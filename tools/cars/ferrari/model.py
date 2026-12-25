# 488 GTB. shared/bl model.py -> car.blend + spec.json
# The outer skin is one smooth implicit surface built from guide lines read off the blueprint; panels, glass, lamps
# and grilles are cut out of it along traced lines, so every panel keeps the normals of the uncut skin.
import bpy, json, math, os
import numpy as np
from scipy.interpolate import RBFInterpolator, RectBivariateSpline, PchipInterpolator
P = lambda *p: PchipInterpolator(*zip(*p), extrapolate=True)
A = np.array

# ---------------------------------------------------------------- guide surfaces (x = |x|)
def sheet(rows, xs, ys, smooth=1e-5):
    pts = A([(s * x, y, z) for y, r in rows for x, z in r for s in ((1, -1) if x else (1,))], float)
    f = RBFInterpolator(pts[:, :2] * (1, .6), pts[:, 2], kernel='thin_plate_spline', smoothing=smooth)
    g = np.stack(np.meshgrid(xs, ys, indexing='ij'), -1).reshape(-1, 2)
    return RectBivariateSpline(xs, ys, f(g * (1, .6)).reshape(len(xs), len(ys)))
XS, YS = np.linspace(-.1, 1.15, 64), np.linspace(-2.6, 2.3, 197)
top_ = sheet([
    (-2.55, [(0, .43), (.3, .42), (.55, .39), (.7, .345), (.79, .30), (.86, .27), (.95, .22)]),
    (-2.44, [(0, .48), (.3, .47), (.55, .44), (.7, .395), (.79, .35), (.86, .31), (.95, .26)]),
    (-2.3, [(0, .55), (.3, .541), (.55, .505), (.7, .46), (.79, .42), (.86, .38), (.95, .33)]),
    (-2.2, [(0, .595), (.3, .588), (.57, .56), (.7, .515), (.79, .475), (.86, .435), (.95, .38)]),
    (-2.0, [(0, .667), (.3, .665), (.55, .657), (.7, .638), (.79, .608), (.86, .57), (.95, .51)]),
    (-1.88, [(0, .705), (.3, .705), (.55, .704), (.7, .702), (.79, .682), (.86, .645), (.95, .585)]),
    (-1.75, [(0, .738), (.3, .738), (.55, .744), (.7, .75), (.79, .745), (.86, .72), (.95, .665)]),
    (-1.6, [(0, .764), (.3, .766), (.55, .776), (.7, .784), (.79, .785), (.86, .775), (.95, .728)]),
    (-1.35, [(0, .79), (.3, .792), (.55, .802), (.7, .811), (.79, .816), (.86, .813), (.95, .775), (1.1, .68)]),
    (-1.1, [(0, .79), (.3, .79), (.55, .793), (.7, .797), (.79, .80), (.86, .792), (.95, .752), (1.1, .66)]),
    (-.9, [(0, .74), (.4, .75), (.7, .775), (.79, .778), (.86, .768), (.95, .728), (1.1, .64)]),
    (-.5, [(0, .72), (.4, .74), (.7, .772), (.79, .777), (.86, .758), (.95, .705), (1.1, .61)]),
    (0, [(0, .74), (.4, .78), (.7, .825), (.77, .83), (.86, .80), (.95, .735), (1.1, .63)]),
    (.3, [(0, .78), (.4, .83), (.65, .885), (.73, .885), (.86, .848), (.95, .785), (1.1, .68)]),
    (.6, [(0, .83), (.4, .89), (.6, .94), (.66, .938), (.79, .920), (.86, .906), (.95, .866), (1.1, .77)]),
    (.9, [(0, .87), (.3, .92), (.55, .978), (.7, .948), (.79, .932), (.86, .925), (.95, .893), (1.1, .81)]),
    (1.2, [(0, .88), (.3, .915), (.49, .958), (.7, .941), (.79, .935), (.88, .935), (.95, .912), (1.1, .83)]),
    (1.45, [(0, .885), (.3, .905), (.42, .925), (.7, .929), (.79, .93), (.88, .930), (.95, .903), (1.1, .82)]),
    (1.7, [(0, .902), (.3, .903), (.55, .905), (.7, .908), (.79, .908), (.88, .895), (.95, .86), (1.1, .78)]),
    (1.88, [(0, .912), (.3, .911), (.55, .905), (.7, .897), (.79, .89), (.88, .87), (.95, .84), (1.1, .76)]),
    (2.02, [(0, .934), (.3, .932), (.55, .918), (.7, .90), (.79, .888), (.88, .865), (.95, .83), (1.1, .75)]),
    (2.2, [(0, .965), (.3, .963), (.55, .94), (.7, .91), (.79, .89), (.95, .82), (1.1, .74)])], XS, YS)
zc = P((-1.6, .63), (-1.39, .735), (-1.2, .826), (-1, .924), (-.8, 1.017), (-.6, 1.098), (-.4, 1.160), (-.2, 1.20), (-.02, 1.213), (.2, 1.203), (.4, 1.176), (.57, 1.142),
       (.8, 1.087), (1, 1.036), (1.2, .985), (1.4, .938), (1.6, .90), (1.8, .872), (2.2, .80))
def cab(y, *r): z = float(zc(y)); return (y, [(0, z)] + [(x, z - d) for x, d in r])
roof_ = sheet([
    cab(-1.6, (.3, .014), (.5, .06), (.65, .13), (.8, .23)), cab(-1.39, (.3, .014), (.5, .06), (.65, .13), (.8, .22)), cab(-1.2, (.3, .013), (.5, .058), (.65, .12), (.8, .2)),
    cab(-1, (.3, .012), (.5, .052), (.65, .11), (.75, .165)), cab(-.8, (.3, .011), (.5, .048), (.65, .10), (.75, .15)), cab(-.6, (.3, .01), (.5, .042), (.62, .083), (.72, .13)),
    cab(-.4, (.3, .009), (.5, .030), (.6, .058), (.7, .115)), cab(-.2, (.3, .008), (.5, .024), (.58, .042), (.7, .10)), cab(0, (.3, .008), (.5, .022), (.58, .040), (.7, .10)),
    cab(.3, (.3, .008), (.5, .023), (.58, .043), (.7, .10)), cab(.57, (.3, .008), (.5, .033), (.58, .06), (.7, .11)), cab(.8, (.3, .008), (.5, .036), (.57, .06), (.7, .11)),
    cab(1, (.3, .008), (.5, .036), (.6, .065)), cab(1.2, (.3, .008), (.46, .03), (.6, .06)), cab(1.4, (.3, .008), (.42, .026), (.6, .06)), cab(1.8, (.3, .008), (.45, .03), (.6, .06)), cab(2.2, (.3, .008), (.6, .05))], XS, YS)
plan = P((-2.6, .66), (-2.4, .735), (-2.3, .775), (-2.2, .808), (-2.1, .838), (-2, .868), (-1.9, .899), (-1.8, .932), (-1.7, .957), (-1.6, .968), (-1.33, .971), (-1.1, .966), (-.9, .959), (-.7, .957),
         (-.4, .964), (0, .972), (.4, .977), (.8, .975), (1.2, .97), (1.5, .966), (1.65, .957), (1.8, .935), (1.9, .912), (2.05, .86), (2.3, .74))
