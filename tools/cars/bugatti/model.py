# Bugatti Chiron. shared/bl model.py -> car.blend, spec.json. Frame: metres, Z up, nose -Y, left +X.
# The body is one smooth function f(x,y,z)=0 built from the blueprint curves; panels are cut into its mesh along exact lines.
import bpy, bmesh, json, math, os
import numpy as np
A = np.array
import faulthandler; faulthandler.dump_traceback_later(75, exit=True)   # never hold a shared slot in a loop
WB, FX, FR, FW, RX, RR, RW = 2.711, .866, .3395, .285, .833, .3555, .355
YF, YR = -WB / 2, WB / 2

# ---------- curves ----------
def pchip(x, y, q):
    h = np.diff(x); d = np.diff(y) / h; m = np.zeros_like(y); m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(x) - 1):
        if d[i - 1] * d[i] > 0:
            a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]; m[i] = (a + b) / (a / d[i - 1] + b / d[i])
    i = np.clip(np.searchsorted(x, q) - 1, 0, len(h) - 1); t = (q - x[i]) / h[i]
    r = y[i] * (1 + 2 * t) * (1 - t) ** 2 + h[i] * m[i] * t * (1 - t) ** 2 + y[i + 1] * t * t * (3 - 2 * t) + h[i] * m[i + 1] * t * t * (t - 1)
    return np.where(q < x[0], y[0] + m[0] * (q - x[0]), np.where(q > x[-1], y[-1] + m[-1] * (q - x[-1]), r))
class C:                                             # smooth curve through keys "x y  x y ..."; s = smoothing length
    def __init__(s, keys, sm=.03, even=False):
        k = A(keys.split(), float).reshape(-1, 2); s.q = np.linspace(-3, 3, 6001); v = pchip(k[:, 0], k[:, 1], abs(s.q) if even else s.q)
        n = int(3 * sm / .001); w = np.exp(-.5 * (np.arange(-n, n + 1) * .001 / sm) ** 2); w /= w.sum()
        s.v = np.convolve(np.pad(v, n, mode='reflect', reflect_type='odd'), w, 'valid'); s.d = np.gradient(s.v, .001)
    def __call__(s, x): return np.interp(x, s.q, s.v)
    def slope(s, x): return np.interp(x, s.q, s.d)
def smax(a, b, k): return .5 * (a + b + np.sqrt((a - b) ** 2 + k * k))
def smin(a, b, k): return -smax(-a, -b, k)
def step(t): t = np.clip(t, 0, 1); return t * t * t * (t * (6 * t - 15) + 10)
def softp(x, k): return .5 * (x + np.sqrt(x * x + k * k))
def spline(pts, closed=False, n=10):                 # Catmull-Rom through 2D/3D points
    p = A(pts, float); N = len(p); out = []
    for i in range(N if closed else N - 1):
        g = lambda j: p[j % N] if closed else (p[j] if 0 <= j < N else 2 * p[min(max(j, 0), N - 1)] - p[min(max(-j, 0) + 0, N - 1) if j < 0 else 2 * (N - 1) - j])
        a, b, c, d = g(i - 1), g(i), g(i + 1), g(i + 2)
        for t in np.arange(n) / n: out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    if not closed: out.append(p[-1])
    return A(out)
def P2(s): return A(s.split(), float).reshape(-1, 2)
def sdpoly(poly, q):                                 # signed distance to a closed outline, negative inside
    a, b = poly, np.roll(poly, -1, 0); best = np.full(len(q), 9e9); ins = np.zeros(len(q), bool)
    for p0, p1 in zip(a, b):
        e = p1 - p0; w = q - p0; t = np.clip((w @ e) / max(e @ e, 1e-12), 0, 1); d = w - t[:, None] * e; best = np.minimum(best, (d * d).sum(1))
        c = (p0[1] > q[:, 1]) != (p1[1] > q[:, 1]); ins ^= c & (q[:, 0] < (p1[0] - p0[0]) * (q[:, 1] - p0[1]) / (p1[1] - p0[1] + 1e-15) + p0[0])
    return np.where(ins, -1, 1) * np.sqrt(best)
def sdline(line, q):                                 # signed distance to an open line, and plain distance
    best = np.full(len(q), 9e9); sg = np.ones(len(q))
    for i, (p0, p1) in enumerate(zip(line[:-1], line[1:])):
        e = p1 - p0; w = q - p0; t = np.clip((w @ e) / (e @ e), 0, 1); d = w - t[:, None] * e; r = (d * d).sum(1); m = r < best; best[m] = r[m]; sg[m] = np.sign(e[0] * w[m, 1] - e[1] * w[m, 0] + 1e-15)
    return sg * np.sqrt(best), np.sqrt(best)

