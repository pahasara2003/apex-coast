# Audi R8 V10 plus (4S). Run: ../shared/bl model.py   Traced from ref/bp_dd2016.gif; px,py below are pixels of its side/front/rear/top views.
# The body is one smooth implicit solid f(p)=0 driven by the traced lines; lamps, grilles, glass and shut lines are cut out of its mesh.
import bpy, json, math, os, sys
import numpy as np
from scipy.interpolate import PchipInterpolator, CubicSpline, Akima1DInterpolator
K = .0024446; KF = .0012265
sy = lambda px: (np.asarray(px, float) - 967) * K
sz = lambda py: (531 - np.asarray(py, float)) * K
def C(pts, sx=lambda v: v, kind=Akima1DInterpolator):                       # smooth curve through a table, held constant outside it
    a = np.array(pts, float); x = sx(a[:, 0]); s = kind(x, a[:, 1])
    return lambda q: s(np.clip(q, x[0], x[-1]))
def smax(a, b, r): h = np.maximum(r - np.abs(a - b), 0) / r; return np.maximum(a, b) + h * h * r / 4
def smin(a, b, r): h = np.maximum(r - np.abs(a - b), 0) / r; return np.minimum(a, b) - h * h * r / 4
def step(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

# ---------- traced lines (side view px -> height or half width)
T0 = C([(16,.50),(45,.572),(75,.633),(100,.660),(150,.709),(200,.750),(250,.780),(300,.804),(350,.826),(405,.841),(455,.846),(600,.85),(1300,.875),(1600,.86),(1700,.845),(1850,.84)], sy)
X1 = C([(16,.40),(45,.43),(100,.51),(180,.585),(290,.650),(390,.700),(560,.757),(760,.775),(940,.787),(1140,.79),(1340,.775),(1500,.74),(1700,.67),(1850,.63)], sy)
Z1 = C([(16,.52),(45,.565),(100,.618),(180,.710),(290,.790),(390,.826),(560,.838),(760,.85),(940,.865),(1140,.875),(1340,.885),(1430,.885),(1600,.862),(1700,.835),(1850,.82)], sy)
X2 = C([(16,.70),(100,.74),(220,.817),(255,.838),(290,.848),(330,.855),(410,.865),(590,.885),(850,.895),(1110,.900),(1240,.900),(1430,.885),(1600,.870),(1690,.855),(1850,.83)], sy)
Z2 = C([(16,.50),(100,.54),(220,.645),(255,.700),(290,.742),(330,.775),(410,.792),(590,.760),(850,.752),(1110,.760),(1240,.800),(1430,.845),(1509,.848),(1600,.830),(1690,.795),(1850,.76)], sy)
X3 = C([(16,.90),(240,.925),(290,.940),(400,.946),(560,.946),(640,.936),(730,.934),(900,.937),(1080,.944),(1200,.950),(1320,.952),(1450,.961),(1690,.961),(1850,.95)], sy)
BOT = C([(16,.200),(45,.17),(70,.146),(300,.144),(540,.130),(1400,.125),(1660,.125),(1745,.158),(1810,.20)], sy, PchipInterpolator)
SEC = C([(.10,-.075),(.13,-.050),(.17,-.018),(.22,-.022),(.30,-.012),(.45,-.003),(.61,0),(.68,-.007),(.75,-.026),(.82,-.062),(.90,-.13)])   # side section: offset from X3 by height
FP = C([(0,0),(.2,1.5),(.33,5),(.42,17),(.51,42),(.648,92),(.75,140),(.826,182),(.892,226),(.936,275),(1.0,355)])                              # nose in plan, px behind its tip
FS = C([(.10,110),(.144,66),(.18,34),(.203,17),(.225,20),(.26,28),(.40,29),(.50,34),(.572,45),(.64,64),(.8,120)], kind=PchipInterpolator)
RP = C([(0,0),(.245,-3),(.51,-14),(.685,-32),(.80,-53),(.87,-77),(.924,-108),(.96,-155),(1.0,-240)])
RS = C([(.10,1690),(.16,1745),(.22,1799),(.30,1812),(.37,1822),(.40,1828),(.455,1827),(.50,1815),(.545,1802),(.66,1799),(.70,1803),(.748,1803),(.80,1792),(.86,1782),(.95,1770)], kind=PchipInterpolator)
P = C([(16,-.6),(200,.30),(330,sz(255)),(400,sz(216)),(452,sz(186)),(500,sz(159)),(560,sz(126)),(620,sz(96)),(680,sz(68)),(725,sz(51)),(760,sz(42)),(820,sz(31)),(880,sz(25.5)),(945,sz(24)),(1010,sz(25.5)),(1080,sz(31)),(1150,sz(40)),(1208,sz(50)),(1300,sz(71)),(1400,sz(95.5)),(1500,sz(123)),(1600,sz(151)),(1650,sz(165)),(1690,sz(176)),(1740,sz(182)),(1785,sz(181)),(1850,sz(181))], sy)
KS = C([(380,.64),(560,.60),(740,.30),(850,.10),(960,0),(1850,0)], sy, PchipInterpolator)
CR = C([(380,0),(700,.02),(850,.14),(950,.165),(1200,.165),(1500,.11),(1700,.09),(1850,.09)], sy, PchipInterpolator)
G = C([(.60,.86),(.80,.802),(.873,.778),(.977,.712),(1.07,.647),(1.155,.590),(1.20,.555),(1.28,.49)])
DG = C([(380,-.09),(450,-.05),(600,-.025),(800,0),(1200,0),(1340,-.02),(1500,-.075),(1700,-.165),(1850,-.18)], sy)
RU = C([(400,.012),(1150,.012),(1330,.05),(1500,.14),(1850,.14)], sy, PchipInterpolator)
SD = C([(600,0),(700,.006),(900,.027),(1110,.052),(1180,.045),(1330,0)], sy, PchipInterpolator)                                              # depth of the door scoop

def side_x(y, z, scoop=True):
    x = X3(y) + SEC(z)
    if scoop:
        a = .757 - .045 * step(sy(640), sy(1115), y); b = .24 + .15 * step(sy(600), sy(1100), y)
        t = np.clip((z - b) / (a - b), 0, 1); x = x - SD(y) * 6.75 * t * t * (1 - t)
    for cy, R in ((-1.325, .385), (1.325, .402)): x = x + .005 * np.exp(-((np.hypot(y - cy, z - .328) - R) / .03) ** 2) * (z > .1)   # rolled arch lips
    return x
def f(p):
    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    x1, z1, x2, z2, t0 = X1(y), Z1(y), X2(y), Z2(y), T0(y)
    s2 = (z2 - z1) / (x2 - x1); L = x2 - x1; r = .012 + .038 * step(.25, .65, y); top = 0          # the crease at x1, averaged over +-r: crisp in front, soft on the haunches
    for k, wk in zip(np.linspace(-1, 1, 9), np.array([1, 3, 6, 8, 9, 8, 6, 3, 1]) / 45):
        q = np.abs(x + k * r); v = np.maximum(q - x1, 0)
        top = top + wk * np.where(q < x1, t0 + (z1 - t0) * np.clip(q / x1, 0, 1) ** 2.6, z1 + s2 * v - .35 * np.maximum(-s2, .12) * (v * v / L - v))
    ft = (z - top) / np.sqrt(1 + np.minimum(np.abs(s2), 1.2) ** 2 * step(-r, r, x - x1))
    fs = x - side_x(y, z)
    g = smax(ft, fs, .05)
    e = 1e-3; fy = sy(16) + (FP(x) + FS(z) - 17) * K; dx = (FP(np.minimum(x + e, 1)) - FP(np.minimum(x, 1 - e))) * K / e
    ff = (fy - y) / np.sqrt(1 + dx * dx); rs = RS(z); ry = (rs - np.maximum(rs - 1800, 0) * .7 * step(.55, .90, x) + RP(x) - 967) * K; dr = (RP(np.minimum(x + e, 1)) - RP(np.minimum(x, 1 - e))) * K / e
    fr = (y - ry) / np.sqrt(1 + dr * dr)
    yy = y - x * x * KS(y); fc = (z - P(yy) + CR(y) * x * x) / 1.12
    fg = (x - G(z) - DG(y)) / 1.15
    cab = smax(smax(fc, fg, .055), .62 - z, .01)
    g = smin(g, cab, RU(y))
    g = smax(g, ff, .035); g = smax(g, fr, .03)
    return smax(g, BOT(y) - z, .02)
def big(fn, p, n=400000): return np.concatenate([fn(p[i:i + n]) for i in range(0, len(p), n)])
def grad(p, e=1.5e-3):
    g = np.empty_like(p)
    for i in range(3): d = np.zeros(3); d[i] = e; g[:, i] = (f(p + d) - f(p - d)) / (2 * e)
    return g
def nrm(v): return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)
def project(p, it=5):
    x0 = np.abs(p[:, 0]) < 1e-6
    for _ in range(it):
        g = grad(p); s = f(p) / np.maximum((g * g).sum(1), .3); p = p - np.clip(s, -.01, .01)[:, None] * g; p[x0, 0] = 0
    return p

