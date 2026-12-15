"""Bake nested levels for the terrain block and boulder kits. Run with Python and NumPy."""
from itertools import combinations
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from glb_geometry import read_glb, write_glb

ROCKS = Path(__file__).resolve().parents[2] / 'data/models/board/rocks'

# (joint seed, intersection power). High powers leave narrow bevels on fresh breaks.
# Jointed blocks keep more sharp edges than the boulders found in stream beds.
BLOCK = ((143, 52), (246, 21), (280, 9), (17, 46), (53, 32), (121, 13), (407, 65), (170, 29))
BOULDER = ((104, 7), (137, 48), (122, 9), (163, 33), (92, 17), (69, 62), (6, 6), (7, 24))


def variants():
    for kind, kit in (('block', BLOCK), ('boulder', BOULDER)):
        for index, (seed, power) in enumerate(kit):
            yield kind, index, seed, power


def fracture(seed, power):
    """Oblique cuts across a weathered core. Soft intersections round the edges of the joints."""
    rand = np.random.default_rng(seed + 1110).uniform
    # Opposing faces have different dips. A few diagonal joints split the sharpest corners.
    planes = np.repeat(np.eye(3), 2, axis=0) * np.tile([1, -1], 3)[:, None]
    planes += rand(-.17, .17, planes.shape)
    planes[:4, 2] += rand(-.14, .14, 4)
    azimuth = seed * .95 + np.arange(5) * 2.4 + rand(-.33, .33, 5)
    cuts = np.column_stack((np.cos(azimuth), np.sin(azimuth), rand(-1.1, .85, 5)))
    cuts /= np.linalg.norm(cuts, axis=1, keepdims=True)
    planes = np.vstack((planes, cuts * rand(.72, 1.13, (len(cuts), 1))))
    # Sample tight corners more densely before fitting the same triangle budgets.
    index = np.arange(640 if power <= 9 else 4096) + .5
    theta = index * (np.pi * (3 - np.sqrt(5)))
    z = index * (2 / len(index)) - 1
    radial = np.sqrt(1 - z * z)
    rays = np.column_stack((np.cos(theta) * radial, np.sin(theta) * radial, z))
    distance = np.maximum(0, rays @ planes.T)
    return rays / (distance ** power).sum(axis=1, keepdims=True) ** (1 / power)


def refine(points, budgets):
    """Start at the six support extrema and split the facets missing the most volume."""
    support = sorted(set(np.r_[points.argmin(axis=0), points.argmax(axis=0)]))
    hull = []
    for a, b, c in combinations(support, 3):
        normal = np.cross(points[b] - points[a], points[c] - points[a])
        side = (points[support] - points[a]) @ normal
        if side.max() < 1e-8:
            hull.append((a, b, c))
        elif side.min() > -1e-8:
            hull.append((a, c, b))
    levels = []
    for budget in reversed(budgets):
        while len(hull) < budget:
            a, b, c = points[np.array(hull)].transpose(1, 0, 2)
            normals = np.cross(b - a, c - a)
            error = points @ normals.T - np.sum(a * normals, axis=1)
            p = int(np.maximum(error, 0).sum(axis=1).argmax())
            assert error[p].max() > 1e-7
            rim = set()
            kept = []
            for face, above in zip(hull, error[p]):
                if above <= 1e-9:
                    kept.append(face)
                    continue
                for i, j in zip(face, face[1:] + face[:1]):
                    if (j, i) in rim:
                        rim.remove((j, i))
                    else:
                        rim.add((i, j))
            hull = kept + [(i, j, p) for i, j in sorted(rim)]
        assert len(hull) == budget
        levels.append(points[np.array(hull)])
    return reversed(levels)


def fallen(points, seed, power):
    """Tumble a fragment across its joints. A projective taper keeps the hull convex."""
    rng = np.random.default_rng(371 + seed)
    frame, _ = np.linalg.qr(rng.uniform(-1, 1, (3, 3)))
    points = points @ frame
    points[:, 2] += rng.uniform(-.31, .31) * points[:, 1]
    planes = (rng.uniform(-.21, .21), rng.uniform(-.12, .12), rng.uniform(.015, .16))
    points /= (1 + points @ planes)[:, None]
    # A joint across the exposed crown leaves a shelf instead of a pyramid tip.
    dip = points @ (rng.uniform(-.24, .24), rng.uniform(-.24, .24), 1)
    cut = np.maximum(0, dip / (dip.max() * rng.uniform(.36, .77)))
    return points / (1 + cut[:, None] ** power) ** (1 / power)


def split(points):
    """Break one mass along a steep joint. The smaller half settles and leans away from the cleft."""
    joint = points @ (-.24, 1, .15) - .16
    main = points[joint < 0]
    shard = points[joint > 0].copy()
    shard[:, 1] += .018 + .11 * shard[:, 2]
    shard[:, 2] *= .72
    # Fit each side separately so the gap stays open even on the last level.
    pieces = np.vstack((main, shard))
    scale = np.ptp(points, axis=0) / np.ptp(pieces, axis=0)
    return [(np.vstack(pair) - pieces.min(axis=0)) * scale + points.min(axis=0)
            for pair in zip(refine(main, [38, 22, 14]), refine(shard, [32, 20, 14]), strict=True)]