# ---------- blueprint curves ----------
Tc = C('-2.6 .50 -2.4 .605 -2.3 .655 -2.2 .705 -2.1 .74 -2 .772 -1.9 .797 -1.8 .818 -1.7 .834 -1.6 .848 -1.5 .859 -1.4 .866 -1.2 .874 -.9 .88 -.5 .88 .1 .87 .8 .82 1.5 .81 1.9 .79 2.3 .73')
Tk = C('-2.6 .50 -2.4 .59 -2.3 .635 -2.2 .68 -2.1 .717 -2 .752 -1.9 .782 -1.8 .81 -1.7 .831 -1.6 .848 -1.5 .861 -1.4 .869 -1.2 .879 -.9 .886 -.5 .882 .3 .872 .6 .89 .8 .908 .95 .932 1.1 .946 1.3 .95 1.5 .94 1.7 .922 1.85 .90 2 .873 2.3 .81', .05)
Ks = C('-2.5 .55 -.6 .5 .3 .55 .9 1 1.6 1 2.4 .7', .1)
Wd = C('-2.6 1.03 -1.8 1.028 -1.4 1.026 -1 1.022 -.8 1.012 -.5 1.006 0 1.004 .4 1 .7 .992 .85 .996 1 1.01 1.2 1.024 1.4 1.028 1.6 1.024 1.8 1.01 2.4 .97', .06)
Pf = C('0 -2.315 .1 -2.312 .2 -2.297 .3 -2.27 .4 -2.238 .5 -2.203 .6 -2.16 .7 -2.105 .8 -2.035 .85 -1.992 .9 -1.942 .95 -1.882 1 -1.80 1.03 -1.70 1.06 -1.55', .025, True)
Gf = C('0 0 .3 0 .4 .010 .5 .028 .6 .058 .68 .098 .8 .19 1.2 .6', .02)
Rr = C('0 2.205 .2 2.2 .3 2.188 .43 2.16 .6 2.1 .75 2.04 .8 2.018 .88 1.985 .93 1.955 .97 1.91 1 1.85 1.03 1.75 1.06 1.6', .025, True)
Gr = C('0 -.16 .15 -.1 .3 -.015 .4 0 .6 0 .85 0 1.3 -.02', .02)
Sz = C('.05 .035 .2 .02 .3 .011 .45 .003 .6 0 .75 0 1.4 0', .04)
Bt = C('-2.5 .165 -1.8 .155 -1.6 .13 -1 .105 1 .105 1.5 .12 1.8 .15 2 .185 2.1 .23 2.2 .30 2.4 .4', .015)
Zg = C('-1.7 .64 -1.43 .77 -1.15 .885 -1 .949 -.9 .99 -.8 1.03 -.7 1.066 -.6 1.099 -.5 1.129 -.4 1.155 -.3 1.176 -.2 1.193 -.1 1.204 0 1.21 .1 1.212 .2 1.211 .3 1.207 .4 1.2 .5 1.191 .6 1.18 .8 1.153 1 1.12 1.3 1.059 1.5 1.008 1.7 .954 1.85 .912 2 .875 2.2 .83 2.4 .78', .025)
Dg = C('-1.6 .16 -1.2 .13 -.9 .105 -.7 .07 -.5 .04 0 .032 .8 .035 1.3 .02 1.8 0 2.4 0', .06)
Bg = C('-1.5 .80 -.9 .82 -.6 .855 -.3 .868 0 .872 .4 .872 .7 .88 .9 .875 1.2 .84 1.6 .79 2 .74 2.4 .70', .05)       # cabin half width at the window sill
WS = spline(P2('0 -1.41  .2 -1.375  .35 -1.305  .5 -1.2  .62 -1.085  .70 -.975  .735 -.89  .71 -.77  .675 -.63  .64 -.535  .59 -.5  .5 -.492  .25 -.49  0 -.49'), n=6)
WS = np.concatenate([WS, (WS * [-1, 1])[::-1][1:-1]])
def f(p):
    x, y, z = abs(p[:, 0]), p[:, 1], p[:, 2]
    s = np.clip(x / .86, 0, 1.3) ** 2; s = np.minimum(s, 1)
    T = Tc(y) + (Tk(y) - Tc(y)) * s - Ks(y) * (softp(x - .87, .06) - .001)
    T = T - .012 * np.exp(-((x - .60 - .1 * (y + 1.4)) / .13) ** 2) * step((y + 2.1) / .4) * step((-.9 - y) / .3)          # valley between bonnet and wing
    near = (y < -.4) & (y > -1.5) & (x < .8); d = np.full(len(x), 1.); d[near] = sdpoly(WS, np.stack([x, y], 1)[near]); T = T - .11 * step(-d / .05)   # cowl under the glass
    hollow = .036 * step((y + .95) / .5) * step((1.0 - y) / .45) * np.exp(-((z - .57) / .15) ** 2)
    side = x - (Wd(y) - Sz(z) - hollow)
    ledge = .016 * step((x - .24) / .12) * step((z - (.500 + .085 * (x - .23))) / .03) * step((1 - x) / .1)               # brow under the lamps
    front = (Pf(x) + Gf(z) + ledge - y) / np.sqrt(1 + Pf.slope(x) ** 2)
    rear = (y - Rr(x) - Gr(z)) / np.sqrt(1 + Rr.slope(x) ** 2)
    low = smax(z - T, side, .055)
    side2 = (x - (Bg(y) - .55 * np.maximum(z - .87, -.03) - .75 * np.clip(z - .87, 0, 1) ** 2 * 1.0)) * .84
    top2 = z - (Zg(y) - Dg(y) * (x / .73) ** 2.2) - .006 * np.exp(-(x / .012) ** 2) * step((y + .5) / .1)
    cab = smax(top2, side2, .05); b = smin(low, cab, .006 + .07 * step((y - .75) / .5))
    b = smax(b, front, .05); b = smax(b, rear, .018); return smax(b, Bt(y) - z, .012)
def fin(p):                                          # body inside the C line: the surface sinks towards the line, that is the side intake
    q = p.copy(); q[:, 0] = q[:, 0] + dip(p); return f(q)
CL = spline(P2('-.88 .283 -.6 .288 -.3 .297 0 .318 .2 .35 .4 .405 .55 .472 .65 .545 .73 .645 .778 .75 .79 .845 .772 .92 .715 .99 .6 1.052 .4 1.105 .2 1.124 0 1.127 -.2 1.118 -.4 1.082 -.6 1.008 -.72 .945 -.83 .885'), n=8)
CP = np.concatenate([CL, [[-1.6, .885], [-1.6, .2], [-.95, .2]]])
def dip(p):
    d = sdline(CL, p[:, 1:])[1]; return .085 * step(1 - d / .30) * step((p[:, 1] - .05) / .45) * step((p[:, 2] - .36) / .15) * step((.835 - p[:, 2]) / .06)
def low_end(p): return step((p[:, 2] - .34) / .25)      # the intake runs out towards the sill
def scoop(p): return sdline(CL, p[:, 1:])[1] - .055 * low_end(p)
def grad(fn, p, h=.003):
    g = np.stack([fn(p + e) - fn(p - e) for e in np.eye(3) * h], 1); return g / (np.linalg.norm(g, axis=1, keepdims=True) + 1e-12)
def ray(o, d, n=90, fn=f):                           # first hit from outside, o -> o+d
    o, d = np.atleast_2d(A(o, float)), np.atleast_2d(A(d, float)); hit = np.full(len(o), 1.); todo = np.ones(len(o), bool)
    for i in range(1, n + 1):
        k = np.where(todo)[0]
        if not len(k): break
        m = k[fn(o[k] + d[k] * i / n) < 0]; hit[m] = i / n; todo[m] = False
    a, b = hit - 1 / n, hit.copy()
    for _ in range(22): c = (a + b) / 2; m = fn(o + d * c[:, None]) < 0; b = np.where(m, c, b); a = np.where(m, a, c)
    return o + d * b[:, None]
def on(view, uv, out=0, fn=f):                       # put 2D points on the body: s = (y,z), f/r = (x,z), t = (x,y)
    uv = np.atleast_2d(A(uv, float)); u, v = uv.T; o = np.zeros(len(u))
    if view == 's': P, D = np.stack([o + 1.3, u, v], 1), (-1.3, 0, 0)
    if view == 'f': P, D = np.stack([u, o - 2.6, v], 1), (0, 1.6, 0)
    if view == 'r': P, D = np.stack([u, o + 2.6, v], 1), (0, -1.6, 0)
    if view == 't': P, D = np.stack([u, v, o + 1.4], 1), (0, 0, -1)
    h = ray(P, np.tile(D, (len(u), 1)), 200, fn); return h + out * grad(fn, h) if out else h