# ---------- mesh of the right half (surface nets)
H = next((float(a[2:]) for a in sys.argv if a.startswith('h=')), .0105)                      # h=.018 gives a quick draft
def nets(h=H):
    ax = [np.arange(-1.5 * h, 1.0, h), np.arange(-2.37, 2.15, h), np.arange(.095, 1.27, h)]; n = [len(a) for a in ax]
    F = np.empty(n, np.float32)
    for j in range(0, n[1], 24):
        q = np.stack(np.meshgrid(ax[0], ax[1][j:j + 24], ax[2], indexing='ij'), -1); F[:, j:j + 24] = f(q.reshape(-1, 3)).reshape(q.shape[:3])
    S = F < 0; m = [k - 1 for k in n]; cnt = np.zeros(m, np.float32); acc = np.zeros(m + [3], np.float32)
    for a in range(3):
        for o1 in (0, 1):
            for o2 in (0, 1):
                off = [0, 0, 0]; b, c = [k for k in range(3) if k != a]; off[b], off[c] = o1, o2
                s0 = tuple(slice(off[k], off[k] + m[k]) for k in range(3)); o = list(off); o[a] = 1; s1 = tuple(slice(o[k], o[k] + m[k]) for k in range(3))
                hit = S[s0] != S[s1]; t = F[s0][hit] / (F[s0][hit] - F[s1][hit]); cnt[hit] += 1
                w = np.tile(np.array(off, np.float32), (len(t), 1)); w[:, a] = t; acc[hit] += w
    on = cnt > 0; idx = np.full(m, -1, np.int64); idx[on] = np.arange(on.sum()); c = np.argwhere(on)
    V = (c + acc[on] / cnt[on][:, None]) * h + [ax[0][0], ax[1][0], ax[2][0]]
    Q = []
    for a in range(3):
        b, c = [k for k in range(3) if k != a]; s0 = [slice(1, m[k]) for k in range(3)]; s0[a] = slice(0, m[a]); s1 = list(s0); s1[a] = slice(1, m[a] + 1)
        A, B = S[tuple(s0)], S[tuple(s1)]; e = np.argwhere(A != B); base = np.array([s.start for s in s0]); e = e + base; ins = S[tuple(e.T)]
        def at(db, dc): q = e.copy(); q[:, b] -= db; q[:, c] -= dc; return idx[tuple(q.T)]
        q = np.stack([at(1, 1), at(0, 1), at(0, 0), at(1, 0)], 1); fl = ins if a != 1 else ~ins; q[~fl] = q[~fl][:, ::-1]; Q.append(q)
    Q = np.concatenate(Q); return V, np.concatenate([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]])
def clip(V, T, lab, g):                                                      # split every triangle along g=0
    g = np.where(np.abs(g) < 2e-5, 2e-5, g); s = g[T] > 0; k = s.sum(1); mix = (k == 1) | (k == 2)
    M = T[mix]; sm = s[mix]; lone = np.where(sm.sum(1) == 1, sm.argmax(1), (~sm).argmax(1)); r = np.arange(len(M))
    a, b, c = M[r, lone], M[r, (lone + 1) % 3], M[r, (lone + 2) % 3]
    E = np.sort(np.concatenate([np.stack([a, b], 1), np.stack([a, c], 1)]), 1); u, inv = np.unique(E, axis=0, return_inverse=True); inv = inv.ravel()
    t = (g[u[:, 0]] / (g[u[:, 0]] - g[u[:, 1]]))[:, None]; N = V[u[:, 0]] * (1 - t) + V[u[:, 1]] * t; ab, ac = inv[:len(a)] + len(V), inv[len(a):] + len(V)
    T2 = np.concatenate([T[~mix], np.stack([a, ab, ac], 1), np.stack([ab, b, c], 1), np.stack([ab, c, ac], 1)])
    l = lab[mix]; return np.concatenate([V, N]), T2, np.concatenate([lab[~mix], l, l, l])