tuckF = P((.05, .06), (.12, .04), (.2, .022), (.3, .010), (.45, .001), (.58, 0), (.7, .004), (.8, .02), (.95, .06), (1.3, .2))
tuckM = P((.05, .07), (.12, .055), (.2, .036), (.3, .02), (.45, .006), (.6, 0), (.7, .004), (.8, .02), (.95, .06), (1.3, .2))
tuckR = P((.05, .14), (.12, .115), (.2, .09), (.3, .055), (.4, .03), (.5, .012), (.62, 0), (.7, .002), (.8, .014), (.95, .05), (1.3, .2))
def sstep(t): t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)
def xside(y, z):
    a, b = sstep((y + 1.15) / .5), sstep((y - .75) / .9)
    return plan(y) - (tuckF(z) * (1 - a) + tuckM(z) * a * (1 - b) + tuckR(z) * b)
nosez = P((.05, -2.38), (.12, -2.42), (.165, -2.455), (.20, -2.472), (.23, -2.468), (.27, -2.452), (.33, -2.45), (.38, -2.458), (.43, -2.474), (.47, -2.468), (.55, -2.44), (.8, -2.33), (1.3, -2))
nosex = P((0, 0), (.2, .013), (.4, .062), (.5, .10), (.6, .155), (.7, .235), (.8, .35), (.9, .50), (1.15, 1.0))
tailz = P((.05, 1.90), (.12, 1.97), (.2, 2.03), (.3, 2.07), (.4, 2.085), (.5, 2.078), (.6, 2.055), (.7, 2.035), (.8, 2.012), (.87, 2.006), (.93, 2.02), (1.3, 2.05))
tailx = P((0, 0), (.2, .008), (.4, .032), (.6, .082), (.7, .125), (.8, .185), (.9, .285), (1.15, .75))
belt = P((-1.2, .80), (-.9, .793), (-.5, .79), (0, .772), (.3, .733), (.6, .66), (.8, .605), (1, .552), (1.2, .492), (1.5, .415), (1.8, .35), (2.2, .27)); beltz = P((-1.2, .77), (-.9, .77), (-.5, .777), (-.2, .802), (0, .83), (.3, .885), (.55, .932), (.8, .966), (1, .972), (1.2, .955), (1.5, .925), (2.2, .9))
lean = P((-1.2, .5), (-.8, .52), (-.5, .57), (0, .63), (.6, .64), (1.2, .6), (2.2, .6))
# scallop that starts at the door and ends in the side intake
su = P((-.6, .70), (-.3, .725), (0, .765), (.35, .832), (.6, .868), (.92, .880), (1.2, .885)); sl = P((-.6, .60), (.2, .60), (.45, .60), (.57, .635), (.75, .765), (.92, .872), (1.0, .93), (1.3, 1.1)); sd = P((-.6, 0), (-.35, 0), (0, .016), (.3, .045), (.55, .085), (.75, .112), (.92, .12), (1.3, .12)); sw = P((-.6, .16), (.1, .15), (.4, .16), (.56, .13), (.68, .03), (.8, .02), (1.3, .02))
def scallop(y, z): return sd(y) * sstep((su(y) - z) / .14) * sstep((z - sl(y)) / sw(y))
def rnd(a, b, r): return np.minimum(np.maximum(a, b), -r) + np.hypot(np.maximum(a + r, 0), np.maximum(b + r, 0))   # rounded intersection
def floor(x, y):
    zb = P((-2.6, .20), (-2.44, .198), (-2.25, .182), (-2.07, .142), (-1.71, .15), (-.96, .118), (1, .097), (1.6, .137), (1.93, .137), (2.02, .175), (2.1, .22), (2.3, .3))(y)
    return zb + np.maximum(.152 - zb, 0) * (1 - sstep((np.abs(x) - .60) / .06))
def field(p):
    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    xx = np.minimum(x, 1.1)
    def h(s): return (z - s.ev(xx, y)) / np.sqrt(1 + s.ev(xx, y, dx=1) ** 2 + s.ev(xx, y, dy=1) ** 2)
    e = .004
    side = (x - xside(y, z)) / np.sqrt(1 + ((xside(y + e, z) - xside(y - e, z)) / 2 / e) ** 2)
    side = side + scallop(y, z)
    fr = (nosez(z) + nosex(x) - y) / np.sqrt(1 + ((nosex(x + e) - nosex(x - e)) / 2 / e) ** 2)
    re = (y - tailz(z) + tailx(x)) / np.sqrt(1 + ((tailx(x + e) - tailx(x - e)) / 2 / e) ** 2)
    low = sstep((z - .2) / .25)
    ends = rnd(side, fr, .03 + .11 * low); ends = rnd(ends, re, .03 + .07 * low)
    t = h(top_); rt = .055 - .03 * sstep((y - 1.75) / .2) * sstep((.75 - x) / .15)
    lower = rnd(t, ends, rt)
    cs = (x - belt(y) + lean(y) * (z - beltz(y)) + .25 * np.clip(z - beltz(y), 0, 1) * np.clip(z - beltz(y) - .3, -1, 0) * -.35) / np.sqrt(1 + lean(y) ** 2)
    c = rnd(h(roof_), cs, .036); c = np.maximum(c, np.maximum(-y - 1.45, y - 1.86)); c = np.maximum(c, .6 - z)
    r = .006 + .03 * sstep((y - .75) / .5)
    body = -rnd(-lower, -c, r)
    return rnd(body, floor(x, y) - z, .016)
def grad(p, e=.0012):
    return np.stack([(field(p + d) - field(p - d)) / 2 / e for d in np.eye(3) * e], 1)
def unit(v): return v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-12)

# ---------------------------------------------------------------- skin: surface nets on x>=0, projected onto the field
def nets(h):
    lo = A([-h / 2, -2.53, .05]); n = np.ceil((A([1.06, 2.16, 1.26]) - lo) / h).astype(int) + 1
    ax = [lo[i] + h * np.arange(n[i]) for i in range(3)]; f = np.empty(n)
    yz = np.stack(np.meshgrid(ax[1], ax[2], indexing='ij'), -1).reshape(-1, 2)
    for i, x in enumerate(ax[0]): f[i] = field(np.column_stack([np.full(len(yz), x), yz])).reshape(n[1:])
    inn = f < 0; co = [f[i:n[0] - 1 + i, j:n[1] - 1 + j, k:n[2] - 1 + k] for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    cs = np.stack(co, -1); s = (cs < 0).sum(-1); act = (s > 0) & (s < 8); ids = -np.ones(act.shape, int); ids[act] = np.arange(act.sum()); cell = np.argwhere(act); c = cs[act]
    off = A([(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)], float); acc, cnt = np.zeros((len(c), 3)), np.zeros((len(c), 1))
    for a in range(8):
        for b in range(a + 1, 8):
            if np.abs(off[a] - off[b]).sum() != 1: continue
            m = (c[:, a] < 0) != (c[:, b] < 0); t = c[m, a] / (c[m, a] - c[m, b]); acc[m] += off[a] + t[:, None] * (off[b] - off[a]); cnt[m] += 1
    V = lo + h * (cell + acc / cnt); Q = []
    for d in range(3):
        u, v = (d + 1) % 3, (d + 2) % 3; sl0 = [slice(None)] * 3; sl1 = [slice(None)] * 3; sl0[d] = slice(0, -1); sl1[d] = slice(1, None)
        a, b = inn[tuple(sl0)], inn[tuple(sl1)]; E = np.argwhere(a != b); E = E[(E[:, u] > 0) & (E[:, v] > 0) & (E[:, u] < n[u] - 1) & (E[:, v] < n[v] - 1)]
        up = a[tuple(E.T)]; eu, ev = np.eye(3, dtype=int)[u], np.eye(3, dtype=int)[v]
        q = np.stack([ids[tuple((E - eu - ev).T)], ids[tuple((E - ev).T)], ids[tuple(E.T)], ids[tuple((E - eu).T)]], 1); q[~up] = q[~up][:, ::-1]; Q.append(q)
    Q = np.concatenate(Q); on = cell[:, 0] == 0; Q = Q[~(on[Q].all(1))]
    for _ in range(4):
        d = field(V)[:, None]; g = grad(V); st = np.clip(d / np.maximum((g * g).sum(1, keepdims=True), .3), -h / 3, h / 3) * g; V = V - st; V[on, 0] = 0
    return V, np.concatenate([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]])

