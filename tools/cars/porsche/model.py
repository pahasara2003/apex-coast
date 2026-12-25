# Porsche 911 GT3 RS (992): run with ../shared/bl model.py, saves car.blend and spec.json
import sys, os, json, math; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh, numpy as np, skin as K
from skin import sd, line, smooth
from mathutils import Matrix, Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
COL = {n: bpy.data.collections.new(n) for n in ('body', 'wheel', 'caliper')}
for c in COL.values(): bpy.context.scene.collection.children.link(c)
def mat(n): return bpy.data.materials.get('m_' + n) or bpy.data.materials.new('m_' + n)
WB = 2.457; FR, RR = .350, .367; YF, YR = -WB / 2, WB / 2

KEEP = .505                                         # share of the paint triangles that stay
def thin(V, T, ratio):
    u, inv = np.unique(T, return_inverse=True); me = bpy.data.meshes.new('t'); me.from_pydata(V[u].tolist(), [], inv.reshape(T.shape).tolist()); o = bpy.data.objects.new('t', me); bpy.context.scene.collection.objects.link(o)
    b = bmesh.new(); b.from_mesh(me); bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-6); b.to_mesh(me); b.free(); d = o.modifiers.new('d', 'DECIMATE'); d.ratio = ratio
    safe = lambda c: c.y > 2.10 and c.z > .85 and c.x < .75; ids = [v.index for v in me.vertices if safe(v.co)]; best = None
    if ids and ratio == KEEP:                            # keep the ducktail edge: the modifier treats a vertex group as more or less to thin, take whichever keeps it
        g = o.vertex_groups.new(name='g'); g.add(ids, 1., 'REPLACE'); d.vertex_group = 'g'; d.vertex_group_factor = 10; n = []
        for f in (False, True): d.invert_vertex_group = f; n.append(sum(safe(v.co) for v in o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices))
        d.invert_vertex_group = n[1] > n[0]; print('ducktail points', len(ids), '->', n)
    q = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data; q.calc_loop_triangles(); V = np.array([v.co[:] for v in q.vertices]); T = np.array([t.vertices[:] for t in q.loop_triangles]); V[np.abs(V[:, 0]) < 1e-4, 0] = 0; bpy.data.objects.remove(o); return V, T
def put(name, V, T, m, col='body', mirror=True, N=None, angle=32, weld=True, ratio=1.):
    """mesh object; mirror adds the right half, N = normals per point (else smoothed below the angle)"""
    V, T = np.asarray(V, float), np.asarray(T, int)
    if len(T) == 0: raise SystemExit(f'{name}: empty')
    if ratio < 1: V, T = thin(V, T, ratio); N = None if N is None else K.normals(V)
    u, inv = np.unique(T, return_inverse=True); V, T = V[u], inv.reshape(T.shape); N = None if N is None else N[u]
    if weld:                                         # drop triangles without area
        a = np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1); T = T[a > 1e-9]
    if mirror:
        n = len(V); V2 = V * (-1, 1, 1); I = np.arange(n) + n; I[np.abs(V[:, 0]) < 1e-6] = np.where(np.abs(V[:, 0]) < 1e-6)[0]
        T = np.vstack([T, I[T][:, ::-1]]); V = np.vstack([V, V2]); N = None if N is None else np.vstack([N, N * (-1, 1, 1)])
        u, inv = np.unique(T, return_inverse=True); V, T = V[u], inv.reshape(T.shape); N = None if N is None else N[u]
    me = bpy.data.meshes.new(name); me.from_pydata(V.tolist(), [], T.tolist()); me.materials.append(mat(m)); me.shade_smooth()
    o = bpy.data.objects.new(name, me); COL[col].objects.link(o)
    if N is not None: me.normals_split_custom_set(N[T].reshape(-1, 3).tolist())
    else:
        b = bmesh.new(); b.from_mesh(me); bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-6); b.to_mesh(me); b.free(); me.set_sharp_from_angle(angle=math.radians(angle))
    return o
def bm_put(name, b, m, col='body', mirror=False, angle=32):
    bmesh.ops.recalc_face_normals(b, faces=b.faces); bmesh.ops.triangulate(b, faces=b.faces); b.verts.index_update()
    V, T = [v.co[:] for v in b.verts], [[v.index for v in f.verts] for f in b.faces]; b.free(); return put(name, V, T, m, col, mirror, angle=angle)