def sdf(poly, q):                                                            # signed distance to a polygon, inside negative
    a = np.asarray(poly, float); b = np.roll(a, -1, 0); d = np.full(len(q), 1e9); ins = np.zeros(len(q), bool)
    for p0, p1 in zip(a, b):
        e = p1 - p0; w = q - p0; t = np.clip(w @ e / (e @ e + 1e-15), 0, 1); d = np.minimum(d, ((w - t[:, None] * e) ** 2).sum(1))
        with np.errstate(all='ignore'): ins ^= ((p0[1] > q[:, 1]) != (p1[1] > q[:, 1])) & (q[:, 0] < e[0] * (q[:, 1] - p0[1]) / e[1] + p0[0])
    return np.where(ins, -1, 1) * np.sqrt(d)
def rnd(poly, r=.012, n=4):                                                  # round the corners of a polygon
    a = np.asarray(poly, float); o = []
    for i in range(len(a)):
        p, q, s = a[i - 1], a[i], a[(i + 1) % len(a)]; k1, k2 = min(r, .45 * np.hypot(*(p - q))), min(r, .45 * np.hypot(*(s - q))); A, B = q + nrm(p - q) * k1, q + nrm(s - q) * k2
        o += [(1 - t) ** 2 * A + 2 * t * (1 - t) * q + t * t * B for t in np.linspace(0, 1, n)]
    return np.array(o)
def smooth(pts, n=60): a = np.array(pts, float); s = np.r_[0, np.cumsum(np.hypot(*np.diff(a, axis=0).T))]; return Akima1DInterpolator(s, a)(np.linspace(0, s[-1], n))
side = lambda pts: np.array([(sy(a), sz(b)) for a, b in pts])
front = lambda pts: np.array([((a - 839) * KF, (1062 - b) * KF) for a, b in pts])
rear = lambda pts: np.array([((a - 878) * KF, (1057 - b) * KF) for a, b in pts])
plan = lambda pts: np.array([(b, sy(a)) for a, b in pts])                     # (px, half width) -> x, y
def mirrored(p): p = np.asarray(p); return np.concatenate([p, (p * [-1, 1])[::-1]])
VIEW = {'side': lambda V: (V[:, 1:3], .35 - V[:, 0]), 'front': lambda V: (V[:, [0, 2]], V[:, 1] + 1.45), 'rear': lambda V: (V[:, [0, 2]], 1.45 - V[:, 1]), 'top': lambda V: (V[:, :2], .60 - V[:, 2])}
def field(poly, view, V): q, lim = VIEW[view](V); return np.maximum(big(lambda s: sdf(poly, s), q), lim)

GRILLE = rnd(mirrored(front([(839,600),(1125,602),(1192,668),(1145,850),(1128,864),(839,867)])[::-1]), .02)
FLAMP = rnd(front([(1187,595),(1500,543),(1511,556),(1508,641),(1352,657),(1325,650)]), .008)
FINT = rnd(front([(1300,664),(1509,652),(1498,760),(1478,838),(1262,854),(1290,700)]), .014)
LIP = mirrored(front([(839,893),(1335,893),(1398,940),(1398,1000),(839,1000)])[::-1])
RLAMP = rnd(rear([(1172,477),(1240,411),(1556,424),(1563,440),(1563,507),(1180,493)]), .008)
RMESH = rnd(rear([(1181,498),(1563,512),(1567,618),(1545,641),(1262,636),(1240,618)]), .014)
EXH = rnd(rear([(1318,763),(1482,765),(1502,780),(1540,828),(1350,832)]), .014)
DIFF = rnd(mirrored(rear([(878,722),(1225,722),(1275,732),(1305,756),(1412,940),(1412,1010),(878,1010)])[::-1]), .02)
DLO = np.concatenate([side(smooth([(600,186),(655,148),(710,114),(768,85),(830,69),(900,63),(975,63),(1060,71),(1164,91)])), side([(1141,170),(880,179)])])
UBLADE = rnd(side([(1171,93),(1240,106),(1304,123),(1322,140),(1340,163),(1332,167),(1147,170)]), .02)
BLADE = rnd(side([(1119,232),(1303,236),(1323,243),(1318,268),(1246,378),(1215,395),(1073,408),(1108,262)]), .03)
GAP = side([(1121,234),(1134,234),(1123,262),(1089,405),(1075,406),(1110,262)])                 # the air intake between door and blade
DOOR = np.concatenate([side([(601,438),(593,340),(590,222),(592,205),(603,190)]), DLO[2:58] + [0, .012], side([(1176,80),(1146,172),(1110,257),(1063,410),(1058,425),(850,432)])])
SCREEN = mirrored(np.concatenate([plan(smooth([(415,0),(421,.17),(438,.34),(466,.50),(511,.640),(553,.715)], 24)), plan([(590,.705),(640,.670),(700,.612),(758,.556),(768,.535)]), plan(smooth([(768,.535),(750,.36),(737,.18),(733,0)], 12))[1:]])[::-1])
LID = rnd(mirrored(plan([(1212,0),(1212,.50),(1602,.50),(1622,.34),(1634,0)])[::-1]), .02)
VENT = mirrored(plan([(1596,0),(1584,.34),(1570,.50),(1640,.50),(1662,.34),(1676,0)])[::-1])
BONNET = mirrored(plan(smooth([(-10,.33),(45,.375),(62,.425),(100,.51),(180,.585),(330,.672),(555,.757),(575,.755)], 40)))
BONNET = np.concatenate([BONNET[:40], plan([(700,.7),(700,-.7)]), BONNET[40:]])

