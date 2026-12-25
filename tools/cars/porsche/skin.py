# The body skin of the 992 GT3 RS: one smooth implicit surface traced from the blueprint, meshed, then cut along panel lines.
# Metres, z up, nose to -y. Works on the half x >= 0; model.py mirrors it.
import os, hashlib, numpy as np
from scipy.interpolate import PchipInterpolator as P1, RectBivariateSpline as R2
from scipy.ndimage import gaussian_filter as blur

def curve(pts): a = np.array(pts, float); return P1(a[:, 0], a[:, 1], extrapolate=True)
Y, X, ZZ = np.arange(-2.7, 2.7, .02), np.arange(-1.2, 1.21, .02), np.arange(-.1, 1.61, .02)
def table(rows, cols, keys, fs, sig, sym=False):
    """fs[k](rows) gives the value at column keys[k]; smooth both ways"""
    K = np.array([f(rows) for f in fs]).T
    q = P1(keys, K, axis=1, extrapolate=True)(np.abs(cols) if sym else np.clip(cols, keys[0], keys[-1]))
    t = R2(rows, cols, blur(q, (sig[0] / .02, sig[1] / .02), mode='nearest'), kx=3, ky=3)
    return t, R2(rows, cols, 1 / np.sqrt(1 + t(rows, cols, dx=1) ** 2 + t(rows, cols, dy=1) ** 2), kx=1, ky=1)

