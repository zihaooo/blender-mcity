"""Misc / riprap. Shapes of broken stone, about 1 wide, as numpy arrays: a block split by planes,
with its sharpest corners worn off."""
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


def stone(number, cuts, worn, hollow):
    """Corners, triangles and planes (normal, offset) of one shape. cuts: planes that split the block. worn: how many of the corners that
    stand out furthest are broken off. hollow: every face is slightly hollow or full, as in broken limestone (more triangles)."""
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
        planes.append((normal, far*rng.uniform(.80, 1.12)))
        faces = clip(faces, *planes[-1])
    for _ in range(worn):
        tips = np.concatenate(faces)/BLOCK
        out = np.linalg.norm(tips, axis=1)
        if out.max() < 1.12:
            break
        normal = tips[out.argmax()]/BLOCK
        normal /= np.linalg.norm(normal)
        planes.append((normal, np.linalg.norm(normal*BLOCK)*rng.uniform(1., 1.08)))
        faces = clip(faces, *planes[-1])
    corners, index = [], {}

    def at(p):
        key = tuple(np.round(p, 5))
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
        if not hollow:
            triangles += [(ring[0], a, b) for a, b in zip(ring[1:], ring[2:])]
            continue
        p = np.array([corners[i] for i in ring])
        normal = np.cross(p[1]-p[0], p[2]-p[0])
        middle = len(corners)
        corners.append(p.mean(0)+normal/np.linalg.norm(normal)*rng.uniform(-.035, .02))
        triangles += [(a, b, middle) for a, b in zip(ring, ring[1:]+ring[:1])]
    return np.array(corners), np.array(triangles), (np.array([n for n, _ in planes]), np.array([c for _, c in planes]))