# ---------------------------------------------------------------- cutting
def spline(pts, closed, n=10):                       # Catmull-Rom through points; a point given twice stays a corner
    p = A(pts, float); out = []; m = len(p)
    for i in range(m if closed else m - 1):
        a, b = p[i], p[(i + 1) % m]
        if np.allclose(a, b): continue
        o = p[i - 1] if (closed or i) else a; c = p[(i + 2) % m] if (closed or i + 2 < m) else b
        t = np.linspace(0, 1, n, endpoint=False)[:, None]; ta, tb = (b - o) / 2, (c - a) / 2
        if np.allclose(o, a): ta = (b - a)
        if np.allclose(c, b): tb = (b - a)
        out.append((2 * t**3 - 3 * t**2 + 1) * a + (t**3 - 2 * t**2 + t) * ta + (-2 * t**3 + 3 * t**2) * b + (t**3 - t**2) * tb)
    if not closed: out.append(p[-1:])
    return np.concatenate(out)
def dist(p2, line, closed):                          # distance to a polyline; signed (inside negative) when closed
    a = line if closed else line[:-1]; b = np.roll(line, -1, 0) if closed else line[1:]; best = np.full(len(p2), 1e9); ins = np.zeros(len(p2), bool)
    for s, e in zip(a, b):
        d = e - s; w = p2 - s; t = np.clip((w @ d) / max(d @ d, 1e-12), 0, 1); best = np.minimum(best, np.hypot(*(w - t[:, None] * d).T))
        if closed: ins ^= ((s[1] > p2[:, 1]) != (e[1] > p2[:, 1])) & (p2[:, 0] < d[0] * (p2[:, 1] - s[1]) / (d[1] if abs(d[1]) > 1e-12 else 1e-12) + s[0])
    return np.where(ins, -best, best) if closed else best
AXES = dict(side=(1, 2), front=(0, 2), top=(1, 0))
class Skin:
    def __init__(s, V, T): s.V, s.T, s.L = V, T, np.array(['Paint'] * len(T), dtype=object)
    def cut(s, phi, label, within=('Paint',), near=9):   # everything in `within` where phi < 0 becomes `label` (None: only split the triangles)
        if hasattr(phi, 'line'): s.cut(phi.line, None, within, .03)
        f = phi(s.V); f[np.abs(f) < 4e-4] = 0; T, L = s.T, s.L; g = f[T]; ok = np.isin(L, within) & (np.abs(g).max(1) < near)
        mix = ok & (g.min(1) < 0) & (g.max(1) > 0); L = L.copy()
        if label: L[ok & ~mix & (g.sum(1) < 0)] = label
        E = np.concatenate([T[mix][:, [0, 1]], T[mix][:, [1, 2]], T[mix][:, [2, 0]]]); E = np.unique(np.sort(E[f[E[:, 0]] * f[E[:, 1]] < 0], 1), axis=0); a, b = E.T
        nt, nl, mem = [], [], {}
        if len(E):                                   # where the cut crosses each edge, with one secant step as the cut lines are curved
            t = f[a] / (f[a] - f[b]); at = lambda t: s.V[a] + t[:, None] * (s.V[b] - s.V[a]); v = phi(at(t)); lo = f[a] * v < 0
            with np.errstate(all='ignore'): t2 = np.where(lo, t * f[a] / (f[a] - v), t + (1 - t) * v / (v - f[b]))
            t = np.where((np.abs(v) > 1e-6) & (t2 > .02) & (t2 < .98), t2, t); mem = {(int(p), int(q)): len(s.V) + k for k, (p, q) in enumerate(E)}; s.V = np.concatenate([s.V, at(t)])
        for i in np.where(mix)[0]:
            t = [int(q) for q in T[i]]; pos, neg = [], []
            for j in range(3):
                a, b = t[j], t[(j + 1) % 3]
                if f[a] >= 0: pos.append(a)
                if f[a] <= 0: neg.append(a)
                if f[a] * f[b] < 0: m = mem[min(a, b), max(a, b)]; pos.append(m); neg.append(m)
            for poly, lab in ((pos, L[i]), (neg, label or L[i])):
                for j in range(1, len(poly) - 1): nt.append((poly[0], poly[j], poly[j + 1])); nl.append(lab)
        s.T = np.concatenate([T[~mix], A(nt, int).reshape(-1, 3)]); s.L = np.concatenate([L[~mix], A(nl, dtype=object)])
    def take(s, label): return s.T[s.L == label]
def region(view, pts, lim=None, grow=0, n=10):       # phi of a traced shape in one view, limited by lim(V) < 0
    line = spline(pts, True, n); ax = AXES[view]
    return lambda V: (lambda d: np.maximum(d, lim(V)) if lim else d)(dist(V[:, ax], line, True) - grow)
def groove(view, pts, lim=None, w=.0024, closed=False):
    line = spline(pts, closed); ax = AXES[view]
    def strip(V): d = np.abs(dist(V[:, ax], line, closed)) - w; return np.maximum(d, lim(V)) if lim else d
    def signed(V):
        if closed: return dist(V[:, ax], line, True)
        p = V[:, ax]; a, b = line[:-1], line[1:]; best = np.full(len(p), 1e9); sg = np.ones(len(p))
        for s, e in zip(a, b):
            d = e - s; q = p - s; t = np.clip((q @ d) / max(d @ d, 1e-12), 0, 1); h = np.hypot(*(q - t[:, None] * d).T); m = h < best - 1e-9; best[m] = h[m]; sg[m] = np.sign(d[0] * q[m, 1] - d[1] * q[m, 0]) + (d[0] * q[m, 1] == d[1] * q[m, 0])
        return best * sg
    strip.line = signed; return strip
