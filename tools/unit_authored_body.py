"""Read the rig and mounting surfaces of a finished Blender body without remeshing its plates."""
from pathlib import Path
import shutil

from glb_geometry import read_glb
from unit_model_geometry import Geometry, add, content_digest


class AuthoredBody(Geometry):
    """The deployed GLB owns its geometry, nodes and detail levels. The recipe still owns the sockets."""

    def __init__(self, name):
        super().__init__(modular=True)
        self.path = Path(__file__).resolve().parents[1] / 'data/models/units/modular/bodies' / (name + '.glb')
        self.vents = []
        self.lods = []
        for level in range(3):
            model = read_glb(self.path, level, linear_colors=True)
            mesh, = model['meshes']
            parts = {part['id']: part['indices'] for part in mesh['parts']}
            self.lods.append({'node': f'{name}-lod{level}', 'triangles': sum(map(len, parts.values())) // 3,
                              'vertices': len(mesh['vertices']) // 12})
            if not level:
                root, = model['nodes']
                self._read_joint(root, None, mesh['vertices'], parts)

    def _read_joint(self, node, parent, vertices, parts):
        name = node['id']
        if 'scale' in node or 'rotation' in node:
            raise ValueError(name + ': apply rotation and scale before exporting a rigid body')
        self.joint(name, add(self.pivots[parent] if parent else (0, 0, 0), node['translation']), parent)
        points = {}
        for part in node['parts']:
            indices = parts[part['meshpartid']]
            for i in set(indices):
                points[i] = add(self.pivots[name], vertices[i*12:i*12+3])
            for start in range(0, len(indices), 3):
                tri = tuple(points[i] for i in indices[start:start+3])
                self.faces.append((tri, name, part['materialid']))
        if '#vent-' in name:
            side = name.split('#vent-')[1].split('-')[0]
            axes = list(zip(*[vertices[i*12:i*12+3] for i in points]))
            self.vents.append({'node': name, 'location': parent, 'side': side, 'authored': True,
                               'min': [round(min(a), 3) for a in axes], 'max': [round(max(a), 3) for a in axes]})
        for child in node['children']:
            self._read_joint(child, name, vertices, parts)

    def stage(self, mesh):
        if mesh.resolve() != self.path:
            mesh.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.path, mesh)
        bounds = [[min(p[i] for tri, _, _ in self.faces for p in tri),
                   max(p[i] for tri, _, _ in self.faces for p in tri)] for i in range(3)]
        return {'triangles': len(self.faces), 'bareUnit': True, 'vertices': self.lods[0]['vertices'],
                'bounds': bounds, 'sha256': content_digest(mesh), 'lods': self.lods}