V, T = nets(); print('NETS', len(V), len(T), flush=True)
lab = np.zeros(len(T), int); V, T, lab = clip(V, T, lab, V[:, 0].copy()); keep = V[T].mean(1)[:, 0] > 0; T, lab = T[keep], lab[keep]; V[np.abs(V[:, 0]) < 1e-4, 0] = 0
V = project(V)
NAMES = ['paint']; INFO = {}
def region(name, polys, view, w=None, lo=None, hi=None, only='paint'):       # label the triangles inside; w: a groove of that half width along the outline instead
    global V, T, lab
    for lev in ((0.,) if w is None and lo is None else (-w, w) if w else (lo, hi)):
        if lev is None: continue
        V, T, lab = clip(V, T, lab, field(polys, view, V) - lev)
    c = V[T].mean(1); d = field(polys, view, c); ins = d < 0 if w is None and lo is None else np.abs(d) < w if w else (d < hi) & (d > (lo if lo is not None else -9))
    if name not in NAMES: NAMES.append(name)
    ok = lab == NAMES.index(only) if only else np.ones(len(lab), bool); lab[ins & ok] = NAMES.index(name)
ARCH = [(-1.325, .328, .358), (1.325, .336, .374)]
for cy, cz, R in ARCH:
    g = lambda q: np.maximum(np.hypot(q[:, 1] - cy, q[:, 2] - cz) - R, .52 - q[:, 0]); V, T, lab = clip(V, T, lab, g(V)); k = g(V[T].mean(1)) > 0; T, lab = T[k], lab[k]
region('grille', GRILLE, 'front'); region('flamp', FLAMP, 'front'); region('fint', FINT, 'front'); region('lip', LIP, 'front')
region('rlamp', RLAMP, 'rear'); region('rmesh', RMESH, 'rear'); region('exh', EXH, 'rear'); region('diff', DIFF, 'rear')
region('glass', DLO, 'side', lo=None, hi=-.012); region('trim', DLO, 'side'); region('ublade', UBLADE, 'side'); region('gap', GAP, 'side'); region('blade', BLADE, 'side')
region('screen', SCREEN, 'top', lo=None, hi=-.014); region('trim', SCREEN, 'top'); region('vent', VENT, 'top'); region('lid', LID, 'top', lo=None, hi=-.02); region('trim', LID, 'top')
region('groove', DOOR, 'side', w=.0022); region('groove', BONNET, 'top', w=.002)
V[len(V) - 0:] = V[len(V) - 0:]; V = project(V, 3)
b = V[T].mean(1)[:, 2] < BOT(V[T].mean(1)[:, 1]) + .008; NAMES.append('floor'); lab[b & (lab == 0)] = len(NAMES) - 1

# ---------- output buffers: one mesh per material, normals always explicit
OUT = {}; GROUP = 'shell'
def add(mat, v, t, n=None, mirror=True, col='body'):
    v = np.asarray(v, float); t = np.asarray(t, int)
    if n is None: v = v[t].reshape(-1, 3); t = np.arange(len(v)).reshape(-1, 3); n = np.repeat(nrm(np.cross(v[1::3] - v[0::3], v[2::3] - v[0::3])), 3, 0)
    for s in (1, -1) if mirror else (1,): OUT.setdefault((col, GROUP if col == 'body' else col, mat), []).append((v * [s, 1, 1], t if s > 0 else t[:, ::-1], n * [s, 1, 1]))
def decimate(v, t, ratio):
    if ratio >= 1: return v, t
    me = bpy.data.meshes.new('d'); me.from_pydata(v.tolist(), [], t.tolist()); o = bpy.data.objects.new('d', me); bpy.context.scene.collection.objects.link(o); m = o.modifiers.new('d', 'DECIMATE'); m.ratio = ratio; m.use_collapse_triangulate = True
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); a = np.empty(len(e.vertices) * 3); e.vertices.foreach_get('co', a); q = np.empty(len(e.polygons) * 3, np.int32); e.loops.foreach_get('vertex_index', q)
    bpy.data.objects.remove(o); bpy.data.meshes.remove(me); return a.reshape(-1, 3), q.reshape(-1, 3).astype(int)
def piece(name, ratio):
    ratio = min(1, ratio * (H / .0105) ** 2)
    t = T[lab == NAMES.index(name)]; u, i = np.unique(t, return_inverse=True); v, t = decimate(V[u], i.reshape(-1, 3), ratio); v[np.abs(v[:, 0]) < 2e-4, 0] = 0; v = project(v, 2); n = nrm(grad(v)); n[v[:, 0] == 0, 0] = 0; return v, t, nrm(n)
def border(t): 
    e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]); s = np.sort(e, 1); _, i, c = np.unique(s, axis=0, return_index=True, return_counts=True); return e[i[c == 1]]
def walls(mat, v, t, v2):                                                   # from the rim of a hole down to its displaced floor, seen from inside the hole
    e = border(t); e = e[~((v[e[:, 0], 0] == 0) & (v[e[:, 1], 0] == 0))]; a, b = e[:, 0], e[:, 1]; q = np.stack([v[a], v[b], v2[b], v2[a]], 1).reshape(-1, 3); k = np.arange(len(e))[:, None] * 4
    add(mat, q, np.concatenate([k + [0, 1, 2], k + [0, 2, 3]]))
def inset(name, ratio, off, floor, wall='m_Black', cover=None):
    v, t, n = piece(name, ratio); v2 = v + (n * -off if np.isscalar(off) else np.asarray(off) if np.ndim(off) == 1 else off(v)); add(floor, v2, t, n); walls(wall, v, t, v2)
    if cover: add(cover, v - n * .001, t, n)
    return v, t, n
RATIO = .15
v, t, n = piece('paint', RATIO); add('m_Paint', v, t, n); v, t, n = piece('floor', .04); add('m_Black', v, t, n)
inset('groove', .07, .008, 'm_Black'); inset('trim', .1, .001, 'm_Trim', 'm_Trim'); inset('glass', .05, .004, 'm_Glass', 'm_Trim'); inset('screen', .05, .003, 'm_Glass', 'm_Trim'); inset('lid', .05, .014, 'm_Glass', 'm_Trim')
inset('ublade', .07, .002, 'm_Carbon'); inset('lip', .07, .012, 'm_Carbon', 'm_Carbon'); inset('vent', .1, .012, 'm_Black')
inset('grille', .05, [0, .045, 0], 'm_Black', 'm_Trim'); inset('fint', .1, [-.02, .05, 0], 'm_Black', 'm_Trim'); inset('rmesh', .1, [0, -.045, 0], 'm_Black', 'm_Trim'); inset('exh', .2, [0, -.09, 0], 'm_Black', 'm_Trim')
inset('diff', .07, [0, -.07, .0], 'm_Carbon', 'm_Carbon'); inset('flamp', .15, [-.02, .045, 0], 'm_Trim', 'm_Trim', 'm_Lens'); inset('rlamp', .15, [0, -.03, 0], 'm_Trim', 'm_Trim', 'm_Lens')
def blade_off(v):                                                            # the side blade stands proud of the scooped door at its front edge and meets the body at its rear
    t = step(sy(1080), sy(1320), v[:, 1] + (v[:, 2] - .5) * .1); o = np.zeros_like(v); o[:, 0] = side_x(v[:, 1], v[:, 2], False) + .020 * (1 - t) - .001 - v[:, 0]; return o
