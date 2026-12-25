# Triangle soups (P: n,3,3 corners; N: n,3,3 corner normals): exact cuts along curves, recesses, lofts, turned parts.
import numpy as np
def cr(pts, closed=True, n=8):
    "smooth curve through points; a point with a third value 1 is a sharp corner"
    q = [tuple(p) + (0,) * (3 - len(p)) for p in pts]; P = np.array([p[:2] for p in q], float); C = [p[2] for p in q]; m = len(P); out = []
    for i in range(m if closed else m - 1):
        b, c = P[i], P[(i + 1) % m]; a = P[i - 1] if (closed or i > 0) and not C[i] else 2 * b - c; d = P[(i + 2) % m] if (closed or i < m - 2) and not C[(i + 1) % m] else 2 * c - b
        ta = np.sqrt(np.linalg.norm(b - a)); tb = np.sqrt(np.linalg.norm(c - b)); tc = np.sqrt(np.linalg.norm(d - c))
        m1 = ((b - a) / max(ta, 1e-6) - (c - a) / max(ta + tb, 1e-6) + (c - b) / tb) * tb; m2 = ((c - b) / tb - (d - b) / max(tb + tc, 1e-6) + (d - c) / max(tc, 1e-6)) * tb
        for k in range(n): t = k / n; out.append((2*t**3-3*t*t+1)*b + (t**3-2*t*t+t)*m1 + (3*t*t-2*t**3)*c + (t**3-t*t)*m2)
    if not closed: out.append(P[-1])
    return np.array(out)
def _near(q, A, B):
    best = np.full(len(q), 1e9); idx = np.zeros(len(q), int)
    for i in range(len(A)):
        d = B[i] - A[i]; t = np.clip(((q - A[i]) @ d) / (d @ d + 1e-18), 0, 1); e = np.hypot(*(q - A[i] - t[:, None] * d).T); k = e < best; best[k] = e[k]; idx[k] = i
    return best, idx
def sd(poly):
    "signed distance to a closed curve, negative inside"
    A = np.asarray(poly); B = np.roll(A, -1, 0)
    def f(q):
        s = q.reshape(-1, 2); d, _ = _near(s, A, B); ins = np.zeros(len(s), bool)
        for a, b in zip(A, B):
            c = (a[1] > s[:, 1]) != (b[1] > s[:, 1])
            if c.any(): ins ^= c & (s[:, 0] < (b[0] - a[0]) * (s[:, 1] - a[1]) / (b[1] - a[1] + 1e-30) + a[0])
        return np.where(ins, -d, d).reshape(q.shape[:-1])
    return f
def sl(line):
    "signed distance to an open curve, by the side one is on"
    A = np.asarray(line)[:-1]; B = np.asarray(line)[1:]
    def f(q):
        s = q.reshape(-1, 2); d, i = _near(s, A, B); e = B[i] - A[i]; r = s - A[i]; return (d * np.where(e[:, 0] * r[:, 1] - e[:, 1] * r[:, 0] > 0, 1, -1)).reshape(q.shape[:-1])
    return f
def band(line):
    A = np.asarray(line)[:-1]; B = np.asarray(line)[1:]
    return lambda q: _near(q.reshape(-1, 2), A, B)[0].reshape(q.shape[:-1])
