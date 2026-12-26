"""Stage 1 scorecard: completeness, surface kind, base colour and position.

Pools the results of the separate checks for one scene version and writes
  position_summary.json, position_worst.csv, position_map.png and scorecard.md.
Position has three sources:
  ground edges  the true edges in layout/rulers/edge_reference.json, read by eye on random samples
                (position_patches.py). The automatic matcher is not used for the score: where
                the scene lacks a gravel strip it follows the wrong side of the strip.
                The names in that file came from the v16 scene. --renamed holds the same points
                named after what the photographs show; they give the score, the old names stand beside it.
                --blind adds a second set, drawn and read from the photographs without a scene.
  markings      position_lines.py
  objects       position_objects.py, without the matches an eye review found false
A marking sample or an object counts as measured only if its best match clearly beats every
rival and two independent halves of the photographs agree. The share that was measured
stands beside every score.

Which edge of the scene a reference point is compared with (see meeting()): an edge of the
paving is the same edge whichever paving ends there and whether grass or gravel follows,
because the point says where the paving ends. The far side of a gravel strip is another edge
and never counts for it, nor do the front, the foot and the back of a curb for each other.
The older rule asked for the same material names; its scores are printed beside the new ones.

The overall average counts the 13 rows named in AVERAGE equally. The list is fixed, so that
versions stay comparable; a row without a score stops the average instead of changing it.
"""
import argparse
import csv
import json
from math import erf
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt   # noqa: E402
import numpy as np                # noqa: E402
from matplotlib.colors import LinearSegmentedColormap   # noqa: E402
from scipy.spatial import cKDTree   # noqa: E402
import shapely as sh              # noqa: E402

from mcity.classes import family, having   # noqa: E402

AVERAGE = ('Completeness', 'Surface kind', 'Base colour', 'Curb', 'Road edge to grass or gravel',
           'Sidewalk and other ground edges', 'Road marking, sideways', 'Sign', 'Street lamp', 'Signal head',
           'Facing: sign', 'Facing: signal head', 'Facing: street lamp')
BLUE = LinearSegmentedColormap.from_list('blue', ['#cce3fd', '#84b9f3', '#338ced', '#1b64be', '#0e3d7e'])

EDGES = {'Curb': ('curb',), 'Road edge to grass or gravel': ('road | grass', 'road | gravel'),
         'Sidewalk and other ground edges': ('walk | grass', 'grass | gravel', 'pavement change', 'tactile panel')}
LINES = {'Road marking, sideways': 'marking', 'Road marking, lengthways': 'marking end'}
OBJECTS = ('sign', 'signal head', 'signal support', 'street lamp', 'channelizer', 'barrier and fence', 'structure',
           'cabinet and other')


def number(row, key):
    value = row.get(key)
    return float(value) if value not in ('', None, 'nan') else np.nan


def usable(row, opts):
    """A clear, repeatable position that does not sit on the edge of the search range."""
    if not row.get('score') or row['edge_of_range'] == 'True':
        return False
    return number(row, 'score')-number(row, 'rival') > opts.lead and number(row, 'half_gap') <= opts.agree


def turn_usable(row, opts):
    return usable(row, opts) and number(row, 'turn_lead') > opts.turn_lead and number(row, 'turn_gap') <= opts.turn_agree


def interval(hits, n):
    """95% Wilson interval of a share."""
    z, p = 1.96, hits/n
    mid, half = (p+z*z/2/n)/(1+z*z/n), z*np.sqrt(p*(1-p)/n+z*z/4/n/n)/(1+z*z/n)
    return [round(float(mid-half), 3), round(float(mid+half), 3)]


# The distance counts at the ruler point itself. Chains shorter than 30 cm are not listed, so a gap that long is bridged.
AT_POINT, GAP = .03, .3   # metres along the edge
ROAD, LOOSE = {'asphalt', 'pad', 'lane', 'blue'}, {'grass', 'gravel'}