v, t, n = piece('blade', .1); v2 = v + blade_off(v); g = np.zeros_like(v); e = 2e-3
sx = lambda y, z: side_x(y, z, False) + .020 * (1 - step(sy(1080), sy(1320), y + (z - .5) * .1))
g[:, 0] = 1; g[:, 1] = -(sx(v[:, 1] + e, v[:, 2]) - sx(v[:, 1] - e, v[:, 2])) / (2 * e); g[:, 2] = -(sx(v[:, 1], v[:, 2] + e) - sx(v[:, 1], v[:, 2] - e)) / (2 * e); add('m_Trim', v2, t, nrm(g)); inset('gap', .3, [-.07, 0, 0], 'm_Black')
ed = border(t); a, b = ed[:, 0], ed[:, 1]; q = np.stack([v[a], v[b], v2[b], v2[a]], 1).reshape(-1, 3); k = np.arange(len(ed))[:, None] * 4; add('m_Black', q, np.concatenate([k + [0, 2, 1], k + [0, 3, 2]]))

# ---------- helpers for parts laid on the body
def hit(view, q):                                                            # first point of the body seen along a view
    q = np.asarray(q, float); a = {'front': 1, 'rear': 1, 'side': 0, 'top': 2}[view]; s0, d = {'front': (-2.5, 1), 'rear': (2.3, -1), 'side': (1.1, -1), 'top': (1.35, -1)}[view]
    o = [k for k in range(3) if k != a]; p = np.zeros((len(q), 3)); p[:, o] = q; ts = np.arange(0, 1.6, .012); lo = np.full(len(q), 1.6); done = np.zeros(len(q), bool)
    for t in ts:
        p[:, a] = s0 + d * t; h = (f(p) < 0) & ~done; lo[h] = t - .012; done |= h
        if done.all(): break
    hi = lo + .012
    for _ in range(12): m = (lo + hi) / 2; p[:, a] = s0 + d * m; i = f(p) < 0; hi = np.where(i, m, hi); lo = np.where(i, lo, m)
    p[:, a] = s0 + d * hi; return p
def bar(mat, view, pts, w, depth, h, seg=.03, mirror=True, closed=False):    # square bar following the body: w wide, from depth to depth+h below the surface
    a = np.asarray(pts, float); a = np.concatenate([a, a[:1]]) if closed else a; L = [a[:1]]
    for p, q in zip(a[:-1], a[1:]): k = max(1, int(np.ceil(np.hypot(*(q - p)) / seg))); L.append(p + (q - p) * (np.arange(1, k + 1) / k)[:, None])
    a = np.concatenate(L); d = np.gradient(a, axis=0)
    if closed: d[0] = d[-1] = a[1] - a[-2]
    m = nrm(np.stack([-d[:, 1], d[:, 0]], 1)) * w / 2; ax = {'front': [0, 1, 0], 'rear': [0, -1, 0], 'side': [-1, 0, 0], 'top': [0, 0, -1]}[view]; ax = np.array(ax, float)
    l, r = hit(view, a + m), hit(view, a - m); R = np.stack([l + ax * depth, r + ax * depth, r + ax * (depth + h), l + ax * (depth + h)], 1); tube(mat, R, mirror)
def tube(mat, R, mirror=True, caps=True, col='body', loop=False):            # R: rings x corners x 3, flat shaded, turned outward
    n, k = R.shape[:2]; v = R.reshape(-1, 3); T_ = []
    for i in range(n if loop else n - 1):
        for j in range(k): a, b, c, d = i * k + j, i * k + (j + 1) % k, ((i + 1) % n) * k + (j + 1) % k, ((i + 1) % n) * k + j; T_ += [(a, b, c), (a, c, d)]
    if caps and not loop:
        for j in range(1, k - 1): T_ += [(0, j + 1, j), ((n - 1) * k, (n - 1) * k + j, (n - 1) * k + j + 1)]
    T_ = np.array(T_); q = v[T_]; vol = np.einsum('ij,ij->i', q[:, 0] - v.mean(0), np.cross(q[:, 1] - v.mean(0), q[:, 2] - v.mean(0))).sum()
    add(mat, v, T_ if vol > 0 else T_[:, ::-1], None, mirror, col)
def honey(mat, view, poly, a, b, w, depth, h, half=False):                   # honeycomb: cells a wide, b high
    q = np.asarray(poly); lo, hi = q.min(0), q.max(0); E = set(); r = lambda p: (round(p[0], 4), round(p[1], 4))
    for i in range(-1, int((hi[1] - lo[1]) / (b * .75)) + 3):
        for j in range(int((lo[0] - hi[0]) / a) - 2 if half else -1, int((hi[0] - lo[0]) / a) + 3):
            c = np.array([(0 if half else lo[0]) + a * (j + .5 * (i % 2)), lo[1] + i * b * .75]); H = [c + d for d in np.array([(0, b / 2), (a / 2, b / 4), (a / 2, -b / 4), (0, -b / 2), (-a / 2, -b / 4), (-a / 2, b / 4)])]
            for k in range(6): E.add(tuple(sorted((r(H[k]), r(H[(k + 1) % 6])))))
    E = np.array(sorted(E)); d = sdf(q, E.reshape(-1, 2)).reshape(-1, 2) < .004; E = E[d.all(1)]
    if half: E = E[(E[:, :, 0] > -1e-6).all(1)]
    d = nrm(E[:, 1] - E[:, 0]); m = np.stack([-d[:, 1], d[:, 0]], 1) * w / 2; ax = np.array({'front': [0, 1., 0], 'rear': [0, -1., 0]}[view])
    P0, P1 = hit(view, E[:, 0]), hit(view, E[:, 1]); M = np.stack([m[:, 0], 0 * m[:, 0], m[:, 1]], 1); A = ax * depth; B = ax * (depth + h)
    q = np.stack([P0 + M + A, P1 + M + A, P1 - M + A, P0 - M + A, P0 + M + B, P1 + M + B, P1 - M + B, P0 - M + B], 1).reshape(-1, 3); k = np.arange(len(E))[:, None] * 8
    t = np.concatenate([k + x for x in ([0, 1, 2], [0, 2, 3], [0, 4, 5], [0, 5, 1], [2, 6, 7], [2, 7, 3])]); add(mat, q, t if view == 'front' else t[:, ::-1])