parts = []                                           # (name, V, T, material, normals or None for flat/auto, mirrored, budget weight)
def add(name, V, T, mat, N=None, mirror=True, auto=30, keep=False): parts.append((name, A(V, float), [tuple(int(i) for i in t) for t in T], mat, N, mirror, auto, keep))
def compact(V, T): u, i = np.unique(T, return_inverse=True); return V[u], i.reshape(-1, 3)
def edges(T):                                        # border edges in the direction of their triangle
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); k = np.sort(e, 1); _, i, c = np.unique(k, axis=0, return_index=True, return_counts=True); return e[i[c == 1]]
def sink(S, label, push, wall='Black', floor='Black', name=None, cover=None, flat_floor=None):
    """turn a cut region into a recess: walls along its border and the region itself moved in by push(V, N)"""
    V, T = compact(S.V, S.take(label)); N = unit(grad(V)); D = push(V, N); name = name or label
    if floor: add(name + '_floor', D, T, floor)
    e = edges(T); e = e[~((V[e[:, 0], 0] < 1e-4) & (V[e[:, 1], 0] < 1e-4))]; u, i = np.unique(e, return_inverse=True); i = i.reshape(-1, 2); n = len(u)
    if wall: add(name + '_wall', np.concatenate([V[u], D[u]]), [t for a, b in i for t in ((a, b, b + n), (a, b + n, a + n))], wall)
    if cover: add(name + '_cover', V, T, cover, N)
    return V, T, N
inward = lambda d: (lambda V, N: V - N * d)
def along(*d): return lambda V, N: V + A(d, float)

print('skin', flush=True)
S = Skin(*nets(.0195)); print(len(S.T), 'triangles in half the raw skin', flush=True)
FA, RA = (-1.33, .335), (1.32, .345)
def arch(c, r, y0, y1):
    line = [(c[0] + r * math.cos(t), c[1] + r * math.sin(t)) for t in np.linspace(0, math.pi, 15)]
    pts = [line[0]] + line + [line[-1], (y0, .02), (y0, .02), (y1, .02), (y1, .02)]; return region('side', pts, lambda V: .5 - V[:, 0], n=4)
S.cut(lambda V: V[:, 2] - floor(V[:, 0], V[:, 1]) - .006, 'Under')
FL = arch(FA, .368, -1.705, -.957); RL = arch(RA, .372, .968, 1.692)
S.cut(FL, 'Arch', ('Paint', 'Under')); S.cut(RL, 'Arch', ('Paint', 'Under'))
front, back = (lambda V: V[:, 1] + 1.98), (lambda V: 1.72 - V[:, 1])
# front bumper
S.cut(region('front', [(.212, .362), (.212, .362), (.45, .382), (.64, .394), (.70, .378), (.745, .325), (.782, .283), (.782, .283), (.725, .228), (.725, .228), (.212, .228), (.212, .228)], front), 'Grille')
S.cut(region('front', [(-.2, .358), (-.2, .358), (.148, .358), (.148, .358), (.142, .228), (.142, .228), (-.2, .228), (-.2, .228)], front), 'Centre')
# lamps
LAMP = [(-2.268, .572), (-2.268, .572), (-2.2, .574), (-2.2, .574), (-2.03, .675), (-1.90, .752), (-1.83, .778), (-1.67, .792), (-1.67, .792), (-1.628, .856), (-1.628, .856), (-1.85, .826), (-2.02, .785), (-2.14, .727), (-2.225, .642)]
S.cut(region('top', LAMP, lambda V: .4 - V[:, 2]), 'Lamp')
TL = [(.418, .842), (.418, .842), (.50, .775), (.60, .728), (.72, .712), (.83, .716), (.885, .755), (.902, .82), (.89, .875), (.85, .895), (.76, .872), (.60, .858)]
S.cut(region('front', TL, back), 'Tail')
S.cut(region('front', [(-.1, .735), (-.1, .735), (.27, .735), (.33, .715), (.41, .64), (.41, .64), (-.1, .64), (-.1, .64)], back), 'Shelf')
# rear bumper
S.cut(region('front', [(.36, .305), (.30, .33), (.285, .385), (.31, .44), (.40, .482), (.50, .492), (.66, .49), (.725, .455), (.762, .36), (.795, .235), (.795, .235), (.72, .28), (.62, .302), (.5, .305)], back), 'Mesh')
S.cut(region('front', [(-.2, .375), (-.2, .375), (.24, .375), (.30, .325), (.36, .299), (.5, .299), (.62, .296), (.72, .274), (.80, .222), (.80, .222), (.81, .05), (.81, .05), (-.2, .05), (-.2, .05)], back), 'Diff')
# glass
out = lambda V: .3 - V[:, 0]
WIN = [(-.862, .787), (-.862, .787), (-.70, .892), (-.5, 1.0), (-.3, 1.083), (-.12, 1.119), (0, 1.124), (.2, 1.108), (.4, 1.071), (.6, 1.017), (.762, .963), (.762, .963), (.55, .938), (.3, .893), (.1, .855), (-.2, .809), (-.5, .784), (-.7, .782)]
gr = lambda V: np.maximum(.3 - V[:, 0], beltz(V[:, 1]) - .035 - V[:, 2])
S.cut(region('side', WIN, gr, .014), 'Seal'); S.cut(region('side', WIN, gr, -.001), 'Window', ('Seal',))
S.cut(region('side', [(.285, .7), (.285, .7), (.322, 1.2), (.322, 1.2), (.358, 1.2), (.358, 1.2), (.315, .7), (.315, .7)], gr), 'Seal2', ('Window',))
up = lambda V: .74 - V[:, 2]
WS = [(-1.45, -.5), (-1.45, -.5), (-1.45, .3), (-1.22, .55), (-1.06, .69), (-.93, .757), (-.93, .757), (-.8, .717), (-.6, .643), (-.45, .583), (-.385, .545), (-.375, .50), (-.40, .3), (-.42, 0), (-.42, -.5), (-.42, -.5)]
isc = lambda V: np.maximum(.74 - V[:, 2], (V[:, 2] - roof_.ev(np.abs(V[:, 0]), V[:, 1])) * -1 - .02)
S.cut(region('top', WS, isc), 'Frame'); S.cut(region('top', WS, isc, -.022), 'Screen', ('Frame',))
RG = [(.575, -.5), (.575, -.5), (.575, .47), (.62, .528), (.68, .535), (.93, .522), (1.1, .487), (1.35, .415), (1.80, .295), (1.80, .295), (1.812, .15), (1.812, -.5), (1.812, -.5)]
S.cut(region('top', RG, lambda V: .85 - V[:, 2]), 'Lid')
S.cut(region('top', [(.60, -.5), (.60, -.5), (.60, .425), (.60, .425), (1.28, .425), (1.28, .425), (1.655, .325), (1.655, .325), (1.655, -.5), (1.655, -.5)], None), 'Rear', ('Lid',))
S.cut(region('top', [(.592, .438), (.592, .438), (.60, .505), (.64, .521), (.92, .51), (1.09, .475), (1.24, .438), (1.24, .438)]), 'Louvre', ('Lid',))
# side intake
INT = [(.665, .872), (.72, .886), (.82, .892), (.925, .893), (.945, .882), (.93, .858), (.86, .810), (.74, .734), (.62, .664), (.598, .662), (.598, .69), (.62, .77), (.64, .84)]   # one opening that takes in the whole step of the scallop
S.cut(region('side', INT, lambda V: .6 - V[:, 0]), 'Intake')
S.cut(region('side', [(-1.0, .125), (-1.0, .125), (-.8, .143), (-.4, .175), (0, .21), (.2, .225), (.45, .222), (.65, .18), (.85, .13), (1.02, .118), (1.02, .118), (1.02, .02), (1.02, .02), (-1.0, .02), (-1.0, .02)], lambda V: .7 - V[:, 0]), 'Sill', ('Paint', 'Under'))
# shut lines
sideof = lambda V: .55 - V[:, 0]
DOOR = [(-.872, .172), (-.872, .172), (-.888, .30), (-.90, .45), (-.90, .60), (-.892, .70), (-.872, .765), (-.872, .765)]; DOOR2 = [(-.872, .172), (-.872, .172), (-.4, .206), (0, .24), (.18, .265), (.262, .29), (.31, .36), (.36, .48), (.388, .58), (.39, .70), (.35, .82), (.30, .878), (.30, .878)]
for d in (DOOR, DOOR2): S.cut(groove('side', d, sideof), 'Gap')
S.cut(groove('side', [(.32, .382), (.98, .382)], sideof, .0016), 'Gap')
S.cut(groove('side', [(1.045 + .062 * math.cos(t), .80 + .062 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 16, endpoint=False)], lambda V: .75 - V[:, 0], .0016, True), 'Gap')
S.cut(groove('top', [(-2.302, -.4), (-2.302, 0), (-2.288, .2), (-2.25, .4), (-2.2, .57)], lambda V: .47 - V[:, 2]), 'Gap')
S.cut(groove('top', [(-1.67, .79), (-1.4, .795), (-1.2, .79), (-1.09, .775), (-1.055, .74)], lambda V: .6 - V[:, 2]), 'Gap')
S.cut(groove('side', [(-1.63, .775), (-1.55, .735), (-1.47, .665)], lambda V: .8 - V[:, 0], .0018), 'Gap')
S.cut(groove('side', [(1.51, .645), (1.65, .735), (1.79, .805), (1.90, .78)], lambda V: .84 - V[:, 0], .0018), 'Gap')
S.cut(groove('top', [(1.50, .385), (1.60, .60), (1.70, .81), (1.80, .92)], lambda V: .845 - V[:, 2], .002), 'Gap')
S.cut(groove('front', [(.752, .512), (.772, .528), (.795, .512), (.80, .485), (.775, .478), (.752, .492)], lambda V: np.maximum(V[:, 1] + 1.98, .7 - V[:, 0]), .0015, True), 'Gap')