AX = {'x': lambda a, b, t: (t, a, b), 'y': lambda a, b, t: (a, t, b), 'z': lambda a, b, t: (a, b, t)}
def slab(name, poly, axis, lo, hi, m, bevel=.004, mirror=True, warp=None, **k):
    """polygon pushed out along an axis with rounded edges"""
    b = bmesh.new(); f = AX[axis]; A = [b.verts.new(f(*p, lo)) for p in poly]; B = [b.verts.new(f(*p, hi)) for p in poly]; n = len(poly)
    b.faces.new(A); b.faces.new(B)
    for i in range(n): b.faces.new((A[i], A[(i + 1) % n], B[(i + 1) % n], B[i]))
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    if bevel: bmesh.ops.bevel(b, geom=[e for e in b.edges if e.calc_face_angle(0) > .5], offset=bevel, segments=1, profile=.6, affect='EDGES', clamp_overlap=True)
    if warp:
        for v in b.verts: v.co = warp(v.co)
    return bm_put(name, b, m, mirror=mirror, **k)
def loft(name, S, m, closed=True, caps=True, **k):
    """skin through equal rings of points"""
    S = np.asarray(S, float); a, n = S.shape[:2]; I = np.arange(a * n).reshape(a, n); b = bmesh.new(); v = [b.verts.new(p) for p in S.reshape(-1, 3)]
    for i in range(a - 1):
        for j in range(n if closed else n - 1): b.faces.new([v[q] for q in (I[i, j], I[i, (j + 1) % n], I[i + 1, (j + 1) % n], I[i + 1, j])])
    if caps: b.faces.new([v[q] for q in I[0]]); b.faces.new([v[q] for q in I[-1]])
    return bm_put(name, b, m, **k)
def ring(c, r, n=24, axis='y'):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False); a, b = r * np.cos(t), r * np.sin(t); z = np.zeros(n)
    return np.array(c) + np.stack({'x': (z, a, b), 'y': (a, z, b), 'z': (a, b, z)}[axis], 1)
def hit(p, d, far=1.5):
    """first point of the skin from p along d"""
    p, d = np.array(p, float), np.array(d, float); t = np.linspace(0, far, 400); i = int(np.argmax(K.F(p + t[:, None] * d) < 0)); a, b = t[max(i - 1, 0)], t[i]
    for _ in range(30): c = (a + b) / 2; a, b = (a, c) if K.F((p + c * d)[None])[0] < 0 else (c, b)
    return p + b * d
def top(x, y): return hit((x, y, 1.5), (0, 0, -1))
def side(y, z): return hit((1.2, y, z), (-1, 0, 0))

# ================= the skin, cut along its lines =================
import time; T00 = time.time(); clock = lambda n: print(f'{time.time() - T00:6.1f}s {n}', flush=True)
s = K.Skin(.042); clock('mesh')
yz, xz, yx = (lambda p: p[:, [1, 2]]), (lambda p: p[:, [0, 2]]), (lambda p: p[:, [1, 0]])
far = lambda f, keep: np.where(keep, f, 1.)
NAMES = ['paint']; 
def tag(n):
    if n not in NAMES: NAMES.append(n)
    return NAMES.index(n)
def cut(new, phi, only=('paint',), h=.028, reach=0.): s.cut(phi, tag(new), None if only is None else [tag(o) for o in only], h, reach); clock(f'{new} {len(s.T)}')
dn = lambda d: (lambda p, n: p - n * d)
def out(name, r, floor, wall=None, own=False, flat=None):
    """write a lifted patch: floor material, wall material"""
    if floor and r['floor'] is not None: put(name, r['q'], r['floor'], floor, N=None if own else r['n'], ratio={'archf': .1, 'archr': .1, 'sill': .15, 'gap': .4}.get(name, .4))
    if wall and len(r['wall'][1]): put(name + '_edge', *r['wall'], wall, ratio=.3 if name == 'gap' else .45)

s.ridge(.70, .03)
# wheel arches: everything inside the circle goes in to x = .55
for n, yc, zc, R in (('archf', YF, .350, .398), ('archr', YR, .362, .408)): cut(n, lambda p: np.maximum(np.hypot(p[:, 1] - yc, p[:, 2] - zc) - R, .56 - p[:, 0]), None, .02)
# black lower parts, seen from the side
FRONT = [(-2.5, .352), (-2.03, .345), (-1.955, .15), (-1.955, 0), (-2.5, 0)]
drl = [(.455, .33), (.462, .378), (.50, .398), (.60, .409), (.715, .418), (.735, .40), (.74, .33)]
cut('nose', lambda p: np.minimum(sd(FRONT, yz(p)), far(sd(drl, xz(p)), p[:, 1] < -1.7)))
BACK = [(1.5, .30), (1.80, .30), (1.915, .30), (1.965, .45), (2.01, .54), (2.09, .583), (2.2, .60), (2.6, .612), (2.6, 0), (1.5, 0)]
cut('rear', lambda p: sd(BACK, yz(p)))
cut('blade', lambda p: far(np.minimum(np.minimum(sd([(-1.80, 0), (-1.80, .15), (-1.745, .42), (-1.715, .475), (-1.66, .50), (-1.5, .50), (-1.5, 0)], yz(p)),
    sd([(-1., 0), (-1., .53), (-.80, .53), (-.765, .495), (-.70, .28), (-.665, .15), (-.665, 0)], yz(p))), sd([(1.5, .588), (1.685, .588), (1.725, .55), (1.79, .33), (1.80, .29), (1.5, .29)], yz(p))), p[:, 0] > .5))
