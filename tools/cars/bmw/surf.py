# The outer skin (left half): lines traced from the drawing, joined by one fair surface. Two grids share their edge nodes:
# W runs round the car (front centre -> side -> rear centre) from the sill up, T is the spine (bonnet, glass, roof, boot).
import numpy as np, scipy.sparse as sp
from scipy.interpolate import Akima1DInterpolator
from scipy.sparse.linalg import splu
NF = 20
YE = np.array([-1.91, -1.43, -.74, -.69, -.13, .4, 1.18, 1.875, 2.31])            # stations along edge line E (bonnet gap, pillar, roof rail, boot gap)
YC = np.array([-2.165, -1.55, -.955, -.83, -.19, .4, 1.255, 1.98, 2.41])           # the same stations on the centre line
CE = [11, 15, 2, 14, 13, 18, 16, 10]
NV_ = [3, 5, 6, 4, 4, 7, 2]                                                        # cells between the rows of W, bottom to top
ye = np.concatenate([[YE[0]]] + [np.linspace(a, b, n + 1)[1:] for a, b, n in zip(YE, YE[1:], CE)]); NI = len(ye) - 1; NV = sum(NV_); NC = 2 * NF + NI
key = np.concatenate([[0], np.cumsum(CE)]); rowv = np.concatenate([[0], np.cumsum(NV_)])
def ak(t, p, x): return Akima1DInterpolator(np.asarray(t, float), np.asarray(p, float), method='makima')(x)