def meeting(kind, pair):
    """What meets at a boundary of the scene, without the names of the materials."""
    if '|' not in pair:
        return kind
    a, b = pair.split('|')
    if {a, b} == LOOSE:
        return 'gravel|grass'
    if b == 'tactile' and a not in ROAD:
        return 'concrete|tactile'
    if {a, b} & {'zinc', 'iron'}:
        return 'concrete|grate' if a in ('concrete', 'gutter', 'curb') else pair
    if a in ROAD and b == 'lane':   # a concrete road slab beside asphalt
        return 'road|concrete'
    if pair == 'concrete|gutter':
        return pair
    if kind == 'curb':
        return 'curb|loose' if b in LOOSE else 'road|curb' if a in ROAD else 'concrete|curb'
    if b in LOOSE:
        return 'paving|loose'
    return f'road|{b}' if a in ROAD and b in ('concrete', 'tactile') else pair


# Names used in the photographs (blind points), what each may meet in the scene, and the same with material names.
PHOTO = {'road|grass': {'paving|loose'}, 'road|gravel': {'paving|loose'}, 'walk|grass': {'paving|loose'}, 'walk|gravel': {'paving|loose'},
         'gravel|grass': {'gravel|grass'}, 'road|walk': {'road|concrete', 'road|curb'}, 'walk|tactile': {'concrete|tactile'},
         'road|gutter': {'road|curb', 'road|concrete'}, 'road|curb': {'road|curb'}, 'gutter|curb': {'concrete|curb'},
         'walk|curb': {'concrete|curb', 'concrete|gutter'}, 'walk|grate': {'concrete|grate'}, 'curb|loose': {'curb|loose'},
         # Only among the renamed points: a flush slab that is driven on, and a tactile panel at the road.
         'road|slab': {'road|concrete', 'road|curb'}, 'road|tactile': {'road|tactile', 'road|concrete', 'road|curb'}}
PHOTO_ROW = {'Curb': ('road|gutter', 'road|curb', 'gutter|curb', 'walk|curb', 'curb|loose'), 'Road edge to grass or gravel': ('road|grass', 'road|gravel'),
             'Sidewalk and other ground edges': ('walk|grass', 'walk|gravel', 'gravel|grass', 'road|walk', 'walk|tactile', 'road|slab', 'road|tactile')}


def reference_errors(path, data, names=False, reach=None):
    """Distance from every reference point to the scene's boundary where the same surfaces meet.

    names: the older rule, which also asks for the same material names.
    """
    points = json.loads(path.read_text())
    pair = np.array([str(o).split()[1] if len(str(o).split()) > 1 else '' for o in data['owner']])
    which, back = np.unique(np.char.add(np.char.add(data['kind'].astype(str), '/'), pair), return_inverse=True)
    meets = np.array([meeting(*w.split('/', 1)) for w in which])[back]
    ground = np.isin(data['kind'], [k for kinds in EDGES.values() for k in kinds])
    tree = cKDTree(data['xyz'][:, :2])
    out = []
    for p in points:
        n = np.array(p['normal'])
        near = np.array(tree.query_ball_point(p['xy'], 1.6), int)
        if 'seen' in p and p['absent']:   # nothing meets there in the photographs, so any ground edge is wrong
            same = ground[near]
        elif 'seen' in p:   # read from the photographs, so the names are ours and not the scene's
            same = np.isin(meets[near], list(PHOTO[p['seen']]))
            beyond = p['seen'].split('|')[1]
            if names and beyond in LOOSE:
                same &= np.char.endswith(pair[near], beyond)
        elif names:
            same = (data['kind'][near] == p['kind']) & (pair[near] == p['pair'])
        else:
            same = meets[near] == meeting(p['kind'], p['pair'])
        near = near[same & (data['normal'][near] @ n > .9)]
        d = data['xyz'][near, :2]-p['xy']
        across, along = np.abs(d @ n), np.abs(d @ [-n[1], n[0]])
        first = along.min() if len(along) else np.inf
        across = across[along < (reach or (AT_POINT if first < AT_POINT else first+AT_POINT if first < GAP else 0))]
        if p['absent']:   # wrong while the scene still draws an edge there
            out.append((p, np.inf if (across < .5).any() else 0.))
        else:
            out.append((p, across.min() if len(across) else np.inf))
    return out