# --- lower body, height over (y, x)
hood = [(-2.7,.20),(-2.4,.385),(-2.27,.465),(-2.2,.503),(-2.1,.555),(-2.0,.602),(-1.8,.672),(-1.6,.73),(-1.4,.785),(-1.2,.835),(-1.0,.878),(-.9,.89),(-.7,.89)]
deck = [(1.2,.93),(1.7,.93),(1.9,.915),(2.0,.905),(2.08,.912),(2.14,.936),(2.19,.965),(2.3,.985),(2.7,1.0)]
T0 = curve(hood + deck)
T25 = curve([(y, z - .006) for y, z in hood] + deck)
T45 = curve([(-2.7,.17),(-2.4,.36),(-2.27,.44),(-2.1,.535),(-2.0,.578),(-1.8,.652),(-1.6,.72),(-1.4,.778),(-1.2,.824),(-1.0,.862),(-.85,.88),(1.2,.93),(1.7,.93),(1.9,.913),(2.0,.902),(2.08,.910),(2.14,.934),(2.19,.962),(2.3,.985),(2.7,1.0)])
T57 = lambda y: np.where(y < .5, T45(y) * .5 + T69(y) * .5, T45(y) - .006 + .004 * np.clip((1.7 - y) / .5, 0, 1))
T69 = curve([(-2.7,.10),(-2.4,.30),(-2.2,.42),(-2.0,.525),(-1.9,.580),(-1.8,.645),(-1.7,.715),(-1.6,.773),(-1.5,.808),(-1.4,.829),(-1.2,.856),(-1.0,.876),(-.7,.888),(0,.895),(.5,.912),(.8,.93),(1.2,.945),(1.5,.94),(1.7,.922),(1.9,.888),(2.05,.862),(2.19,.845),(2.4,.82),(2.7,.80)])
T82 = curve([(-2.7,.02),(-2.2,.33),(-2.0,.47),(-1.9,.525),(-1.8,.585),(-1.7,.655),(-1.6,.722),(-1.5,.768),(-1.4,.796),(-1.2,.823),(-1.0,.834),(-.7,.832),(0,.835),(.4,.85),(.8,.888),(1.2,.905),(1.5,.900),(1.7,.878),(1.9,.842),(2.05,.812),(2.2,.79),(2.7,.75)])
T95 = curve([(-2.7,-.1),(-2.2,.22),(-2.0,.38),(-1.8,.48),(-1.6,.615),(-1.4,.72),(-1.2,.755),(-1.0,.74),(-.7,.70),(0,.70),(.4,.72),(.8,.80),(1.2,.825),(1.5,.81),(1.7,.78),(2.0,.73),(2.7,.62)])
TL = table(Y, X, [0,.25,.45,.57,.69,.82,.95,1.2], [T0,T25,T45,T57,T69,T82,T95,lambda y: T95(y) - .28], (.03,.035), True)
# --- lower body, half width over (y, z)
plan = curve([(-2.7,.80),(-2.1,.84),(-1.9,.872),(-1.7,.900),(-1.5,.927),(-1.23,.944),(-1.0,.935),(-.85,.912),(-.7,.884),(-.5,.866),(-.2,.860),(.2,.860),(.4,.868),(.6,.896),(.75,.930),(.9,.945),(1.2,.950),(1.5,.945),(1.7,.918),(1.9,.880),(2.1,.835),(2.3,.79),(2.7,.70)])
arch = curve([(-2.7,1),(-.95,1),(-.6,0),(.35,0),(.8,1),(2.7,1)])
def off(d, a): return lambda y: plan(y) + d * (1 - arch(y)) + a * arch(y)
SL = table(Y, ZZ, [-.1,.1,.2,.32,.46,.62,.72,.80,.90,1.05,1.6], [off(*q) for q in ((-.02,-.02),(-.005,-.012),(0,-.006),(-.008,-.006),(-.012,-.004),(0,0),(-.010,0),(-.022,-.006),(-.05,-.03),(-.10,-.08),(-.3,-.3))], (.04,.022))
# --- nose and tail, y over (x, z)
nz = curve([(-.1,.12),(.1,.10),(.2,.08),(.28,.05),(.34,.022),(.42,0),(.48,.012),(.55,.05),(.65,.12),(1.6,1)])
def nose(z): return lambda x: -2.268 + .50 * (np.abs(x) / .83) ** 2.7 + nz(z)
zk = [-.1,.1,.2,.28,.34,.42,.48,.55,.65,1.6]
NO = table(X, ZZ, zk, [nose(z) for z in zk], (.03,.02))
tz = [(-.1,2.12),(.1,2.14),(.2,2.21),(.28,2.275),(.40,2.295),(.55,2.297),(.62,2.308),(.68,2.302),(.73,2.265),(.765,2.215),(.80,2.187),(.84,2.170),(.90,2.176),(.95,2.192),(1.6,2.2)]
def tail(y0): return lambda x: y0 - .27 * (np.abs(x) / .82) ** 2.7
TA = table(X, ZZ, [z for z, _ in tz], [tail(y) for _, y in tz], (.03,.008))
# --- greenhouse
Zc = curve([(-2.7,-.2),(-1.2,.735),(-1.0,.845),(-.9,.898),(-.7,1.0),(-.5,1.10),(-.3,1.196),(-.2,1.238),(-.1,1.268),(0,1.287),(.15,1.303),(.3,1.307),(.5,1.299),(.7,1.275),(.9,1.235),(1.1,1.18),(1.3,1.12),(1.5,1.058),(1.6,1.025),(1.75,.97),(1.9,.915),(2.1,.84),(2.7,.6)])
fall = curve([(-2.7,1),(-.9,1),(-.2,.5),(.25,0),(2.7,0)])
def green(x): return lambda y: Zc(y - .19 * (x / .65) ** 2.3 * fall(y)) - .15 * x * x
gx = [0,.1,.2,.3,.4,.5,.6,.7,.85,1.2]
TG = table(Y, X, gx, [green(x) for x in gx], (.035,.02), True)
gp = curve([(-2.7,.66),(-1.1,.70),(-.7,.722),(0,.727),(.4,.717),(.8,.683),(1.0,.655),(1.2,.622),(1.5,.572),(1.8,.525),(2.1,.48),(2.7,.4)])
def tum(z): return lambda y: gp(y) - .27 * (z - .9) - .55 * max(z - .9, 0) ** 2
gz = [-.1,.8,.9,1.0,1.1,1.2,1.3,1.6]
SG = table(Y, ZZ, gz, [tum(z) for z in gz], (.05,.02))