# ---------- shell mesh: a box grid shot onto the body, right half mirrored later ----------
def grid():
    B0, B1 = A([0, -2.45, 0.]), A([1.15, 2.45, 1.38]); nx, ny, nz = 26, 150, 32; lx, ly, lz = [np.linspace(0, 1, n + 1) for n in (nx, ny, nz)]
    V, F, key = [], [], {}
    def vid(i, j, k):
        if (i, j, k) not in key: key[i, j, k] = len(V); V.append(B0 + (B1 - B0) * (lx[i], ly[j], lz[k]))
        return key[i, j, k]
    for i in range(nx):
        for j in range(ny): F += [[vid(i, j, nz), vid(i + 1, j, nz), vid(i + 1, j + 1, nz), vid(i, j + 1, nz)], [vid(i, j, 0), vid(i, j + 1, 0), vid(i + 1, j + 1, 0), vid(i + 1, j, 0)]]
        for k in range(nz): F += [[vid(i, 0, k), vid(i + 1, 0, k), vid(i + 1, 0, k + 1), vid(i, 0, k + 1)], [vid(i, ny, k), vid(i, ny, k + 1), vid(i + 1, ny, k + 1), vid(i + 1, ny, k)]]
    for j in range(ny):
        for k in range(nz): F += [[vid(nx, j, k), vid(nx, j + 1, k), vid(nx, j + 1, k + 1), vid(nx, j, k + 1)]]
    V = A(V); Q = np.stack([V[:, 0] * .6, V[:, 1] * .75, .45 + (V[:, 2] - .45) * .3], 1); return ray(V, Q - V), F
V, F = grid(); bad = f(V) > 1e-3; assert not bad.any(), (bad.sum(), V[bad][:12], f(V[bad][:12]))
bm = bmesh.new(); bv = [bm.verts.new(v) for v in V]
for q in F: bm.faces.new([bv[i] for i in q])
LAB = bm.faces.layers.int.new('lab'); bm.verts.ensure_lookup_table()

def cut(fn, where):                                  # split the shell along fn(points)=0, only near faces with where(points)
    bm.verts.index_update(); vs = list(bm.verts); P = A([v.co for v in vs]); w = where(P); s = np.full(len(P), 9.)
    if w.any(): s[w] = fn(P[w])
    ok = {v: w[i] for i, v in enumerate(vs)}; S = {v: (0 if abs(s[i]) < 6e-4 else math.copysign(1, s[i])) for i, v in enumerate(vs)}
    E = [e for e in bm.edges if ok[e.verts[0]] and ok[e.verts[1]] and S[e.verts[0]] * S[e.verts[1]] < 0]
    if not E: return
    a, b = A([e.verts[0].co for e in E]), A([e.verts[1].co for e in E]); sa = A([S[e.verts[0]] for e in E]); lo, hi = np.zeros(len(E)), np.ones(len(E))
    for _ in range(16): m = (lo + hi) / 2; r = np.sign(fn(a + (b - a) * m[:, None])) == sa; lo = np.where(r, m, lo); hi = np.where(r, hi, m)
    faces = set()
    for e, t in zip(E, lo):
        faces |= set(e.link_faces); _, n = bmesh.utils.edge_split(e, e.verts[0], float(t)); S[n] = 0; ok[n] = True
    todo = [g for g in faces] + [g for v in S if S[v] == 0 for g in v.link_faces if g not in faces]; seen = set()
    while todo:
        g = todo.pop()
        if g in seen or not g.is_valid: continue
        vs_ = list(g.verts); n = len(vs_); sg = [S[v] for v in vs_]
        if not (1 in sg and -1 in sg) or not all(ok[v] for v in vs_): seen.add(g); continue
        z = [i for i in range(n) if sg[i] == 0]; done = False
        for i, j in zip(z, z[1:] + [z[0] + n] if z else []):
            if j - i < 2 or (j - i) > n - 2: continue
            run = {sg[k % n] for k in range(i + 1, j)}
            if len(run - {0}) == 1:
                r = bmesh.utils.face_split(g, vs_[i], vs_[j % n])
                if r and r[0]: todo += [g, r[0]]; done = True; break
        if not done: seen.add(g)
AX = {'s': (1, 2), 'f': (0, 2), 'r': (0, 2), 't': (0, 1)}
WH = {'s': lambda p: p[:, 0] > .45, 'f': lambda p: p[:, 1] < -1.62, 'r': lambda p: p[:, 1] > 1.7, 't': lambda p: p[:, 2] > .5}
def cen(): fs = list(bm.faces); return fs, A([g.calc_center_median() for g in fs])
def region(view, poly, lab, off=0, extra=None):      # cut a closed outline and label the faces inside
    uv = AX[view]; fn = lambda p: sdpoly(poly, p[:, uv]) - off; wh = (lambda p: WH[view](p) & extra(p)) if extra else WH[view]
    lo, hi = poly.min(0) - .15, poly.max(0) + .15; near = lambda p: wh(p) & (p[:, uv] > lo).all(1) & (p[:, uv] < hi).all(1)
    if lab is None: return cut(fn, near)
    cut(fn, near); fs, c = cen(); m = near(c); m[m] = fn(c[m]) < 0
    for g, k in zip(fs, m):
        if k: g[LAB] = lab
def groove(view, line, extra=None, w=.0024):         # a 5 mm shut line
    uv = AX[view]; wh = lambda p: WH[view](p) & (extra(p) if extra else True); near = lambda p: wh(p) & (sdline(line, p[:, uv])[1] < .09)
    for s in (w, -w): cut(lambda p: sdline(line, p[:, uv])[0] + s, near)
    fs, c = cen(); m = wh(c); m[m] = sdline(line, c[m][:, uv])[1] < w
    for g, k in zip(fs, m):
        if k and g[LAB] in (0, 1): g[LAB] = 90

# labels: 0 paint, 1 paint inside the C line, others below
L = dict(horse=10, intake=11, intake2=12, lamp=13, wind=20, frame=21, side=22, pillar=23, cline=30, scoop=31, trim=40, tail=50, diff=51, tunnel=60, groove=90, floor=70, gone=99)
HS = spline(P2('0 .648 .07 .643 .135 .62 .178 .575 .198 .51 .2 .43 .19 .34 .172 .262 .145 .213 .1 .198 0 .196'), n=5); HS = np.concatenate([HS, (HS * [-1, 1])[::-1][1:-1]])
LA = spline(P2('.33 .640 .5 .657 .7 .674 .86 .686 .915 .683 .94 .655 .934 .612 .9 .578 .75 .560 .6 .551 .52 .557 .46 .575 .42 .60'), True, 5)
I1 = spline(P2('.36 .408 .45 .42 .7 .434 .86 .436 .9 .41 .925 .335 .905 .307 .6 .302 .39 .30 .337 .325 .332 .375'), True, 5)
I2 = spline(P2('.27 .252 .5 .262 .8 .271 .915 .272 .92 .24 .9 .215 .6 .208 .36 .208 .3 .222'), True, 5)
TP = spline(P2('0 .806 .3 .815 .5 .83 .7 .842 .8 .832 .875 .79 .925 .70 .95 .58 .952 .48 .935 .41 .89 .37 .8 .357 .65 .378 .5 .403 .3 .414 0 .418'), n=6); TP = np.concatenate([TP, (TP * [-1, 1])[::-1][1:-1]])
DF = np.concatenate([spline(P2('0 .398 .3 .394 .5 .38 .68 .345 .78 .29 .83 .22 .84 .13'), n=6), [[.84, 0], [-.84, 0]]])
SW = spline(P2('-.79 .884 -.69 .935 -.58 .992 -.4 1.058 -.2 1.094 0 1.103 .2 1.10 .4 1.081 .58 1.03 .69 .972 .745 .91 .762 .845 .755 .826 .6 .831 .4 .838 0 .853 -.4 .866 -.7 .876'), True, 5)
TN = spline(P2('.05 .99 .4 .99 .44 1.02 .435 1.4 .41 1.66 .37 1.70 .07 1.72 .045 1.66 .045 1.05'), True, 5)