def box(mat, c, s, rot=0, mirror=True, taper=1., col='body'):
    x, y, z = np.array(s) / 2; R = np.array([[(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z)], [(-x * taper, -y * taper, z), (x * taper, -y * taper, z), (x * taper, y * taper, z), (-x * taper, y * taper, z)]]); a = math.radians(rot)
    tube(mat, R @ np.array([[1, 0, 0], [0, math.cos(a), math.sin(a)], [0, -math.sin(a), math.cos(a)]]) + c, mirror, True, col)
def blob(mat, c, s, e=3., n=14, m=10, mirror=True, shape=None):              # rounded box (superellipsoid)
    u, w = np.meshgrid(np.linspace(0, 2 * np.pi, n, endpoint=False), np.linspace(-np.pi / 2, np.pi / 2, m)); p = lambda a: np.sign(a) * np.abs(a) ** (2 / e)
    q = np.stack([p(np.cos(w)) * p(np.cos(u)), p(np.cos(w)) * p(np.sin(u)), p(np.sin(w))], -1).reshape(-1, 3); q = shape(q) if shape else q
    t = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n) for i in range(m - 1) for j in range(n)] + [(i * n + j, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(m - 1) for j in range(n)]
    v = q * np.array(s) / 2 + c; add(mat, *soft(v, np.array(t)), mirror)
def soft(v, t):                                                              # weld and average normals
    k, i = np.unique(np.round(v, 5), axis=0, return_inverse=True); t = i.ravel()[t]; t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]; fn = np.cross(k[t[:, 1]] - k[t[:, 0]], k[t[:, 2]] - k[t[:, 0]]); n = np.zeros_like(k)
    for j in range(3): np.add.at(n, t[:, j], fn)
    return k, t, nrm(n)
def lathe(mat, prof, n=48, col='wheel', sharp=False):                        # profile (x, r) turned about X
    a = np.linspace(0, 2 * np.pi, n, endpoint=False); p = np.array(prof, float); v = np.stack([np.repeat(p[:, :1], n, 1), p[:, 1:] * np.cos(a), p[:, 1:] * np.sin(a)], -1).reshape(-1, 3)
    t = np.array([(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n) for i in range(len(p) - 1) for j in range(n)] + [(i * n + j, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(p) - 1) for j in range(n)]); add(mat, *((v, t, None) if sharp else soft(v, t)), False, col)

# ---------- wheel wells
GROUP = 'well'
for cy, cz, R in ARCH:
    a = np.radians(np.linspace(-34, 214, 44)); y, z = cy + R * np.cos(a), cz + R * np.sin(a); o = np.maximum(side_x(y, z), .6) - .002; n = len(a)
    v = np.concatenate([np.stack([o, y, z], 1), np.stack([0 * o + .52, y, z], 1), [[.52, cy, cz]]]); add('m_Black', v, np.array([(i, i + n, i + 1) for i in range(n - 1)] + [(i + 1, i + n, i + n + 1) for i in range(n - 1)] + [(i + n, 2 * n, i + n + 1) for i in range(n - 1)])[:, ::-1])
# ---------- face
GROUP = 'face'
honey('m_Trim', 'front', GRILLE, .0500, .0345, .0036, .012, .012, True)
bar('m_Metal', 'front', GRILLE, .004, -.003, .012, closed=True, mirror=False)
honey('m_Trim', 'front', FINT, .034, .026, .003, .022, .010)
for a, b in (((1388,662), (1360,846)), ((1500,660), (1470,840))): bar('m_Trim', 'front', front([a, b]), .013, .002, .035)
F_ = lambda *p: front(p)
bar('m_Headlight', 'front', F_((1498,556), (1496,628), (1354,644), (1206,599)), .0075, .008, .010); bar('m_Headlight', 'front', F_((1392,572), (1378,622)), .007, .010, .010)
bar('m_Metal', 'front', F_((1206,594), (1488,551)), .004, .008, .008)
for x in (1452, 1424, 1345, 1312, 1280): bar('m_Metal', 'front', F_((x, 583 + (1452 - x) * .05), (x - 4, 618 + (1452 - x) * .03)), .021 if x > 1400 else .019, .024, .01); bar('m_Headlight', 'front', F_((x - 1, 592 + (1452 - x) * .05), (x - 3, 608 + (1452 - x) * .03)), .010, .022, .004)
# ---------- tail
GROUP = 'tail'
R_ = lambda *p: rear(p)
bar('m_Brakelight', 'rear', R_((1258,424), (1548,437), (1550,484), (1194,472), (1240,428)), .007, .005, .010)
for x in (1300, 1366, 1432): bar('m_Brakelight', 'rear', R_((x + 14, 436), (x - 8, 468)), .006, .008, .010); bar('m_Brakelight', 'rear', R_((x - 46, 455), (x - 14, 456)), .017, .020, .006)
bar('m_Signal', 'rear', R_((1492,456), (1532,458)), .012, .012, .006)
honey('m_Trim', 'rear', RMESH, .036, .027, .003, .020, .010)
for a, b in (((1452,512), (1430,634)), ((1535,516), (1522,634))): bar('m_Trim', 'rear', R_(a, b), .012, .002, .035)
bar('m_Trim', 'rear', EXH, .007, -.003, .02, closed=True); bar('m_Trim', 'rear', R_((1428,770), (1444,826)), .008, .012, .05)
honey('m_Trim', 'rear', R_((878,750), (1170,750), (1172,784), (878,788)), .026, .019, .003, .048, .010)
bar('m_Trim', 'rear', R_((878,744), (1180,744)), .008, .035, .03); bar('m_Trim', 'rear', R_((878,794), (1180,794)), .010, .03, .035)
for x in (1005, 1130): bar('m_Trim', 'rear', R_((x, 800), (x, 925)), .009, .004, .065)
bar('m_Trim', 'rear', R_((1182,748), (1184,860), (1212,930)), .012, .0, .07)
x = np.linspace(-.26, .26, 9); lo, hi = hit('rear', np.stack([x, 0 * x + .560], 1)), hit('rear', np.stack([x, 0 * x + .670], 1)); y = np.maximum(lo[:, 1], hi[:, 1]) + .004
R = np.stack([np.stack([x, y - d, 0 * x + z], 1) for z, d in ((.560, 0), (.670, 0), (.670, .012), (.560, .012))], 1); tube('m_Plate', R, False)
GROUP = 'deck'
# ---------- deck: slats over the engine, wing of the "plus"
for px in range(1598, 1662, 11): bar('m_Trim', 'top', plan([(px + 12, 0), (px, .30), (px - 18, .50)]), .009, .001, .008)
s = np.linspace(-1, 1, 25); R = []
for u in s:
    x, d = .80 * u, abs(u); y0 = 1.655 + .055 * u * u; y1 = 1.965 - .13 * abs(u) ** 2.2; z0 = .897 - .050 * step(.72, 1, d); z1 = .944 - .062 * step(.72, 1, d); c = y1 - y0
    R.append([(x, y0, z0), (x, y0 + .25 * c, z0 + .028 - .004), (x, y1, z1), (x, y1, z1 - .010), (x, y0 + .4 * c, z0 - .001)])