# ---------------------------------------------------------------- the outer panels
N_ = lambda V: unit(grad(V))
def panel(name, label, mat, off=0):
    V, T = compact(S.V, S.take(label))
    if len(T): N = N_(V); add(name, V - N * off, T, mat, N)
V, T = compact(S.V, S.take('Paint'))                 # paint, split into its islands between the shut lines
par = np.arange(len(V))
while True:
    m = par[T].min(1); new = par.copy()
    for k in range(3): np.minimum.at(new, T[:, k], m)
    new = new[new]
    if (new == par).all(): break
    par = new
for i, r in enumerate(np.unique(par[T[:, 0]])):
    v, t = compact(V, T[par[T[:, 0]] == r])
    if len(t) > 8: add(f'paint{i}', v, t, 'Paint', N_(v))
panel('under', 'Under', 'Black'); panel('sill', 'Sill', 'Carbon'); panel('seal', 'Seal', 'Trim', .002); panel('seal2', 'Seal2', 'Trim', -.001); panel('window', 'Window', 'Glass', .004)
panel('frame', 'Frame', 'Trim', .002); panel('screen', 'Screen', 'Glass', .002); panel('lid', 'Lid', 'Trim', .002); panel('rearglass', 'Rear', 'Glass', .002)
sink(S, 'Gap', inward(.008)); sink(S, 'Louvre', inward(.03), 'Black', 'Black')
sink(S, 'Grille', along(0, .13, 0), 'Black', None); sink(S, 'Centre', along(0, .06, 0), 'Black', 'Black'); sink(S, 'Shelf', along(0, -.035, .0), 'Paint', 'Paint'); sink(S, 'Mesh', along(0, -.09, 0), 'Black', None); sink(S, 'Diff', along(0, -.03, 0), 'Black', 'Black')
n0 = len(parts); sink(S, 'Intake', lambda V, N: np.column_stack([np.full(len(V), .79), V[:, 1] + .02, V[:, 2]]), 'Black', 'Black'); parts[n0:] = [p[:7] + (True,) for p in parts[n0:]]

def grid(name, view, poly, yf, cell, w, mat='Black', hole=None):  # diamond mesh in a grille opening, bars as flat ribbons, plus a dark sheet behind
    line = spline(poly, True, 5); lo, hi = line.min(0), line.max(0); V, F = [], []
    for sg in (1, -1):
        for c in np.arange(-3, 3, cell):
            t = np.arange(lo[0] - .01, hi[0] + .01, .008); q = np.column_stack([t, c + sg * t * .6]); ins = dist(q, line, True) < .004
            if hole: ins &= np.hypot(q[:, 0] - hole[0], q[:, 1] - hole[1]) > hole[2]
            i = 0
            while i < len(t):
                if ins[i]:
                    j = i
                    while j + 1 < len(t) and ins[j + 1]: j += 1
                    if j > i:
                        n = max(1, round((j - i) / 9)); k = np.linspace(i, j, n + 1).astype(int); b = len(V)
                        for m in k: V += [(q[m, 0], yf(q[m, 0], q[m, 1]), q[m, 1] - w), (q[m, 0], yf(q[m, 0], q[m, 1]), q[m, 1] + w)]
                        for m in range(n): a = b + 2 * m; F.append((a, a + 2, a + 3, a + 1) if view == 'front' else (a, a + 1, a + 3, a + 2))
                    i = j
                i += 1
    add(name, V, F, mat, keep=True)              # never thinned: collapsing ribbons leaves long stray bars
G1 = [(.20, .37), (.20, .37), (.45, .39), (.66, .398), (.72, .37), (.79, .285), (.79, .285), (.725, .22), (.725, .22), (.20, .22), (.20, .22)]
grid('mesh_front', 'front', G1, lambda x, z: float(nosez(z) + nosex(x)) + .045, .034, .0022, 'Trim')
G2 = [(.36, .30), (.29, .33), (.28, .385), (.31, .445), (.40, .488), (.50, .497), (.66, .495), (.73, .46), (.77, .36), (.80, .23), (.80, .23), (.72, .275), (.62, .297), (.5, .30)]
grid('mesh_rear', 'rear', G2, lambda x, z: float(tailz(z) - tailx(x)) - .03, .034, .0022, 'Trim', (.362, .385, .05))
def back_sheet(name, poly, yf, s):
    l = spline(poly, True, 3); c = l.mean(0); V = [(c[0], yf(*c), c[1])] + [(x, yf(x, z), z) for x, z in l]; n = len(l); ccw = np.sum(l[:, 0] * np.roll(l[:, 1], -1) - np.roll(l[:, 0], -1) * l[:, 1]) > 0
    F = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]; add(name, V, F if (ccw == (s < 0)) else [f[::-1] for f in F], 'Black')