for yc in (YF, YR):                                  # wheel openings
    R = .388; fn = lambda p, yc=yc: np.where(p[:, 2] > .355, np.hypot(p[:, 1] - yc, p[:, 2] - .355), abs(p[:, 1] - yc)) - R
    wh = lambda p, yc=yc: (p[:, 0] > .5) & (abs(p[:, 1] - yc) < .55) & (p[:, 2] < .85); cut(fn, wh); cut(lambda p: p[:, 0] - .60, lambda p, yc=yc: (p[:, 2] < .3) & (abs(p[:, 1] - yc) < .5) & (p[:, 0] > .4) & (p[:, 0] < .8))
    fs, c = cen(); m = wh(c); m[m] = (fn(c[m]) < 0) & (c[m][:, 0] > .6)
    for g, k in zip(fs, m):
        if k: g[LAB] = L['gone']
bmesh.ops.delete(bm, geom=[g for g in bm.faces if g[LAB] == 99], context='FACES')
hi = lambda p: p[:, 2] > .24
region('s', CP, 1, 0, lambda p: hi(p) & (p[:, 1] > -.93)); region('s', CP, None, .024, lambda p: hi(p) & (p[:, 1] > -.93))
region('s', SW, L['side'])
for l in ('.265 .838 .372 1.088', '.295 .838 .402 1.082', '-.565 .87 -.508 1.03', '-.592 .87 -.535 1.02'): ln = P2(l); cut(lambda p: sdline(ln, p[:, 1:])[0], lambda p: (p[:, 0] > .45) & (abs(p[:, 1] - ln[:, 1].min() * 0 - ln[:, 0].mean()) < .13) & (p[:, 2] > .82) & (p[:, 2] < 1.12))
cut(scoop, lambda p: (p[:, 0] > .45) & (p[:, 1] > .1) & (p[:, 2] > .34) & (p[:, 2] < .86) & (sdpoly(CP, p[:, 1:]) < .001))
hw = lambda p: (p[:, 2] > .72) & (p[:, 1] < -.3)
region('t', WS, L['frame'], .022, hw); region('t', WS, L['wind'], 0, hw)
region('f', HS, L['horse']); region('f', LA, L['lamp']); region('f', I1, L['intake']); region('f', I2, L['intake2'])
region('r', DF, L['diff']); region('r', TP, L['tail'])
cut(lambda p: p[:, 0] - .47, lambda p: (p[:, 1] > 1.9) & (p[:, 2] > .35) & (p[:, 2] < .86)); region('t', TN, L['tunnel'])
low1 = lambda p: p[:, 2] - (.262 + .02 * np.clip(p[:, 0], 0, 1)); cut(low1, lambda p: (p[:, 1] < -1.7) & (p[:, 2] < .4)); cut(lambda p: p[:, 2] - .272, lambda p: (abs(p[:, 1]) < 1.01) & (p[:, 2] < .4) & (p[:, 0] > .7))
for v, l, e in (('s', '-.862 .885 -.892 .76 -.899 .65 -.888 .5 -.868 .283', None), ('s', '.392 .836 .32 .70 .25 .58 .165 .42 .083 .274', None), ('t', '.165 -2.24 .3 -2.1 .4 -1.99 .5 -1.83 .6 -1.66 .7 -1.42 .75 -1.27 .772 -1.17 .762 -1.09 .745 -1.045', lambda p: p[:, 1] < -1),
                ('t', '.605 -.46 .57 0 .54 .45 .5 1.1 .46 1.8 .43 2.14', lambda p: p[:, 1] > -.5), ('t', '0 .445 .54 .445', lambda p: (p[:, 1] > .3) & (p[:, 1] < .6)), ('t', '.46 1.80 .6 1.80 .665 1.825 .72 1.89 .755 1.97 .765 2.03', lambda p: p[:, 1] > 1.7), ('t', '0 1.80 .46 1.80', lambda p: p[:, 1] > 1.7)):
    groove(v, spline(P2(l), n=6), e)

fs, c = cen(); sdC = sdpoly(CP, c[:, 1:]); dC = sdline(CL, c[:, 1:])[1]
for g, p, s, d in zip(fs, c, sdC, dC):
    k = g[LAB]; y, z = p[1], p[2]
    if k in (0, 90) and p[0] > .5 and 0 < s < .024 and d < .024 and z > .28: g[LAB] = L['cline']
    elif k in (0, 1) and ((y < -1.7 and low1(p[None])[0] < 0) or (abs(y) < 1.01 and z < .272)): g[LAB] = L['trim']
    elif k == 1 and y > .1 and z > .35 and scoop(p[None])[0] < 0: g[LAB] = L['scoop']
    elif k == L['side'] and (abs(y - .333 - (z - .96) * .428) < .015 or abs(y + .55 - (z - .945) * .36) < .0135): g[LAB] = L['pillar']
    if g[LAB] in (0, 40, 51) and g.normal.z < -.8 and z < .4: g[LAB] = L['floor']
    elif g[LAB] == 0 and s < 0 and p[0] > .5 and -.93 < y: g[LAB] = 1