YZ, XZ, XY = [1, 2], [0, 2], [0, 1]
def on(f, ax): return lambda P: f(P[..., ax])
def cat(*s): s = [x for x in s if len(x[0])]; return (np.concatenate([x[0] for x in s]), np.concatenate([x[1] for x in s])) if s else (np.zeros((0, 3, 3)),) * 2
def nrm(v): return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-15)
def pick(s, m): return (s[0][m], s[1][m]), (s[0][~m], s[1][~m])
def refine(s, f, tol=.0012, least=.011, rounds=5):
    "split edges near the curve where the straight edge misses its bend; the rule looks at the edge only, so no cracks appear"
    P, N = s
    for _ in range(rounds):
        if not len(P): break
        F = f(P); a = P; b = P[:, [1, 2, 0]]; mid = (a + b) / 2; L = np.linalg.norm(a - b, axis=2); fa, fb = F, F[:, [1, 2, 0]]; near = np.minimum(np.abs(fa), np.abs(fb)) < L; flag = np.zeros(L.shape, bool); fm = np.zeros(L.shape)
        c = near & (L > least); fm[c] = f(mid[c]); flag[c] = np.abs(fm[c] - (fa[c] + fb[c]) / 2) > tol
        if not flag.any(): break
        k = flag.sum(1); out = [(P[k == 0], N[k == 0])]; MN = nrm(N + N[:, [1, 2, 0]])
        for r in range(3):
            i = [r, (r + 1) % 3, (r + 2) % 3]
            def T(sel, *v):                                                          # v: corner index 0..2 or middle 3..5 (of edge 0..2)
                p = np.stack([P[sel][:, i[x]] if x < 3 else mid[sel][:, i[x - 3]] for x in v], 1); n = np.stack([N[sel][:, i[x]] if x < 3 else MN[sel][:, i[x - 3]] for x in v], 1); out.append((p, n))
            s1 = (k == 1) & flag[:, r]; T(s1, 0, 3, 2); T(s1, 3, 1, 2)
            s2 = (k == 2) & ~flag[:, r]; T(s2, 0, 1, 4); T(s2, 0, 4, 5); T(s2, 5, 4, 2)
        s3 = k == 3
        for v in ((0, 3, 5), (3, 1, 4), (5, 4, 2), (3, 4, 5)): out.append((np.stack([P[s3][:, x] if x < 3 else mid[s3][:, x - 3] for x in v], 1), np.stack([N[s3][:, x] if x < 3 else MN[s3][:, x - 3] for x in v], 1)))
        P, N = cat(*out)
    return P, N
def cut(s, f, level=0., fine=True):
    "(part with f < level, the rest)"
    if fine: s = refine(s, f)
    P, N = s
    if not len(P): return s, s
    F = f(P) - level; F = np.where(np.abs(F) < 3e-4, np.where(F < 0, -1e-9, 1e-9), F); neg = F < 0; k = neg.sum(1); A, B = [pick(s, k == 3)[0]], [pick(s, k == 0)[0]]
    for one, near, far in ((1, A, B), (2, B, A)):
        for r in range(3):
            m = (k == one) & (neg[:, r] == (one == 1)); i = [r, (r + 1) % 3, (r + 2) % 3]
            if not m.any(): continue
            p, n, g = P[m][:, i], N[m][:, i], F[m][:, i]
            def X(u, v):
                a, b, fa, fb, na, nb = p[:, u], p[:, v], g[:, u], g[:, v], n[:, u], n[:, v]; d = a - b; sw = np.where(d[:, 0] != 0, d[:, 0] > 0, np.where(d[:, 1] != 0, d[:, 1] > 0, d[:, 2] > 0))[:, None]
                a, b, na, nb = np.where(sw, b, a), np.where(sw, a, b), np.where(sw, nb, na), np.where(sw, na, nb); fa, fb = np.where(sw[:, 0], fb, fa), np.where(sw[:, 0], fa, fb); t = (fa / (fa - fb))[:, None]; return a + t * (b - a), nrm(na + t * (nb - na))
            (x1, n1), (x2, n2) = X(0, 1), X(0, 2); near.append((np.stack([p[:, 0], x1, x2], 1), np.stack([n[:, 0], n1, n2], 1)))
            far.append((np.stack([x1, p[:, 1], p[:, 2]], 1), np.stack([n1, n[:, 1], n[:, 2]], 1))); far.append((np.stack([x1, p[:, 2], x2], 1), np.stack([n1, n[:, 2], n2], 1)))
    return clean(cat(*A)), clean(cat(*B))
def clean(s):
    a = np.linalg.norm(np.cross(s[0][:, 1] - s[0][:, 0], s[0][:, 2] - s[0][:, 0]), axis=1); return s[0][a > 1e-10], s[1][a > 1e-10]
def rim(s):
    "outer edges of a piece, as directed pairs with their normals; edges on the centre line do not count"
    P, N = s; k = np.round(P * 2e5).astype(np.int64); _, v = np.unique(k.reshape(-1, 3), axis=0, return_inverse=True); v = v.reshape(-1, 3); a, b = v.ravel(), v[:, [1, 2, 0]].ravel(); M = v.max() + 1; twin = np.isin(a * M + b, b * M + a)
    p, q, n, o = P.reshape(-1, 3), P[:, [1, 2, 0]].reshape(-1, 3), N.reshape(-1, 3), N[:, [1, 2, 0]].reshape(-1, 3); e = ~twin & (a != b) & ~((p[:, 0] < 1e-5) & (q[:, 0] < 1e-5)); return p[e], q[e], n[e], o[e]
