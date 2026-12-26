/* Leaf cover of the plants in many views at once. Compiled and called by tree_cover.py.

   A plant is a cloud of leaf points. For every cell of 8 x 8 pixels of every view TAU holds the layers of leaves of all plants together,
   so exp(-TAU) is the share of light that comes through. A trial changes one plant and asks for the change of the cost:
   the pixels in which the light let through and the open sky of the photograph disagree. */
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#define CELL 8.f
#define TOP 8.f                                   /* so many layers are taken as closed */

typedef struct { float R[9], C[3], f, cx, cy; int32_t w, h; int64_t off; } View;
typedef struct { int v, u0, v0, u1, v1; int64_t at; } Patch;            /* the cells of one view that a plant touches */
typedef struct { Patch *a; int n; float *pool; int64_t used, size; } Set;

static const View *V;
static int NV, NL, MORE = 1, *LIST, *IU, *IV;
static float *TAU, *TMP, EX[1026], BOX, KAPPA, LAYER;
static const uint8_t *S, *W;                      /* open sky of the photograph and weight of every cell */
static int64_t NTMP;
static Set OLD, NEW;                              /* the plant as it stands, and the trial */

static inline float ex(float t) {
    if (t <= 0) return 1;
    if (t >= TOP) return 0;
    float s = t*(1024.f/TOP);
    int i = (int)s;
    return EX[i]+(s-i)*(EX[i+1]-EX[i]);
}

/* The sky of a cell is wrong. LAYER adds a cost for every layer of leaves before clear sky, so that a plant also feels a gap that others cover. */
static inline float cost(float q, float t, float e) {
    float s = fabsf(q-e);
    if (LAYER > 0 && q > .5f) s += LAYER*(2*q-1)*(t < 0 ? 0 : t > 3*TOP ? 3 : t/TOP);
    return s;
}

void init(const View *v, int nv, float *tau, const uint8_t *s, const uint8_t *w, float kappa) {
    V = v; NV = nv; TAU = tau; S = s; W = w; KAPPA = kappa;
    for (int i = 0; i < 1026; i++) EX[i] = expf(-i*TOP/1024.f);
    if (LIST) return;
    LIST = malloc(nv*sizeof(int)); IU = malloc(4*65536); IV = malloc(4*65536);
    OLD.a = malloc(nv*sizeof(Patch)); NEW.a = malloc(nv*sizeof(Patch));
}

void set_layer(float m) { LAYER = m; }
void set_box(float b) { BOX = b; }                /* metres over which a leaf point is spread */

static float *room(Set *s, int64_t n) {
    if (s->used+n > s->size) { s->size = 2*(s->used+n)+4096; s->pool = realloc(s->pool, s->size*sizeof(float)); }
    float *p = s->pool+s->used;
    memset(p, 0, n*sizeof(float));
    s->used += n;
    return p;
}

/* Running sum over b values, centred, along n cells that lie step apart. */
static void spread(float *r, int n, int step, int b) {
    float sum = 0, keep[32] = {0};
    int at = 0, half = b/2;
    for (int i = 0; i < n+half; i++) {
        float in = i < n ? r[i*step] : 0;
        sum += in-keep[at];
        keep[at] = in;
        at = (at+1)%b;
        if (i >= half) r[(i-half)*step] = sum;
    }
}