back_sheet('grille_back', G1, lambda x, z: float(nosez(z) + nosex(x)) + .125, -1); back_sheet('mesh_back', G2, lambda x, z: float(tailz(z) - tailx(x)) - .085, 1)

# ---------------------------------------------------------------- small solids
def sweep(rings, closed_ends=True):                  # rings: list of equally long loops
    n = len(rings[0]); V = [p for r in rings for p in r]; F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(rings) - 1) for j in range(n)]
    if closed_ends: F += [tuple(range(n))[::-1], tuple((len(rings) - 1) * n + j for j in range(n))]
    return V, F
def orient(V, F):                                    # make a closed solid face outwards
    V = A(V, float); vol = sum(np.dot(V[f[0]], np.cross(V[f[i]], V[f[i + 1]])) for f in F for i in range(1, len(f) - 1)); return V, (F if vol > 0 else [f[::-1] for f in F])
def solid(name, rings, mat, mirror=True, auto=35, ends=True): V, F = orient(*sweep(rings, ends)); add(name, V, F, mat, None, mirror, auto, True)
def box(name, lo, hi, mat, mirror=True, r=.0, f=lambda p: p):
    lo, hi = A(lo, float), A(hi, float); rings = []; r = min(r, *(hi - lo) / 2.01)
    for z, i in ([(lo[2], r), (lo[2] + r * .3, r * .3), (lo[2] + r, 0), (hi[2] - r, 0), (hi[2] - r * .3, r * .3), (hi[2], r)] if r else [(lo[2], 0), (hi[2], 0)]):
        a, b = lo[:2] + i, hi[:2] - i; q = r * .8
        loop = [(a[0] + q, a[1]), (b[0] - q, a[1]), (b[0], a[1] + q), (b[0], b[1] - q), (b[0] - q, b[1]), (a[0] + q, b[1]), (a[0], b[1] - q), (a[0], a[1] + q)] if r else [(a[0], a[1]), (b[0], a[1]), (b[0], b[1]), (a[0], b[1])]
        rings.append([f(A((*p, z))) for p in loop])
    solid(name, rings, mat, mirror, 50)
def plate(name, poly, thick, mat, place, mirror=True): solid(name, [[place(a, b, -thick / 2) for a, b in poly], [place(a, b, thick / 2) for a, b in poly]], mat, mirror)
def ring(name, c, n, prof, mat, seg=36, caps=False):  # profile (radius, along n) turned round axis n through c
    n = A(n, float) / np.linalg.norm(n); u = np.cross(n, (0, 0, 1.)); u /= np.linalg.norm(u); w = np.cross(n, u); c = A(c, float)
    R = [[c + n * h + r * (u * math.cos(t) + w * math.sin(t)) for t in np.linspace(0, 2 * math.pi, seg, endpoint=False)] for r, h in prof]
    if caps: solid(name, R, mat)
    else: V, F = sweep(R + [R[0]], False); V, F = orient(V, F); add(name, V, F, mat, None, True, 35, True)
def surf_y(x, z, back):                              # y of the skin at (x, z)
    a, b = (1.6, 2.3) if back else (-1.6, -2.6)
    for _ in range(30):
        m = (a + b) / 2
        if field(A([[x, m, z]]))[0] < 0: a = m
        else: b = m
    return a
def surf_z(x, y):
    a, b = .3, 1.3
    for _ in range(30):
        m = (a + b) / 2
        if field(A([[x, y, m]]))[0] < 0: a = m
        else: b = m
    return a

# headlamp: dark housing, LED strip along the outer edge, projector, clear cover
sink(S, 'Lamp', lambda V, N: V - N * .03 - A([0, 0, .02]), 'Trim', 'Black', 'headlamp', 'Lens')
strip = spline([(-2.0, .768), (-1.9, .796), (-1.8, .815), (-1.68, .832)], False, 8)
for k in range(7):
    a, b = strip[int(k * 3.3)], strip[min(len(strip) - 1, int(k * 3.3) + 2)]; m = lambda p, dx, dz: (p[1] + dx, p[0], surf_z(p[1], p[0]) - .010 + dz)
    solid(f'led{k}', [[m(a, -.009, -.006), m(a, .006, -.008), m(a, .006, 0), m(a, -.009, .002)], [m(b, -.009, -.006), m(b, .006, -.008), m(b, .006, 0), m(b, -.009, .002)]], 'Headlight')
LC = A((.700, -2.105, surf_z(.70, -2.105) - .030)); LN = (.18, -.92, .33)
ring('projector_ring', LC, LN, [(.036, -.02), (.036, .008), (.030, .012), (.028, -.02)], 'Metal', 24); ring('projector', LC, LN, [(.028, -.01), (.027, .004), (.018, .011), (.006, .014)], 'Headlight', 20, True)
box('reflector', (.60, -2.215, 0), (.672, -2.15, .012), 'Metal', r=.005, f=lambda p: (p[0], p[1] + (p[0] - .63) * .9, surf_z(p[0], p[1] + (p[0] - .63) * .9) - .036 + p[2]))
# tail lamp: black hollow with one round light
sink(S, 'Tail', along(-.0, -.075, 0), 'Trim', 'Black', 'taillamp')
TC = A((.808, surf_y(.808, .808, True) - .012, .808)); TN = A((.42, .90, .03))
ring('tail_red', TC, TN, [(.084, -.07), (.084, .008), (.079, .018), (.071, .020), (.066, .012), (.066, -.02)], 'Brakelight', 40); ring('tail_core', TC, TN, [(.066, -.02), (.064, .004), (.045, .007), (.040, 0), (.010, .003)], 'Trim', 32, True)
ring('tail_rim', TC, TN, [(.092, -.07), (.092, .0), (.088, .006), (.084, .002), (.084, -.07)], 'Trim', 40)
ring('reverse', TC, TN, [(.036, -.005), (.034, .006), (.012, .008)], 'Metal', 20, True)
box('third_light', (-.17, 0, .918), (.17, .004, .926), 'Brakelight', False, f=lambda p: (p[0], surf_y(abs(p[0]), .918, True) - .001 + p[1], p[2]))
plate('foglight', [(-.035, .24), (.035, .24), (.045, .30), (.045, .372), (-.045, .372), (-.045, .30)], .12, 'Trim', lambda a, b, t: (a, 2.045 + t, b), False)
for x in (.225, .425, .615):                         # diffuser fins
    yb = float(tailz(.3) - tailx(x)); plate(f'fin{x}', [(yb - .42, .125), (yb - .06, .125), (yb - .005, .17), (yb + .0, .30), (yb - .05, .31), (yb - .35, .20)], .012, 'Black', lambda a, b, t, x=x: (x + t, a, b))
