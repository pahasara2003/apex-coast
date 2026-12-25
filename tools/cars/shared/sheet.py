# shared/bl shared/sheet.py [views] [paint=#c8102e] [size=960] : renders car.blend with game-like materials to out/<view>.png and out/sheet.png
# At most 900 pixels and 10 samples (the noise filter does the rest); the word "final" gives 48 samples and up to 1600 pixels, for the last check only.
# views: front34 rear34 side front rear top face tail wheel zebra (default: the first six). "zebra" is a striped-light picture that shows every lump.
import bpy, os, sys, math, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import load, places, parts
from mathutils import Vector
args = sys.argv[sys.argv.index('--') + 1:]; opt = dict(a.split('=') for a in args if '=' in a); want = [a for a in args if '=' not in a] or ['front34', 'rear34', 'side', 'front', 'rear', 'top']
S = load(); sc = bpy.context.scene; L, W, H, wb = S['length'], S['width'], S['height'], S['wheelbase']; hx = opt.get('paint', '#b01010').lstrip('#')
lin = lambda c: c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
paint = [lin(int(hx[i:i + 2], 16) / 255) for i in (0, 2, 4)]
LOOK = {  # colour, metallic, roughness, coat, extra
    'Paint': (paint, .45, .34, 1, {}), 'Trim': ([.004] * 3, .3, .3, 1, {}), 'Black': ([.006] * 3, 0, .62, 0, {}), 'Carbon': ([.018] * 3, .2, .4, 1, {}), 'Glass': ([.004, .006, .007], 0, .03, 0, {'Alpha': .78}), 'Lens': ([.9, .93, .95], 0, .02, 0, {'Alpha': .16}),
    'Accent': ([.14, .012, .006], 0, .55, 0, {}), 'Metal': ([.5] * 3, 1, .2, 0, {}), 'Headlight': ([.8] * 3, 0, .3, 0, {'glow': ([.75, .88, 1], 6)}), 'Brakelight': ([.12, 0, 0], 0, .3, 0, {'glow': ([1, .02, .008], 2.5)}), 'Signal': ([.4, .1, .01], 0, .3, 0, {'glow': ([1, .25, .02], .4)}),
    'Plate': ([.75] * 3, 0, .5, 0, {}), 'Rim': ([.02] * 3, .7, .34, .6, {}), 'RimEdge': ([.6] * 3, 1, .16, 0, {}), 'Disc': ([.2] * 3, 1, .38, 0, {}), 'Tyre': ([.006] * 3, 0, .78, 0, {}), 'Tread': ([.005] * 3, 0, .92, 0, {}), 'Caliper': ([.7, .05, .01], .2, .35, 0, {})}
for m in bpy.data.materials:
    k = m.name.split('.')[0][2:]
    if k not in LOOK: continue
    c, me, ro, co, x = LOOK[k]; m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); p = nt.nodes.new('ShaderNodeBsdfPrincipled'); o = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(p.outputs[0], o.inputs[0]); I = p.inputs
    I['Base Color'].default_value = (*c, 1); I['Metallic'].default_value = me; I['Roughness'].default_value = ro; I['Coat Weight'].default_value = co; I['Coat Roughness'].default_value = .03
    if 'Alpha' in x: I['Alpha'].default_value = x['Alpha']
    if 'glow' in x: I['Emission Color'].default_value = (*x['glow'][0], 1); I['Emission Strength'].default_value = x['glow'][1]
for col in ('wheel', 'caliper'):
    for o in parts(col):
        base = o.matrix_world.copy()
        for M, end, s in places(S):
            c = o.copy(); c.parent = None; sc.collection.objects.link(c); c.matrix_world = M @ base
        o.hide_render = True