/* Layers of leaves of one plant in the views of LIST. */
static void draw(Set *out, const float *p, int n, float area) {
    out->n = 0; out->used = 0;
    if (n <= 0) return;
    float mid[3] = {0, 0, 0};
    int step = n > 512 ? n/512 : 1, m = 0;
    for (int i = 0; i < n; i += step, m++) for (int k = 0; k < 3; k++) mid[k] += p[3*i+k];
    for (int k = 0; k < 3; k++) mid[k] /= m;
    for (int q = 0; q < NL; q++) {
        const View *v = V+LIST[q];
        const float *R = v->R, g = v->f/CELL, ox = v->cx/CELL, oy = v->cy/CELL;
        float dx = mid[0]-v->C[0], dy = mid[1]-v->C[1], dz = mid[2]-v->C[2], dc = fmaxf(sqrtf(dx*dx+dy*dy+dz*dz), 1);
        float cells = 144.f*(g/dc)*(g/dc);        /* far away a part of the points is enough */
        int use = 25*cells < n ? (int)(25*cells) : n;
        if (use < 1200) use = n < 1200 ? n : 1200;
        int a0 = 1<<30, b0 = 1<<30, a1 = -1, b1 = -1, k = 0;
        for (int i = 0; i < use; i++) {
            float x = p[3*i]-v->C[0], y = p[3*i+1]-v->C[1], z = p[3*i+2]-v->C[2], c = x*R[2]+y*R[5]+z*R[8];
            if (c < .8f) continue;
            int iu = (int)floorf((x*R[0]+y*R[3]+z*R[6])*g/c+ox), iv = (int)floorf((x*R[1]+y*R[4]+z*R[7])*g/c+oy);
            if (iu < -8 || iv < -8 || iu >= v->w+8 || iv >= v->h+8) continue;
            IU[k] = iu; IV[k++] = iv;
            if (iu < a0) a0 = iu;
            if (iu > a1) a1 = iu;
            if (iv < b0) b0 = iv;
            if (iv > b1) b1 = iv;
        }
        if (!k) continue;
        int b = (int)(BOX*g/dc+.5f);
        b = b < 1 ? 1 : b > 25 ? 25 : b;
        a0 -= b/2; b0 -= b/2; a1 += b-b/2; b1 += b-b/2;
        int w = a1-a0+1, h = b1-b0+1;
        if ((int64_t)w*h > NTMP) { NTMP = 2*(int64_t)w*h; TMP = realloc(TMP, NTMP*sizeof(float)); }
        memset(TMP, 0, (int64_t)w*h*sizeof(float));
        for (int i = 0; i < k; i++) TMP[(int64_t)(IV[i]-b0)*w+IU[i]-a0] += 1;
        int u0 = a0 < 0 ? 0 : a0, v0 = b0 < 0 ? 0 : b0, u1 = a1 >= v->w ? v->w-1 : a1, v1 = b1 >= v->h ? v->h-1 : b1;
        if (u0 > u1 || v0 > v1) continue;
        if (b > 1) {
            for (int j = 0; j < h; j++) spread(TMP+(int64_t)j*w, w, 1, b);
            for (int i = 0; i < w; i++) spread(TMP+i, h, w, b);
        }
        Patch *t = out->a+out->n++;
        *t = (Patch){LIST[q], u0, v0, u1, v1, 0};
        float *d = room(out, (int64_t)(u1-u0+1)*(v1-v0+1)), value = KAPPA*area/use*(g/dc)*(g/dc)/(b*b);
        t->at = d-out->pool;
        for (int j = v0; j <= v1; j++) for (int i = u0; i <= u1; i++) *d++ = value*TMP[(int64_t)(j-b0)*w+i-a0];
    }
}

static inline float take(const Set *s, const Patch *t, int i, int j) {
    if (!t || i < t->u0 || i > t->u1 || j < t->v0 || j > t->v1) return 0;
    return s->pool[t->at+(int64_t)(j-t->v0)*(t->u1-t->u0+1)+i-t->u0];
}

/* Starts work on one plant that stands now as these points (area 0: it does not stand yet). reach: radius round (x, y, z) that a changed
   plant may fill. most: so many views at most are judged, -1: every view that sees the place. Returns the number of views. */
int begin(const float *p, int n, float area, float x, float y, float z, float reach, float far, float near, int most) {
    NL = 0;
    for (int q = 0; q < NV; q++) {
        const View *v = V+q;
        const float *R = v->R, dx = x-v->C[0], dy = y-v->C[1], dz = z-v->C[2], d = sqrtf(dx*dx+dy*dy+dz*dz);
        float c = dx*R[2]+dy*R[5]+dz*R[8], u = dx*R[0]+dy*R[3]+dz*R[6], w = dx*R[1]+dy*R[4]+dz*R[7];
        if (d > far || d < near || c < -reach) continue;
        if (c > reach*1.2f && ((u-reach)*v->f/(c+(u > 0 ? reach : -reach))+v->cx > v->w*CELL || (u+reach)*v->f/(c+(u < 0 ? reach : -reach))+v->cx < 0
                            || (w-reach)*v->f/(c+(w > 0 ? reach : -reach))+v->cy > v->h*CELL || (w+reach)*v->f/(c+(w < 0 ? reach : -reach))+v->cy < 0)) continue;
        LIST[NL++] = q;
    }
    MORE = 1;
    draw(&OLD, p, area > 0 ? n : 0, area);
    if (most < 0) return NL;
    /* Only views in which something could change: cells that count and that other plants do not close. */
    int k = 0, o = 0;
    for (int q = 0; q < NL; q++) {
        const View *v = V+LIST[q];
        const Patch *t = o < OLD.n && OLD.a[o].v == LIST[q] ? OLD.a+o++ : 0;
        const float *R = v->R, *T = TAU+v->off, dx = x-v->C[0], dy = y-v->C[1], dz = z-v->C[2], c = dx*R[2]+dy*R[5]+dz*R[8];
        const uint8_t *g = W+v->off;
        int u0 = 0, v0 = 0, u1 = v->w-1, v1 = v->h-1, free = 0;
        if (c > reach*1.2f) {
            float s = v->f/CELL/c, u = (dx*R[0]+dy*R[3]+dz*R[6])*s+v->cx/CELL, w = (dx*R[1]+dy*R[4]+dz*R[7])*s+v->cy/CELL, r = 1.3f*reach*v->f/CELL/(c-reach);
            if (u-r > u0) u0 = (int)(u-r);
            if (w-r > v0) v0 = (int)(w-r);
            if (u+r < u1) u1 = (int)(u+r);
            if (w+r < v1) v1 = (int)(w+r);
        }
        for (int j = v0; j <= v1 && free < 4; j++) for (int i = u0; i <= u1; i++) if (g[j*v->w+i] > 40 && T[j*v->w+i]-take(&OLD, t, i, j) < 4) free++;
        if (free >= 4) LIST[k++] = LIST[q];
    }
    if (k > most) {
        MORE = (k+most-1)/most;
        int m = 0;
        for (int q = 0; q < k; q += MORE) LIST[m++] = LIST[q];
        k = m;
    }
    NL = k;
    draw(&OLD, p, area > 0 ? n : 0, area);
    return NL;
}