# ---------- plain arrays: every label becomes shell, sunk floor and wall ----------
MATS = 'Paint Trim Black Carbon Glass Lens Accent Metal Headlight Brakelight Signal Plate Rim RimEdge Disc Tyre Tread Caliper'.split()
mats = {m: bpy.data.materials.new('m_' + m) for m in MATS}
SHOW = {'Paint': (.02, .15, .6), 'Glass': (.02, .03, .04), 'Metal': (.7, .7, .7), 'Brakelight': (.8, .02, .02), 'Lens': (.8, .85, .9), 'Plate': (.8, .8, .8)}
for k, m in mats.items(): m.diffuse_color = (*SHOW.get(k, (.03, .03, .03)), 1)
cols = {}
for n in ('body', 'wheel', 'caliper'): cols[n] = bpy.data.collections.new(n); bpy.context.scene.collection.children.link(cols[n])
def mesh(name, V, F, M, col='body', N=None, smooth=True, angle=35, mirror=False):   # M: one material name or one per face; N: per face None or list of normals
    V = [tuple(map(float, v)) for v in V]; F = [list(map(int, q)) for q in F]; M = [M] * len(F) if isinstance(M, str) else list(M); N = N or [None] * len(F)
    if mirror:
        n = len(V); mp = [i if abs(v[0]) < 1e-6 else None for i, v in enumerate(V)]
        for i in range(n):
            if mp[i] is None: mp[i] = len(V); V.append((-V[i][0], V[i][1], V[i][2]))
        F += [[mp[i] for i in q[::-1]] for q in F]; M += M; N += [None if a is None else [(-b[0], b[1], b[2]) for b in a[::-1]] for a in N]
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); used = sorted(set(M))
    for u in used: me.materials.append(mats[u])
    me.polygons.foreach_set('material_index', [used.index(m) for m in M]); me.polygons.foreach_set('use_smooth', [smooth] * len(F))
    if any(a is not None for a in N):
        sh = [a is not None for a in N]; ef = {}
        for i, q in enumerate(F):
            for a, b in zip(q, q[1:] + q[:1]): ef.setdefault((min(a, b), max(a, b)), []).append(i)
        fnm = [p.normal.copy() for p in me.polygons]
        me.edges.foreach_set('use_edge_sharp', [(lambda r: len(r) == 2 and (sh[r[0]] != sh[r[1]] or (not sh[r[0]] and fnm[r[0]].dot(fnm[r[1]]) < .8)))(ef.get(tuple(sorted(e.vertices)), [])) for e in me.edges])
        me.normals_split_custom_set([tuple(map(float, x)) for a, q in zip(N, F) for x in (a if a is not None else [(0, 0, 0)] * len(q))])
    elif smooth: me.set_sharp_from_angle(angle=math.radians(angle))
    o = bpy.data.objects.new(name, me); cols[col].objects.link(o); return o

bm.verts.index_update(); BV = A([v.co for v in bm.verts]); FL = [([v.index for v in g.verts], g[LAB]) for g in bm.faces]; bm.free()
# how each label is finished: (move rule, floor material, wall material)
back = lambda ax, d: (lambda p: p + A(ax) * d)
def tail(p): q = p.copy(); q[:, 1] -= .07 + .035 * step((.62 - q[:, 2]) / .15) * step((.62 - abs(q[:, 0])) / .1); return q
def tun(p): q = p.copy(); q[:, 2] = np.minimum(q[:, 2] - .012, .885 - .03 * (q[:, 1] - 1)); return q
def dipped(p): q = p.copy(); q[:, 0] -= dip(p); return q
def inn(d, fn=f): return lambda p: p - d * grad(fn, p)
RULE = {10: (back((0, 1, 0), .055), 'Black', 'Trim'), 11: (back((0, 1, 0), .09), 'Black', 'Black'), 12: (back((0, 1, 0), .07), 'Black', 'Trim'), 13: (back((0, 1, 0), .05), 'Trim', 'Trim'),
        20: (inn(.004), 'Glass', 'Trim'), 21: (inn(.002), 'Trim', 'Trim'), 22: (inn(.008), 'Glass', 'Trim'), 23: (inn(.004), 'Trim', 'Trim'), 30: (inn(-.004), 'Metal', 'Metal'), 1: (dipped, 'Paint', 'Black'), 31: (lambda p: dipped(p) - np.outer(.05 * low_end(p), [1, 0, 0]), 'Black', 'Black'),
        50: (tail, 'Black', 'Paint'), 51: (back((0, -1, 0), .06), 'Black', 'Trim'), 60: (tun, 'Black', 'Trim'), 90: (None, 'Black', 'Black')}
SMOOTH = {0: f, 40: f, 20: f, 21: f, 22: f, 23: f, 30: f, 1: fin}
def build_shell():
    V, F, M, N, idx = [], [], [], [], {}; G = {0: grad(f, BV), 1: grad(fin, dipped(BV))}
    pos = {0: BV}; dd = np.zeros(len(BV), bool)
    for q, k in FL:
        if k in (1, 31): dd[q] = True
    for k, r in RULE.items(): pos[k] = r[0](BV) if r[0] else np.where(dd[:, None], dipped(BV) - .007 * G[1], BV - .007 * G[0])
    def vid(i, k):
        p = pos.get(k, BV)[i]; p = A([0 if abs(BV[i][0]) < 1e-6 else p[0], p[1], p[2]]); key = (i, *np.round(p, 5))
        if key not in idx: idx[key] = len(V); V.append(p)
        return idx[key]
    edges = {}
    for q, k in FL:
        key = k if k in RULE else 0; ff = [vid(i, key) for i in q]; ctr = BV[q].mean(0)
        mat = RULE[k][1] if k in RULE else {0: 'Paint', 40: 'Trim', 70: 'Black'}[k]
        if k == 50: mat = 'Trim' if ctr[0] < .47 else 'Black'
        F.append(ff); M.append(mat); N.append([G[1 if k == 1 else 0][i] for i in q] if k in SMOOTH else None)
        for a, b in zip(q, q[1:] + q[:1]): edges.setdefault((min(a, b), max(a, b)), []).append((a, b, key))
    for e in edges.values():                         # walls between neighbours that moved differently
        if len(e) != 2 or e[0][2] == e[1][2]: continue
        (a, b, k), (_, _, m) = e; dn, up = (k, m)
        w = [vid(b, k), vid(a, k), vid(a, m), vid(b, m)]; w = [v for i, v in enumerate(w) if v not in w[:i]]
        if len(w) < 3: continue
        own = max(k, m) if max(k, m) != 90 else 90; F.append(w); M.append(RULE[own][2] if own in RULE else 'Black'); N.append(None)
    for yc in (YF, YR):                              # wheel wells
        n = 28; an = np.linspace(0, math.pi, n + 1); ring = [(yc + .388 * math.cos(t), .355 + .388 * math.sin(t)) for t in an]; ring = [(yc + .388, .13)] + ring + [(yc - .388, .13)]
        rw = on('s', [(y, max(z, .16)) for y, z in ring]); b = len(V); m = len(ring)
        V += [A([rw[i][0] - .004, y, z]) for i, (y, z) in enumerate(ring)] + [A([.60, y, z]) for y, z in ring]
        for i in range(m - 1): F.append([b + i, b + i + m, b + i + m + 1, b + i + 1]); M.append('Black'); N.append(None)
        F.append([b + m + i for i in range(m)][::-1]); M.append('Black'); N.append(None)
    for u in sorted(set(M)):                         # one object per material, the light version thins each on its own
        k = [i for i in range(len(F)) if M[i] == u]; ids = sorted({i for j in k for i in F[j]}); at = {i: n for n, i in enumerate(ids)}
        mesh('shell ' + u, [V[i] for i in ids], [[at[i] for i in F[j]] for j in k], u, N=[N[j] for j in k], mirror=True)
build_shell()