# centre line from the side view, y -> z
CZ = np.array([(-2.165,.762),(-2.05,.815),(-1.9,.874),(-1.8,.9),(-1.7,.922),(-1.6,.939),(-1.5,.952),(-1.4,.961),(-1.3,.97),(-1.2,.977),(-1.1,.984),(-1.,.991),(-.955,.994)])
WS = np.array([(-.83,.985),(-.7,1.067),(-.6,1.128),(-.5,1.183),(-.4,1.238),(-.3,1.291),(-.19,1.341)])
RF = np.array([(-.19,1.341),(-.1,1.368),(0,1.388),(.1,1.402),(.2,1.410),(.3,1.414),(.4,1.415),(.5,1.413),(.6,1.409),(.7,1.403),(.8,1.394),(.9,1.383),(1.,1.37),(1.1,1.352),(1.2,1.327),(1.255,1.311)])
RG = np.array([(1.255,1.311),(1.4,1.278),(1.5,1.25),(1.6,1.22),(1.7,1.187),(1.8,1.15),(1.9,1.113),(1.98,1.083)])
BT = np.array([(1.98,1.083),(2.1,1.064),(2.2,1.049),(2.3,1.038),(2.41,1.030)])
# edge line E: y, x, z
EL = np.array([(-1.91,.76,.757),(-1.8,.772,.790),(-1.6,.79,.829),(-1.43,.797,.852),(-1.2,.803,.875),(-1.,.803,.892),(-.9,.79,.913),(-.8,.755,.955),(-.74,.73,.982),(-.69,.716,.998),(-.5,.667,1.095),(-.4,.641,1.155),(-.3,.615,1.215),(-.2,.589,1.272),(-.13,.571,1.312),(0,.541,1.353),(.1,.528,1.373),(.2,.522,1.384),(.3,.52,1.389),(.4,.52,1.39),(.5,.52,1.387),(.6,.522,1.381),(.8,.53,1.361),(1.,.542,1.325),(1.18,.555,1.285),(1.4,.572,1.226),(1.6,.584,1.168),(1.8,.587,1.11),(1.875,.587,1.088),(2.,.597,1.058),(2.1,.602,1.036),(2.24,.603,1.016),(2.31,.60,1.008)])
# rows of W: (tag, x, y, z). tag: ('f', x of the E line there / .76), ('r', same at the back), or the y of E for the side
f, r = (lambda u: u), (lambda u: 200 - u)
def side(*q): return [(100 + t, x, (t if yy is None else yy), z) for t, x, z, yy in [(a + (None,))[:4] for a in q]]
R = [
 # 0 bottom edge
 [(f(0),0,-2.272,.205),(f(.25),.19,-2.268,.205),(f(.5),.38,-2.250,.205),(f(.75),.60,-2.195,.205)] + side((-1.91,.84,.20,-1.99),(-1.7,.915,.17),(-1.43,.925,.17),(-1.,.885,.155),(-.75,.855,.155),(0,.855,.158),(.6,.855,.162),(1.,.875,.165),(1.43,.92,.24),(1.875,.90,.24),(2.1,.865,.25,2.08),(2.31,.80,.27,2.27)) + [(r(.80),.62,2.405,.29),(r(.70),.56,2.42,.33),(r(.5),.35,2.472,.475),(r(.25),.18,2.492,.478),(r(0),0,2.495,.48)],
 # 1
 [(f(0),0,-2.262,.275),(f(.25),.19,-2.257,.275),(f(.5),.38,-2.235,.28),(f(.75),.60,-2.18,.29)] + side((-1.91,.835,.31,-2.0),(-1.7,.922,.32),(-1.43,.937,.32),(-1.,.91,.29),(-.75,.888,.285),(0,.887,.29),(.6,.887,.31),(1.,.90,.33),(1.43,.937,.38),(1.875,.912,.40),(2.1,.872,.42,2.08),(2.31,.795,.45,2.285)) + [(r(.75),.575,2.437,.545),(r(.5),.335,2.480,.555),(r(.25),.17,2.494,.558),(r(0),0,2.498,.56)],
 # 2
 [(f(0),0,-2.280,.40),(f(.25),.19,-2.274,.40),(f(.5),.38,-2.246,.405),(f(.75),.60,-2.182,.41)] + side((-1.91,.828,.43,-2.02),(-1.7,.932,.49),(-1.43,.943,.53),(-1.,.920,.50),(-.75,.900,.50),(0,.905,.51),(.6,.902,.52),(1.,.915,.55),(1.43,.941,.60),(1.875,.912,.58),(2.1,.873,.60,2.08),(2.31,.785,.62,2.30)) + [(r(.75),.555,2.415,.635),(r(.5),.32,2.450,.64),(r(.25),.16,2.462,.64),(r(0),0,2.465,.64)],
 # 3 widest line
 [(f(0),0,-2.288,.54),(f(.25),.19,-2.282,.54),(f(.5),.385,-2.252,.545),(f(.75),.595,-2.185,.555)] + side((-1.91,.822,.57,-2.04),(-1.7,.930,.665),(-1.43,.9435,.735),(-1.,.926,.74),(-.75,.908,.74),(0,.917,.755),(.6,.910,.765),(1.,.926,.775),(1.43,.9435,.775),(1.7,.930,.78),(1.875,.905,.785),(2.1,.862,.78,2.08),(2.31,.765,.74,2.315)) + [(r(.75),.545,2.372,.72),(r(.5),.315,2.392,.72),(r(.25),.16,2.40,.72),(r(0),0,2.402,.72)],
 # 4 crest of the wings
 [(f(0),0,-2.284,.62),(f(.25),.19,-2.274,.625),(f(.5),.387,-2.236,.63),(f(.75),.59,-2.158,.635)] + side((-1.91,.808,.65,-2.0),(-1.7,.883,.758),(-1.43,.903,.811),(-1.2,.890,.828),(-1.,.876,.838),(-.75,.866,.85),(-.4,.875,.86),(0,.882,.867),(.4,.876,.873),(.6,.868,.878),(1.,.861,.898),(1.43,.868,.917),(1.7,.850,.927),(1.875,.825,.930),(2.1,.800,.905,2.10),(2.31,.735,.845,2.31)) + [(r(.75),.53,2.365,.82),(r(.5),.31,2.383,.82),(r(.25),.155,2.392,.82),(r(0),0,2.394,.82)],
 # 5 belt line
 [(f(0),0,-2.253,.70),(f(.25),.19,-2.245,.71),(f(.5),.386,-2.204,.692),(f(.75),.585,-2.128,.682)] + side((-1.91,.792,.708,-1.965),(-1.7,.848,.787),(-1.43,.866,.835),(-1.,.850,.866),(-.75,.815,.912),(-.5,.808,.935),(0,.810,.962),(.5,.799,.985),(.8,.785,1.0),(1.,.765,1.018),(1.2,.735,1.043),(1.43,.708,1.072),(1.6,.705,1.055),(1.875,.730,1.005),(2.1,.725,.965,2.12),(2.31,.70,.92,2.315)) + [(r(.75),.52,2.372,.90),(r(.5),.305,2.393,.90),(r(.25),.153,2.403,.90),(r(0),0,2.406,.90)],
 # 6 top of the side windows
 [(f(0),0,-2.212,.738),(f(.25),.19,-2.204,.747),(f(.5),.383,-2.170,.725),(f(.75),.58,-2.105,.707)] + side((-1.91,.775,.738,-1.937),(-1.7,.812,.806),(-1.43,.832,.846),(-1.,.828,.881),(-.8,.800,.925),(-.66,.768,.958),(-.5,.730,1.045),(-.4,.702,1.11),(-.3,.675,1.17),(-.2,.648,1.23),(-.1,.622,1.28),(0,.605,1.308),(.1,.597,1.327),(.2,.594,1.336),(.4,.594,1.341),(.6,.600,1.331),(.8,.613,1.307),(1.,.627,1.268),(1.2,.641,1.215),(1.43,.650,1.148),(1.6,.648,1.110),(1.875,.650,1.052),(2.1,.655,1.010),(2.31,.655,.972,2.31)) + [(r(.75),.50,2.385,.975),(r(.5),.303,2.412,.98),(r(.25),.152,2.424,.985),(r(0),0,2.428,.985)],
]
# spine: lines a (dome of the bonnet) and b (near its edge) at the stations; and the front and rear rows
JA, JB = round(NF * .39), round(NF * .9)
LA = [(YE[0],.30,-2.155,.766),(-1.78,.385,-1.87,.883),(-1.43,.42,-1.5,.946),(-1.1,.445,-1.12,.978),(-.74,.46,-.905,.988),(-.69,.46,-.775,.985),(-.13,.30,-.175,1.337),(.4,.285,.4,1.408),(1.18,.30,1.24,1.309),(1.875,.31,1.965,1.083),(2.1,.305,2.17,1.050),(2.31,.30,2.395,1.028)]
LB = [(YE[0],.684,-1.985,.752),(-1.78,.715,-1.80,.822),(-1.43,.748,-1.44,.888),(-1.1,.762,-1.1,.926),(-.74,.715,-.775,.979),(-.69,.690,-.69,.992),(-.13,.53,-.137,1.319),(.4,.483,.4,1.394),(1.18,.520,1.19,1.289),(1.875,.552,1.91,1.086),(2.1,.555,2.12,1.036),(2.31,.555,2.335,1.013)]
FRONT = [(0,0,-2.165,.762),(.25,.19,-2.162,.767),(.43,.33,-2.150,.763),(.55,.42,-2.12,.742),(.75,.57,-2.075,.726),(.88,.67,-1.995,.740),(1,.76,-1.91,.757)]
REAR = [(0,0,2.41,1.030),(.4,.30,2.398,1.028),(.78,.47,2.365,1.02),(1,.60,2.31,1.008)]

