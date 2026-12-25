# shared/bl shared/dump.py : writes the finished triangles of car.blend (current folder), wheels in place, to out/mesh.npz
import bpy, json, os, sys
import numpy as np
from mathutils import Matrix
import math
os.makedirs('out', exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=os.path.abspath('car.blend'))
S = json.load(open('spec.json'))
wb = S['wheelbase'] / 2
places = []
for end, y in (('front', -wb), ('rear', wb)):
    e, f = S[end], S['front']
    for s in (1, -1):
        grow = Matrix.Diagonal((e['w'] / f['w'], e['r'] / f['r'], e['r'] / f['r'], 1))
        places.append(Matrix.Translation((s * e['x'], y, e['r'])) @ (Matrix() if s > 0 else Matrix.Rotation(math.pi, 4, 'Z')) @ grow)
dg = bpy.context.evaluated_depsgraph_get()
V, F, M, G, names, base = [], [], [], [], [], 0
for ci, (col, mats) in enumerate((('body', [Matrix()]), ('wheel', places), ('caliper', places))):
    if col not in bpy.data.collections: sys.exit(f'collection "{col}" is missing')
    for o in bpy.data.collections[col].all_objects:
        if o.type not in ('MESH', 'CURVE', 'SURFACE') or o.hide_render: continue
        m = o.evaluated_get(dg).to_mesh(); m.calc_loop_triangles()
        if not m.vertices: continue
        v = np.empty(len(m.vertices) * 3, np.float32); m.vertices.foreach_get('co', v); v = v.reshape(-1, 3)
        t = np.empty(len(m.loop_triangles) * 3, np.int32); m.loop_triangles.foreach_get('vertices', t); t = t.reshape(-1, 3)
        k = np.empty(len(m.loop_triangles), np.int32); m.loop_triangles.foreach_get('material_index', k)
        idx = []
        for s in (o.material_slots or [None]):
            n = s.material.name.split('.')[0] if s and s.material else 'none'
            if n not in names: names.append(n)
            idx.append(names.index(n))
        k = np.array(idx)[np.clip(k, 0, len(idx) - 1)]
        for w in mats:
            A = np.array(w @ o.matrix_world); flip = np.linalg.det(A[:3, :3]) < 0
            V.append(v @ A[:3, :3].T + A[:3, 3]); F.append((t[:, ::-1] if flip else t) + base); M.append(k); G.append(np.full(len(t), ci)); base += len(v)
np.savez('out/mesh.npz', v=np.concatenate(V), f=np.concatenate(F), m=np.concatenate(M), g=np.concatenate(G), names=np.array(names))
print('DUMP triangles', sum(len(x) for x in F), names)