def smax(a, b, r): h = np.maximum(r - np.abs(a - b), 0) / r; return np.maximum(a, b) + h ** 3 * r / 6
def smin(a, b, r): return -smax(-a, -b, r)
def height(t, u, v, w): return (w - t[0].ev(u, v)) * t[1].ev(u, v)
def F(p):
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    f = smax(height(TL, y, x, z), height(SL, y, z, np.abs(x)), .10)
    f = smax(f, -height(NO, x, z, y), .13); f = smax(f, .11 + .16 * np.maximum(y - 1.6, 0) ** 1.15 - z, .03)
    g = smax(height(TG, y, x, z), height(SG, y, z, np.abs(x)), .13); g = smax(g, .5 - z, .05)
    return smax(smin(f, g, np.interp(y, [-1.0, .2, .8, 1.4, 1.8, 2.0], [.035, .035, .12, .30, .2, .1])), height(TA, x, z, y), .014)
def grad(p, e=.002): return np.stack([F(p + d) - F(p - d) for d in np.eye(3) * e], -1) / (2 * e)
def settle(p, n=4):
    p = p.copy()
    for _ in range(n):
        f = F(p); g = np.stack([F(p + d) - f for d in np.eye(3) * .001], -1) / .001; p -= (f / np.maximum((g * g).sum(-1), .05))[:, None] * g
    return p
def normals(p): g = grad(p, .003); return g / np.linalg.norm(g, axis=-1, keepdims=True)

def mesh(h=.034):
    """surface nets, then slide the points until the grid is even and lies on F = 0"""
    ax = [None, np.arange(-2.42, 2.45, h), np.arange(.0, 1.42, h)]
    ax[0] = (np.arange(-3, round(1.02 / h)) + .5) * h
    G = np.stack(np.meshgrid(*ax, indexing='ij'), -1); f = F(G); s = f < 0; n = f.shape
    acc, cnt = np.zeros((n[0]-1, n[1]-1, n[2]-1, 3)), np.zeros((n[0]-1, n[1]-1, n[2]-1)); quads = []
    ids = np.arange(cnt.size).reshape(cnt.shape)
    for a in range(3):
        b, c = (a + 1) % 3, (a + 2) % 3; lo = [slice(None)] * 3; hi = lo.copy(); lo[a], hi[a] = slice(0, -1), slice(1, None)
        cr = s[tuple(lo)] != s[tuple(hi)]; I = np.argwhere(cr); I = I[(I[:, b] > 0) & (I[:, c] > 0) & (I[:, b] < n[b]-1) & (I[:, c] < n[c]-1)]
        J = I.copy(); J[:, a] += 1; f0, f1 = f[tuple(I.T)], f[tuple(J.T)]; t = f0 / (f0 - f1); pt = G[tuple(I.T)] * (1 - t)[:, None] + G[tuple(J.T)] * t[:, None]; q = []
        for db, dc in ((0, 0), (1, 0), (1, 1), (0, 1)):
            C = I.copy(); C[:, b] -= db; C[:, c] -= dc; np.add.at(acc, tuple(C.T), pt); np.add.at(cnt, tuple(C.T), 1); q.append(ids[tuple(C.T)])
        q = np.stack(q, 1); neg = f0 > 0; q[neg] = q[neg][:, ::-1]; quads.append(q)
    Q = np.concatenate(quads); u, inv = np.unique(Q, return_inverse=True); Q = inv.reshape(Q.shape)
    V = (acc.reshape(-1, 3)[u] / cnt.reshape(-1)[u][:, None])
    E = np.concatenate([Q[:, [i, (i + 1) % 4]] for i in range(4)]); E = np.concatenate([E, E[:, ::-1]]); deg = np.bincount(E[:, 0], minlength=len(V))[:, None]
    for i in range(8):
        m = np.zeros_like(V); np.add.at(m, E[:, 0], V[E[:, 1]]); d = m / deg - V; N = normals(V); V = settle(V + .5 * (d - (d * N).sum(1)[:, None] * N), 1)
    V = settle(V); a, c = V[Q[:, 0]] - V[Q[:, 2]], V[Q[:, 1]] - V[Q[:, 3]]; s = (a * a).sum(1) < (c * c).sum(1)
    T = np.concatenate([Q[s][:, [0, 1, 2]], Q[s][:, [0, 2, 3]], Q[~s][:, [0, 1, 3]], Q[~s][:, [1, 2, 3]]])
    n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); N = normals(V)
    if (n * N[T[:, 0]]).sum() < 0: T = T[:, ::-1]
    return V, T