EX = A((.362, float(tailz(.385) - tailx(.362)) + .012, .385)); ring('exhaust', EX, (0, 1, .04), [(.052, -.13), (.053, .0), (.050, .006), (.046, .0), (.044, -.12)], 'Metal', 32); ring('exhaust_in', EX - (0, .09, 0), (0, 1, .04), [(.045, -.01), (.045, 0), (.01, .001)], 'Black', 20, True)
PY = max(surf_y(x, z, True) + (z - .57) * .26 for x in (0, .12, .24) for z in (.515, .57, .625)) + .005
plate('plate', [(-.24, .515), (.24, .515), (.24, .625), (-.24, .625)], .006, 'Plate', lambda a, b, t: (a, PY + t - (b - .57) * .26, b), False)
plate('centre_bar', [(-.14, .262), (.14, .262), (.14, .285), (-.14, .285)], .012, 'Trim', lambda a, b, t: (a, -2.41 + t, b), False)
# tongue in the side intake
BT, BB = P((.616, .762), (.63, .780), (.66, .800), (.70, .818), (.78, .842), (.85, .853), (.90, .857)), P((.616, .752), (.63, .749), (.70, .749), (.76, .754), (.80, .772), (.85, .806), (.90, .840))
R = []
for y in (.616, .621, .63, .645, .67, .70, .74, .78, .82, .86, .90):
    m, h, xo = float(BT(y) + BB(y)) / 2, float(BT(y) - BB(y)) / 2, .888 + .13 * (y - .618) - .035 * max(0, (.645 - y) / .029) ** 2
    R.append([(xo - .05 + .05 * np.sign(math.cos(t)) * abs(math.cos(t)) ** .5, y, m + h * np.sign(math.sin(t)) * abs(math.sin(t)) ** .7) for t in np.linspace(0, 2 * math.pi, 20, endpoint=False)])
solid('tongue', R, 'Paint', auto=60)
# mirrors: housing traced in top and side view, glass at the back, arm to the door
def egg(k, y): a = PchipInterpolator((0, .15, .4, .75, 1), (.12, .52, .84, 1, .97))(k); return a
rings = []
for k in (0, .12, .3, .55, .8, 1):
    y = -.705 + .185 * k; a = float(egg(k, y)); rings.append([(1.022 + .012 * k + a * .095 * (np.sign(math.cos(t)) * abs(math.cos(t)) ** .8), y + .075 * math.cos(t) * (1 - k * .6), .812 + a * (.062 if math.sin(t) > 0 else .052) * math.sin(t) + .012 * math.cos(t)) for t in np.linspace(0, 2 * math.pi, 28, endpoint=False)])
solid('mirror', rings, 'Paint', auto=60)
gl = rings[-1]; c = np.mean(gl, 0); solid('mirror_glass', [[c + (A(p) - c) * .86 + (0, -.002, 0) for p in gl], [c + (A(p) - c) * .84 + (0, .004, 0) for p in gl]], 'Metal')
arm = lambda x, y, z, a, b: [(x, y - a, z), (x, y, z + b), (x, y + a, z), (x, y, z - b)]
solid('mirror_arm', [arm(.90, -.745, .725, .055, .018), arm(.945, -.71, .752, .042, .014), arm(1.0, -.67, .782, .035, .014)], 'Paint', auto=60)
def door_x(y, z):
    a, b = .5, 1.05
    for _ in range(30):
        m = (a + b) / 2
        if field(A([[m, y, z]]))[0] < 0: a = m
        else: b = m
    return a
hd = [(.187, .597), (.205, .617), (.235, .635), (.308, .637), (.312, .59), (.20, .588)]; hc = np.mean(hd, 0)
solid('handle', [[(door_x(y, z) + o, *(hc + (A((y, z)) - hc) * s)) for y, z in hd] for o, s in ((-.012, 1), (.010, 1), (.016, .82))], 'Paint')
# wipers
for a, b in (((.05, -1.30), (.56, -1.10)), ((-.55, -1.12), (-.02, -1.32))):
    L = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for t in np.linspace(0, 1, 7)]; solid(f'wiper{a[0]}', [[(x, y - .008, surf_z(abs(x), y) + .002), (x, y + .008, surf_z(abs(x), y) + .002), (x, y, surf_z(abs(x), y) + .014)] for x, y in L], 'Black', False)
# wheel wells: a lining inside each arch
for nme, c, r, y0, y1, xo in (('front', FA, .374, -1.72, -.945, .93), ('rear', RA, .378, .955, 1.705, .93)):
    prof = [(y0, .12)] + [(c[0] - r * math.cos(t), c[1] + r * math.sin(t)) for t in np.linspace(0, math.pi, 17)] + [(y1, .12)]; n = len(prof)
    xs = [min(xo + .05, door_x(y, max(z, .16)) - .003) for y, z in prof]; V = [(x, y, z) for x, (y, z) in zip(xs, prof)] + [(.56, y, z) for y, z in prof]
    add(f'well_{nme}', V, [(i, n + i, n + i + 1, i + 1) for i in range(n - 1)] + [tuple(range(n, 2 * n))], 'Black', None, True, 40, True)
# ---------------------------------------------------------------- cabin
I = 'interior_'
box(I + 'floor', (-.72, -1.2, .20), (.72, .56, .24), 'Black', False); box(I + 'dash', (-.76, -1.12, .52), (.76, -.62, .765), 'Black', False, .06, lambda p: (p[0] * (1 - .12 * max(0, -.62 - p[1])), p[1], p[2] - .05 * max(0, (p[1] + .8) / .2)))
box(I + 'tunnel', (-.14, -.8, .24), (.14, .5, .46), 'Black', False, .04); box(I + 'bulkhead', (-.70, .52, .22), (.70, .57, .90), 'Black', False)
box(I + 'doorcard', (.74, -.85, .25), (.78, .5, .74), 'Accent', r=.01); box(I + 'engine', (-.42, .62, .55), (.42, 1.62, .80), 'Black', False, .05); box(I + 'plenum', (.10, .80, .80), (.30, 1.35, .86), 'Accent', r=.03)
for nme, y0, y1, z0, z1, w, ln in (('seat', -.38, .12, .26, .44, .24, 0), ('back', .06, .20, .40, .90, .235, .32), ('head', .16, .26, .86, 1.03, .12, .2)):
    box(I + nme, (.38 - w, y0, z0), (.38 + w, y1, z1), 'Accent', r=.045, f=lambda p, ln=ln, z0=z0: (p[0] + (.38 - p[0]) * max(0, p[2] - .6) * .5, p[1] + (p[2] - z0) * ln, p[2]))
box(I + 'binnacle', (.24, -.80, .72), (.52, -.62, .82), 'Black', False, .04)
c, u = A((.38, -.52, .70)), np.linspace(0, 2 * math.pi, 28, endpoint=False); ax = A((0, .93, .36)); e1, e2 = A((1., 0, 0)), np.cross(ax, (1., 0, 0))
R = [[c + (e1 * math.cos(t) + e2 * math.sin(t)) * (.175 + .014 * math.cos(q)) + ax * .014 * math.sin(q) for q in np.linspace(0, 2 * math.pi, 6, endpoint=False)] for t in u]; V, F = sweep(R + [R[0]], False); V, F = orient(V, F); add(I + 'wheel', V, F, 'Black', None, False, 60, True)
box(I + 'hub', (.22, -.56, .67), (.54, -.53, .73), 'Black', False, .01)

