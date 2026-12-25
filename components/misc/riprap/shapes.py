"""Misc / riprap. Shapes of broken stone, about 1 wide, as numpy arrays: a block split by planes,
with its sharpest corners worn off and all edges bevelled."""
import numpy as np

BLOCK = np.array([.5, .39, .30])         # half length, width and height of the block before it is split


def clip(faces, normal, offset):
    """The convex body of these faces (lists of corners, seen from outside against the clock) on the inner side of normal*x = offset."""
    kept, rim = [], []
    for face in faces:
        away, part = face @ normal-offset, []
        for i in range(len(face)):
            j = (i+1) % len(face)
            if away[i] <= 0:
                part.append(face[i])
            if (away[i] < 0) != (away[j] < 0) and away[i] != 0 and away[j] != 0:
                part.append(face[i]+(face[j]-face[i])*away[i]/(away[i]-away[j]))
                rim.append(part[-1])
        if len(part) > 2:
            kept.append(np.array(part))
    if len(rim) < 3:
        return kept
    rim = np.array(rim)
    middle = rim.mean(0)
    side = rim[0]-middle
    turn = np.arctan2((rim-middle) @ np.cross(normal, side), (rim-middle) @ side)
    order = np.argsort(turn)
    ring = rim[order][np.r_[True, np.diff(turn[order]) > 1e-6]]
    return kept+[ring] if len(ring) > 2 else kept


def edges(faces, planes):
    """The edges of a convex body: numbers of its two planes and the two ends."""
    found = {}
    for face in faces:
        middle = face.mean(0)
        plane = min(range(len(planes)), key=lambda k: abs(planes[k][0] @ middle-planes[k][1]))
        for p, q in zip(face, np.roll(face, -1, 0)):
            found.setdefault(tuple(np.round((p+q)/2, 5)), []).append((plane, p, q))
    return [(two[0][0], two[1][0], two[0][1], two[0][2]) for two in found.values() if len(two) == 2]


def chipped(corners, triangles, finer, rough, rng):
    """The body with a broken surface: every triangle split into four, finer times, and the corners moved in and out by up to about rough."""
    for _ in range(finer):
        sides = np.sort(triangles[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2), axis=1)
        pairs, number = np.unique(sides, axis=0, return_inverse=True)
        a, b, c = triangles.T
        d, e, f = (number.reshape(-1, 3)+len(corners)).T
        corners = np.concatenate([corners, corners[pairs].mean(1)])
        triangles = np.concatenate([np.stack(t, 1) for t in ((a, d, f), (d, b, e), (f, e, c), (d, e, f))])
    waves = rng.normal(size=(24, 3))*np.geomspace(4, 22, 24)[:, None]
    lift = np.sin(corners @ waves.T+rng.uniform(0, 2*np.pi, 24)) @ np.geomspace(1, .35, 24)/3.5
    return corners*(1+rough*lift/np.linalg.norm(corners, axis=1))[:, None], triangles


def stone(number, cuts, worn, bevel, hollow, finer, rough):
    """Corners, triangles and planes (normal, offset) of one shape. cuts: planes that split the block. worn: how many of the corners that
    stand out furthest are broken off. bevel: how deep the edges are worn off. hollow: how far the middle of a face lies in or out.
    finer, rough: see chipped; the planes stay those of the smooth body."""
    rng = np.random.default_rng([25, number])
    unit = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)
    planes = [(np.eye(3)[k]*way, BLOCK[k]) for k in range(3) for way in (-1, 1)]
    faces = []
    for normal, _ in planes:
        own = unit[(unit @ normal) > 0]
        a = np.cross(normal, own[0]-normal)
        turn = np.arctan2((own-normal) @ a, (own-normal) @ (own[0]-normal))
        faces.append(own[np.argsort(turn)]*BLOCK)
    for k in range(cuts):
        normal = rng.normal(size=3)*[1., 1., .8]
        normal /= np.linalg.norm(normal)
        far = np.linalg.norm(normal*BLOCK)
        planes.append((normal, far*rng.uniform(.72, 1.0)))
        faces = clip(faces, *planes[-1])
    for _ in range(worn):
        tips = np.concatenate(faces)/BLOCK
        out = np.linalg.norm(tips, axis=1)
        if out.max() < 1.12:
            break
        normal = tips[out.argmax()]/BLOCK
        normal /= np.linalg.norm(normal)
        planes.append((normal, np.linalg.norm(normal*BLOCK)*rng.uniform(.96, 1.04)))
        faces = clip(faces, *planes[-1])
    for i, j, p, q in edges(faces, planes):                     # every sharp edge becomes a narrow face
        normal = planes[i][0]+planes[j][0]
        if planes[i][0] @ planes[j][0] > .94 or np.linalg.norm(normal) < .3:
            continue
        normal = normal/np.linalg.norm(normal)
        planes.append((normal, normal @ (p+q)/2-bevel*rng.uniform(.5, 1.5)))
        faces = clip(faces, *planes[-1])
    corners, index = [], {}

    def at(p):
        key = tuple(np.round(p, 3))
        if key not in index:
            index[key] = len(corners)
            corners.append(p)
        return index[key]
    triangles = []
    for face in faces:
        ring = [at(p) for p in face]
        ring = [a for a, b in zip(ring, ring[1:]+ring[:1]) if a != b]
        if len(ring) < 3:
            continue
        p = np.array([corners[i] for i in ring])
        normal = sum(np.cross(p[k]-p[0], p[k+1]-p[0]) for k in range(1, len(p)-1))
        if len(ring) < 5 or np.linalg.norm(normal) < .08:
            triangles += [(ring[0], a, b) for a, b in zip(ring[1:], ring[2:])]
            continue
        middle = len(corners)
        corners.append(p.mean(0)+normal/np.linalg.norm(normal)*rng.uniform(-1., .6)*hollow)
        triangles += [(a, b, middle) for a, b in zip(ring, ring[1:]+ring[:1])]
    corners, triangles = chipped(np.array(corners), np.array(triangles), finer, rough, rng)
    return corners, triangles, (np.array([n for n, _ in planes]), np.array([c for _, c in planes]))