# ---- cutting ----
def sd(poly, p):
    """signed distance to a closed polygon, negative inside"""
    a = np.array(poly, float); b = np.roll(a, -1, 0); d = np.full(len(p), 1e9); w = np.zeros(len(p), bool)
    for A, B in zip(a, b):
        e = B - A; q = p - A; t = np.clip(q @ e / max(e @ e, 1e-12), 0, 1); d = np.minimum(d, ((q - t[:, None] * e) ** 2).sum(1))
        c = (A[1] > p[:, 1]) != (B[1] > p[:, 1]); w ^= c & (p[:, 0] < (B[0] - A[0]) * (p[:, 1] - A[1]) / (B[1] - A[1] if B[1] != A[1] else 1e-12) + A[0])
    return np.where(w, -1, 1) * np.sqrt(d)
def line(pts, p):
    a = np.array(pts, float); d = np.full(len(p), 1e9)
    for A, B in zip(a[:-1], a[1:]): e = B - A; q = p - A; t = np.clip(q @ e / (e @ e), 0, 1); d = np.minimum(d, ((q - t[:, None] * e) ** 2).sum(1))
    return np.sqrt(d)
def signed(pts, p):
    """distance to an open line, positive on its left"""
    a = np.array(pts, float); d, g = np.full(len(p), 1e9), np.ones(len(p))
    for A, B in zip(a[:-1], a[1:]):
        e = B - A; q = p - A; t = np.clip(q @ e / (e @ e), 0, 1); r = q - t[:, None] * e; n = np.sqrt((r ** 2).sum(1)); c = e[0] * q[:, 1] - e[1] * q[:, 0]; k = n < d - 1e-9; d[k] = n[k]; g[k] = np.where(c[k] < 0, -1, 1)
    return d * g
def smooth(pts, closed=True, n=6):
    """rounded curve through the points (centripetal Catmull-Rom)"""
    a = np.array(pts, float); k = len(a); out = []
    at = (lambda i: a[i % k]) if closed else (lambda i: a[i] if 0 <= i < k else (2 * a[0] - a[1] if i < 0 else 2 * a[-1] - a[-2]))
    for i in range(k if closed else k - 1):
        p = [at(i + j) for j in (-1, 0, 1, 2)]; t = [0]
        for j in range(3): t.append(t[-1] + max(np.linalg.norm(p[j + 1] - p[j]) ** .5, 1e-6))
        for s in np.linspace(t[1], t[2], n, endpoint=False):
            A = [((t[j + 1] - s) * p[j] + (s - t[j]) * p[j + 1]) / (t[j + 1] - t[j]) for j in range(3)]
            B = [((t[j + 2] - s) * A[j] + (s - t[j]) * A[j + 1]) / (t[j + 2] - t[j]) for j in range(2)]
            out.append(((t[2] - s) * B[0] + (s - t[1]) * B[1]) / (t[2] - t[1]))
    if not closed: out.append(a[-1])
    return np.array(out)

