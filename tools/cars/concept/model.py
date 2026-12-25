# The game's first car (Khronos "CarConcept", CC BY 4.0) in the layout the other cars use. Run: ../shared/bl model.py <folder>/car.glb, the file tools/car.py writes
import bpy, os, json, sys
from mathutils import Matrix
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=sys.argv[-1])
cols = {}
for c in ('body', 'light', 'wheel', 'caliper'): cols[c] = bpy.data.collections.new(c); bpy.context.scene.collection.children.link(cols[c])
for o in list(bpy.data.objects):
    if o.type != 'MESH' or o.name.split('.')[0] == 'wheel_lo': bpy.data.objects.remove(o); continue
    k = o.name; c = 'wheel' if 'wheel' in k else 'caliper' if 'caliper' in k else 'light' if 'body_lo' in k else 'body'
    for u in list(o.users_collection): u.objects.unlink(o)
    cols[c].objects.link(o)
    M = o.matrix_world.copy(); o.parent = None; o.matrix_world = (Matrix.Translation((0, .0855, 0)) if c in ('body', 'light') else Matrix()) @ M
    if k in ('rear', 'wing'): d = o.copy(); cols['light'].objects.link(d)
json.dump({"name": "Concept", "length": 4.42, "width": 2.2, "height": 1.33, "wheelbase": 2.799, "front": {"x": .98, "r": .384, "w": .29}, "rear": {"x": .98, "r": .384, "w": .29}, "lamps": [[-.74, .74, .73, 2.0, .03], [-.62, -.36, .96, 1.75, .03], [.36, .62, .96, 1.75, .03]], "exhaust": [[-.36, 2.0, .47], [.36, 2.0, .47]]}, open('spec.json', 'w'))
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('car.blend')); print('SAVED')
