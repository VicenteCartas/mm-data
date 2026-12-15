"""A freshly uprooted tree. Model coordinates put the centre of the palm at the origin."""
from math import cos, sin, sqrt, tau

from glb_geometry import write_glb
from unit_model_geometry import Geometry, add, content_digest, sub, mul, cross, normal


def _tree_model(level):
    vertices, bark, wood = [], [], []

    def vertex(position, n, colour, uv):
        vertices.extend((*position, *n, *colour, 1, *uv))
        return len(vertices)//12-1

    def length(v):
        return sqrt(sum(x*x for x in v))

    def tube(path, sides, seed, stem=False):
        # Parallel-transport the rings along the centreline, keeping the bark grain continuous at bends.
        across = (1, 0, 0)
        distance = 0
        previous = None
        for j, (*p, r) in enumerate(path):
            pre, post = path[max(0, j-1)], path[min(j+1, len(path)-1)]
            delta = sub(post[:3], pre[:3])
            axis = normal(delta)
            across = normal(cross(cross(axis, across), axis))
            other = cross(axis, across)
            slope = (post[3]-pre[3])/length(delta)
            if j:
                distance += length(sub(p, pre))
            end = j == len(path)-1
            ring = []
            for k in range(sides+1):
                a = tau*(k % sides)/sides
                radial = add(mul(across, cos(a)), mul(other, sin(a)))
                # The buttresses carry bark ridges into the roots. The torn rim follows the grain.
                swell = max(0, min(1, (r-1.9)/1.9)) if stem else 0
                flute = 1 + (.055+.10*swell)*sin(5*a + seed + distance*.06) + .065*sin(3*a + seed)
                edge = end or (stem and j == 0)
                tear = r*(.25*cos(2*a+seed)+.34*sin(5*a+.52)+.16*sin(17*a)) if edge else 0
                pos = add(add(p, mul(radial, r*flute)), mul(axis, tear))
                n = normal(sub(radial, mul(axis, slope)))
                shade = (.9 + .105*cos(a*3+.13*distance+seed)) * (1-.31*swell)
                if not stem:
                    shade *= (.55 if not j else .8 if path[0][1] > 22 else 1)
                tint = (shade*.88, shade*.82, shade*.77)
                u = (3 if stem else 1) * k/sides + .018*sin(.6*distance + seed)
                v = -distance/(6.65 if stem else 5) + seed
                ring.append(vertex(pos, n, tint, (u, v)))
            if previous:
                last = previous
                for k in range(sides):
                    bark.extend((last[k], last[k+1], ring[k+1], last[k], ring[k+1], ring[k]))
            previous = ring
            if end or (stem and j == 0):
                # A splintered lip, pale sapwood and inset end grain, with separate end normals.
                outward = axis if end else mul(axis, -1)
                def chip(a, b, c):
                    wood.extend((a, b, c) if end else (c, b, a))
                middle = vertex(sub(p, mul(outward, .4*r)), outward, (.88, .78, .64), (.51, .46))
                border, inner = [], []
                for k in range(sides):
                    a = tau*k/sides
                    at = ring[k]*12
                    point = vertices[at:at+3]
                    edge = (.5+.449*cos(a), .5+.449*sin(a))
                    border.append(vertex(point, outward, (1, .96, .90), edge))
                    if stem and not level:
                        inset = add(add(p, mul(sub(point, p), .78)), mul(outward, -.49*r))
                        inner.append(vertex(inset, outward, (1, .94, .82), (.5+.36*cos(a), .5+.36*sin(a))))
                if not inner:
                    inner = border
                for k in range(sides):
                    if stem and not level:
                        chip(border[k-1], border[k], inner[k])
                        chip(border[k-1], inner[k], inner[k-1])
                    chip(inner[k-1], inner[k], middle)

    # A light bend at the snapped crown, a thicker bend near the root collar.
    stem = [(1.47,-13.6,-2.15,1.21), (.6,-8,-.65,1.32), (0,-4,0,1.49), (0,0,0,1.55),
            (0,6,-1.3,1.68), (-.8,10,-2.05,1.94), (-1.2,13,-2.2,2.1),
            (-.54,16.4,-2.12,2.29), (.1,19.1,-2.3,2.48), (.2,21.7,-2.9,2.91),
            (-.68,24.5,-3.26,3.85), (-1.28,26,-3.84,3.14)]
    if level:
        keep = (0, 3, 4, 6, 9, 10, 11) if level == 1 else (0, 3, 6, 10, 11)
        stem = [stem[i] for i in keep]
    tube(stem, (14, 6, 4)[level], .38, True)

    # Broken boughs and branching, tapering roots. Dark creases where each joins the trunk.
    boughs = [
        [(-.9,12,-2,1.28), (-3.12,11.8,-1.7,1), (-5.3,10.6,-1.25,.75), (-6.7,8.6,-1.34,.57)],
        [(0,17,-2.34,1.62), (2.5,16.6,-2.7,1.28), (4.2,15.1,-3.6,1), (6.4,14.3,-4.4,.68)],
        [(.1,20.8,-2.3,1.65), (-.22,22,.6,1.23), (-1.38,21.7,2.6,.82), (-1.1,20.7,3.73,.61)],
        [(-1,23.7,-3.1,2.28), (-4,24,-3.4,1.68), (-6.45,26,-3.8,1.04), (-8,29,-3.5,.66), (-10.5,30.1,-4.4,.4)],
        [(-.4,24,-3.8,2.05), (2.73,25.1,-2.71,1.67), (5.1,27.8,-1.85,1.17), (7.16,28.1,-.8,.76), (7.67,29.5,-1.3,.51)],
        [(-1,23.8,-3.1,2.02), (-2.7,25,-.76,1.34), (-3.7,26.2,1.1,1.01), (-3.96,29.1,3,.55), (-5.9,30,3.32,.34)],
        [(-.6,24,-3.8,1.97), (-.3,24.8,-6.2,1.47), (1.3,26.36,-8.2,.96), (2,29.4,-9.5,.47), (3.9,30.2,-10,.22)],
        [(-1,24,-4,1.62), (-3.6,25.5,-6.6,.97), (-4.4,26.4,-8,.62), (-4.56,27.46,-8.35,.44)]]
    twigs = [
        [(2.8,16.3,-3,.72), (4.9,16.9,-1.67,.55), (6.2,16,-1.2,.39)],
        [(-3.12,11.8,-1.78,.61), (-4.03,10.1,-2.4,.39), (-4.29,9.51,-3.6,.27)],
        [(-6,25.9,-3.6,.82), (-8.6,25.4,-4.4,.5), (-10.86,26.1,-5.34,.16)],
        [(-8,29,-3.55,.47), (-8.1,30,-4.51,.23), (-8.7,31.9,-5.05,.11)],
        [(4.5,27.4,-2,.84), (6.2,29.04,-3.32,.49), (7.3,30.4,-5.37,.22)],
        [(-3.8,28.77,2.8,.45), (-3.07,29.6,4.4,.36), (-2.48,28.4,5.8,.17)],
        [(.6,25.5,-7.2,.79), (3.3,25.7,-8.83,.52), (5.9,26.7,-9,.2)],
        [(-4,26.3,-7.7,.61), (-6.1,26.4,-8.4,.23), (-7.51,27,-9.4,.1)]]
    for i, path in enumerate(boughs):
        if level == 2 and i not in (0, 3, 4, 5):
            continue
        if level:
            path = [path[0], path[len(path)//2], path[-1]] if level == 1 else [path[0], path[-1]]
        tube(path, (6,4,3)[level], i*.83)
    if not level:
        for i, path in enumerate(twigs):
            tube(path, 4, i*.41)
    return vertices, bark, wood


class UprootedTree(Geometry):
    """Retain the forest's smooth normals and cylindrical UVs instead of planar, flat-shaded faces."""

    def __init__(self, level):
        super().__init__(modular=True)
        self.joint('mount', (0, 0, 0))
        self.emitter((-1, 26, -3.8), (0, 1, 0), 'mount', 'contact', 'melee')
        self.vertices, bark, wood = _tree_model(level)
        self.parts = {'bark': bark, 'authored/timber-endgrain': wood}
        # Use the common face validation and triangle budget, including the small broken ends.
        for role, indices in self.parts.items():
            for start in range(0, len(indices), 3):
                self.face([self.vertices[i*12:i*12+3] for i in indices[start:start+3]], 'mount', role)

    def export(self, path, name, **options):
        # Refer to the existing board materials. Their .tres files provide the normal and finish maps.
        def material(role, texture):
            return {'id': role, 'roughness': 1, 'metallic': 0,
                    'textures': [{'id': role, 'type': 'DIFFUSE',
                                  'filename': '../../../board/textures/'+texture+'_albedo.png'}]}

        mesh = {'attributes': ['POSITION', 'NORMAL', 'COLOR', 'TEXCOORD0'], 'vertices': self.vertices,
                'parts': [{'id': role, 'type': 'TRIANGLES', 'indices': indices} for role, indices in self.parts.items()]}
        mount = {'id': 'mount', 'translation': [0, 0, 0],
                 'parts': [{'meshpartid': role, 'materialid': role} for role in self.parts]}
        model = {'id': name, 'meshes': [mesh],
                 'materials': [material('bark', 'vegetation/forest-bark'),
                               material('authored/timber-endgrain', 'scenery/timber-endgrain')],
                 'nodes': [{'id': 'root', 'translation': [0, 0, 0], 'children': [mount]}]}
        path.parent.mkdir(parents=True, exist_ok=True)
        write_glb(path, levels={0: model})
        bounds = [[min(self.vertices[i::12]), max(self.vertices[i::12])] for i in range(3)]
        return {'triangles': len(self.faces), 'bareUnit': False, 'vertices': len(self.vertices)//12,
                'bounds': bounds, 'sha256': content_digest(path)}