def ceiling(points, limit):
    """Share a perfect scene would reach, given how well the points could be read."""
    return float(np.mean([1. if p['absent'] else erf(limit/(p.get('sigma', .05)*2**.5)) for p in points]))


def row_of(p):
    """Row of a ground point: by what the photographs show, else by the kind copied from the scene."""
    if 'row' in p:
        return p['row']
    return next((name for name, kinds in EDGES.items() if p['kind'] in kinds), None)


def edge_stats(errors, limit):
    e = np.array(errors)
    hits = int((e <= limit).sum())
    return dict(unit='samples', measured=len(e), within=round(hits/len(e), 3), interval_95=interval(hits, len(e)),
                within_25cm=round(float((e <= .25).mean()), 3), over_50cm_or_no_such_edge=round(float((e > .5).mean()), 3),
                median=round(float(np.median(e)), 3))


def overall(scores):
    """Mean of the AVERAGE rows, and the rows that have no score."""
    missing = [name for name in AVERAGE if scores.get(name) is None]
    return (None if missing else float(np.mean([scores[name] for name in AVERAGE]))), missing


def stats(error, weight, limit):
    order = np.argsort(error)
    e, w = error[order], weight[order]
    c = np.cumsum(w)/w.sum()
    at = lambda q: float(e[min(np.searchsorted(c, q), len(e)-1)])
    return dict(within=round(float(w[e <= limit].sum()/w.sum()), 3), median=round(at(.5), 3), p90=round(at(.9), 3))


def position(opts):
    data = dict(np.load(opts.lines))
    edges = dict(np.load(opts.edges))
    kind = np.where(data['end'], 'marking end', data['kind'])
    size, off = data['length'], np.abs(data['shift'])
    summary = {}
    errors, named = (reference_errors(opts.reference, edges, names) for names in (False, True))
    blind, blind_named = (reference_errors(opts.blind, edges, names) if opts.blind else [] for names in (False, True))
    photo = reference_errors(opts.renamed, edges) if opts.renamed else errors
    pick = lambda some, name: [(p, e) for p, e in some if row_of(p) == name]
    for name, kinds in EDGES.items():
        k = np.isin(data['kind'], kinds)
        some = pick(photo, name)
        summary[name] = edge_stats([e for p, e in some], opts.limit)
        if opts.renamed:
            summary[name]['old_names'] = edge_stats([e for _, e in pick(errors, name)], opts.limit)
        summary[name].update(perfect_scene=round(ceiling([p for p, _ in some], opts.limit), 2),
                             same_names=edge_stats([e for _, e in pick(named, name)], opts.limit)['within'],
                             scene_m=round(float(size[k].sum())), visible_m=round(float(size[k & data['seen']].sum())))
        some = [(p, e) for p, e in blind if p['seen'] in PHOTO_ROW[name]]
        if some:
            summary[name]['blind'] = dict(edge_stats([e for _, e in some], opts.limit), perfect_scene=round(ceiling([p for p, _ in some], opts.limit), 2),
                                          same_names=edge_stats([e for p, e in blind_named if p['seen'] in PHOTO_ROW[name]], opts.limit)['within'])
    summary['All ground edges'] = edge_stats([e for p, e in photo if row_of(p)], opts.limit)
    paint = edge_stats([e for p, e in reference_errors(opts.reference, data, reach=.6) if p['kind'] == 'marking'], opts.limit)
    for name, what in LINES.items():
        k = kind == what
        seen, ok = k & data['seen'], k & data['matched']
        summary[name] = dict(unit='m', scene_m=round(float(size[k].sum())), visible=round(float(size[seen].sum())), measured=round(float(size[ok].sum())),
                             **stats(off[ok], size[ok], opts.limit))
    summary['Road marking, sideways']['by_eye'] = paint
    verdict = {}
    if opts.review:
        with opts.review.open() as file:
            verdict = {r['unit']: r['verdict'] for r in csv.DictReader(file)}
    with opts.objects.open() as file:
        rows = list(csv.DictReader(file))
    for r in rows:
        if r['unit'] in verdict or r['family'].startswith('span'):   # wires are too thin to match
            r['score'] = ''
    for g in OBJECTS:
        some = [r for r in rows if r['group'] == g]
        ok = [r for r in some if usable(r, opts)]
        entry = dict(unit='objects' if g not in ('barrier and fence', 'structure') else 'pieces', visible=len(some), measured=len(ok))
        if ok:
            entry.update(stats(np.array([number(r, 'horizontal') for r in ok]), np.ones(len(ok)), opts.limit))
        if ok and g in ('sign', 'signal head'):   # posts have no clear end at the ground
            entry['height'] = stats(np.array([abs(number(r, 'dz')) for r in ok]), np.ones(len(ok)), opts.limit)
        turned = [r for r in some if turn_usable(r, opts)]
        if turned:
            entry['facing'] = dict(could=sum(number(r, 'turn') == number(r, 'turn') for r in some), measured=len(turned),
                                   **stats(np.array([abs(number(r, 'turn')) for r in turned]), np.ones(len(turned)), opts.turn))
        summary[g[0].upper()+g[1:]] = entry
    return data, kind, rows, summary, photo