# ================================================================ into Blender
print('blender', flush=True)
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; mats = {}; cols = {}
VIEW = dict(Paint=(.5, .01, .01), Glass=(.02, .03, .03), Lens=(.8, .9, .9), Headlight=(1, 1, 1), Brakelight=(.8, 0, 0), Metal=(.6, .6, .6), Accent=(.2, .02, .01), Rim=(.4, .4, .42), RimEdge=(.7, .7, .7), Caliper=(.7, .5, 0), Plate=(.8, .8, .8))
for c in ('body', 'wheel', 'caliper'): cols[c] = bpy.data.collections.new(c); sc.collection.children.link(cols[c])
def mat(n):
    if n not in mats: mats[n] = bpy.data.materials.new('m_' + n); mats[n].diffuse_color = (*VIEW.get(n, (.02, .02, .02)), 1)
    return mats[n]
def obj(name, V, F, m, col, auto=30):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(map(float, v)) for v in V], [], F); me.materials.append(mat(m)); o = bpy.data.objects.new(name, me); cols[col].objects.link(o); me.validate()
    if auto: me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(auto))
    return o
def tris(o): o.data.calc_loop_triangles(); return len(o.data.loop_triangles)
dg = bpy.context.evaluated_depsgraph_get(); skin = []
for name, V, F, m, N, mirror, auto, keep in parts:
    if mirror:                                       # both halves, joined where they meet at x = 0
        n = len(V); on = np.abs(V[:, 0]) < 1e-5; j = np.where(on, np.arange(n), 0); j[~on] = n + np.arange((~on).sum()); V = np.concatenate([V, V[~on] * (-1, 1, 1)]); F = F + [tuple(int(j[i]) for i in f[::-1]) for f in F]
    o = obj(name, V, F, m, 'body', auto)
    if not keep: skin.append((o, N is not None))
fixed = sum(tris(o) for o in cols['body'].objects) - sum(tris(o) for o, _ in skin); raw = sum(tris(o) for o, _ in skin); ratio = min(1, (82000 - fixed) / raw); print('triangles: solids', fixed, 'skin', raw, 'keep', round(ratio, 3), flush=True)
for o, curved in skin:
    if ratio < 1 and tris(o) > 60:
        d = o.modifiers.new('d', 'DECIMATE'); d.ratio = ratio; d.use_symmetry = False
        me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); o.modifiers.clear(); o.data = me
    if curved:                                       # exact normals of the uncut skin
        co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get('co', co); co = co.reshape(-1, 3); q = co * (np.where(co[:, :1] < 0, -1, 1), 1, 1) if False else np.column_stack([np.abs(co[:, 0]), co[:, 1:]])
        n = unit(grad(q)); n[:, 0] *= np.where(co[:, 0] < 0, -1, 1); n[np.abs(co[:, 0]) < 1e-5, 0] = 0; o.data.shade_smooth(); o.data.normals_split_custom_set_from_vertices(unit(n).tolist())

# ---------------------------------------------------------------- wheel, axle along x, outside +x
def lathe(name, prof, m, seg=48, col='wheel', auto=30):
    R = [[(x, r * math.cos(t), r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, seg, endpoint=False)] for r, x in prof]; V, F = sweep(R + [R[0]], False); V, F = orient(V, F); return obj(name, V, F, m, col, auto)
RT, WT = .340, .245
lathe('tyre', [(.252, .100), (.262, .114), (.290, .1225), (.318, .119), (.332, .108), (.332, -.108), (.318, -.119), (.290, -.1225), (.262, -.114), (.252, -.100)], 'Tyre', 56, auto=50)
lathe('tread', [(.331, .109), (.3375, .096), (.340, .06), (.340, .035), (.334, .033), (.334, .027), (.340, .025), (.340, -.025), (.334, -.027), (.334, -.033), (.340, -.035), (.340, -.06), (.3375, -.096), (.331, -.109)], 'Tread', 56, auto=25)
lathe('barrel', [(.247, .101), (.238, .095), (.232, .06), (.228, -.095), (.246, -.10), (.250, -.10), (.250, .101)], 'Rim', 56)
lathe('rim_edge', [(.246, .099), (.249, .106), (.2555, .109), (.258, .104), (.252, .098)], 'RimEdge', 56, auto=60)
lathe('disc', [(.075, .012), (.199, .012), (.199, -.014), (.075, -.014)], 'Disc', 48); lathe('disc_hat', [(.02, .035), (.08, .03), (.088, .012), (.088, -.01), (.02, -.01)], 'Rim', 32)
lathe('hub', [(.004, .062), (.030, .062), (.034, .058), (.060, .056), (.072, .046), (.072, .02), (.004, .02)], 'Rim', 40); lathe('cap', [(.003, .068), (.024, .067), (.028, .062), (.003, .05)], 'RimEdge', 24)
for k in range(5):
    a = math.pi / 2 + k * 2 * math.pi / 5; rot = lambda p: (p[0], p[1] * math.cos(a) - p[2] * math.sin(a), p[1] * math.sin(a) + p[2] * math.cos(a))
    for s in (1, -1):                                # each spoke is a pair of blades that part towards the rim
        R = []
        for r, off, w, x, d in ((.052, .010, .012, .055, .030), (.085, .016, .0125, .055, .032), (.13, .0245, .0115, .066, .030), (.18, .032, .0115, .082, .028), (.222, .037, .0135, .095, .026), (.243, .040, .018, .099, .024)):
            R.append([rot((xx, r, s * off + yy)) for xx, yy in ((x - d, -w), (x - .006, -w), (x, -w * .45), (x, w * .45), (x - .006, w), (x - d, w))])
        V, F = orient(*sweep(R)); obj(f'spoke{k}{s}', V, F, 'Rim', 'wheel', 50)
    b = a + math.pi / 5; c = A((0, .052 * math.cos(b), .052 * math.sin(b))); L = [[(x, c[1] + r * math.cos(t), c[2] + r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 6, endpoint=False)] for x, r in ((.045, .0095), (.066, .0095), (.069, .006))]; V, F = orient(*sweep(L)); obj(f'bolt{k}', V, F, 'RimEdge', 'wheel', 40)
R = []                                               # caliper behind the axle, as on the car
for t in np.linspace(-.62, .62, 9):
    e = .012 * (abs(t) / .62) ** 4; R.append([(x, r * math.cos(t), r * math.sin(t)) for x, r in ((-.045, .128 + e), (.036, .128 + e), (.046, .140), (.046, .196 - e), (.036, .214 - e), (-.045, .214 - e))])
V, F = orient(*sweep(R)); obj('caliper', V, F, 'Caliper', 'caliper', 40)

json.dump(dict(name='Ferrari 488 GTB', length=4.568, width=1.952, height=1.213, wheelbase=2.65, front=dict(x=.842, r=RT, w=WT), rear=dict(x=.815, r=.3455, w=.295),
    lamps=[[s * TC[0] - .07, s * TC[0] + .07, .808, round(float(TC[1]) + .02, 3), .07] for s in (1, -1)], exhaust=[[s * EX[0], round(float(EX[1]), 3), .385] for s in (1, -1)]), open('spec.json', 'w'), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('car.blend'), compress=True)
print('BODY', sum(tris(o) for o in cols['body'].objects), 'WHEEL', sum(tris(o) for o in cols['wheel'].objects), 'CALIPER', sum(tris(o) for o in cols['caliper'].objects))