def pairs(E, n): k, inv = np.unique(E[:, 0].astype(np.int64) * n + E[:, 1], return_inverse=True); return np.stack([k // n, k % n], 1), inv
def cached(h):
    """the uncut mesh depends only on the shape above, so keep it"""
    src = open(__file__).read().split('# ---- cutting')[0] + str(h); f = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tmp', 'mesh_' + hashlib.md5(src.encode()).hexdigest()[:10] + '.npz')
    if not os.path.exists(f): os.makedirs(os.path.dirname(f), exist_ok=True); V, T = mesh(h); np.savez(f, V=V, T=T)
    z = np.load(f); return z['V'], z['T']

class Skin:
    def __init__(s, h):
        s.V, s.T = cached(h); s.tag = np.zeros(len(s.T), int); s.split(s.V[:, 0].copy(), 9999, None)
        k = s.tag != 9999; s.T, s.tag = s.T[k], s.tag[k]; s.V[np.abs(s.V[:, 0]) < 1e-5, 0] = 0; s.extra = []
    def _new(s, i, j, t):
        c = s.V[i] * (1 - t)[:, None] + s.V[j] * t[:, None]; r = settle(c, 3); m = np.abs(c[:, 0]) < 1e-6; r[m, 0] = 0; return r
    def refine(s, phi, h, reach):
        """halve edges near phi = 0 until they are shorter than h"""
        for _ in range(4):
            f = np.abs(phi(s.V)); E = np.sort(np.concatenate([s.T[:, [0, 1]], s.T[:, [1, 2]], s.T[:, [2, 0]]]), 1); U, inv = pairs(E, len(s.V)); inv = inv.reshape(3, -1)
            L = np.linalg.norm(s.V[U[:, 0]] - s.V[U[:, 1]], axis=1); m = (L > h) & (np.minimum(f[U[:, 0]], f[U[:, 1]]) < np.maximum(L * .5, reach))
            if not m.any(): break
            mid = np.full(len(U), -1); mid[m] = len(s.V) + np.arange(m.sum()); s.V = np.vstack([s.V, s._new(U[m, 0], U[m, 1], np.full(m.sum(), .5))]); M = mid[inv].T; c = (M >= 0).sum(1); T, G = [s.T[c == 0]], [s.tag[c == 0]]
            for r in range(3):
                a, b, d = r, (r + 1) % 3, (r + 2) % 3
                k = (c == 1) & (M[:, a] >= 0); t, g = s.T[k], M[k, a]; T += [np.stack([t[:, a], g, t[:, d]], 1), np.stack([g, t[:, b], t[:, d]], 1)]; G += [s.tag[k]] * 2
                k = (c == 2) & (M[:, d] < 0); t, g, e = s.T[k], M[k, a], M[k, b]; T += [np.stack([g, t[:, b], e], 1), np.stack([t[:, a], g, e], 1), np.stack([t[:, a], e, t[:, d]], 1)]; G += [s.tag[k]] * 3
            k = c == 3; t, m3 = s.T[k], M[k]; T += [np.stack(q, 1) for q in ((t[:, 0], m3[:, 0], m3[:, 2]), (m3[:, 0], t[:, 1], m3[:, 1]), (m3[:, 2], m3[:, 1], t[:, 2]), (m3[:, 0], m3[:, 1], m3[:, 2]))]; G += [s.tag[k]] * 4
            s.T, s.tag = np.concatenate(T), np.concatenate(G)
    def split(s, f, new, only, ok=None):
        """cut the triangles along f = 0; the part with f < 0 gets the tag new (only where the old tag is in only)"""
        f = np.where(np.abs(f) < 2e-5, 0, f); E = np.sort(np.concatenate([s.T[:, [0, 1]], s.T[:, [1, 2]], s.T[:, [2, 0]]]), 1); U, inv = pairs(E, len(s.V)); inv = inv.reshape(3, -1)
        m = f[U[:, 0]] * f[U[:, 1]] < 0
        if ok is not None: m &= ok[U[:, 0]] & ok[U[:, 1]]
        mid = np.full(len(U), -1); mid[m] = len(s.V) + np.arange(m.sum()); i, j = U[m].T; t = f[i] / (f[i] - f[j])
        n0 = len(s.V); s.V = np.vstack([s.V, s._new(i, j, t)]); f = np.concatenate([f, np.zeros(m.sum())]); M = mid[inv].T; c = (M >= 0).sum(1); T, G = [s.T[c == 0]], [s.tag[c == 0]]
        for a in range(3):
            b, d = (a + 1) % 3, (a + 2) % 3
            k = (c == 1) & (M[:, a] >= 0); t, g = s.T[k], M[k, a]; T += [np.stack([t[:, a], g, t[:, d]], 1), np.stack([g, t[:, b], t[:, d]], 1)]; G += [s.tag[k]] * 2
            k = (c == 2) & (M[:, d] < 0); t, g, e = s.T[k], M[k, a], M[k, b]; q = np.linalg.norm(s.V[t[:, a]] - s.V[e], axis=1) < np.linalg.norm(s.V[g] - s.V[t[:, d]], axis=1) if len(t) else np.zeros(0, bool)
            T += [np.stack([g, t[:, b], e], 1), np.stack([t[q, a], g[q], e[q]], 1), np.stack([t[q, a], e[q], t[q, d]], 1), np.stack([t[~q, a], g[~q], t[~q, d]], 1), np.stack([g[~q], e[~q], t[~q, d]], 1)]; G += [s.tag[k], s.tag[k][q], s.tag[k][q], s.tag[k][~q], s.tag[k][~q]]
        s.T, s.tag = np.concatenate(T), np.concatenate(G)
        if new is None: return
        w = f[s.T].min(1) < 0
        if only is not None: w &= np.isin(s.tag, only)
        s.tag[w] = new
    def cut(s, phi, new, only=None, h=.02, reach=.0):
        s.refine(phi, h, reach); s.split(phi(s.V), new, only)
    def groove(s, pts, flat, keep, new, only, w, h):
        """a real groove: cut along both edges, then tag what lies between"""
        f = lambda p: np.where(keep(p), signed(pts, flat(p)), 1.)
        s.refine(f, h, 0.)
        for e in (w, -w): s.split(f(s.V) - e, None, None)
        s.tag[(np.abs(f(s.V))[s.T].max(1) < w + 4e-4) & np.isin(s.tag, only)] = new
    def ridge(s, xmax, h):
        """a line of points exactly on the ducktail edge, where top and tail surface meet"""
        def crest(x):
            y = np.full(len(x), 2.17)
            for _ in range(40): z = TL[0].ev(y, x); y = .5 * y + .5 * TA[0].ev(x, z)
            return np.stack([x, y, TL[0].ev(y, x)], 1)
        far = lambda p: np.where((p[:, 0] < xmax) & (p[:, 1] > 1.95) & (p[:, 2] > .8), np.linalg.norm(p - crest(np.minimum(p[:, 0], xmax)), axis=1), 9.)
        def snap(on): c = crest(s.V[on][:, 0]); r = settle(c, 5); r[:, 0] = c[:, 0]; s.V[on] = r
        p = s.V; f = height(TL, p[:, 1], p[:, 0], p[:, 2]) - height(TA, p[:, 0], p[:, 2], p[:, 1]); d = far(p); on = d < .008; f[on] = 0; n = len(p)
        s.split(f, None, None, d < .09); snap(np.concatenate([on, np.ones(len(s.V) - n, bool)]))
        d = far(s.V); d = np.where(d < .0035, 0, d)                      # the rounding ends .0145 from the edge: a parallel row there on both sides keeps the shading even
        s.split(d - .0145, None, None, d < .09); s.refine(far, h, h); snap(far(s.V) < .0035)
    def lift(s, tag, move, drop=False):
        """take the faces of a tag, move their points with move(p, n) and close the gap with walls. Kept separately, so later cuts do not see them."""
        k = s.tag == tag; t = s.T[k]; e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]); o = s.T[~k]; oe = np.concatenate([o[:, [0, 1]], o[:, [1, 2]], o[:, [2, 0]]]); key = lambda q: q[:, 0].astype(np.int64) * len(s.V) + q[:, 1]
        e = e[np.isin(key(e), key(oe[:, ::-1]))]; u, inv = np.unique(np.concatenate([t.ravel(), e.ravel()]), return_inverse=True); p = s.V[u]; n = normals(p); q = move(p, n); I = inv[:t.size].reshape(-1, 3); J = inv[t.size:].reshape(-1, 2); z = len(p)
        W = np.concatenate([np.stack([J[:, 0], J[:, 1], J[:, 1] + z], 1), np.stack([J[:, 0], J[:, 1] + z, J[:, 0] + z], 1)])
        s.T, s.tag = s.T[~k], s.tag[~k]; return dict(p=p, n=n, q=q, floor=None if drop else I, wall=(np.vstack([p, q]), W))