# ---------- helpers for the added parts ----------
def sweep(name, path, prof, mat, up=None, closed=False, mirror=False, cap=True, col='body', taper=None):  # profile (side, up) along a 3D path
    P = A(path, float); n = len(P); T = (np.roll(P, -1, 0) - np.roll(P, 1, 0)) if closed else np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True)
    U = np.tile(A((0, 0, 1.) if up is None else up, float), (n, 1)) if up is None or np.ndim(up) == 1 else A(up); S = np.cross(T, U); S /= np.linalg.norm(S, axis=1, keepdims=True); U = np.cross(S, T)
    m = len(prof); t = np.ones(n) if taper is None else A(taper); V = [P[i] + S[i] * a * t[i] + U[i] * b * t[i] for i in range(n) for a, b in prof]
    F = [[i * m + j, i * m + (j + 1) % m, ((i + 1) % n) * m + (j + 1) % m, ((i + 1) % n) * m + j] for i in range(n if closed else n - 1) for j in range(m)]
    if cap and not closed: F += [list(range(m))[::-1], [(n - 1) * m + j for j in range(m)]]
    a2 = sum(prof[j][0] * prof[(j + 1) % m][1] - prof[(j + 1) % m][0] * prof[j][1] for j in range(m))
    if a2 < 0: F = [q[::-1] for q in F]
    return mesh(name, V, F, mat, col, mirror=mirror)
def rect(w, h, y0=0): return [(-w / 2, y0), (w / 2, y0), (w / 2, y0 + h), (-w / 2, y0 + h)]
def box(name, c, s, mat, mirror=False, rot=None, bev=.0, col='body'):
    b = bmesh.new(); bmesh.ops.create_cube(b, size=1); bmesh.ops.scale(b, vec=s, verts=b.verts)
    if bev: bmesh.ops.bevel(b, geom=list(b.edges), offset=bev, segments=2, affect='EDGES', profile=.5)
    V = A([v.co for v in b.verts]); b.verts.index_update(); F = [[v.index for v in q.verts] for q in b.faces]; b.free()
    if rot is not None:
        a = math.radians(rot[1]); i, j = {'x': (1, 2), 'y': (2, 0), 'z': (0, 1)}[rot[0]]; R = np.eye(3); R[i, i] = R[j, j] = math.cos(a); R[i, j], R[j, i] = -math.sin(a), math.sin(a); V = V @ R.T
    return mesh(name, V + A(c), F, mat, col, mirror=mirror)
def clipgrid(name, poly, view, dx, dz, w, depth, mat, mirror=True, xmin=None):       # diamond mesh ribbons inside an outline, lying behind the opening
    segs = []; lo, hi = poly.min(0), poly.max(0); W_ = hi[0] - lo[0] + hi[1] - lo[1]
    for sg in (1, -1):
        for k in np.arange(-W_ / dx - 2, W_ / dx * 2 + 2):
            t = np.linspace(lo[1], hi[1], 25); x = lo[0] + k * dx + sg * (t - lo[1]) * dx / dz; q = np.stack([x, t], 1); m = sdpoly(poly, q) < -.002
            if xmin is not None: m &= x >= xmin
            i = 0
            while i < 25:
                if m[i]:
                    j = i
                    while j + 1 < 25 and m[j + 1]: j += 1
                    if j > i: segs.append((q[i], q[j]))
                    i = j
                i += 1
    V, F = [], []; Q = [np.stack([a + (b - a) * t for t in np.linspace(0, 1, max(2, int(np.hypot(*(b - a)) / .09) + 1))]) for a, b in segs]
    P = np.split(on(view, np.concatenate(Q)), np.cumsum([len(q) for q in Q])[:-1])
    for (a, b), p in zip(segs, P):
        n = len(p); p[:, 1] += depth if view == 'f' else -depth
        d = (b - a) / np.hypot(*(b - a)); s = A([-d[1], 0, d[0]]) * w / 2; i0 = len(V)
        for r in p: V += [r - s, r + s]
        for i in range(n - 1): z = i0 + 2 * i; q4 = [z, z + 2, z + 3, z + 1]; F.append(q4 if (view == 'f') else q4[::-1])
    return mesh(name, V, F, mat, mirror=mirror, smooth=False)

# ---------- front ----------
h = on('f', HS); sweep('horseshoe', h + A([0, -.004, 0]), [(-.013, -.004), (.005, -.004), (.004, .008), (-.004, .013), (-.012, .008)], 'Metal', up=(0, -1, 0), closed=True)
clipgrid('horse mesh', HS, 'f', .034, .024, .0045, .03, 'Metal', mirror=False)
clipgrid('intake mesh', I1, 'f', .05, .03, .005, .035, 'Trim'); clipgrid('intake2 mesh', I2, 'f', .06, .03, .005, .03, 'Trim')
q = np.stack([np.linspace(.335, .915, 16), .2885 + .004 * np.linspace(0, 1, 16)], 1); sweep('blade', on('f', q) + A([0, -.004, 0]), rect(.009, .008), 'Metal', up=(0, -1, 0), mirror=True)
for i, (x, z) in enumerate(((.575, .612), (.672, .622), (.768, .633), (.862, .642))):
    p = on('f', [(x, z)])[0] + A([0, .026, 0]); sl = math.degrees(math.atan(Pf.slope(x)))
    box(f'lamp ring {i}', p, (.082, .03, .070), 'Black', True, ('z', sl), .012); box(f'lamp {i}', p + A([math.sin(math.radians(sl)), -math.cos(math.radians(sl)), 0]) * .010, (.056, .018, .044), 'Headlight', True, ('z', sl), .007)
    box(f'lamp cover {i}', p + A([math.sin(math.radians(sl)), -math.cos(math.radians(sl)), 0]) * .022, (.064, .004, .052), 'Lens', True, ('z', sl))
q = np.stack([np.linspace(.50, .90, 14), np.linspace(.571, .598, 14)], 1); sweep('drl', on('f', q) + A([0, .016, 0]), rect(.007, .006), 'Headlight', up=(0, -1, 0), mirror=True)
q = spline(P2('0 -1.375 .2 -1.34 .35 -1.27 .5 -1.165 .6 -1.07'), n=5); sweep('wiper', on('t', q, .010), rect(.014, .012), 'Black', up=(0, 0, 1))
# splitter
q = spline(P2('0 -2.318 .2 -2.302 .4 -2.243 .6 -2.165 .8 -2.04 .9 -1.947 .97 -1.85 1 -1.765'), n=5); q = np.concatenate([(q * [-1, 1])[::-1][:-1], q]); sweep('splitter', np.column_stack([q * [.985, 1] + A([0, .02]), np.full(len(q), .158)]), rect(.05, .014), 'Carbon')

# ---------- side ----------
def handle():
    q = [(.18 + .115 * math.cos(t), .69 + .036 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 24, endpoint=False)]; p = on('s', q, .002, fin); V = list(p) + [p.mean(0) - A([.016, 0, 0])]
    mesh('handle cup', V, [[i, (i + 1) % 24, 24] for i in range(24)], 'Black', mirror=True); q = np.stack([np.linspace(.09, .27, 9), np.full(9, .69)], 1); sweep('handle', on('s', q, .004, fin), rect(.026, .012), 'Paint', up=(1, 0, 0), mirror=True, taper=[.5, .85, 1, 1, 1, 1, 1, .85, .5])
