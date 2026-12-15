"""Bake nested levels for the terrain block and boulder kits. Run with Python and NumPy."""
from itertools import combinations
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from glb_geometry import read_glb, write_glb

ROCKS = Path(__file__).resolve().parents[2] / 'data/models/board/rocks'

# Keep a stable seed for each placement variant across all distances.
BLOCK = (143, 246, 280, 17, 53, 121, 407, 170)
BOULDER = (104, 137, 122, 163, 92, 69, 6, 7)


def fracture(block, seed):
    """Oblique cuts across a weathered core. Soft intersections round the edges of the joints."""
    rand = np.random.default_rng(seed + (740 if block else 1110)).uniform
    # Opposing faces have different dips. A few diagonal joints split the sharpest corners.
    planes = np.repeat(np.eye(3), 2, axis=0) * np.tile([1, -1], 3)[:, None]
    planes += rand(-.17, .17, planes.shape)
    planes[:4, 2] += rand(-.14, .14, 4)
    azimuth = seed * .95 + np.arange(5) * 2.4 + rand(-.33, .33, 5)
    cuts = np.column_stack((np.cos(azimuth), np.sin(azimuth), rand(-1.1, .85, 5)))
    cuts /= np.linalg.norm(cuts, axis=1, keepdims=True)
    planes = np.vstack((planes, cuts * rand(.72, 1.13, (len(cuts), 1))))
    index = np.arange(640) + .5
    theta = index * (np.pi * (3 - np.sqrt(5)))
    z = index * (2 / len(index)) - 1
    radial = np.sqrt(1 - z * z)
    rays = np.column_stack((np.cos(theta) * radial, np.sin(theta) * radial, z))
    power = 15 if block else 9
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


def fallen(variant):
    """Tumbled and tapered sandstone fragments. A projective taper keeps the hull convex."""
    seed = BLOCK[variant]
    points = fracture(False, seed)
    rng = np.random.default_rng(371 + seed)
    frame, _ = np.linalg.qr(rng.uniform(-1, 1, (3, 3)))
    points = points @ frame
    points[:, 2] += rng.uniform(-.31, .31) * points[:, 1]
    planes = (rng.uniform(-.21, .21), rng.uniform(-.12, .12), rng.uniform(.07, .24))
    return points / (1 + points @ planes)[:, None]


def weather(levels, near, seed):
    """Erode the same seam on every mesh before restoring the envelope used for placement."""
    rng = np.random.default_rng(seed + 181)
    slope_x, slope_y = rng.uniform(-.18, .18), rng.uniform(-.22, .22)
    depth = rng.uniform(.42, .72) * near[:, 2].max()
    for triangles in levels:
        x, y, z = np.moveaxis(triangles, -1, 0)
        dip = z + slope_x * x + slope_y * y
        crack = np.exp(-((dip - depth) / .086) ** 2)
        grit = np.sin(17 * x + seed + 8 * z) * np.cos(16 * y + 7 * z)
        triangles[..., :2] *= (1 - .095 * crack + .033 * grit)[..., None]
    corners = levels[0][..., :2].reshape(-1, 2)
    offset = corners.min(axis=0)
    scale = np.ptp(near[:, :2], axis=0) / np.ptp(corners, axis=0)
    for triangles in levels:
        triangles[..., :2] = (triangles[..., :2] - offset) * scale + near[:, :2].min(axis=0)


def build(source, output, block, seed):
    """Preserve the authored bounds and node names at all three detail levels."""
    model = read_glb(source, linear_colors=True)
    mesh = model['meshes'][0]
    budgets = [len(part['indices']) // 3 for part in mesh['parts']]
    near = np.array(mesh['vertices']).reshape(-1, 12)[mesh['parts'][0]['indices'], :3]
    if block:
        budgets = [62, 36, 24]
    points = fallen(seed) if block else fracture(False, BOULDER[seed])
    points = (points - points.min(axis=0)) * (np.ptp(near, axis=0) / np.ptp(points, axis=0)) + near.min(axis=0)
    vertices = []
    levels = list(refine(points, budgets))
    if block:
        weather(levels, near, seed)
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
    write_glb(output, model, linear_colors=True)


if __name__ == '__main__':
    for kind in ('block', 'boulder'):
        for variant in range(8):
            path = ROCKS / f'{kind}-{variant}.glb'
            build(path, path, kind == 'block', variant)