tube('m_Carbon', np.array(R), False); box('m_Carbon', (.50, 1.80, .882), (.012, .13, .075), -12)
# ---------- mirrors, handles, sills
GROUP = 'side'
def mir(q): q = q.copy(); q[:, 1] = np.where(q[:, 1] > 0, q[:, 1] * .55, q[:, 1] * (1 - .30 * np.maximum(q[:, 0], 0))); q[:, 2] *= 1 - .22 * np.maximum(q[:, 0], 0) - .1 * (q[:, 2] > 0) * q[:, 0]; return q
MC = np.array([.910, sy(700), .895]); blob('m_Carbon', MC, (.215, .17, .118), 3.2, 20, 12, shape=mir)
box('m_Trim', MC + [-.005, .049, -.004], (.165, .006, .085)); tube('m_Trim', np.array([[(.775, sy(672), .858), (.775, sy(712), .858), (.775, sy(712), .874), (.775, sy(672), .874)], [(.855, sy(680), .872), (.855, sy(712), .872), (.855, sy(712), .892), (.855, sy(680), .892)]]))
bar('m_Black', 'side', side([(1012,236), (1093,242)]), .034, -.0005, .004); bar('m_Paint', 'side', side([(1014,234), (1062,238)]), .016, -.010, .016)
bar('m_Trim', 'side', side([(1086,83), (1067,171)]), .030, -.001, .008); bar('m_Black', 'side', side([(590,447), (1345,424)]), .004, -.0006, .006)
bar('m_Black', 'side', side([(218,293), (322,288)]), .003, -.0006, .005); bar('m_Black', 'side', side([(521,283), (588,283)]), .003, -.0006, .005); bar('m_Black', 'side', side([(1608,271), (1692,262)]), .003, -.0006, .005)
bar('m_Black', 'top', plan([(1690, 0), (1688, .30), (1678, .488), (1640, .500)]), .003, -.0006, .005)
# ---------- cabin seen through the glass
GROUP = 'interior'
tr = lambda y0, y1, x, z0, z1: tube('m_Black', np.array([[(-x, y0, z0), (x, y0, z0), (x, y1, z0), (-x, y1, z0)], [(-x, y0, z1), (x, y0, z1), (x, y1, z1), (-x, y1, z1)]]), False)
tr(-1.0, .50, .70, .15, .30); tr(.42, .52, .55, .30, 1.10); blob('m_Black', (0, -.80, .72), (1.36, .50, .24), 4, 24, 8, False)
blob('m_Accent', (.36, .02, .36), (.48, .56, .22), 4); blob('m_Accent', (.36, .28, .66), (.46, .17, .66), 4, shape=lambda q: q @ np.array([[1, 0, 0], [0, 1, 0], [0, 1.1, 1]])); blob('m_Accent', (.36, .40, 1.00), (.27, .10, .19), 3.5)
box('m_Black', (0, -.15, .42), (.22, 1.0, .24), mirror=False); a = np.linspace(0, 2 * np.pi, 24, endpoint=False); c = np.linspace(0, 2 * np.pi, 6, endpoint=False)
tube('m_Black', np.array([[(.36 + (.175 + .014 * math.cos(d)) * math.cos(b), -.47 + .014 * math.sin(d) + .35 * .175 * math.sin(b), .77 + (.175 + .014 * math.cos(d)) * math.sin(b) * .93) for d in c] for b in a]), False, loop=True)
add('m_Black', [(-.74, -1.0, .80), (.74, -1.0, .80), (.70, .50, .80), (-.70, .50, .80), (-.74, -1.0, .2), (.74, -1.0, .2), (.70, .50, .2), (-.70, .50, .2)], [(1, 6, 5), (1, 2, 6), (0, 4, 7), (0, 7, 3)], mirror=False)
t = lab == 0; q = V[T].mean(1); t &= (q[:, 2] > .90) & (q[:, 1] < .60); u, i = np.unique(T[t], return_inverse=True); v, t = decimate(V[u], i.reshape(-1, 3), .06); n = nrm(grad(v)); add('m_Black', v - n * .014, t[:, ::-1], -n)
add('m_Black', [(-.47, .60, .93), (.47, .60, .93), (.47, 1.55, .80), (-.47, 1.55, .80)], [(0, 1, 2), (0, 2, 3)], mirror=False); blob('m_Trim', (0, 1.02, .90), (.40, .62, .14), 5, 16, 8, False)
for sx_ in (.14,): blob('m_Metal', (sx_, 1.0, .955), (.14, .52, .06), 5, 12, 6)
# ---------- wheel: 245/30 R20, ten Y spokes
r0, w0 = .328, .245; h = w0 / 2; lathe('m_Tyre', [(-h + .012, .258), (-h - .002, .285), (-h + .006, .312), (-h + .024, r0 - .003), (-h + .03, r0 - .0012)], 64); lathe('m_Tyre', [(h - .03, r0 - .0012), (h - .024, r0 - .003), (h - .006, .312), (h + .002, .285), (h - .012, .258)], 64)
tread = []
for x in np.linspace(-h + .03, h - .03, 5): tread += [(x - .004, r0), (x - .004, r0 - .006), (x + .004, r0 - .006), (x + .004, r0)] if abs(x) < h - .031 else [(x, r0 - .0012)]
lathe('m_Tread', tread, 64, sharp=False)
lathe('m_RimEdge', [(h - .012, .259), (h - .006, .2585), (h - .005, .2555), (h - .012, .247)], 64); lathe('m_Rim', [(h - .012, .247), (h - .03, .238), (h - .10, .228), (-h + .012, .232), (-h + .010, .258)], 64)
def spoke(p0, p1, w_0, w_1, x0, x1, d=.022, mat='m_Rim'):
    p0, p1 = np.array(p0), np.array(p1); m = nrm(np.array([-(p1 - p0)[1], (p1 - p0)[0]])); R = []
    for p, w, x in ((p0, w_0, x0), (p1, w_1, x1)): R.append([(x - d, *(p + m * w * .62)), (x - .005, *(p + m * w * .5)), (x, *(p + m * w * .30)), (x, *(p - m * w * .30)), (x - .005, *(p - m * w * .5)), (x - d, *(p - m * w * .62))])
    tube(mat, np.array(R), False, True, 'wheel')