def move(s, d, along=None):
    P, N = s; Q = P - d * (N if along is None else np.broadcast_to(np.asarray(along, float), N.shape)); z = P[..., 0] < 1e-5; Q[..., 0] = np.where(z, 0, Q[..., 0]); return Q, N
def walls(s, d0, d1, along=None):
    "side walls from depth d0 to d1 round a piece; they face its middle when d1 is deeper"
    p, q, n, o = rim(s); u, v = (n, o) if along is None else (np.broadcast_to(np.asarray(along, float), n.shape),) * 2
    a, b, c, d = p - d0 * u, q - d0 * v, q - d1 * v, p - d1 * u; m = nrm(np.cross(b - a, d - a)); T = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)]); M = np.concatenate([m, m]); return clean((T, np.repeat(M[:, None], 3, 1)))
def flip(s): return s[0][:, ::-1], -s[1][:, ::-1]
def mesh(V, F, ang=35):
    "vertices + faces (3 or 4 corners) -> soup, smooth where faces meet flatter than ang"
    V = np.asarray(V, float); T = []
    for f in F: T += [(f[0], f[1], f[2])] + ([(f[0], f[2], f[3])] if len(f) == 4 else [])
    T = np.array(T); n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); ok = np.linalg.norm(n, axis=1) > 1e-11; T, n = T[ok], n[ok]; u = nrm(n)
    _, w = np.unique(np.round(V * 1e5).astype(np.int64), axis=0, return_inverse=True); w = w.ravel(); inc = {}
    for i, t in enumerate(T):
        for v in t: inc.setdefault(w[v], []).append(i)
    N = np.empty((len(T), 3, 3)); c = np.cos(np.radians(ang))
    for i, t in enumerate(T):
        for k, v in enumerate(t): j = np.array(inc[w[v]]); N[i, k] = n[j[u[j] @ u[i] > c]].sum(0)
    return V[T], nrm(N)
def loft(S, closed=True, caps=False, ang=35):
    S = np.asarray(S, float); m, n = S.shape[:2]; F = []
    for i in range(m - 1):
        for j in range(n if closed else n - 1): k = (j + 1) % n; F.append((i*n+j, i*n+k, (i+1)*n+k, (i+1)*n+j))
    V = S.reshape(-1, 3)
    if caps:
        V = np.concatenate([V, S[0].mean(0)[None], S[-1].mean(0)[None]])
        for j in range(n): k = (j + 1) % n; F.append((k, j, m*n)); F.append(((m-1)*n+j, (m-1)*n+k, m*n+1))
    return mesh(V, F, ang)
def turn(prof, seg=48, ang=35, axis='x'):
    "profile [(along the axle, radius)] turned round the axle; outward when it runs with the axle"
    a = np.linspace(0, 2 * np.pi, seg, endpoint=False); s = [[(x, r * np.cos(t), r * np.sin(t)) for t in a] for x, r in prof]; q = loft(s, True, False, ang); return q if axis == 'x' else ((q[0] @ R_y), (q[1] @ R_y))
R_y = np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1.]])                                   # x axis -> y axis
def box(lo, hi, ang=20):
    (a, b, c), (d, e, f) = lo, hi; V = [(a,b,c),(d,b,c),(d,e,c),(a,e,c),(a,b,f),(d,b,f),(d,e,f),(a,e,f)]; return mesh(V, [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)], ang)
def hexa(V, ang=20): return mesh(V, [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)], ang)
def sup(cy, cz, a, b, p=3., n=20, tilt=0.):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False); c, s = np.cos(t), np.sin(t); y = np.sign(c) * np.abs(c) ** (2 / p) * a; z = np.sign(s) * np.abs(s) ** (2 / p) * b; k, l = np.cos(tilt), np.sin(tilt); return np.stack([cy + y * k - z * l, cz + y * l + z * k], 1)
def out(s):
    "make a closed piece face outwards"
    P = s[0]; return s if np.einsum('ij,ij->', P[:, 0] - P.mean((0, 1)), np.cross(P[:, 1] - P.mean((0, 1)), P[:, 2] - P.mean((0, 1)))) > 0 else flip(s)
def at(s, d): return s[0] + np.asarray(d, float), s[1]
def rotx(s, a): c, k = np.cos(a), np.sin(a); M = np.array([[1, 0, 0], [0, c, k], [0, -k, c]]); return s[0] @ M, s[1] @ M