def weather(levels, near, seed, power):
    """Erode a weak bed and a crossing joint, then restore the envelope used for placement."""
    rng = np.random.default_rng(seed + 181)
    slope_x, slope_y = rng.uniform(-.18, .18), rng.uniform(-.22, .22)
    depth = rng.uniform(.42, .72) * near[:, 2].max()
    angle, offset = rng.uniform(-1, 1), rng.uniform(-.21, .21)
    relief = .8 * min(1, power / 15)
    for triangles in levels:
        x, y, z = np.moveaxis(triangles, -1, 0)
        dip = z + slope_x * x + slope_y * y
        crack = np.exp(-((dip - depth) / .086) ** 2)
        grit = np.sin(17 * x + seed + 8 * z) * np.cos(16 * y + 7 * z)
        joint = x * np.cos(angle) + y * np.sin(angle) - offset
        groove = np.exp(-(joint / .066) ** 2)
        triangles[..., :2] *= (1 + relief * (.031 * grit - .09 * crack))[..., None]
        z *= 1 + relief * (.041 * grit - .13 * groove + .049 * np.tanh(joint * 18))
    corners = levels[0].reshape(-1, 3)
    scale = np.ptp(near, axis=0) / np.ptp(corners, axis=0)
    origin = corners.min(axis=0)
    for triangles in levels:
        triangles[:] = (triangles - origin) * scale + near.min(axis=0)


def chip(triangles, seed, power):
    """Break long exposed edges on the near mesh. Both incident faces must share each new corner."""
    rand = np.random.default_rng(seed + 273).uniform
    points, faces = np.unique(triangles.reshape(-1, 3), axis=0, return_inverse=True)
    faces = faces.reshape(-1, 3)
    lo, hi = points.min(axis=0), points.max(axis=0)
    for _ in range(18):
        edges = np.stack((faces, np.roll(faces, -1, axis=1)), axis=-1)
        a, b = points[edges].transpose(2, 0, 1, 3)
        # Prefer exposed ridges to buried edges.
        length = np.linalg.norm(b - a, axis=-1)
        score = length * (.32 + .5 * (a[..., 2] + b[..., 2]) / hi[2])
        i, j = np.unravel_index(score.argmax(), score.shape)
        u, v = edges[i, j]
        rows, cols = np.where((edges[..., 0] == v) & (edges[..., 1] == u))
        k, l = rows.item(), cols.item()
        x, y = faces[i, j - 1], faces[k, l - 1]
        direction = points[v] - points[u]
        normals = np.cross(direction, [points[x] - points[u], points[u] - points[y]])
        areas = np.linalg.norm(normals, axis=1)
        normal = (normals / areas[:, None]).sum(axis=0)
        normal /= np.linalg.norm(normal)
        # A narrow bevel can lose only a shallow flake before folding over itself.
        reach = min(.11 * length[i, j], .3 * areas.min() / length[i, j])
        cut = rand(-.4, 1) * reach * min(1, power / 12)
        point = points[u] + rand(.32, .68) * direction - cut * normal
        mid = len(points)
        points = np.vstack((points, point.clip(lo, hi)))
        faces[i], faces[k] = (u, mid, x), (v, mid, y)
        faces = np.vstack((faces, (mid, v, x), (mid, u, y)))
    return points[faces]


def build(kind, variant, seed, power):
    """Preserve the authored bounds and node names at all three detail levels."""
    path = ROCKS / f'{kind}-{variant}.glb'
    model = read_glb(path, linear_colors=True)
    mesh = model['meshes'][0]
    budgets = [len(part['indices']) // 3 for part in mesh['parts']]
    budgets[0] = 64  # Fit the underlying hull before adding the near-only chips.
    near = np.array(mesh['vertices']).reshape(-1, 12)[mesh['parts'][0]['indices'], :3]
    fragment = kind == 'block' or power >= 24
    points = fracture(seed, power)
    if fragment:
        points = fallen(points, seed, power)
    points = (points - points.min(axis=0)) * (np.ptp(near, axis=0) / np.ptp(points, axis=0)) + near.min(axis=0)
    vertices = []
    # The centre of a rough hex gets an odd variant. Leave its support intact.
    levels = split(points) if variant == 0 else list(refine(points, budgets))
    levels[0] = chip(levels[0], seed, power)
    weather(levels, near, seed + 38, power)
    for part, triangles in zip(mesh['parts'], levels, strict=True):
        a, b, c = triangles.transpose(1, 0, 2)
        normals = np.cross(b - a, c - a)
        normals /= np.linalg.norm(normals, axis=1, keepdims=True)
        start = len(vertices) // 12
        part['indices'] = list(range(start, start + 3 * len(triangles)))
        for triangle, normal in zip(triangles, normals):
            for position in triangle:
                vertices.extend((*position, *normal, 1, 1, 1, 1, 0, 0))
    mesh['vertices'] = vertices
    write_glb(path, model, linear_colors=True)


if __name__ == '__main__':
    for kind, variant, seed, power in variants():
        build(kind, variant, seed, power)
