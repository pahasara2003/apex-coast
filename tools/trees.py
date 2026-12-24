# blender -b --factory-startup -P trees.py -- <src> <tile dir> <species...>
# Impostors that can be lit at any time of day: each plant is rendered from 8 sides as plain colour (with leaf-to-leaf occlusion) and as surface direction.
import bpy, sys, math, json, random, glob, os
from mathutils import Vector
args = sys.argv[sys.argv.index('--') + 1:]; src, out, names = args[0], args[1], args[2:]
SPEC = {'fir_a': ('fir_tree_01', '_01_b', 896), 'fir_b': ('fir_tree_01', '_01_c', 768), 'sap_a': ('fir_sapling_medium', 'medium_a', 448), 'sap_b': ('fir_sapling_medium', 'medium_c', 384),
        'fern': ('fern_02', 'scatter', 160), 'bush': ('searsia_lucida', 'lucida_a', 224), 'grass': ('grass_medium_01', 'scatter', 160)}                       # model, which part, tile height in pixels
RX = 384
for nm in names:
    model, pick, RY = SPEC[nm]; bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; path = f'{src}/mod/{model}/{model}.gltf'
    if pick != 'scatter':                                       # load only the variant we want: the firs run to millions of triangles
        j = json.load(open(path)); keep = [i for i, n in enumerate(j['nodes']) if 'mesh' in n and pick in n['name']]; assert keep, [n['name'] for n in j['nodes']]
        used = [j['nodes'][keep[0]]['mesh']]; j['nodes'] = [dict(j['nodes'][keep[0]], mesh=0)]; j['meshes'] = [j['meshes'][used[0]]]; j['scenes'] = [{'nodes': [0]}]; j['scene'] = 0
        path = f'{src}/mod/{model}/_{nm}.gltf'; json.dump(j, open(path, 'w'))
    bpy.ops.import_scene.gltf(filepath=path); obs = [o for o in bpy.data.objects if o.type == 'MESH']
    if pick == 'scatter':
        random.seed(4); g = nm == 'grass'; srcs = [o for o in obs if not g or 'tall' not in o.name]; obs = []
        for i in range(70 if g else 9):
            o = random.choice(srcs); c = o.copy(); sc.collection.objects.link(c); a, r = random.random() * 6.28, math.sqrt(random.random()) * (.55 if g else .5)
            c.location = (r * math.cos(a), r * math.sin(a), 0); c.rotation_mode = 'XYZ'; c.rotation_euler = (0, 0, random.random() * 6.28); k = random.uniform(1.3, 2.4) if g else random.uniform(1., 1.5); c.scale = (k, k, k); obs.append(c)
        for o in srcs: o.hide_render = True
    bpy.context.view_layer.update(); pts = [o.matrix_world @ Vector(b) for o in obs for b in o.bound_box]; lo, hi = Vector(map(min, *pts)), Vector(map(max, *pts)); cx, cy = (lo.x + hi.x) / 2, (lo.y + hi.y) / 2
    rad = max(hi.x - lo.x, hi.y - lo.y) / 2; H = max(hi.z * 1.02, 2 * rad * 1.02 * RY / RX)
    print('TREE', nm, 'polys', sum(len(o.data.polygons) for o in obs), 'dims', [round(v, 2) for v in hi - lo], 'tile', round(H * RX / RY, 2), 'x', round(H, 2), flush=True)
    sw = []
    for m in {s.material for o in obs for s in o.material_slots if s.material}:
        nt = m.node_tree; N, Lk = nt.nodes, nt.links; b = next(n for n in N if n.type == 'BSDF_PRINCIPLED'); mo = next(n for n in N if n.type == 'OUTPUT_MATERIAL'); new = N.new
        src_ = lambda s, to: Lk.new(s.links[0].from_socket, to) if s.links else setattr(to, 'default_value', s.default_value)
        ao = new('ShaderNodeAmbientOcclusion'); ao.samples = 6; ao.inputs['Distance'].default_value = max(.25, hi.z * .06); src_(b.inputs['Base Color'], ao.inputs['Color'])
        e1 = new('ShaderNodeEmission'); Lk.new(ao.outputs['Color'], e1.inputs['Color'])
        g = new('ShaderNodeNewGeometry'); sub = new('ShaderNodeVectorMath'); sub.operation = 'SUBTRACT'; Lk.new(g.outputs['Position'], sub.inputs[0]); mul = new('ShaderNodeVectorMath'); mul.operation = 'MULTIPLY_ADD'      # outward from the trunk, a little up
        Lk.new(g.outputs['Position'], mul.inputs[0]); mul.inputs[1].default_value = (0, 0, 1); mul.inputs[2].default_value = (cx, cy, -.12 * hi.z); Lk.new(mul.outputs[0], sub.inputs[1]); no = new('ShaderNodeVectorMath'); no.operation = 'NORMALIZE'; Lk.new(sub.outputs[0], no.inputs[0])
        ad = new('ShaderNodeVectorMath'); ad.operation = 'MULTIPLY_ADD'; Lk.new(g.outputs['Normal'], ad.inputs[0]); ad.inputs[1].default_value = (.55, .55, .55); Lk.new(no.outputs[0], ad.inputs[2]); n2 = new('ShaderNodeVectorMath'); n2.operation = 'NORMALIZE'; Lk.new(ad.outputs[0], n2.inputs[0])
        vt = new('ShaderNodeVectorTransform'); vt.vector_type = 'NORMAL'; vt.convert_from = 'WORLD'; vt.convert_to = 'CAMERA'; Lk.new(n2.outputs[0], vt.inputs[0]); en = new('ShaderNodeVectorMath'); en.operation = 'MULTIPLY_ADD'; Lk.new(vt.outputs[0], en.inputs[0]); en.inputs[1].default_value = (.5, .5, .5); en.inputs[2].default_value = (.5, .5, .5)
        e2 = new('ShaderNodeEmission'); Lk.new(en.outputs[0], e2.inputs['Color']); tr = new('ShaderNodeBsdfTransparent'); mx = new('ShaderNodeMixShader'); 
        mask = [f for f in glob.glob(f'{src}/mod/{model}/textures/*alpha*.png') if os.path.basename(f).split('_alpha')[0] == m.name.split('.')[0]]        # leaf masks ship beside the model, not in it
        if mask: im = new('ShaderNodeTexImage'); im.image = bpy.data.images.load(mask[0]); Lk.new(im.outputs['Color'], mx.inputs[0])
        else: src_(b.inputs['Alpha'], mx.inputs[0])
        print('MASK', m.name, bool(mask))
        Lk.new(tr.outputs[0], mx.inputs[1]); Lk.new(mx.outputs[0], mo.inputs['Surface']); sw.append((Lk, e1, e2, mx))
    r = sc.render; r.engine = 'CYCLES'; c = sc.cycles; c.use_denoising = False; c.transparent_max_bounces = 24; c.max_bounces = 0; r.use_persistent_data = True; r.film_transparent = True; r.resolution_x, r.resolution_y = RX, RY
    r.image_settings.file_format = 'OPEN_EXR'; r.image_settings.color_mode = 'RGBA'; r.image_settings.color_depth = '16'
    cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.sensor_fit = 'VERTICAL'; cam.ortho_scale = H; cam.clip_end = 500; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
    for tag, i, spp in (('c', 1, 24), ('n', 2, 12)):
        for Lk, *e, mx in sw: Lk.new(e[i - 1].outputs[0], mx.inputs[2])
        c.samples = spp
        for k in range(8):
            a = k * math.pi / 4; dv = Vector((math.cos(a), -math.sin(a), 0)); co.location = Vector((cx, cy, H * .5)) + dv * (rad * 3 + 5); co.rotation_euler = dv.to_track_quat('Z', 'Y').to_euler(); r.filepath = f'{out}/{nm}_{tag}{k}.exr'; bpy.ops.render.render(write_still=True)
    json.dump({'w': H * RX / RY, 'h': H, 'top': hi.z, 'px': RY}, open(f'{out}/{nm}.json', 'w'))