def worst(opts, data, kind, rows):
    """Runs of one line that are off by more than twice the limit, and the objects that are."""
    out = []
    # The size of a large mismatch is only a lead: the matcher may follow a neighbouring edge.
    bad = data['matched'] & (np.abs(data['shift']) > 2*opts.limit)
    for owner in np.unique(data['owner'][bad]):
        k = np.flatnonzero(bad & (data['owner'] == owner))
        points = sh.points(data['xyz'][k, :2])
        parts = np.asarray(sh.get_parts(sh.union_all(sh.buffer(points, 1.6))))
        which = sh.STRtree(parts).query(points, predicate="intersects")[1]
        for p in np.unique(which):
            i = k[which == p]
            length = data['length'][i].sum()
            if length < 1.5:
                continue
            c = data['xyz'][i].mean(axis=0)
            out.append(dict(what=kind[i[0]], name=owner, x=round(c[0], 1), y=round(c[1], 1), metres=round(float(length), 1),
                            error_cm=round(float(np.median(np.abs(data['shift'][i])))*100), views=int(np.median(data['views'][i]))))
    out.sort(key=lambda r: -abs(r['error_cm'])*min(r['metres'], 20))
    objects = [dict(what=r['group'], name=r['unit'], x=r['x'], y=r['y'], metres='', views=r['views'],
                    error_cm=round(number(r, 'horizontal')*100), move_x_cm=round(number(r, 'dx')*100), move_y_cm=round(number(r, 'dy')*100),
                    height_cm=round(number(r, 'dz')*100) if r['group'] in ('sign', 'signal head') else '',
                    turn_deg=round(number(r, 'turn')) if turn_usable(r, opts) else '')
               for r in rows if usable(r, opts) and (number(r, 'horizontal') > opts.limit or
                                                     (r['group'] in ('sign', 'signal head') and abs(number(r, 'dz')) > opts.limit) or
                                                     (turn_usable(r, opts) and abs(number(r, 'turn')) > opts.turn))]
    objects.sort(key=lambda r: -r['error_cm'])
    fields = ['what', 'name', 'x', 'y', 'metres', 'error_cm', 'move_x_cm', 'move_y_cm', 'height_cm', 'turn_deg', 'views']
    with (opts.output/'position_worst.csv').open('w', newline='') as file:
        writer = csv.DictWriter(file, fields)
        writer.writeheader()
        writer.writerows(out+objects)
    return out, objects