P2 = lambda r, a: (r * math.cos(a), r * math.sin(a))
for k in range(5):
    for s_ in (1, -1):
        c0 = math.radians(90 + 72 * k); a0, a1 = c0 + s_ * .33, c0 + s_ * .30
        spoke(P2(.050, a0), P2(.150, a1), .030, .021, h - .034, h - .024); spoke(P2(.144, a1), P2(.250, a1 - s_ * .17), .017, .013, h - .0245, h - .010); spoke(P2(.144, a1), P2(.250, a1 + s_ * .17), .017, .013, h - .0245, h - .010)
lathe('m_Rim', [(h - .075, .076), (h - .036, .074), (h - .030, .062), (h - .030, .036), (h - .022, .033), (h - .021, .0001)], 30)
for k in range(5): a = math.radians(54 + 72 * k); o_ = np.linspace(0, 2 * np.pi, 6, endpoint=False); tube('m_Black', np.array([[(x, .056 * math.cos(a) + .009 * math.cos(b), .056 * math.sin(a) + .009 * math.sin(b)) for b in o_] for x in (h - .036, h - .026)]), False, True, 'wheel')
lathe('m_Disc', [(-.004, .085), (.030, .085), (.030, .188), (-.004, .188), (-.004, .085)], 48, sharp=True); lathe('m_Black', [(-.02, .001), (-.02, .088), (.036, .086), (.036, .070)], 24)
def cal(q): a = q[:, 2] * .62; r = .150 + q[:, 1] * .042; return np.stack([q[:, 0], r * np.cos(a), r * np.sin(a)], 1)
u, w = np.meshgrid(np.linspace(0, 2 * np.pi, 12, endpoint=False), np.linspace(-np.pi / 2, np.pi / 2, 14)); sp = lambda a: np.sign(a) * np.abs(a) ** .5; q = cal(np.stack([sp(np.cos(w)) * sp(np.cos(u)), sp(np.cos(w)) * sp(np.sin(u)), sp(np.sin(w))], -1).reshape(-1, 3)); q[:, 0] = q[:, 0] * .046 + .014
t = [(i * 12 + j, i * 12 + (j + 1) % 12, (i + 1) * 12 + (j + 1) % 12) for i in range(13) for j in range(12)] + [(i * 12 + j, (i + 1) * 12 + (j + 1) % 12, (i + 1) * 12 + j) for i in range(13) for j in range(12)]; add('m_Caliper', *soft(q, np.array(t)), False, 'caliper')

# ---------- write the blend
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
tris = {}
for (col, grp, mat), L in OUT.items():
    if col not in bpy.data.collections: bpy.context.scene.collection.children.link(bpy.data.collections.new(col))
    b = np.cumsum([0] + [len(x[0]) for x in L[:-1]]); v = np.concatenate([x[0] for x in L]); t = np.concatenate([x[1] + k for x, k in zip(L, b)]); n = np.concatenate([x[2] for x in L])
    ok = np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1) > 1e-10; t = t[ok]; assert np.isfinite(v).all() and np.isfinite(n).all(), mat
    me = bpy.data.meshes.new(f'{grp}_{mat[2:]}'); me.from_pydata(v.tolist(), [], t.tolist()); me.polygons.foreach_set('use_smooth', np.ones(len(t), bool)); me.normals_split_custom_set_from_vertices(nrm(n).tolist())
    me.materials.append(bpy.data.materials.get(mat) or bpy.data.materials.new(mat)); bpy.data.collections[col].objects.link(bpy.data.objects.new(me.name, me)); tris[col] = tris.get(col, 0) + len(t); print('PART', col, grp, mat, len(t))
print('TRIANGLES', tris)
def lamp(a, b): p = hit('rear', R_(a, b)); return [round(float(x), 4) for x in (p[0, 0], p[1, 0], (p[0, 2] + p[1, 2]) / 2, max(p[0, 1], p[1, 1]) + .002, .012)]
l1, l2 = lamp((1196,484), (1552,484)), lamp((1250,440), (1548,446)); mm = lambda l: [-l[1], -l[0]] + l[2:]; e = hit('rear', R_((1428, 798)))[0]
json.dump({'name': 'Audi R8 V10 plus', 'length': 4.426, 'width': 1.940, 'height': 1.240, 'wheelbase': 2.650, 'front': {'x': .819, 'r': .328, 'w': .245}, 'rear': {'x': .800, 'r': .336, 'w': .305}, 'lamps': [l1, mm(l1), l2, mm(l2)], 'exhaust': [[round(float(s * e[0]), 4), round(float(e[1]), 4), round(float(e[2]), 4)] for s in (1, -1)]}, open('spec.json', 'w'), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('car.blend'), compress=True)
assert tris['body'] <= 90000 and tris['wheel'] <= 8000 and tris['caliper'] <= 1000, 'over the triangle budget'