cut('sill', lambda p: p[:, 2] - np.interp(p[:, 1], [-.7, .85], [.158, .190]))
# glass
DLO = smooth([(-.625, .888), (-.2, .893), (.2, .902), (.6, .920), (1.0, .950), (1.14, .968), (1.205, 1.0), (1.14, 1.040), (1.0, 1.088), (.8, 1.142), (.6, 1.180), (.4, 1.203), (.2, 1.208), (.05, 1.196), (-.1, 1.164), (-.25, 1.106), (-.4, 1.024), (-.53, .940)])
pil = lambda p, a, b: (p[:, 1] - np.interp(p[:, 2], [.90, 1.20], [a, b]))
cut('frame', lambda p: far(sd(DLO, yz(p)), p[:, 0] > .3))
cut('glass_side', lambda p: far(np.maximum(sd(DLO, yz(p)) + .014, np.maximum(pil(p, .515, .59), -(p[:, 1] + .50 - .6 * (p[:, 2] - .9)))), p[:, 0] > .3), ('frame',))
cut('glass_quarter', lambda p: far(np.maximum(sd(DLO, yz(p)) + .026, -pil(p, .655, .705)), p[:, 0] > .3), ('frame',))
half = lambda q: q + [(y, -x) for y, x in q[::-1] if x > 0]
WS = smooth(half([(-1.0, 0), (-.985, .22), (-.93, .42), (-.84, .575), (-.73, .68), (-.65, .702), (-.52, .678), (-.34, .625), (-.18, .565), (-.155, .53), (-.16, .3)]))
WG = smooth(half([(-.885, 0), (-.862, .28), (-.79, .48), (-.70, .625), (-.63, .665), (-.52, .648), (-.34, .594), (-.21, .535), (-.195, .49), (-.205, .25)]))
cut('cowl', lambda p: far(sd(WS, yx(p)), (p[:, 2] > .8)), ('paint',)); cut('glass_front', lambda p: far(sd(WG, yx(p)), p[:, 2] > .8), ('cowl',))
RS = smooth(half([(.885, 0), (.885, .40), (.897, .475), (.94, .502), (1.3, .497), (1.6, .478), (1.82, .455), (1.89, .42), (1.915, .30), (1.92, .1)]))
RG = smooth(half([(.935, 0), (.935, .38), (.95, .445), (.99, .465), (1.3, .458), (1.47, .432), (1.545, .36), (1.57, .2)]))
cut('deck', lambda p: far(sd(RS, yx(p)), p[:, 2] > .8)); cut('glass_rear', lambda p: far(sd(RG, yx(p)), p[:, 2] > .8), ('deck',))
cut('grille', lambda p: far(sd(smooth(half([(1.645, 0), (1.645, .26), (1.66, .285), (1.82, .285), (1.835, .26)])), yx(p)), p[:, 2] > .8), ('deck',))
# lamps
LC, LA, LB = (.690, .683), .126, .119
rl = lambda p: np.hypot((p[:, 0] - LC[0]) / LA, (p[:, 2] - LC[1]) / LB)
cut('lamp', lambda p: far((rl(p) - 1) * .12, (p[:, 1] < -1.4) & (p[:, 0] > 0)), h=.012)
cut('drl', lambda p: far(sd([(.485, .381), (.50, .391), (.60, .401), (.705, .409), (.712, .398), (.60, .388)], xz(p)), p[:, 1] < -1.7), ('nose',), .012)
TB = [(-.2, .828), (.5, .822), (.72, .806), (.93, .790), (.93, .768), (.84, .745), (.70, .738), (.50, .748), (.43, .771), (-.2, .774)]
cut('tail', lambda p: far(sd(TB, xz(p)), p[:, 1] > 1.62), h=.014)
cut('bar', lambda p: far(sd([(-.2, .8155), (.5, .8105), (.70, .796), (.84, .7835), (.84, .772), (.70, .784), (.5, .7985), (-.2, .8035)], xz(p)), p[:, 1] > 1.62), ('tail',), .012)
cut('bar', lambda p: far(np.minimum(sd([(.48, .771), (.70, .765), (.80, .761), (.80, .754), (.70, .757), (.49, .763)], xz(p)), sd([(.52, .7565), (.70, .7505), (.77, .7495), (.70, .7445), (.52, .7505)], xz(p))), p[:, 1] > 1.62), ('tail',), .012)
cut('fog', lambda p: far(sd([(.585, .492), (.755, .476), (.768, .462), (.75, .452), (.575, .470)], xz(p)), p[:, 1] > 1.8), ('rear',), .015)
# intakes
cut('mouth', lambda p: far(sd(smooth([(-.6, .325), (.3, .325), (.41, .322), (.45, .30), (.458, .25), (.445, .20), (.40, .180), (.3, .176), (-.6, .176)], n=4), xz(p)), p[:, 1] < -1.7), ('nose',))
cut('corner', lambda p: far(sd(smooth([(.545, .345), (.66, .362), (.695, .34), (.71, .25), (.71, .19), (.64, .175), (.56, .20), (.535, .27)], n=4), xz(p)), p[:, 1] < -1.7), ('nose',))
cut('intake', lambda p: far(sd(smooth([(.722, .60), (.75, .588), (.785, .60), (.82, .665), (.88, .74), (.945, .805), (.95, .835), (.92, .846), (.86, .838), (.805, .785), (.76, .70)]), yz(p)), p[:, 0] > .5), h=.014)
cut('duct', lambda p: far(sd([(-1.872, .098), (-1.42, .122), (-1.50, .165), (-1.505, .392), (-1.53, .402), (-1.868, .362)], yx(p)), p[:, 2] > .45), h=.02)
cut('hole', lambda p: far(sd([(-1.845, .19), (-1.525, .195), (-1.522, .385), (-1.845, .35)], yx(p)), p[:, 2] > .45), ('duct',), .02)
cut('louvre', lambda p: far(sd([(-1.355, .888), (-1.29, .775), (-1.255, .765), (-1.05, .765), (-1.09, .80), (-1.12, .848), (-.97, .872), (-.96, .888)], yx(p)), p[:, 2] > .6), h=.016)
cut('diff', lambda p: far(sd([(-.2, .375), (.30, .368), (.50, .356), (.565, .33), (.60, .28), (.52, .215), (.42, .16), (.40, -.1), (-.2, -.1)], xz(p)), (p[:, 1] > 1.95)), ('rear',))
# shut lines
w = .0024
DOOR = np.vstack([smooth([(-.60, .895), (-.655, .82), (-.695, .70), (-.705, .52), (-.69, .33), (-.675, .262)], False), smooth([(-.60, .252), (.12, .272), (.24, .30), (.36, .352), (.46, .44), (.535, .56), (.578, .70), (.590, .82), (.585, .93)], False)])
def groove(pts, view, keep, w=.0024, h=.025): s.groove(pts, view, keep, tag('gap'), [tag('paint')], w, h); clock(f'gap {len(s.T)}')
groove(DOOR, yz, lambda p: p[:, 0] > .4)
BON = smooth([(-2.112, -.30), (-2.112, 0), (-2.108, .22), (-2.092, .335), (-2.06, .385), (-1.98, .418), (-1.7, .500), (-1.3, .592), (-1.0, .665), (-.80, .715)], False)
groove(BON, yx, lambda p: p[:, 2] > .42)
groove([(.375, .5455), (.60, .548), (.80, .556), (1.0, .575)], xz, lambda p: (p[:, 1] < -1.45) & (p[:, 0] > .370))
groove([(1.55, .652), (1.85, .672), (2.0, .690), (2.5, .700)], yz, lambda p: p[:, 1] > 1.6, .0022)
groove(smooth([(1.80, .45), (1.90, .52), (1.98, .64), (2.05, .72), (2.13, .73)], False), yx, lambda p: (p[:, 2] > .8) & (p[:, 1] > 1.82) & (p[:, 1] < 2.12), .0022)
HAN = smooth([(.262, .708), (.30, .728), (.38, .737), (.46, .738), (.502, .727), (.46, .708), (.38, .699), (.30, .697)])
groove(np.vstack([HAN, HAN[:1]]), yz, lambda p: p[:, 0] > .5, .0022, .014)