def chart(opts, data, kind, rows, errors):
    fig, axes = plt.subplots(1, 3, figsize=(18, 10.4), sharex=True, sharey=True, layout='constrained')
    scale = dict(vmin=0, vmax=.5, cmap=BLUE)
    paint = np.isin(kind, ['marking', 'marking end'])
    edges = [(p, e) for p, e in errors if row_of(p)]
    ax = axes[0]
    ax.scatter(*data['xyz'][~paint & data['seen'], :2].T, s=1, c='#c9c9c9')
    dots = ax.scatter(*np.array([p['xy'] for p, _ in edges]).T, s=46, c=[min(e, 1) for _, e in edges], edgecolors='#555555', linewidths=.6, **scale)
    ax.set_title(f'Curbs, road and ground edges: {len(edges)} random samples')
    ax = axes[1]
    ax.scatter(*data['xyz'][paint & data['seen'] & ~data['matched'], :2].T, s=1, c='#c9c9c9')
    ok = paint & data['matched']
    order = np.flatnonzero(ok)[np.argsort(np.abs(data['shift'][ok]))]
    ax.scatter(*data['xyz'][order, :2].T, s=8, c=np.abs(data['shift'][order]), **scale)
    ax.set_title('Road markings')
    ax = axes[2]
    good, rest = [r for r in rows if usable(r, opts)], [r for r in rows if not usable(r, opts)]
    good.sort(key=lambda r: number(r, 'horizontal'))
    ax.scatter([float(r['x']) for r in rest], [float(r['y']) for r in rest], s=7, c='#c9c9c9')
    ax.scatter([float(r['x']) for r in good], [float(r['y']) for r in good], s=46, c=[number(r, 'horizontal') for r in good],
               edgecolors='#555555', linewidths=.6, **scale)
    ax.set_title('Objects')
    for ax in axes:
        ax.set_aspect('equal')
        ax.set_xlabel('x, metres east')
        ax.grid(color='#eeeeee', linewidth=.7)
        ax.set_axisbelow(True)
        ax.spines[['top', 'right']].set_visible(False)
    axes[0].set_ylabel('y, metres north')
    bar = fig.colorbar(dots, ax=axes, shrink=.45, extend='max', pad=.01)
    bar.set_label('Position error, metres')
    fig.suptitle(f'Position error of the Stage 1 scene, {opts.version}. Grey: visible, but not measured', fontsize=14)
    fig.savefig(opts.output/'position_map.png', dpi=100)


def basis(opts, summary, kinds, scored, colours):
    """What each averaged row was measured on, and which part of the scene that is."""
    out = {}
    if opts.evidence:
        with np.load(opts.evidence) as f:
            kept = f['site'] & (f['h'] >= .25) & (f['h'] < 14) & (f['sigma'] < .1) & ~f['plant']
            out['Completeness'] = f'{kept.sum():,} July structure points within 12 m of the pavement; nothing beyond that, no plants'
    seen = sum(number(r, 'area_m2') for r in colours.values())
    if kinds:
        out['Surface kind'] = f"{kinds['judged']} random points for {kinds['all']['area_m2']:,} m² that the July cameras see within 40 m"
        if opts.triangles:
            with np.load(opts.triangles) as f:
                beyond = having('background')
                far = np.array([family(n) in beyond for n in f['asm']])
                v, t = f['v'], f['t'][~far[f['a']]]
                size = np.empty(len(t))
                for k in range(0, len(t), 10**7):   # all corners at once do not fit into the memory
                    p, q, r = (v[t[k:k+10**7, c]] for c in range(3))
                    size[k:k+10**7] = np.linalg.norm(np.cross(q-p, r-p), axis=1)/2
                total = size.sum()
            out['Surface kind'] += f", {kinds['all']['area_m2']/total:.0%} of all faces"
    part = sum(number(colours[m], 'area_m2') for m in scored)
    out['Base colour'] = f'{len(scored)} materials of {len(colours)}, {part/seen:.0%} of the visible area with a plain colour'
    for name in AVERAGE:
        s = summary.get(name, {})
        if s.get('unit') == 'samples':
            out[name] = f"{s['measured']} points for {s['visible_m']:,} m seen of {s['scene_m']:,} m in the scene"
            if 'blind' in s:
                out[name] += f"; {s['blind']['measured']} blind points"
        elif s.get('unit') == 'm':
            out[name] = f"{s['measured']:,} m of {s['visible']:,} m seen, {s['scene_m']:,} m in the scene"
        elif s:
            out[name] = f"{s['measured']} of {s['visible']} {s['unit']} ({s['measured']/s['visible']:.0%})"
        elif name.startswith('Facing: '):
            f = summary[name[8].upper()+name[9:]].get('facing')
            out[name] = f"{f['measured']} of {f['could']} objects ({f['measured']/f['could']:.0%})" if f else 'nothing'
    return out