def grids():
    W = -np.ones((NC + 1, NV + 1), int); T = -np.ones((NI + 1, NF + 1), int); W[:] = np.arange(W.size).reshape(W.shape); n = W.size
    T[0, :] = W[:NF + 1, NV]; T[:, NF] = W[NF:NF + NI + 1, NV]; T[NI, :] = W[NC - np.arange(NF + 1), NV]
    m = T < 0; T[m] = n + np.arange(m.sum()); return W, T, n + int(m.sum())
def ctag():                                                                          # row tag of every column of W
    return np.concatenate([np.arange(NF) / NF, 100 + ye, 200 - np.arange(NF - 1, -1, -1) / NF])

def solve(verbose=False):
    W, T, N = grids(); tag = ctag(); D = {}                                         # node -> (weight, xyz)
    lin = np.arange(NC + 1, dtype=float)
    def colof(t): return np.interp(t, tag, lin)
    rows = np.zeros((NC + 1, 8, 3))
    for k, q in enumerate(R):
        c = [colof(a[0]) for a in q]
        for d in range(3): rows[:, k, d] = ak(c, [a[1 + d] for a in q], lin)
    s = lin[NF:NF + NI + 1]; e = np.stack([ak(EL[:, 0], EL[:, 1], ye), ye, ak(EL[:, 0], EL[:, 2], ye)], 1); rows[NF:NF + NI + 1, 7] = e
    jt = np.arange(NF + 1) / NF
    fr = np.stack([ak([a[0] for a in FRONT], [a[1 + d] for a in FRONT], jt) for d in range(3)], 1); rr = np.stack([ak([a[0] for a in REAR], [a[1 + d] for a in REAR], jt) for d in range(3)], 1)
    rows[:NF + 1, 7] = fr; rows[NC - np.arange(NF + 1), 7] = rr
    for k in range(8):
        for c in range(NC + 1): D[W[c, rowv[k]]] = (1., rows[c, k])
    # spine
    yc = np.concatenate([[YC[0]]] + [np.linspace(a, b, n + 1)[1:] for a, b, n in zip(YC, YC[1:], CE)]); zc = np.empty(NI + 1)
    for q, (a, b) in zip((CZ, WS, RF, RG, BT), ((0, 2), (3, 4), (4, 6), (6, 7), (7, 8))):
        i = slice(key[a], key[b] + 1); zc[i] = ak(q[:, 0], q[:, 1], np.clip(yc[i], q[0, 0], q[-1, 0]))
    zc[key[2]:key[3] + 1] = np.linspace(.994, .985, CE[2] + 1)
    cen = np.stack([0 * yc, yc, zc], 1); L = []
    for q in (LA, LB): L.append(np.stack([ak([a[0] for a in q], [a[1 + d] for a in q], ye) for d in range(3)], 1))
    full = {key[2], key[3], key[4], key[5], key[6], key[7]}
    X0 = np.zeros((N, 3)); ja = [0, JA, JB, NF]
    for i in range(NI + 1):
        P = np.stack([cen[i], L[0][i], L[1][i], e[i]]); row = np.stack([ak([-JB, -JA] + ja, np.concatenate([[P[2, d] * (-1 if d == 0 else 1), P[1, d] * (-1 if d == 0 else 1)], P[:, d]]), np.arange(NF + 1)) for d in range(3)], 1)
        X0[T[i]] = row; w = 1. if i in full else 0
        for j in range(NF + 1):
            if T[i, j] in D: continue
            if j == 0: D[T[i, j]] = (3., cen[i])
            elif w: D[T[i, j]] = (.6, row[j])
            elif j in (JA, JB): D[T[i, j]] = (1. if i < key[2] else .25, row[j])
    for c in range(NC + 1): X0[W[c]] = np.stack([np.interp(np.arange(NV + 1), rowv, rows[c, :, d]) for d in range(3)], 1)
    # bending energy along both families of grid lines, continuing across the shared edge
    tr = []; add = lambda a, b, c, w: tr.append((a, b, c, w))
    glass = lambda t: 100 - .72 < t < 101.36
    for v in range(NV + 1):
        for c in range(1, NC): add(W[c - 1, v], W[c, v], W[c + 1, v], 1.)
    for c in range(NC + 1):
        t = tag[c]
        for v in range(1, NV):
            w = 1.
            if v == rowv[5] and glass(t): w = .02
            if v == rowv[6] and glass(t): w = .15
            if v == rowv[4] and 98.2 < t < 102: w = .25
            if v == rowv[1] and 99 < t < 101: w = .3
            if v == rowv[1] and t > 102.3: w = .1
            if v == rowv[3] and t < 1: w = .5
            add(W[c, v - 1], W[c, v], W[c, v + 1], w)
        if c < NF: add(W[c, NV - 1], W[c, NV], T[1, c], .5)
        elif c > NF + NI: add(W[c, NV - 1], W[c, NV], T[NI - 1, NC - c], .01)
        elif c == NF: add(W[c, NV - 1], W[c, NV], T[1, NF - 1], .5)
        elif c == NF + NI: add(W[c, NV - 1], W[c, NV], T[NI - 1, NF - 1], .05)
        else: add(W[c, NV - 1], W[c, NV], T[c - NF, NF - 1], .3 if t < 99.2 else (.12 if t < 101.3 else .5))
    kr = {key[2]: 0., key[3]: 0., key[4]: .3, key[6]: .3, key[7]: .05}
    for i in range(1, NI):
        for j in range(1, NF): add(T[i, j - 1], T[i, j], T[i, j + 1], .06 if j == JA and i < key[2] else 1.); add(T[i - 1, j], T[i, j], T[i + 1, j], kr.get(i, 1.))
        add(T[i - 1, 0], T[i, 0], T[i + 1, 0], kr.get(i, 1.))
    tr_ = np.array([t[:3] for t in tr]); tw = np.array([t[3] for t in tr]) + 1e-5
    sym = [(W[0, v], W[1, v]) for v in range(NV + 1)] + [(W[NC, v], W[NC - 1, v]) for v in range(NV + 1)] + [(T[i, 0], T[i, 1]) for i in range(1, NI)]; sym = np.array(sym)
    ids = np.array(list(D)); dw = np.array([D[i][0] for i in ids]); dp = np.array([D[i][1] for i in ids]); X = X0.copy()
    LAM = 4e6
    for it in range(3):
        a, b, c = tr_.T; h1 = np.linalg.norm(X[b] - X[a], axis=1).clip(.004); h2 = np.linalg.norm(X[c] - X[b], axis=1).clip(.004); m = (h1 + h2) / 2; q = np.sqrt(tw * m * .035)
        k = np.arange(len(a)); S = sp.csr_matrix((np.concatenate([q / h1 / m, -q * (1 / h1 + 1 / h2) / m, q / h2 / m]), (np.tile(k, 3), np.concatenate([a, b, c]))), (len(a), N))
        a, b = sym.T; h = np.linalg.norm(X[b] - X[a], axis=1).clip(.004); q = np.sqrt(h * .035) * 2 / h ** 2; k = np.arange(len(a)); Y = sp.csr_matrix((np.concatenate([-q, q]), (np.tile(k, 2), np.concatenate([a, b]))), (len(a), N))
        w = np.sqrt(LAM * dw * .035 * .035); A = sp.csr_matrix((w, (np.arange(len(ids)), ids)), (len(ids), N))
        H = (S.T @ S + A.T @ A).tocsc(); lu = splu((H + Y.T @ Y).tocsc()); g = A.T @ (w[:, None] * dp); X[:, 1] = lu.solve(g[:, 1]); X[:, 2] = lu.solve(g[:, 2])
        x0 = np.zeros(N, bool); x0[sym[:, 0]] = True; big = sp.diags(np.where(x0, 1e9, 0.)); X[:, 0] = splu((H + big).tocsc()).solve(g[:, 0]); X[x0, 0] = 0
    if verbose:
        dev = np.linalg.norm(X[ids] - dp, axis=1); print('deviation from traced lines: mean %.1f mm, 95%% %.1f mm, max %.1f mm' % (dev.mean() * 1e3, np.percentile(dev, 95) * 1e3, dev.max() * 1e3), X[ids[dev.argmax()]])
    return X, W, T