take = lambda n, move, drop=False: s.lift(tag(n), move, drop)
def flat(p, n): q = p.copy(); q[:, 0] = .55; return q
for n, yc, zc, R in (('archf', YF, .350, .400), ('archr', YR, .362, .410)):
    out(n, take(n, flat), None, 'Black'); a0 = math.asin((.109 - zc) / R); a = np.linspace(a0, math.pi - a0, 40); put(n, [(.551, yc + R * math.cos(t), zc + R * math.sin(t)) for t in a], [(0, i, i + 1) for i in range(1, 39)], 'Black')
out('gap', take('gap', dn(.007)), 'Black', 'Black')
for n in ('glass_side', 'glass_quarter', 'glass_front', 'glass_rear'): out(n, take(n, dn(.003)), 'Glass', 'Trim')
back = lambda d: (lambda p, n: p + (0, d, 0))
r = take('lamp', lambda p, n: p + np.stack([0 * p[:, 0], .018 + .085 * np.clip(1 - rl(p) ** 2.5, 0, 1), 0 * p[:, 0]], 1)); out('lamp', r, 'Trim', 'Trim', True); put('lens', r['p'] - r['n'] * .001, r['floor'], 'Lens', N=r['n'], ratio=.5)
out('drl', take('drl', dn(.006)), 'Headlight', 'Black'); out('mouth', take('mouth', back(.06)), 'Black', 'Black', True); out('corner', take('corner', back(.045)), 'Black', 'Black', True)
out('bar', take('bar', dn(.007)), 'Brakelight', 'Trim'); out('tail', take('tail', dn(.010)), 'Trim', 'Black'); out('fog', take('fog', dn(.004)), 'Brakelight', 'Black')
out('grille', take('grille', dn(.035)), 'Black', 'Black'); out('hole', take('hole', dn(.07)), 'Black', 'Black'); out('duct', take('duct', dn(.004)), 'Black', 'Black')
out('intake', take('intake', lambda p, n: p + (-.05, .02, 0)), 'Black', 'Black'); out('louvre', take('louvre', dn(.03)), 'Black', 'Black')
out('diff', take('diff', back(-.16)), 'Black', 'Black', True)
out('blade', take('blade', dn(-.010)), 'Black', 'Black'); out('nose', take('nose', dn(.008)), 'Black', 'Black'); out('rear', take('rear', dn(.008)), 'Black', 'Black'); out('sill', take('sill', dn(.010)), 'Black', 'Black')
N = K.normals(s.V)
for i, n in enumerate(NAMES):
    if (s.tag == i).any(): put(n, s.V, s.T[s.tag == i], {'paint': 'Paint', 'frame': 'Trim', 'cowl': 'Trim', 'deck': 'Trim'}[n], N=N, ratio=KEEP if n == 'paint' else .4)