def averages(opts, scores, summary, based):
    """The rows of the average, with the stricter readings of the ground edges beside them."""
    show = lambda x: '' if x is None else f'{x:.0%}'
    blind = {name: s['blind'] for name, s in summary.items() if 'blind' in s}
    text = ['', f'## The {len(AVERAGE)} averaged rows', '']
    text += ['| Row | Score | Old names | Old names, older rule | Blind points | Blind, older rule | Measured on |', '|---|---|---|---|---|---|---|']
    for name in AVERAGE:
        b, s = blind.get(name, {}), summary.get(name, {})
        text.append(f"| {name} | {show(scores.get(name)) or 'to be read'} | {show(s.get('old_names', {}).get('within'))} | {show(s.get('same_names'))} | {show(b.get('within'))} | "
                    f"{show(b.get('same_names'))} | {based.get(name, '')} |")
    old = scores | {name: s['same_names'] for name, s in summary.items() if 'same_names' in s}
    labels = {name: s['old_names']['within'] for name, s in summary.items() if 'old_names' in s}
    for title, table in (('Overall average', scores), ('With the old names of the ground points', scores | labels if labels else None),
                         ('With the old names and the older matching rule', old),
                         ('With the blind points for ground edges', scores | {name: b['within'] for name, b in blind.items()} if blind else None)):
        if table:
            mean, missing = overall(table)
            text += ['', f'**{title}: {mean:.1%}**' if not missing else f"**{title}: not available.** No score for: {', '.join(missing)}."]
    if labels:
        text += ['', 'Old names: what meets at each ground point as copied from the v16 scene. The score uses the names read from the photographs.']
    text += ['', 'Older rule: a ground edge counts only under the same material names. The score asks for the same edge of the paving,',
             'whichever paving ends there and whether grass or gravel follows. The distance limit is the same.']
    best = [f"{name.lower()} {s['perfect_scene']:.0%}"+(f" ({s['blind']['perfect_scene']:.0%} on the blind points)" if 'blind' in s else '')
            for name, s in summary.items() if 'perfect_scene' in s]
    return text+['', f"A perfect scene would score about, because the points themselves are read to a few centimetres: {', '.join(best)}."]


def leaf_lines(path, scored, fine):
    """Leaf colour per plant, and the base-colour row if its leaf kinds counted as materials. Neither enters the average."""
    s = json.loads(path.read_text())
    text = []
    for title, some in (('plants on the site', s['site']), ('woodland outside', s['woodland'])):
        n = some['measured']
        text += [f"| Leaf colour per plant, {title} (not averaged) | {some['yes']/n:.0%}: {some['yes']} fit, {some['no']} are off, {some['unclear']} unclear | {n} of {some['seen']} plants seen |"
                 if n else f'| Leaf colour per plant, {title} (not averaged) | not measurable | no plant |']
    if not s['kinds']:
        return text
    other = [m for m in scored if not m.startswith(('leaf', 'needle', 'hedge'))]
    kinds = [k['fits'] for k in s['kinds'].values()]
    good = sum(m in fine for m in other)
    return [*text,
            f'| Base colour without any leaf material (not averaged) | {good} of {len(other)} ({good/len(other):.0%}) | {len(other)} materials |',
            f"| Base colour with each leaf kind as one material (not averaged) | {good+kinds.count('yes')} of {len(other)+len(kinds)} ({(good+kinds.count('yes'))/(len(other)+len(kinds)):.0%}) | {len(other)} materials and {len(kinds)} leaf kinds |"]


