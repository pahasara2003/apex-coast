# blender -b --factory-startup -P car.py -- <src dir> <out dir>
# Khronos "CarConcept" -> car.glb with hi/lo body, one wheel, one caliper. Drops every logo texture.
import bpy, sys
from mathutils import Matrix
src, out = sys.argv[-2:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=f'{src}/CarConcept.glb')

GROUP = {'Paint 1': 'Paint', 'Paint 2': 'Trim', 'Glass': 'Glass', 'Interior 3': 'Accent', 'Hardware': 'Metal', 'Mirror': 'Metal',
         'Headlight': 'Headlight', 'Brakelight': 'Brakelight', 'Signallight': 'Signal', 'License': 'Plate', 'Rim1': 'Rim', 'Rim2': 'RimEdge',
         'Disc': 'Disc', 'Tireside': 'Tyre', 'Tiretread': 'Tread', 'Brake': 'Caliper'}
mats = {}
def simple(old):
    name = next((v for k, v in GROUP.items() if old.name.startswith(k)), 'Black')
    if name not in mats: mats[name] = bpy.data.materials.new('m_' + name)
    return mats[name]
for o in bpy.data.objects:
    if o.type == 'MESH':
        for s in o.material_slots:
            if s.material and not s.material.name.startswith('m_'): s.material = simple(s.material)

def dup(objs, name, ratio, origin=None):
    new = []
    for o in objs:
        c = o.copy(); c.data = o.data.copy(); c.parent = None; c.matrix_world = o.matrix_world.copy()
        bpy.context.scene.collection.objects.link(c)
        r = ratio(o) if callable(ratio) else ratio
        if r < 1:
            m = c.modifiers.new('d', 'DECIMATE'); m.ratio = r
        new.append(c)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action='DESELECT')
    for c in new: c.select_set(True)
    bpy.context.view_layer.objects.active = new[0]
    bpy.ops.object.convert(target='MESH')
    if len(new) > 1: bpy.ops.object.join()
    j = bpy.context.view_layer.objects.active
    if origin: j.matrix_world = Matrix.Translation(-origin) @ j.matrix_world
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    j.name = j.data.name = name
    print('OUT', name, 'tris', sum(len(p.vertices) - 2 for p in j.data.polygons), [s.name for s in j.material_slots], 'dim', [round(v, 2) for v in j.dimensions])
    return j

meshes = [o for o in bpy.data.objects if o.type == 'MESH']
wheel_kids = lambda n: [o for o in bpy.data.objects[n].children_recursive if o.type == 'MESH']
wheels = {o for n in ('WheelFrontL', 'WheelFrontR', 'WheelRearL', 'WheelRearR') for o in wheel_kids(n)}
body = [o for o in meshes if o not in wheels]
c = bpy.data.objects['WheelRearL'].matrix_world.translation.copy()
rl = wheel_kids('WheelRearL')
spin = [o for o in rl if 'Pad' not in o.name]
keep = [dup(body, 'body_hi', lambda o: .06 if 'Wipers' in o.name else .5 if 'Interior' in o.name else 1),
        dup([o for o in body if not o.name.startswith('Interior') and 'Wipers' not in o.name], 'body_lo', lambda o: .2 if len(o.data.polygons) > 1500 else .5),
        dup(spin, 'wheel_hi', lambda o: .4 if 'Rim' in o.name else 1, c),
        dup(spin, 'wheel_lo', lambda o: .09 if 'Rim' in o.name else .6, c),
        dup([o for o in rl if 'Pad' in o.name], 'caliper', .2, c)]
print('WHEEL', c)

# --- rear aero, modelled here: carbon wing, light bar wrapped onto the bodywork, diffuser fins, exhausts ---
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import math
bv = BVHTree.FromPolygons([v.co for v in keep[0].data.vertices], [p.vertices[:] for p in keep[0].data.polygons])
def rear(x, z):
    h = bv.ray_cast(Vector((x, 4, z)), Vector((0, -1, 0)))
    return h[0].y if h[0] else None
def mesh(name, verts, faces, mat, bevel=0, smooth=True):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    if mat not in mats: mats[mat] = bpy.data.materials.new('m_' + mat)
    me.materials.append(mats[mat])
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o; bpy.ops.object.select_all(action='DESELECT'); o.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.normals_make_consistent(); bpy.ops.object.mode_set(mode='OBJECT')
    if bevel:
        m = o.modifiers.new('b', 'BEVEL'); m.width = bevel; m.segments = 2; bpy.ops.object.convert(target='MESH')
    if smooth: bpy.ops.object.shade_auto_smooth(angle=math.radians(35)); bpy.ops.object.convert(target='MESH')
    uv = o.data.uv_layers.new(name='UVMap') if not o.data.uv_layers else o.data.uv_layers[0]
    for l in o.data.loops:
        c = o.data.vertices[l.vertex_index].co; uv.data[l.index].uv = (c.x * 4, (c.y + c.z) * 4)
    return o