# inside of the shell, so that nobody looks through the car
k = (s.V[s.T][:, :, 2].min(1) > .60) & (s.V[s.T][:, :, 1].min(1) > -1.05) & (s.V[s.T][:, :, 1].max(1) < 1.75)
o = put('interior_shell', s.V - N * .018, s.T[k][:, ::-1], 'Black'); d = o.modifiers.new('d', 'DECIMATE'); d.ratio = .05
o.data = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); o.modifiers.clear()

clock('skin written')
# ================= parts =================
box = lambda x0, y0, x1, y1: [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
# lamps: four lit blocks round a projector
for i, (dx, dz) in enumerate(((-.040, .038), (.040, .038), (-.040, -.038), (.040, -.038))):
    x, z = LC[0] + dx, LC[1] + dz; y = hit((x, -2.6, z), (0, 1, 0))[1] + .020
    loft(f'led{i}', [ring((x, y + .05, z), .021, 12), ring((x, y + .004, z), .021, 12), ring((x, y, z), .017, 12)], 'Trim', mirror=True); loft(f'ledlit{i}', [ring((x, y + .01, z), .0145, 12), ring((x, y - .002, z), .0135, 12)], 'Headlight', mirror=True)
y = hit((LC[0], -2.6, LC[1]), (0, 1, 0))[1] + .045; loft('projector', [ring((*LC[:1], y + .05, LC[1]), .027, 20), ring((LC[0], y + .01, LC[1]), .027, 20), ring((LC[0], y, LC[1]), .018, 20)], 'Metal', mirror=True)
t = np.linspace(0, 2 * np.pi, 40, endpoint=False); P = [hit((LC[0] + LA * 1.0 * math.cos(a), -2.6, LC[1] + LB * 1.0 * math.sin(a)), (0, 1, 0)) for a in t]; C = np.mean(P, 0)
rim = lambda f, d: [p * f + C * (1 - f) + np.array((0, d, 0)) for p in P]
loft('lampring', np.array([rim(.995, .004), rim(.985, .0), rim(.955, .010), rim(.95, .03)]), 'Trim', caps=False, mirror=True)
# front lip, sills
lip = smooth([(0, -2.286), (.25, -2.276), (.45, -2.225), (.62, -2.115), (.76, -1.97), (.86, -1.83), (.905, -1.72)], False, 4).tolist() + [(.908, -1.60), (0, -1.60)]
full = lip[:-1] + [(-x, y) for x, y in lip[-2:0:-1]]
slab('lip', full, 'z', .108, .128, 'Black', .005, False)
slab('skirt', [(.70, -.86), (.905, -.86), (.90, -.70), (.888, -.4), (.888, .5), (.915, .74), (.925, .84), (.70, .84)], 'z', .105, .124, 'Black', .004)
slab('mouthbar', box(-.45, .243, .45, .249), 'y', -2.2, -2.17, 'Black', 0, False)
for i in range(6): slab(f'mesh{i}', box(-.45, .194 + .022 * i, .45, .197 + .022 * i), 'y', -2.165, -2.14, 'Trim', 0, False)
# bonnet duct fins
R = []
for y in np.linspace(-1.86, -1.43, 9):
    t = (y + 1.86) / .43; h = .010 + .046 * math.sin(math.pi * min(t * .62 + .06, .5)); x0, x2 = .098 + .024 * t, .205 - .05 * max(t - .75, 0) * 4; z0 = top(x0, y)[2]; z2 = top(x2, y)[2]
    R.append([(x0, y, z0 - .003), (x0 + .022, y, z0 + h * .75), (x0 + .045, y, z0 + h), (x0 + .058, y, z0 + h * .93), (x2, y, z2 - .035), (x0, y, z0 - .04)])
loft('ductfin', R, 'Black', mirror=True)
for i, y in enumerate((-1.78, -1.71, -1.64, -1.57)): z = top(.27, y)[2]; slab(f'ductvane{i}', [(y - .02, z - .06), (y + .012, z - .012), (y + .018, z - .014), (y - .014, z - .062)], 'x', .19, .38, 'Black', 0)
# arch louvres
for i, y in enumerate((-1.30, -1.215, -1.13)):
    R = []
    for x in np.linspace(.772, .848 if i == 0 else .872, 6):
        yy = y - .75 * (x - .772) * (1 - .25 * i); a, b = top(x, yy), top(x, yy + .045); up = np.array((0, 0, .006)); R.append([a + (0, 0, -.022), a + up * .2, b + up, b + (0, .004, -.004), b + (0, 0, -.024)])
    loft(f'louvre{i}', R, 'Black', mirror=True)
# roof fins
R = []
for y in np.linspace(.33, .90, 14):
    t = (y - .33) / .57; h = .024 * min(1, t * 2.2) * min(1, (1 - t) * 9 + .15); x = .478 - .035 * t; z = top(x, y)[2]; R.append([(x - .012, y, z - .008), (x - .006, y, z + h), (x + .003, y, z + h), (x + .012, y, z - .012)])
loft('rooffin', R, 'Black', mirror=True)
# engine grille
for i, x in enumerate((.055, .105, .155, .205, .255)): a, b = top(x, 1.655)[2], top(x, 1.825)[2]; slab(f'slat{i}', [(1.647, a - .03), (1.647, a - .004), (1.835, b - .002), (1.835, b - .03)], 'x', x - .006, x + .006, 'Trim', 0)
# mirrors
u = np.linspace(0, 2 * np.pi, 20, endpoint=False); R = []
for t in np.linspace(0, 1, 9):
    y = -.475 + .235 * t; f = max(.12, (1 - (1 - t) ** 2.6) ** .5); q = np.sign(np.cos(u)) * np.abs(np.cos(u)) ** .72, np.sign(np.sin(u)) * np.abs(np.sin(u)) ** .72; cx = .872 + .036 * t
    R.append(np.stack([cx + q[0] * .098 * f, y + 0 * u + .035 * q[0] * t, 0.932 + q[1] * (.055 + .006 * q[0]) * f - .006 * (1 - t)], 1))
loft('mirror', R, 'Paint', mirror=True, angle=50); c = R[-1].mean(0); loft('mirrorglass', [c + (R[-1] - c) * .93 + (0, .001, 0), c + (R[-1] - c) * .90 + (0, .004, 0)], 'Metal', mirror=True)
a = side(-.44, .855); loft('mirrorarm', [[(x, y - .045, z), (x, y + .045, z + .006), (x, y + .04, z + .026), (x, y - .035, z + .022)] for x, y, z in ((a[0] - .03, -.44, .848), (.80, -.42, .862), (.86, -.385, .885), (.93, -.36, .892))], 'Black', mirror=True)
# door handle grip shadow line comes from the cut; wing next
def foil(x, y0, z0, y1, z1, th, camber):
    t = (1 - np.cos(np.linspace(0, np.pi, 10))) / 2; c = np.array((y1 - y0, z1 - z0)); n = np.array((-c[1], c[0])) / np.linalg.norm(c); y = 5 * th * (.2969 * np.sqrt(t) - .126 * t - .3516 * t ** 2 + .2843 * t ** 3 - .1036 * t ** 4); m = -camber * 4 * t * (1 - t)
    up, lo = m + y, m - y; pts = [np.array((y0, z0)) + c * a + n * b for a, b in zip(t, up)] + [np.array((y0, z0)) + c * a + n * b for a, b in zip(t[-2:0:-1], lo[-2:0:-1])]; return [(x, *p) for p in pts]
XS = [-.852, -.6, -.4, -.2, 0, .2, .4, .6, .852]; dz = lambda x: .012 * min(1, max(0, (abs(x) - .4) / .3))
loft('wing', [foil(x, 1.845, 1.212 + dz(x), 2.075, 1.262, .038, .022) for x in XS], 'Carbon', angle=60); loft('flap', [foil(x, 2.058, 1.264, 2.214, 1.300, .018, .008) for x in XS], 'Carbon', angle=60)
def corners(pts, r=.02, n=5):
    """polygon with rounded corners"""
    a = np.array(pts, float); o = []
    for i in range(len(a)):
        p, c, q = a[i - 1], a[i], a[(i + 1) % len(a)]; u, v = p - c, q - c; k = min(r, np.linalg.norm(u) * .45, np.linalg.norm(v) * .45); A, B = c + u / np.linalg.norm(u) * k, c + v / np.linalg.norm(v) * k
        o += [(1 - t) ** 2 * A + 2 * t * (1 - t) * c + t * t * B for t in np.linspace(0, 1, n)]
    return o
EP = corners([(1.798, 1.158), (1.868, 1.330), (1.93, 1.348), (2.244, 1.357), (2.244, 1.292), (2.03, 1.168), (1.97, 1.158)], .022)
slab('endplate', EP, 'x', -.007, .007, 'Black', .003, warp=lambda c: Vector((c.x + .855 - .20 * (c.z - 1.25), c.y, c.z)))
LEG = corners([(1.618, .975), (1.785, 1.318), (1.852, 1.350), (2.050, 1.356), (2.068, 1.334), (1.985, 1.300), (1.880, 1.296), (1.838, 1.262), (1.708, .95)], .03)
slab('leg', LEG, 'x', .294, .318, 'Black', .004); slab('strut', [(1.782, 1.160), (1.815, 1.200), (1.872, .925), (1.828, .930)], 'x', .297, .315, 'Black', .003)
slab('hanger', corners([(1.905, 1.305), (1.985, 1.306), (1.965, 1.232), (1.925, 1.226)], .01), 'x', .300, .312, 'Metal', .002); slab('hanger2', corners([(2.040, 1.345), (2.060, 1.340), (2.100, 1.278), (2.080, 1.272)], .006), 'x', .300, .312, 'Black', .002)
# diffuser fins, exhaust, plate
for i, x in enumerate((.175, .30, .425)): slab(f'fin{i}', [(1.98, .19), (2.13, .185), (2.235, .235), (2.262, .30), (2.255, .335), (1.98, .345)], 'x', x - .006, x + .006, 'Black', .002, warp=lambda c: Vector((c.x + (.34 - c.z) * -.18, c.y - .18 * max(0, c.x - .2), c.z)))
slab('pipebox', [(-.135, .29), (-.125, .245), (-.10, .235), (.10, .235), (.125, .245), (.135, .29), (.135, .355), (.115, .382), (-.115, .382), (-.135, .355)], 'y', 2.10, 2.246, 'Trim', .008, False)
loft('pipe', [ring((.063, y, .310), r, 28) for y, r in ((2.25, .050), (2.280, .050), (2.283, .0475), (2.280, .0445), (2.246, .0435))], 'Metal', caps=False, mirror=True)
loft('pipein', [ring((.063, 2.2485, .310), .0445, 28), ring((.063, 2.2475, .310), .0445, 28)], 'Black', mirror=True)
yp = hit((0, 2.7, .50), (0, -1, 0))[1]; slab('plate', box(-.26, .455, .26, .565), 'y', yp - .004, yp + .008, 'Plate', .003, False)
# cabin
slab('interior_floor', box(-.66, -.95, .66, 1.55), 'z', .50, .52, 'Black', 0, False)
slab('interior_dash', [(-.92, .55), (-.92, .84), (-.62, .885), (-.45, .875), (-.40, .80), (-.44, .55)], 'x', -.66, .66, 'Black', .02, False)
slab('interior_back', [(.62, .52), (.70, .80), (1.5, .84), (1.5, .52)], 'x', -.60, .60, 'Black', .02, False)
for sx, n in ((.36, 'l'), (-.36, 'r')):
    R = [[(sx + a * wd, y + b * .05 - .10 * abs(a) ** 2, z) for a, b in ((-1, -1), (-.55, -.5), (0, -.35), (.55, -.5), (1, -1), (1, .6), (0, 1), (-1, .6))] for y, z, wd in ((.30, .56, .25), (.36, .70, .26), (.42, .84, .27), (.46, .94, .235), (.485, 1.0, .155), (.50, 1.08, .135), (.505, 1.125, .11))]
    loft(f'interior_seat_{n}', R, 'Accent', angle=50); slab(f'interior_cushion_{n}', box(sx - .25, -.20, sx + .25, .36), 'z', .52, .64, 'Accent', .03, False)
sw = Matrix.Translation((.36, -.33, .865)) @ Matrix.Rotation(math.radians(-68), 4, 'X'); R = []
for a in np.linspace(0, 2 * np.pi, 25): R.append([sw @ Vector(((.175 + .015 * math.cos(b)) * math.cos(a), (.175 + .015 * math.cos(b)) * math.sin(a), .015 * math.sin(b))) for b in np.linspace(0, 2 * np.pi, 6, endpoint=False)])
loft('interior_wheel', R, 'Black', caps=False)

clock('parts')
# ================= wheel, brake =================
def lathe(name, prof, m, n=56, col='wheel', angle=35): loft(name, [ring((x, 0, 0), r, n, 'x') for x, r in prof], m, caps=False, col=col, angle=angle)
W = .275; h = W / 2
lathe('tyre', [(-h + .012, .262), (-h - .001, .285), (-h - .002, .310), (-h + .012, .338)][::1], 'Tyre'); lathe('tyre_out', [(h - .012, .338), (h + .002, .310), (h + .001, .285), (h - .010, .264), (h - .022, .260)], 'Tyre')
lathe('tread', [(-h + .012, .338), (-h + .030, .347), (-.06, .350), (-.058, .345), (-.050, .345), (-.048, .350), (.048, .350), (.050, .345), (.058, .345), (.060, .350), (h - .030, .347), (h - .012, .338)], 'Tread')
lathe('barrel', [(h - .040, .246), (h - .060, .236), (-h + .05, .232), (-h + .012, .255)], 'Rim'); lathe('lipring', [(h - .022, .262), (h - .012, .262), (h - .009, .257), (h - .014, .247), (h - .040, .243)], 'RimEdge')
def bar(name, pts):                                  # spoke: (angle, radius, face x, width, depth)
    R = []
    for i, (a, r, x, wd, d) in enumerate(pts):
        p = np.array((0, r * math.cos(a), r * math.sin(a))); q0, q1 = (pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]); t = np.array((0, q1[1] * math.cos(q1[0]) - q0[1] * math.cos(q0[0]), q1[1] * math.sin(q1[0]) - q0[1] * math.sin(q0[0]))); t /= np.linalg.norm(t); g = np.array((0, -t[2], t[1])); X = np.array((1., 0, 0))
        R.append([p + X * x + g * wd * .30, p + X * (x - .006) + g * wd * .5, p + X * (x - d) + g * wd * .42, p + X * (x - d) - g * wd * .42, p + X * (x - .006) - g * wd * .5, p + X * x - g * wd * .30])
    loft(name, R, 'Rim', col='wheel', angle=40)
