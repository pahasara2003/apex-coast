# blender -b --factory-startup -P rocks.py -- <src dir> <out dir>   : Poly Haven scans -> light meshes, same UVs; textures.py ships the scanned maps
import bpy, sys
from mathutils import Vector, Matrix
src, out = sys.argv[-2:]
bpy.ops.wm.read_factory_settings(use_empty=True)
done = []
for name, tris, far in (('rock_face_01', 2400, 260), ('boulder_01', 900, 120), ('namaqualand_cliff_02', 2600, 320)):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=f'{src}/mod/{name}/{name}.gltf')
    obs = [o for o in set(bpy.data.objects) - before if o.type == 'MESH']
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = 'scan'
    bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.remove_doubles(threshold=1e-5); bpy.ops.object.mode_set(mode='OBJECT')
    n = sum(len(p.vertices) - 2 for p in o.data.polygons)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    c = [Vector(b) for b in o.bound_box]; lo = Vector(map(min, *c)); hi = Vector(map(max, *c))
    o.data.transform(Matrix.Translation(-Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))))
    for suffix, count in (('', tris), ('_far', far)):       # the far one is drawn past 70 m
        d = o.copy(); d.data = o.data.copy(); bpy.context.collection.objects.link(d)
        d.modifiers.new('d', 'DECIMATE').ratio = min(1, count / n)
        bpy.ops.object.select_all(action='DESELECT'); d.select_set(True); bpy.context.view_layer.objects.active = d
        bpy.ops.object.convert(target='MESH')
        d.name = d.data.name = name + suffix; done.append(d)
        print('OUT', d.name, n, '->', len(d.data.polygons), 'dim', [round(v, 2) for v in d.dimensions])
    bpy.data.objects.remove(o)
bpy.ops.object.select_all(action='DESELECT')
for o in done: o.select_set(True)
bpy.ops.export_scene.gltf(filepath=f'{out}/rocks.glb', use_selection=True, export_animations=False, export_image_format='NONE')