def extrude(prof, x0, x1, name, mat, **k):         # yz profile swept along x
    n = len(prof); v = [(x, y, z) for x in (x0, x1) for y, z in prof]
    return mesh(name, v, [list(range(n)), list(range(n, 2 * n))] + [[i, (i + 1) % n, (i + 1) % n + n, i + n] for i in range(n)], mat, **k)
def foil(cx, cz, chord, thick, ang, n=14):         # inverted aerofoil: downforce, not lift
    p = []
    for up in (1, -1):
        for i in range(n):
            t = (i if up > 0 else n - i) / n; yt = 5 * thick * (.2969 * math.sqrt(t) - .126 * t - .3516 * t * t + .2843 * t ** 3 - .1036 * t ** 4)
            p.append((t * chord, up * yt * chord - .35 * thick * chord * math.sin(math.pi * t)))
    ca, sa = math.cos(ang), math.sin(ang)
    return [(cx + a * ca - b * sa, cz + a * sa + b * ca) for a, b in p]
aero = [extrude(foil(1.60, 1.200, .30, .13, math.radians(9)), -.84, .84, 'wing', 'Carbon'),
        extrude(foil(1.84, 1.262, .13, .12, math.radians(24)), -.84, .84, 'flap', 'Carbon')]
for s in (-1, 1):
    aero.append(extrude([(1.55, 1.10), (1.99, 1.13), (2.0, 1.335), (1.66, 1.29), (1.55, 1.23)], s * .84, s * .852, 'plate', 'Paint', bevel=.003))
    aero.append(extrude([(1.40, .93), (1.60, .93), (1.72, 1.17), (1.77, 1.24), (1.70, 1.245), (1.60, 1.15)], s * .42 - .007, s * .42 + .007, 'stay', 'Carbon', bevel=.002))
def band(z0, z1, half, off, mat, name, n=48):      # strip that hugs the rear bodywork
    v, f = [], []
    for i in range(n + 1):
        x = -half + 2 * half * i / n; k = 1 - .35 * abs(x / half) ** 6
        for z in (z0 + (z1 - z0) * (.5 - .5 * k), (z0 + z1) / 2, z1 - (z1 - z0) * (.5 - .5 * k)):
            y = rear(x, z); v.append((x, (y if y is not None else v[-1][1] - off) + off, z))
        if i:
            a, b = 3 * i - 3, 3 * i
            f += [[a, b, b + 1, a + 1], [a + 1, b + 1, b + 2, a + 2]]
    return mesh(name, v, f, mat)
lights = [band(.655, .795, .80, .004, 'Black', 'lightpanel'), band(.722, .744, .76, .008, 'Brakelight', 'lightbar')]
for i in range(-3, 4):
    if i: lights.append(extrude([(1.45, .15), (1.93, .15), (1.96, .27), (1.45, .24)], i * .19 - .005, i * .19 + .005, 'fin', 'Carbon', bevel=.002))
lights.append(extrude([(1.35, .135), (1.94, .165), (1.94, .18), (1.35, .15)], -.72, .72, 'tray', 'Carbon', bevel=.002))
for s in (-1, 1):
    for r0, r1, mat in ((.052, .044, 'Metal'), (.044, .001, 'Black')):
        yb = (rear(s * .36, .47) or 1.9); n = 24
        ring = lambda r, y: [(s * .36 + r * 1.25 * math.cos(2 * math.pi * k / n), y, .47 + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
        v = ring(r0, yb - .05) + ring(r0, yb + .035) + ring(r1, yb + .035) + ring(r1, yb - .02) if mat == 'Metal' else ring(r0, yb + .005) + ring(r1, yb + .005)
        q = len(v) // n
        lights.append(mesh('exh', v, [[j * n + k, j * n + (k + 1) % n, (j + 1) * n + (k + 1) % n, (j + 1) * n + k] for j in range(q - 1) for k in range(n)], mat))
print('EXHAUST y', rear(.36, .47))
def join(obs, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]; bpy.ops.object.join(); o = bpy.context.view_layer.objects.active
    o.name = o.data.name = name; print('OUT', name, len(o.data.polygons)); return o
keep += [join(aero, 'wing'), join(lights, 'rear')]

bpy.ops.object.select_all(action='DESELECT')
for k in keep: k.select_set(True)
bpy.ops.export_scene.gltf(filepath=f'{out}/car.glb', use_selection=True, export_tangents=False, export_animations=False, export_yup=True, export_image_format='NONE')