def brightness_lines(path):
    """Brightness of level surfaces against the photographs. It enters no score; brightness.md beside the table has the details."""
    with path.open() as file:
        rows = list(csv.DictReader(file))
    text = ['', '## Brightness, for information only', '',
            'Not in any score or average. Sunlit asphalt beside the surface = 1; the last two columns are model / photograph, against asphalt and against the concrete lane.', '',
            '| Surface | Photographs | Model | Against asphalt | Against the lane | Mark |', '|'+'---|'*6]
    for r in rows:
        photo = r['photo'] if r['photo'] != 'inf' else 'overexposed'
        text.append(f"| {r['surface']} | {photo} ({r['photos']} photos) | {r['model']}{'' if r['source'] == 'render' else ' *'} | {r['times']} | {r['times_lane']} | {r['mark']} |")
    marked = [f"{r['surface']} ({r['mark']})" for r in rows if r['mark'].startswith('too')]
    return text+['', '\\* estimated from the base colours, too few stills of the same views.', '', f"Marked: {', '.join(marked) or 'none'}."]


def left_out_line(files):
    """Objects that the measurement passes did not see. All passes must have left out the same ones."""
    hidden = {str(f): json.loads(f.read_text()).get('hidden', []) for f in files}
    if len({tuple(h) for h in hidden.values()}) > 1:
        raise SystemExit(f'The passes left out different objects: {hidden}')
    names = next(iter(hidden.values()), [])
    return ['', f"Not measured: {', '.join(names)}. The passes left these objects out, so the scores describe the surfaces below them, "
            "not the objects."] if names else []


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--lines', type=Path, required=True, help='lines_both.npz from position_lines.py')
    ap.add_argument('--edges', type=Path, required=True, help='edges_fine.npz from position_lines.py')
    ap.add_argument('--objects', type=Path, required=True, help='objects.csv from position_objects.py')
    ap.add_argument('--review', type=Path, help='Eye review of matches: unit, verdict; every unit in it is left out')
    ap.add_argument('--reference', type=Path, default=Path('layout/rulers/edge_reference.json'))
    ap.add_argument('--renamed', type=Path, help='The same ground points, named after the photographs')
    ap.add_argument('--blind', type=Path, help='Edges read from the photographs without a scene')
    ap.add_argument('--triangles', type=Path, help='World triangles, to state the visible share of the surface')
    ap.add_argument('--evidence', type=Path, help='Completeness evidence, to state its size')
    ap.add_argument('--materials', type=Path, required=True, help='Output folder of material_check.py')
    ap.add_argument('--completeness', type=Path, required=True, help='metrics.json of the completeness check')
    ap.add_argument('--leaves', type=Path, help='Summary of leaf_colour.py; adds lines of its own, outside the average')
    ap.add_argument('--brightness', type=Path, help='brightness.csv from brightness.py; adds a table below the scores, outside the average')
    ap.add_argument('--pass-settings', type=Path, nargs='+', default=[], help='settings.json of the measurement passes, to list the objects they left out')
    ap.add_argument('--version', required=True, help='Scene version, as named in the completeness file')
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--limit', type=float, default=.1, help='Largest acceptable position error, in metres')
    ap.add_argument('--turn', type=float, default=5, help='Largest acceptable turn, in degrees')
    ap.add_argument('--lead', type=float, default=.02)
    ap.add_argument('--agree', type=float, default=.1)
    ap.add_argument('--turn-lead', type=float, default=.02)
    ap.add_argument('--turn-agree', type=float, default=8)
    opts = ap.parse_args()
    opts.output.mkdir(parents=True, exist_ok=True)
    data, kind, rows, summary, errors = position(opts)
    lines, objects = worst(opts, data, kind, rows)
    chart(opts, data, kind, rows, errors)
    (opts.output/'position_summary.json').write_text(json.dumps(summary, indent=1)+'\n')
    labels = opts.materials/'class_summary.json'   # needs the crops read by eye
    kinds = json.loads(labels.read_text())['reviewed'] if labels.exists() else None
    colour = [json.loads((opts.materials/n).read_text()) for n in ('colour_summary.json', 'colour_summary_sign_reference.json')]
    tables = []
    for n in ('colour.csv', 'colour_sign_reference.csv'):
        with (opts.materials/n).open() as file:
            tables.append({r['material']: r for r in csv.DictReader(file)})
    left_out = {*colour[0]['patches_missed_object'], *colour[0]['materials_unscored']}
    scored = [m for m in tables[0] if m not in left_out]
    worst_case = {m: [number(t[m], 'delta_e') for t in tables] for m in scored}
    area = {m: number(tables[0][m], 'area_m2') for m in scored}
    fine, wrong = ([m for m in scored if test(worst_case[m])] for test in (lambda e: max(e) <= 5, lambda e: min(e) > 5))
    share = lambda some: sum(area[m] for m in some)/sum(area.values())
    recall = json.loads(opts.completeness.read_text())
    text = [f'# Stage 1 scorecard, {opts.version}', '', '| Check | Score | Measured on |', '|---|---|---|']
    found = recall[opts.version]
    text.append(f"| Completeness: structure in the photos that the scene has | {found['all']:.0f}% ({found['without_perimeter_fence']:.0f}% without the perimeter fence) | July structure points |")
    if kinds:
        k = kinds['all']
        text.append(f"| Surface kind: visible area with the right kind of surface | {k['area_weighted']:.0%} ({k['interval_95'][0]:.0%} to {k['interval_95'][1]:.0%}) | {k['area_m2']} m² |")
    text.append(f'| Base colour: materials whose hue and saturation fit | {len(fine)} of {len(scored)} fit, {len(wrong)} are off, {len(scored)-len(fine)-len(wrong)} unclear ({share(fine):.0%}, {share(wrong):.0%} and {1-share(fine)-share(wrong):.0%} of the area) | {len(scored)} materials |')
    if opts.leaves:
        text += leaf_lines(opts.leaves, scored, fine)
    for name, s in summary.items():
        base = f"| Position: {name[0].lower()+name[1:]} within {opts.limit*100:.0f} cm "
        if 'interval_95' in s:
            text.append(base+f"| {s['within']:.0%} ({s['interval_95'][0]:.0%} to {s['interval_95'][1]:.0%}); {s['over_50cm_or_no_such_edge']:.0%} over 50 cm or no such edge | {s['measured']} random samples |")
        elif 'within' in s:
            text.append(base+f"| {s['within']:.0%} (median {s['median']*100:.0f} cm, 90% under {s['p90']*100:.0f} cm) | {s['measured']} of {s['visible']} {s['unit']} |")
        else:
            text.append(base+f"| not measurable | 0 of {s['visible']} {s['unit']} |")
        if 'height' in s:
            text.append(f"| Height: {name.lower()} within {opts.limit*100:.0f} cm | {s['height']['within']:.0%} | {s['measured']} of {s['visible']} |")
        if 'facing' in s and s['facing']['measured'] >= 10:
            f = s['facing']
            text.append(f"| Facing: {name.lower()} within {opts.turn:.0f}° | {f['within']:.0%} (median {f['median']:.0f}°, 90% under {f['p90']:.0f}°) | {f['measured']} of {f['could']} |")
    scores = {'Completeness': found['all']/100, 'Surface kind': kinds and kinds['all']['area_weighted'], 'Base colour': len(fine)/len(scored)}
    scores |= {name: s.get('within') for name, s in summary.items()}
    scores |= {f'Facing: {name.lower()}': s['facing']['within'] for name, s in summary.items() if 'facing' in s}
    text += averages(opts, scores, summary, basis(opts, summary, kinds, scored, tables[0]))
    text += left_out_line(opts.pass_settings)
    if opts.brightness:
        text += brightness_lines(opts.brightness)
    (opts.output/'scorecard.md').write_text('\n'.join(text)+'\n')
    print('\n'.join(text))
    print(len(lines), 'line runs over', 2*opts.limit, 'm;', len(objects), 'objects off')


if __name__ == '__main__':
    main()
