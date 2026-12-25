# Shared by sheet.py and finish.py: opens car.blend of the current folder and places the wheels
import bpy, json, math, os, sys
from mathutils import Matrix, Vector

NAMES = 'Paint Trim Black Carbon Glass Lens Accent Metal Headlight Brakelight Signal Plate Rim RimEdge Disc Tyre Tread Caliper'.split()

def load():
    if not os.path.exists('car.blend'): sys.exit('no car.blend here: run it from your own folder, after model.py')
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath('car.blend')); S = json.load(open('spec.json')); bad = []
    for c in ('body', 'wheel', 'caliper'):
        if c not in bpy.data.collections: bad.append(f'collection "{c}" is missing'); continue
        for o in bpy.data.collections[c].all_objects:
            if o.type != 'MESH': continue
            if not o.data.polygons: bad.append(f'{o.name}: no faces')
            if not o.material_slots: bad.append(f'{o.name}: no material')
            for s in o.material_slots:
                n = s.material.name.split('.')[0] if s.material else 'nothing'
                if n[:2] != 'm_' or n[2:] not in NAMES: bad.append(f'{o.name}: material "{n}" is not in the list')
    for k in ('name', 'length', 'width', 'height', 'wheelbase', 'front', 'rear', 'lamps', 'exhaust'):
        if k not in S: bad.append(f'spec.json: "{k}" is missing')
    if bad: sys.exit('PROBLEMS\n' + '\n'.join(bad[:40]))
    return S

def places(S):                                       # where the four wheels go, as the game will place them
    out = []
    for end, y in (('front', -S['wheelbase'] / 2), ('rear', S['wheelbase'] / 2)):
        e, f = S[end], S['front']
        for s in (1, -1):
            grow = Matrix.Diagonal((e['w'] / f['w'], e['r'] / f['r'], e['r'] / f['r'], 1))
            out.append((Matrix.Translation((s * e['x'], y, e['r'])) @ (Matrix() if s > 0 else Matrix.Rotation(math.pi, 4, 'Z')) @ grow, end, s))
    return out

def parts(col): return [o for o in bpy.data.collections[col].all_objects if o.type == 'MESH' and not o.hide_render]