handle()
def blob(name, sec, mat, mirror=True):               # rings of points, closed with fans
    n = len(sec[0]); V = [p for r in sec for p in r]; F = [[i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j] for i in range(len(sec) - 1) for j in range(n)]; F += [list(range(n))[::-1], [(len(sec) - 1) * n + j for j in range(n)]]
    o = mesh(name, V, F, mat, mirror=mirror); b = bmesh.new(); b.from_mesh(o.data); bmesh.ops.recalc_face_normals(b, faces=b.faces); b.to_mesh(o.data); b.free(); o.data.set_sharp_from_angle(angle=math.radians(50)); return o
sec = []
for x, y0, y1, z0, z1 in ((.955, -.70, -.62, .905, .94), (.962, -.735, -.60, .88, .972), (.985, -.75, -.59, .866, .985), (1.03, -.738, -.578, .859, .979), (1.08, -.70, -.562, .864, .957), (1.12, -.655, -.55, .878, .933), (1.145, -.61, -.543, .895, .915)):
    cy, cz, a, b_ = (y0 + y1) / 2, (z0 + z1) / 2, (y1 - y0) / 2, (z1 - z0) / 2; sec.append([(x, cy + a * np.sign(math.cos(t)) * abs(math.cos(t)) ** .8, cz + b_ * np.sign(math.sin(t)) * abs(math.sin(t)) ** .8) for t in np.linspace(0, 2 * math.pi, 18, endpoint=False)])
blob('mirror', sec, 'Trim'); sweep('mirror arm', [(.90, -.70, .845), (.945, -.70, .862), (.985, -.695, .885)], rect(.07, .016, -.008), 'Trim', up=(0, 0, 1), mirror=True)
sec = [[(1.0 + 0 * t, -.594 + .0, .0)] for t in (0,)]
V = [(x, y - .002, z) for x, y, z in [(.97, -.598, .885), (1.05, -.572, .872), (1.115, -.549, .885), (1.12, -.548, .925), (1.06, -.569, .965), (.98, -.592, .97)]]; mesh('mirror glass', [(x, y + .012, z) for x, y, z in V], [[0, 1, 2, 3, 4, 5]], 'Metal', mirror=True)
q = np.stack([np.linspace(-.955, .975, 40), np.full(40, .112)], 1); w = Wd(q[:, 0]) - .03 - .03 * (1 - step((q[:, 0] + .955) / .25)); sweep('skirt', np.column_stack([w, q[:, 0], q[:, 1]]), [(-.05, -.008), (.010, -.008), (.010, .006), (-.05, .02)], 'Black', mirror=True)

# ---------- tail ----------
def rl(x): return float(pchip(A([0, .2, .3, .5, .6, .7, .8, .85, .9]), A([2.236, 2.227, 2.213, 2.172, 2.142, 2.102, 2.055, 2.03, 2.]), A([abs(x)]))[0])
xs = np.linspace(-.83, .83, 61); sweep('light bar body', [(x, rl(x) - .035, .683) for x in xs], [(-.034, -.05), (.034, -.05), (.024, .026), (-.024, .026)], 'Trim', up=(0, 1, 0))
sweep('light bar', [(x, rl(x) - .009, .683) for x in np.linspace(-.815, .815, 61)], rect(.022, .012), 'Brakelight', up=(0, 1, 0))
for z in (.704, .662): sweep('light bar edge', [(x, rl(x) - .012, z) for x in np.linspace(-.82, .82, 61)], rect(.008, .009), 'Metal', up=(0, 1, 0))
xs = np.linspace(.50, .85, 14); sweep('lamp wing', [(x, rl(x) - .055, .683) for x in xs], [(-.044, -.02), (.044, -.02), (.034, .012), (-.034, .012)], 'Brakelight', up=(0, 1, 0), mirror=True, taper=np.linspace(1, .75, 14))
clipgrid('tail mesh', TP * .985 + A([0, .009]), 'r', .052, .03, .0055, .05, 'Trim', xmin=.478)
mesh('plate', [(-.24, 2.146, .50), (.24, 2.146, .50), (.24, 2.152, .585), (-.24, 2.152, .585)], [[1, 0, 3, 2]], 'Plate')
q = P2('-.36 .485 -.30 .60 -.25 .628 .25 .628 .30 .60 .36 .485'); sweep('plate frame', [(x, 2.15 - .12 * x * x, z) for x, z in q], rect(.016, .05, -.04), 'Trim', up=(0, 1, 0))
def frame(name, out, inn_, y0, y1, mat, inner):      # tube with walls: outline out/inn in x,z
    n = len(out); V = [(x, y1, z) for x, z in out] + [(x, y1, z) for x, z in inn_] + [(x, y0, z) for x, z in inn_] + [(x, y0, z) for x, z in out]; F, M = [], []
    for i in range(n):
        j = (i + 1) % n; F += [[i, j, n + j, n + i], [n + i, n + j, 2 * n + j, 2 * n + i], [3 * n + i, 3 * n + j, j, i]]; M += [mat] * 3
    F.append([2 * n + i for i in range(n)]); M.append(inner); o = mesh(name, V, F, M, mirror=False); b = bmesh.new(); b.from_mesh(o.data)
    a = sum(out[i][0] * out[(i + 1) % n][1] - out[(i + 1) % n][0] * out[i][1] for i in range(n))
    if a > 0: bmesh.ops.reverse_faces(b, faces=b.faces)
    b.to_mesh(o.data); b.free()
for s in (1, -1):
    o_ = [(x * s, z) for x, z in P2('.012 .335 .035 .372 .06 .383 .235 .383 .262 .37 .268 .35 .2 .262 .175 .243 .065 .243 .045 .255')]; c = A(o_).mean(0); i_ = [tuple(c + (A(p) - c) * A([.84, .76])) for p in o_]; frame('exhaust', o_, i_, 2.0, 2.185, 'Metal', 'Black'); box('exhaust bar', (.14 * s, 2.14, .313), (.014, .05, .12), 'Metal')
q = spline(P2('0 .228 .17 .228 .23 .262 .29 .335 .34 .356 .5 .345 .66 .318 .76 .262 .81 .20'), n=6); q = np.concatenate([(q * [-1, 1])[::-1][:-1], q]); sweep('diffuser lip', [(x, 2.20 - .30 * x * x, z) for x, z in q], rect(.012, .06, -.045), 'Metal', up=(0, 1, 0))
for x in (.33, .48, .635): mesh('fin', *(lambda P: ([(x + s, y, z) for s in (-.006, .006) for y, z in P], [[0, 1, 2, 3], [7, 6, 5, 4], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]]))([(1.75, .30), (1.75, .15), (2.10 - .2 * x * x, .165), (2.19 - .3 * x * x, .335)]), 'Carbon', mirror=True)
# engine covers in the open deck
for i in (-1, 1):
    box('engine', (.245 * i, 1.17, .905), (.20, .28, .05), 'Metal', rot=('x', -4), bev=.018)
    for k in range(3): box('engine rib', (.245 * i + (k - 1) * .055, 1.165, .931), (.02, .22, .012), 'Trim', rot=('x', -4))