q = 2 * np.pi / 14
for i in range(7):
    a = 2 * q * i + .1
    for sgn in (1, -1): bar(f'spoke{i}{sgn}', [(a + sgn * q * .10, .045, .072, .040, .045), (a + sgn * q * .12, .098, .078, .030, .040), (a + sgn * q * .24, .130, .086, .022, .034), (a + sgn * q * .41, .190, .101, .0165, .028), (a + sgn * q * .5, .250, .118, .0165, .030)])
lathe('hub', [(.03, .075), (.066, .072), (.074, .062), (.074, .046)], 'Rim', 35); lathe('nut', [(.074, .047), (.088, .044), (.090, .036), (.082, .032), (.082, .0001)], 'Black', 28)
lathe('disc', [(.028, .085), (.028, .204), (-.004, .204), (-.004, .085)], 'Disc'); lathe('bell', [(.028, .112), (.040, .100), (.045, .060)], 'Black', 28)
lathe('backing', [(-.03, .232), (-.031, .0001)], 'Black', 28)
arc = [(math.cos(a) * r, math.sin(a) * r) for r, A in ((.222, np.linspace(-.52, .52, 9)), (.142, np.linspace(.50, -.50, 9))) for a in A]
slab('caliper', arc, 'x', -.040, .062, 'Caliper', .008, False, col='caliper')

S = dict(name='Porsche 911 GT3 RS', length=4.572, width=1.900, height=1.322, wheelbase=WB, front=dict(x=.800, r=FR, w=W), rear=dict(x=.775, r=RR, w=.335),
    lamps=[[-.5, .5, .806, round(float(hit((.25, 2.7, .806), (0, -1, 0))[1]), 3), .007], [.5, .84, .790, round(float(hit((.68, 2.7, .79), (0, -1, 0))[1]), 3), .008], [-.84, -.5, .790, round(float(hit((.68, 2.7, .79), (0, -1, 0))[1]), 3), .008]], exhaust=[[.063, 2.283, .31], [-.063, 2.283, .31]])
json.dump(S, open('spec.json', 'w'), indent=1); bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('car.blend'), compress=True)
for c in COL: print(c, sum(len(o.data.polygons) for o in COL[c].objects))
print('biggest', sorted(((len(o.data.polygons), o.name) for o in COL['body'].objects), reverse=True)[:45])