/* Change of the cost in pixels when these points stand in place of the present ones. */
double eval(const float *p, int n, float area) {
    draw(&NEW, p, area > 0 ? n : 0, area);
    double sum = 0;
    int o = 0, w = 0;
    while (o < OLD.n || w < NEW.n) {
        const Patch *a = o < OLD.n ? OLD.a+o : 0, *b = w < NEW.n ? NEW.a+w : 0;
        if (a && b && a->v != b->v) { if (a->v < b->v) b = 0; else a = 0; }
        if (a) o++;
        if (b) w++;
        const View *v = V+(a ? a : b)->v;
        const float *T = TAU+v->off;
        const uint8_t *g = W+v->off, *s = S+v->off;
        Patch r = a ? *a : *b;
        if (a && b) {
            if (b->u0 < r.u0) r.u0 = b->u0;
            if (b->v0 < r.v0) r.v0 = b->v0;
            if (b->u1 > r.u1) r.u1 = b->u1;
            if (b->v1 > r.v1) r.v1 = b->v1;
        }
        for (int j = r.v0; j <= r.v1; j++) for (int i = r.u0; i <= r.u1; i++) {
            int64_t c = (int64_t)j*v->w+i;
            if (!g[c]) continue;
            float x = take(&OLD, a, i, j), y = take(&NEW, b, i, j);
            if (x == y) continue;
            float t = T[c], q = s[c]/255.f;
            sum += g[c]*(cost(q, t-x+y, ex(t-x+y))-cost(q, t, ex(t)));
        }
    }
    return sum*MORE*CELL*CELL/255;
}

/* Cost without this plant minus the cost with it, and its pixels in the views used. */
double own(double *pixels) {
    double sum = 0, px = 0;
    for (int o = 0; o < OLD.n; o++) {
        const Patch *a = OLD.a+o;
        const View *v = V+a->v;
        const float *T = TAU+v->off;
        const uint8_t *g = W+v->off, *s = S+v->off;
        for (int j = a->v0; j <= a->v1; j++) for (int i = a->u0; i <= a->u1; i++) {
            int64_t c = (int64_t)j*v->w+i;
            float x = take(&OLD, a, i, j), q = s[c]/255.f;
            if (!g[c] || x <= 0) continue;
            sum += g[c]*(cost(q, T[c]-x, ex(T[c]-x))-cost(q, T[c], ex(T[c])));
            px += g[c]*(1-ex(x));
        }
    }
    *pixels = px*MORE*CELL*CELL/255;
    return sum*MORE*CELL*CELL/255;
}

/* Several processes write the same cells: no addition may get lost. */
static inline void add(float *cell, float x) {
    uint32_t *c = (uint32_t *)cell, was = __atomic_load_n(c, __ATOMIC_RELAXED), is;
    float f;
    do { memcpy(&f, &was, 4); f += x; memcpy(&is, &f, 4); }
    while (!__atomic_compare_exchange_n(c, &was, is, 1, __ATOMIC_RELAXED, __ATOMIC_RELAXED));
}

/* These points take the place of the present ones, in the views of the last begin. */
void commit(const float *p, int n, float area) {
    draw(&NEW, p, area > 0 ? n : 0, area);
    for (int pass = 0; pass < 2; pass++) {
        const Set *s = pass ? &NEW : &OLD;
        for (int o = 0; o < s->n; o++) {
            const Patch *a = s->a+o;
            const float *d = s->pool+a->at;
            float *T = TAU+V[a->v].off;
            for (int j = a->v0; j <= a->v1; j++) for (int i = a->u0; i <= a->u1; i++, d++) if (*d != 0) add(T+(int64_t)j*V[a->v].w+i, pass ? *d : -*d);
        }
    }
    Set t = OLD; OLD = NEW; NEW = t;
}