# ---------- interior: seats, dash, wheel, seen through dark glass ----------
for s in (1, -1):
    box('interior seat', (.36 * s, .02, .36), (.46, .52, .16), 'Accent', bev=.05); box('interior seat back', (.36 * s, .30, .66), (.44, .14, .62), 'Accent', rot=('x', -16), bev=.05); box('interior head rest', (.36 * s, .41, 1.0), (.24, .09, .14), 'Accent', rot=('x', -14), bev=.035)
box('interior dash', (0, -.80, .74), (1.40, .42, .13), 'Black', bev=.04); box('interior console', (0, -.25, .48), (.18, 1.0, .22), 'Trim', bev=.03); box('interior bulkhead', (0, .55, .72), (1.36, .05, .74), 'Black'); box('interior cabin floor', (0, -.2, .26), (1.5, 1.6, .02), 'Black')
t = np.linspace(0, 2 * math.pi, 28, endpoint=False); sweep('interior steering', np.column_stack([.36 + .175 * np.cos(t), -.56 + .055 * np.sin(t), .80 + .165 * np.sin(t)]), [(.013 * math.cos(a), .013 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 6, endpoint=False)], 'Black', up=(0, -.95, .3), closed=True)

# ---------- wheel: outer face +X ----------
def lathe(name, prof, mat, n=56, col='wheel'):       # prof: (x, r) from inside to outside
    m = len(prof); V = [(x, r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n) for x, r in prof]
    F = [[i * m + j, i * m + j + 1, ((i + 1) % n) * m + j + 1, ((i + 1) % n) * m + j] for i in range(n) for j in range(m - 1)]
    M = mat if isinstance(mat, str) else [mat[j] for i in range(n) for j in range(m - 1)]; return mesh(name, V, F, M, col, angle=40)
w, R, r = FW / 2, FR, .262
lathe('tyre', [(-.118, r - .004), (-w + .004, r + .02), (-w, R - .04), (-w + .012, R - .012), (-w + .034, R - .0015), (-.03, R), (.03, R), (w - .034, R - .0015), (w - .012, R - .012), (w, R - .04), (w - .004, r + .02), (.122, r - .004)], ['Tyre'] * 4 + ['Tread'] * 3 + ['Tyre'] * 4)
lathe('rim', [(-.118, r), (-.115, r - .016), (.08, r - .026), (.112, r - .018), (.124, r - .012), (.127, r - .004), (.122, r + .001)], ['Rim'] * 3 + ['RimEdge'] * 3)
lathe('disc', [(.0, .07), (.0, .198), (.03, .198), (.03, .075), (.05, .07)], 'Disc', 40); lathe('back', [(-.03, .0001), (-.03, .235)], 'Tread', 28)
lathe('hub', [(.04, .062), (.092, .058), (.098, .05), (.098, .034), (.106, .03), (.106, .0001)], ['Rim', 'Rim', 'RimEdge', 'Rim', 'RimEdge'], 25)
def spokes():
    V, F, M = [], [], []
    def spoke(pts):                                  # (r, angle, half width, x of the face)
        b = len(V); P = [A([x, q * math.cos(a), q * math.sin(a)]) for q, a, h, x in pts]
        for i, (q, a, h, x) in enumerate(pts):
            t = P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]; t /= np.linalg.norm(t); s = np.cross([1, 0, 0], t); s /= np.linalg.norm(s)
            V.extend([P[i] - s * h * 1.05 - A([.032, 0, 0]), P[i] - s * h - A([.004, 0, 0]), P[i] - s * h * .7, P[i] + s * h * .7, P[i] + s * h - A([.004, 0, 0]), P[i] + s * h * 1.05 - A([.032, 0, 0])])
        for i in range(len(pts) - 1):
            for j in range(5): F.append([b + 6 * i + j, b + 6 * i + 6 + j, b + 6 * i + 7 + j, b + 6 * i + 1 + j]); M.append('RimEdge' if j == 2 else 'Rim')
    for k in range(5):
        a = 2 * math.pi * k / 5 + math.pi / 2
        for s in (1, -1):                            # five Y pairs, the arms leave the stem in a curve
            spoke([(.045, a, .017, .097), (.10, a + s * .05, .013, .101), (.15, a + s * .13, .0105, .106), (.20, a + s * .215, .0095, .112), (.252, a + s * .275, .011, .119)])
            spoke([(.135, a + s * .105, .008, .104), (.17, a + s * .27, .0085, .108), (.21, a + s * .40, .0085, .113), (.252, a + s * .475, .0105, .119)])
    mesh('spokes', V, F, M, 'wheel', angle=30)
spokes()
def caliper():
    n = 9; an = np.linspace(-.62, .62, n) + math.pi; V, F = [], []          # sits behind the axle on the front wheel
    for t in an:
        for x, q in ((-.035, .125), (.052, .125), (.064, .14), (.064, .195), (.052, .214), (-.035, .214)): V.append((x, -q * math.cos(t), q * math.sin(t)))
    F = [[i * 6 + j, i * 6 + (j + 1) % 6, (i + 1) * 6 + (j + 1) % 6, (i + 1) * 6 + j] for i in range(n - 1) for j in range(6)] + [list(range(6))[::-1], [(n - 1) * 6 + j for j in range(6)]]
    o = mesh('caliper', V, F, 'Caliper', 'caliper'); b = bmesh.new(); b.from_mesh(o.data); bmesh.ops.recalc_face_normals(b, faces=b.faces); b.to_mesh(o.data); b.free()
caliper()

# ---------- save ----------
json.dump({'name': 'Bugatti Chiron', 'length': 4.544, 'width': 2.038, 'height': 1.212, 'wheelbase': WB, 'front': {'x': FX, 'r': FR, 'w': FW}, 'rear': {'x': RX, 'r': RR, 'w': RW},
           'lamps': [[-.815, -.5, .683, round(rl(.66), 3), .012], [-.5, 0, .683, round(rl(.25), 3), .012], [0, .5, .683, round(rl(.25), 3), .012], [.5, .815, .683, round(rl(.66), 3), .012]], 'exhaust': [[-.14, 2.19, .313], [.14, 2.19, .313]]}, open('spec.json', 'w'), indent=1)
for n, c in cols.items(): print(n, 'triangles', sum(len(p.vertices) - 2 for o in c.objects for p in o.data.polygons))
bpy.data.scenes[0].unit_settings.system = 'METRIC'
for n in ('Cube', 'Camera', 'Light'):
    if n in bpy.data.objects: bpy.data.objects.remove(bpy.data.objects[n])
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('car.blend'))
