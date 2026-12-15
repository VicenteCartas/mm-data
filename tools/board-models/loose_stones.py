"""Bake chipped loose stones and seated splinters at two distances. Run with Python and NumPy."""

import numpy as np

from rocks import ROCKS, fracture, refine, variants, write_glb


def unit(vectors):
    return vectors / np.linalg.norm(vectors, axis=-1, keepdims=True)


def chipped(triangles, seed, detail):
    """Refine shared edges, then erode along inclined layers in the stone."""
    points, faces = np.unique(triangles.reshape(-1, 3), axis=0, return_inverse=True)
    faces = faces.reshape(-1, 3)
    # Track the contribution of the coarse corners to each new vertex.
    coarse = faces
    blend = np.eye(len(points))
    for _ in range(detail):
        edges = np.stack((faces, np.roll(faces, -1, axis=1)), axis=-1)
        pairs, indices = np.unique(np.sort(edges.reshape(-1, 2)), axis=0, return_inverse=True)
        a, b, c = faces.T
        ab, bc, ca = indices.reshape(-1, 3).T + len(blend)
        faces = np.vstack([np.column_stack(t) for t in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))])
        blend = np.vstack((blend, blend[pairs].mean(axis=1)))
    points = blend @ points
    rand = np.random.default_rng(240 + seed).uniform
    # A dipping bed with a broken edge, interrupted by a second, steeper fracture.
    basis, _ = np.linalg.qr(rand(-1, 1, (3, 3)))
    # Tumble the parent before shaping its fracture. A bedding plane rarely lies perfectly flat.
    points = points @ basis
    if np.linalg.det(basis) < 0:
        points[:, 0] *= -1
    x, y, z = (points @ np.roll(basis, 1, axis=1)).T
    dip = z + .07 * np.sin(3 * x + y)
    notch = np.exp(-((dip - rand(-.3, .5)) / .12) ** 2)
    gravel = np.sin(x * 8 + y * 4) * np.cos(y * 9 - z * 2)
    split = np.exp(-((.75 * x + .35 * y - z * .38 - rand(-.3, .3)) / .17) ** 2)
    loss = .055 * gravel + .059 * np.sin(7 * dip + .8 * x) - .16 * notch - .165 * split
    # Break up exposed ridges at a finer scale.
    loss = .69 * loss + .026 * np.sin(15 * x - 21 * y + 3 * np.cos(z * 17))
    # Keep the large faces of freshly split pieces intact between chips.
    points *= (1 + loss * .60)[:, None]
    points[:, 2] += .12 * points[:, 0] - rand(-.38, .38) * points[:, 1]
    # Taper a weathered end across the bedding plane.
    points[:, 1] *= rand(.58, .96) * (1 + rand(-.4, .4) * points[:, 0])
    points[:, 0] += rand(-.23, .23) * points[:, 2]
    points[:, :2] -= (points[:, :2].max(axis=0) + points[:, :2].min(axis=0)) / 2
    points[:, :2] /= np.linalg.norm(points[:, :2], axis=1).max()
    points[:, 2] = (points[:, 2] - points[:, 2].min()) / np.ptp(points[:, 2])
    yield points.copy(), faces, loss
    # Fit the low mesh to the finished surface, including the chipped edges.
    fit = np.linalg.lstsq(blend, np.column_stack((points, loss)), rcond=None)[0]
    # Anchor the fit to the original corners so thin facets don't fold over the neighbouring bevel.
    fit[:, :3] = .5 * (fit[:, :3] + points[:len(fit)])
    fit[:, 2] = (fit[:, 2] - fit[:, 2].min()) / np.ptp(fit[:, 2])
    # Account for the small loss of silhouette area between coarse corners.
    fit[:, :2] *= 1.009
    fit[:, :2] /= np.maximum(1, np.linalg.norm(fit[:, :2], axis=1, keepdims=True))
    yield fit[:, :3], coarse, fit[:, 3]


def normals(points, faces):
    a, b, c = points[faces].transpose(1, 0, 2)
    # As in BoardShape, weight the normal by both area and corner angle.
    face = np.cross(b - a, c - a)
    result = np.zeros_like(points)
    for i in range(3):
        u = unit(points[faces[:, (i + 1) % 3]] - points[faces[:, i]])
        v = unit(points[faces[:, (i + 2) % 3]] - points[faces[:, i]])
        angle = np.arccos((u * v).sum(axis=1).clip(-1, 1))
        np.add.at(result, faces[:, i], face * angle[:, None])
    return unit(result)


def pieces(index, seed):
    """All chips fit the culling sphere and straddle both burial depths."""
    rand = np.random.default_rng(230 + index).uniform
    yield seed, 0, 0, 0, rand(.71, .87), 1, 0, 1, 44
    angle = rand(-np.pi, np.pi)
    for i in range(3 + index % 3):
        angle += rand(.30, .58) if i in (1, 3) else rand(.58, 2.26)
        radius = rand(.21, .31) if i == 0 else rand(.073, .168)
        offset = rand(.87, .997) - radius
        height = radius * rand(1.05, 1.7)
        yield (seed * 31 + i, offset * np.cos(angle), offset * np.sin(angle), .27 - height * .15,
               radius, height + .06, angle + rand(-1, 1), rand(.61, 1.1), 20 if i == 0 else 12)


def model():
    mesh = {'attributes': ['POSITION', 'NORMAL', 'COLOR', 'TEXCOORD0'], 'vertices': [], 'parts': []}
    nodes = []
    for kind, index, parent, power in variants():
        batches = [[], []]
        for seed, x, y, z, radius, height, angle, tone, budget in pieces(index, parent):
            triangles, = refine(fracture(seed, power), [budget])
            for lod, (points, faces, breaks) in enumerate(chipped(triangles, seed, 2 if radius > .45 else 1)):
                points *= (radius, radius, height)
                cs, sn = np.cos(angle), np.sin(angle)
                points[:, :2] = points[:, :2] @ [[cs, sn], [-sn, cs]]
                points += (x, y, z)
                if radius < .45:
                    # Tuck the broken slivers into the surface, even on gently falling ground.
                    points[:, 2] -= (z - .025) * np.clip((.35 - points[:, 2]) / (.35 - z), 0, 1)
                assert np.linalg.norm(points[:, :2], axis=1).max() <= 1.00001
                assert points[:, 2].min() >= 0 and points[:, 2].max() <= 1
                direction = normals(points, faces)
                exposure = np.clip((points[:, 2] - .28) * 2.1, 0, 1)
                pigment = (tone * (.29 + .71 * exposure) * (1 + 2.02 * breaks)).clip(.13, 1)
                start = len(mesh['vertices']) // 12
                batches[lod].extend((faces.ravel() + start).tolist())
                for p, n, shade, ao in zip(points, direction, pigment, exposure, strict=True):
                    mesh['vertices'].extend([*p, *n, shade, shade, shade, 1, 0, .33 + .67 * ao])
        for level, batch in enumerate(batches):
            name = f'loose-{kind}-{index}-lod{level}'
            mesh['parts'].append({'id': name, 'type': 'TRIANGLES', 'indices': batch})
            nodes.append({'id': name, 'parts': [{'meshpartid': name, 'materialid': 'geometry'}]})
    return {'meshes': [mesh], 'nodes': nodes, 'materials': [{'id': 'geometry', 'diffuse': [1, 1, 1]}]}


if __name__ == '__main__':
    write_glb(ROCKS / 'loose.glb', model(), linear_colors=True)