fl = bpy.data.meshes.new('floor'); fl.from_pydata([(-60, -60, 0), (60, -60, 0), (60, 60, 0), (-60, 60, 0)], [], [(0, 1, 2, 3)]); fo = bpy.data.objects.new('floor', fl); sc.collection.objects.link(fo); fm = bpy.data.materials.new('floor'); fm.use_nodes = True
next(n for n in fm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (.12, .12, .125, 1); next(n for n in fm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Roughness'].default_value = .8; fl.materials.append(fm)
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; nt = w.node_tree; bg = next(n for n in nt.nodes if n.type == 'BACKGROUND')
def world(zebra):
    for n in list(nt.nodes):
        if n.type not in ('BACKGROUND', 'OUTPUT_WORLD'): nt.nodes.remove(n)
    if zebra:
        tc = nt.nodes.new('ShaderNodeTexCoord'); wv = nt.nodes.new('ShaderNodeTexWave'); wv.bands_direction = 'Z'; wv.inputs['Scale'].default_value = 3.2; rp = nt.nodes.new('ShaderNodeValToRGB'); rp.color_ramp.elements[0].position = .49; rp.color_ramp.elements[1].position = .51
        nt.links.new(tc.outputs['Generated'], wv.inputs[0]); nt.links.new(wv.outputs[0], rp.inputs[0]); nt.links.new(rp.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = 1
    else:
        e = nt.nodes.new('ShaderNodeTexEnvironment'); e.image = bpy.data.images.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../assets/env_day.hdr')); nt.links.new(e.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = 1.1
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sun.data.energy = 2.2; sun.data.angle = .05; sun.rotation_euler = (math.radians(48), 0, math.radians(35)); sc.collection.objects.link(sun)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
final = 'final' in args; want = [v for v in want if v != 'final'] or ['front34', 'rear34', 'side', 'front', 'rear', 'top']; size = min(int(opt.get('size', 800)), 1600 if final else 900); sc.render.resolution_x = size; sc.render.resolution_y = round(size * .5625); sc.render.resolution_percentage = 100
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 48 if final else 10; sc.render.use_persistent_data = True; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 6; sc.cycles.transparent_max_bounces = 8; sc.render.threads_mode = 'FIXED'; sc.render.threads = 8
try: sc.view_settings.view_transform = 'AgX'
except TypeError: pass
SH = {'front34': ((-3.6, -5.6, 1.25), (0, -.15, .52), 38), 'rear34': ((3.6, 5.6, 1.45), (0, .15, .55), 38), 'side': ((12, 0, .75), (0, 0, .62), 68), 'front': ((0, -11, .75), (0, 0, .62), 100), 'rear': ((0, 11, .85), (0, 0, .62), 100), 'top': ((-4.2, -4.2, 4.6), (0, 0, .4), 42),
      'face': ((-1.3, -4.4, .85), (-.25, -L / 2 + .3, .5), 50), 'tail': ((1.3, 4.6, .95), (.25, L / 2 - .3, .6), 50), 'wheel': ((3.2, -wb / 2 - .5, .55), (S['front']['x'], -wb / 2, S['front']['r']), 70), 'zebra': ((-4.4, -5.0, 1.6), (0, 0, .55), 40)}
out = []
for v in want:
    at, look, lens = SH[v]; z = v == 'zebra'; world(z); sun.hide_render = fo.hide_render = z; cam.data.lens = lens; cam.location = at; cam.rotation_euler = (Vector(look) - Vector(at)).to_track_quat('-Z', 'Y').to_euler()
    keep = []
    if z:
        for m in bpy.data.materials:
            if m.name.startswith('m_Paint'):
                p = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); p.inputs['Metallic'].default_value = 1; p.inputs['Roughness'].default_value = .02; p.inputs['Base Color'].default_value = (.9, .9, .9, 1)
    sc.render.filepath = os.path.abspath(f'out/{v}.png'); bpy.ops.render.render(write_still=True); out.append(sc.render.filepath); print('RENDERED', sc.render.filepath, flush=True)
code = "import sys;from PIL import Image;f=[Image.open(p).convert('RGB') for p in sys.argv[2:]];w,h=f[0].size;c=min(3,len(f)) if len(f)!=4 else 2;s=Image.new('RGB',(w*c,h*-(-len(f)//c)));[s.paste(i,(k%c*w,k//c*h)) for k,i in enumerate(f)];s.thumbnail((1920,1920));s.save(sys.argv[1])"
subprocess.run(['/usr/bin/python3', '-I', '-c', code, os.path.abspath('out/sheet.png'), *out], check=True); print('SHEET out/sheet.png')