LAST = {}
def skin(verbose=False):
    "triangle soups with corner normals: {'wall': (P, N), 'spine': (P, N)}"
    X, W, T = LAST['s'] = solve(verbose)
    qw = np.stack([W[:-1, :-1], W[1:, :-1], W[1:, 1:], W[:-1, 1:]], -1).reshape(-1, 4); qt = np.stack([T[:-1, :-1], T[:-1, 1:], T[1:, 1:], T[1:, :-1]], -1).reshape(-1, 4)
    Q = np.concatenate([qw, qt]); d = np.linalg.norm(X[Q[:, 0]] - X[Q[:, 2]], axis=1) <= np.linalg.norm(X[Q[:, 1]] - X[Q[:, 3]], axis=1)
    F = np.where(d[:, None], Q[:, [0, 1, 2, 0, 2, 3]], Q[:, [0, 1, 3, 1, 2, 3]]).reshape(-1, 3)
    n = np.cross(X[F[:, 1]] - X[F[:, 0]], X[F[:, 2]] - X[F[:, 0]]); u = n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-15)
    inc = [[] for _ in range(len(X))]
    for i, t in enumerate(F):
        for v in t: inc[v].append(i)
    CN = np.empty((len(F), 3, 3)); ct = np.cos(np.radians(24))
    for i, t in enumerate(F):
        for k, v in enumerate(t):
            j = np.array(inc[v]); s = n[j[u[j] @ u[i] > ct]].sum(0)
            if X[v, 0] < 1e-6: s[0] = 0
            CN[i, k] = s / np.linalg.norm(s)
    a = 2 * len(qw); return {'wall': (X[F[:a]], CN[:a]), 'spine': (X[F[a:]], CN[a:])}
if __name__ == '__main__':
    import time; t = time.time(); S = skin(True); print({k: len(v[0]) for k, v in S.items()}, round(time.time() - t, 1), 's'); np.savez('out/skin.npz', **{k + s: v[i] for k, v in S.items() for i, s in enumerate('PN')})
