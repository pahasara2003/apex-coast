# BMW M4 Competition (G82). shared/bl model.py -> car.blend + spec.json;  python3 model.py -> out/parts.npz for look.py
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from kit import *; import surf
PARTS = {}                                                                            # (collection, name, material) -> soups; body parts are left halves
def put(name, mat, *s, col='body', half=True): PARTS.setdefault((col, name, mat, half), []).extend(s)
DZ = -.005                                                                            # the drawing's tyres are 346 mm, the real ones 340: the body comes down by that
AX, AZ, AR = 1.4285, .346, .383
S = surf.skin(__name__ == '__main__'); paint = cat(S['wall'], S['spine'])
def zone(mask, f, fine=True):
    "cut f out of the paint, looking only at triangles whose middle passes mask"
    global paint
    c = paint[0].mean(1); m = mask(c[:, 0], c[:, 1], c[:, 2]); a, b = pick(paint, m); i, o = cut(a, f, 0., fine); paint = cat(o, b); return i
def groove(mask, f, w=.0021, deep=.008):
    global paint
    c = paint[0].mean(1); a, b = pick(paint, mask(c[:, 0], c[:, 1], c[:, 2])); n_ = np.abs(f(a[0].mean(1))) < .09; a, far = pick(a, n_); b = cat(b, far); a = refine(a, f, .002, .018); i, o = cut(a, f, w, False); j, k = cut(i, f, -w, False); paint = cat(o, j, b); put('gaps', 'm_Black', move(k, deep), walls(k, 0, deep))
side_ = lambda x, y, z: x > .5

def press(mask, f, depth, w=.016):
    "press a shape into the paint: full depth(P) from w inside its outline, a soft step at the edge"
    global paint
    c = paint[0].mean(1); a, b = pick(paint, mask(c[:, 0], c[:, 1], c[:, 2])); done = [b]
    for lv in (0, -w / 4, -w / 2, -w * 3 / 4, -w): a, o = cut(a, f, lv, False); done.append(o)
    done.append(a); P, N = cat(*done); c = P.mean(1); (P, N), b = pick((P, N), mask(c[:, 0], c[:, 1], c[:, 2]))
    def D(Q): t = np.clip(-f(Q) / w, 0, 1); return depth(Q) * t * t * (3 - 2 * t)
    g = np.zeros_like(P); h = .002
    for k in range(2): e = np.zeros(3); e[k] = h; g[..., k] = (D(P + e) - D(P - e)) / (2 * h)
    d = D(P)[..., None]; paint = cat((P - d * N, nrm(N + g - (g * N).sum(-1, keepdims=True) * N)), b)
hood = lambda x, y, z: (x < .5) & (y < -.97) & (z > .70)
press(hood, on(sd(np.array([(-.3,-2.6),(.050,-2.6),(.064,-2.24),(.092,-1.55),(.125,-.99),(-.3,-.99)])), XY), lambda P: -.0065 * np.clip((-1.02 - P[..., 1]) / .85, 0, 1) * np.clip((P[..., 2] - .70) / .03, 0, 1), .034)   # raised middle: two long creases from the inner grille corners, fading towards the windscreen
# ---- wheel arches
for sy in (-1, 1):
    c = np.array([sy * AX, AZ])
    def arch(P, c=c): q = P[..., YZ] - c; r = np.hypot(q[..., 0], q[..., 1]) - AR; return np.where(q[..., 1] < 0, np.maximum(np.abs(q[..., 0]) - AR + .0, -9), r)
    g = zone(lambda x, y, z: (x > .6) & (np.abs(y - c[0]) < .5), arch); put('arch', 'm_Black', walls(g, .0, .03, (1, 0, 0)))
    t = np.radians(np.linspace(-25, 205, 38)); w = [[(x, c[0] + np.cos(a) * (AR + .006), AZ + np.sin(a) * (AR + .006)) for a in t] for x in (.60, .75, .905)]; L = loft(w, False)
    if (L[1][len(L[1]) // 2, 0] @ (L[0][len(L[1]) // 2, 0] - np.array([.75, c[0], AZ]))) > 0: L = flip(L)
    put('liner', 'm_Black', L); r = w[0]; V = [(.60, c[0], AZ)] + r; put('liner', 'm_Black', mesh(V, [(0, i + 1, i + 2) for i in range(len(r) - 1)]))

# ---- glass house
belt = [(-.69,.922,1),(-.3,.944),(.1,.965),(.5,.983),(.8,1.003),(1.1,1.035),(1.3,1.064),(1.38,1.080),(1.403,1.096),(1.385,1.120),(1.32,1.168),(1.25,1.198),(1.1,1.243),(.9,1.287),(.7,1.320),(.5,1.337),(.3,1.341),(.2,1.337),(.1,1.325),(0,1.305),(-.1,1.275),(-.2,1.235),(-.3,1.182),(-.4,1.122),(-.5,1.060),(-.6,.990),(-.664,.942,1)]
dlo = zone(lambda x, y, z: (x > .45) & (y > -.9) & (y < 1.6) & (z > .85), on(sd(cr(belt)), YZ)); put('frame', 'm_Trim', walls(dlo, 0, .005))
gf = [(-.545,.966,1),(-.3,.958),(.1,.980),(.4,.996),(.572,1.007,1),(.652,1.285,1),(.515,1.308),(.365,1.313),(.193,1.306),(.043,1.284),(-.107,1.233),(-.236,1.176),(-.364,1.102),(-.46,1.036)]
gr = [(.70,1.014),(.85,1.025),(1.065,1.053),(1.27,1.079),(1.303,1.098),(1.285,1.135),(1.24,1.180),(1.17,1.200),(1.0,1.236),(.85,1.266),(.73,1.286),(.697,1.268),(.683,1.150),(.677,1.035)]
for g in (gf, gr): i, dlo = cut(dlo, on(sd(cr(g)), YZ)); put('glass', 'm_Glass', move(i, .009)); put('frame', 'm_Trim', walls(i, .005, .009))
put('frame', 'm_Trim', move(dlo, .005))
EX = lambda y, d=.012: float(np.interp(y, surf.EL[:, 0], surf.EL[:, 1])) - d
up = lambda x, y, z: (z > .85) & (x < .8)
ws = [(-.3,-.927),(0,-.947),(.3,-.927),(.45,-.892),(.6,-.838),(.68,-.775),(EX(-.72),-.72,1),(EX(-.5),-.5),(EX(-.3),-.3),(EX(-.14),-.14,1),(.3,-.178),(0,-.193),(-.3,-.178,1)]
W = zone(up, on(sd(cr(ws)), XY)); put('frame', 'm_Trim', walls(W, 0, .004)); cowl, W = cut(W, on(sd(cr([(-.3,-1.1,1),(-.3,-.815,1),(0,-.83),(.3,-.812),(.5,-.768),(.6,-.728),(.68,-.67,1),(.9,-.60,1),(.9,-1.1,1)])), XY)); put('cowl', 'm_Black', move(cowl, .010), walls(cowl, .004, .010))
g, W = cut(W, on(sd(cr([(-.3,-.790),(0,-.808),(.3,-.788),(.5,-.742),(.6,-.695),(.648,-.645),(.648,-.58),(.612,-.42),(.575,-.27),(.545,-.232),(.49,-.226),(.3,-.232),(0,-.245),(-.3,-.232,1)])), XY)); put('glass', 'm_Glass', move(g, .005)); put('frame', 'm_Trim', move(W, .004))
rf = [(-.3,-.170,1),(0,-.185),(.3,-.170),(EX(-.13),-.132,1)] + [(EX(y), y) for y in (0, .1, .2, .3, .5, .8, 1.0)] + [(EX(1.17),1.17,1),(.3,1.222),(0,1.242),(-.3,1.222,1)]
R = zone(up, on(sd(cr(rf)), XY)); put('roof', 'm_Carbon', move(R, .003)); put('frame', 'm_Trim', walls(R, 0, .003))
rg = [(-.3,1.230,1),(0,1.250),(.3,1.230),(EX(1.18),1.178,1),(EX(1.4),1.4),(EX(1.6),1.6),(EX(1.74),1.74),(.553,1.83),(.50,1.90),(.3,1.955),(0,1.975),(-.3,1.955,1)]
B = zone(up, on(sd(cr(rg)), XY)); put('frame', 'm_Trim', walls(B, 0, .004)); g, B = cut(B, on(sd(cr([(-.19,1.33,1),(.19,1.33),(.23,1.305),(.44,1.272),(.482,1.285),(.50,1.4),(.518,1.6),(.52,1.74),(.505,1.81),(.45,1.872),(.3,1.913),(0,1.93),(-.19,1.92,1)])), XY)); put('glass', 'm_Glass', move(g, .005)); put('frame', 'm_Trim', move(B, .004))

# ---- lamps in front: outline from the front view where the skin faces forward, from the side view where it faces sideways
both_ = lambda f, g: (lambda P: np.maximum(f(P), g(P)))
hf = [(.405,.665),(.42,.683),(.5,.703),(.6,.727),(.7,.747),(.76,.758),(.82,.767),(.9,.772,1),(1.1,.775,1),(1.1,.650,1),(.9,.648,1),(.85,.638),(.8,.628),(.7,.617),(.6,.610),(.5,.604),(.45,.611),(.42,.637)]
hs = [(-1.715,.733,1),(-1.78,.755),(-1.83,.7625),(-1.9,.758),(-2.0,.742),(-2.08,.80,1),(-2.4,.85,1),(-2.4,.5,1),(-2.15,.55,1),(-2.1,.604),(-2.0,.620),(-1.9,.650),(-1.8,.691)]
H = zone(lambda x, y, z: (y < -1.55) & (z > .5) & (x > .3), both_(on(sd(cr(hf)), XZ), on(sd(cr(hs, n=5)), YZ)))
HD = nrm(np.array([.30, -1., .25])); put('lamp', 'm_Trim', walls(H, 0, .004)); put('lens', 'm_Lens', move(H, .003)); deep = move(H, .055, HD); put('lamp', 'm_Black', deep, walls(H, .004, .055, HD))
for line, w, d0, d1, m in (([(.452,.662),(.505,.630),(.60,.640),(.632,.670)], .0060, .020, .045, 'm_Headlight'), ([(.668,.645),(.76,.657),(.795,.700)], .0060, .020, .045, 'm_Headlight'), ([(.812,.668),(.842,.705),(.850,.735)], .0045, .020, .040, 'm_Signal'), ([(.47,.682),(.56,.655),(.60,.700)], .0028, .030, .05, 'm_Metal'), ([(.66,.700),(.735,.683),(.765,.735)], .0028, .030, .05, 'm_Metal')):
    f_ = on(band(np.array(line)), XZ); b, _ = cut(refine(H, f_, .002, .016), f_, w, False); put('drl', m, move(b, d0, HD), walls(b, d1, d0, HD))
def snap(x, z, s=None):
    "point of the skin at x, z on the nose or tail"
    P = s[0]; q = P.reshape(-1, 3); i = np.argmin((q[:, 0] - x) ** 2 + (q[:, 2] - z) ** 2); return q[i]
for x, z in ((.545, .686), (.70, .718)):
    p = snap(x, z, H) - HD * .040; o = turn([(0, .021), (.012, .019), (.018, .010), (.020, .0005)], 16, 60); a = np.arctan2(-HD[0], -HD[1]); M = np.stack([HD, nrm(np.cross((0, 0, 1), HD)), np.cross(HD, nrm(np.cross((0, 0, 1), HD)))]); put('eyes', 'm_Glass', (o[0] @ M + p, o[1] @ M)); o = turn([(0, .025), (.010, .025), (.010, .020)], 16, 30); put('eyes', 'm_Metal', (o[0] @ M + p, o[1] @ M))

# ---- grille
FW = (0, -1, 0); nose = lambda x, y, z: (y < -1.75) & (x < 1)
ko = [(.015,.47),(.018,.58),(.030,.640),(.060,.690),(.090,.708),(.18,.713),(.27,.709),(.302,.698),(.335,.630),(.360,.550),(.358,.470),(.345,.400),(.310,.330),(.268,.268),(.23,.250),(.07,.250),(.040,.265),(.022,.310)]
ki = [(.029,.46),(.033,.580),(.047,.640),(.072,.680),(.105,.693),(.18,.697),(.26,.694),(.290,.684),(.320,.620),(.344,.545),(.342,.472),(.330,.408),(.297,.342),(.258,.283),(.225,.265),(.082,.265),(.055,.277),(.037,.315)]
K = zone(lambda x, y, z: nose(x, y, z) & (z < .8) & (x < .45), on(sd(cr(ko)), XZ)); inner, ring = cut(K, on(sd(cr(ki)), XZ))
put('kidney', 'm_Paint', move(ring, -.009, FW), walls(K, .0, -.009, FW)); put('kidney', 'm_Trim', walls(inner, -.009, .012, FW)); put('grille', 'm_Black', move(inner, .075, FW), walls(inner, .012, .075, FW))
for z0, z1, d in ((.640,.662,.012),(.584,.606,.010),(.528,.550,.008),(.436,.500,.006),(.372,.394,.008),(.316,.338,.010)):
    a, _ = cut(inner, lambda P: P[..., 2], z1, False); _, a = cut(a, lambda P: P[..., 2], z0, False); hi, lo = cut(a, lambda P: -P[..., 2], -(z0 + z1) / 2 - .001, False)
    put('grille', 'm_Trim', move(hi, d, FW), walls(hi, d + .03, d, FW), move(lo, d + .010, FW), walls(lo, d + .035, d + .010, FW))
low = [(.352,.413,1),(.47,.417),(.592,.421,1),(.648,.330),(.655,.305),(.636,.280),(.59,.256),(.53,.243),(.40,.240),(.268,.240,1)]
I = zone(lambda x, y, z: nose(x, y, z) & (z < .5), on(sd(cr(low)), XZ)); put('intake', 'm_Trim', walls(I, 0, .02, FW)); put('intake', 'm_Black', walls(I, .02, .11, FW), move(I, .11, FW))
a, _ = cut(I, lambda P: P[..., 2], .262, False); put('intake', 'm_Trim', move(a, .012, FW), walls(a, .08, .012, FW))
C = zone(lambda x, y, z: (y < -1.75) & (x > .7) & (z < .6), on(sd(cr([(.818,.420),(.838,.500),(.852,.492),(.860,.40),(.863,.262,1),(.832,.262,1)])), XZ)); put('intake', 'm_Black', move(C, .05, (.3, -1, 0)), walls(C, 0, .05, (.3, -1, 0)))
lip = zone(lambda x, y, z: (y < -1.6) & (z < .35) & (x > .5), on(sd(cr([(.60,.10,1),(.612,.202,1),(.635,.224),(.72,.236),(.83,.250),(.90,.254),(1.1,.256,1),(1.1,.10,1)])), XZ)); put('lip', 'm_Trim', move(lip, -.012), walls(lip, 0, -.012))

# ---- lamps at the back
tf = [(.27,.900,1),(.4,.917),(.5,.927),(.6,.935),(.7,.942),(.8,.945),(1.1,.950,1),(1.1,.780,1),(.85,.782,1),(.80,.789),(.70,.797),(.66,.812),(.61,.836),(.5,.842),(.40,.846),(.34,.862)]
ts = [(1.913,.905),(1.932,.927),(2.0,.930),(2.12,.931),(2.2,1.0,1),(2.8,1.2,1),(2.8,.5,1),(2.3,.70,1),(2.2,.781),(2.1,.810),(1.98,.853),(1.93,.880)]
back = lambda x, y, z: (y > 1.75) & (z > .6)
G = zone(back, both_(on(sd(cr(tf)), XZ), on(sd(cr(ts, n=5)), YZ))); TD = nrm(np.array([.35, 1., 0])); put('tail', 'm_Trim', walls(G, 0, .004), move(G, .04, TD)); put('tail', 'm_Black', walls(G, .004, .04, TD)); put('lens', 'm_Lens', move(G, .003))
b, rest = cut(G, on(sd(cr([(.33,.876),(.60,.872),(.655,.852),(.70,.822),(.735,.808),(.80,.806),(.832,.815),(.838,.86),(.833,.905),(.812,.912),(.800,.85),(.790,.838),(.745,.838),(.705,.856),(.665,.882),(.61,.898),(.33,.893)])), XZ)); put('tail', 'm_Brakelight', move(b, .010, TD), walls(b, .035, .010, TD))
rf_ = zone(lambda x, y, z: (y > 1.8) & (x > .6) & (z < .7), on(sd(cr([(.766,.600),(.784,.626),(.796,.606),(.800,.395,1),(.771,.395,1)])), XZ)); put('reflector', 'm_Accent', move(rf_, .003), walls(rf_, 0, .003))
bk = zone(lambda x, y, z: (y > 1.7) & (z < .5), on(sd(cr([(-.1,.10,1),(-.1,.470,1),(.50,.460),(.575,.425),(.625,.393),(.68,.389),(.80,.383),(.86,.360),(.91,.322),(.96,.295,1),(1.1,.29,1),(1.1,.10,1)])), XZ)); put('lip', 'm_Trim', move(bk, -.008), walls(bk, 0, -.008))

# ---- sill, side gill, door handle
sk = zone(lambda x, y, z: (x > .6) & (np.abs(y) < 1.12) & (z < .4), lambda P: P[..., 2] - np.interp(P[..., 1], (-1.05, 0, .75, 1.05), (.243, .256, .276, .262)), False); put('sill', 'm_Black', sk)
b, _ = cut(sk, on(sd(cr([(-.957,.192),(-.90,.208),(-.75,.224),(0,.237),(.7,.247),(.85,.241),(.97,.216),(.965,.198),(.88,.180),(.5,.174),(-.85,.166),(-.94,.174)])), YZ)); put('sill', 'm_Trim', move(b, -.028, (1, 0, 0)), walls(b, 0, -.028, (1, 0, 0)))
gl = zone(lambda x, y, z: (x > .6) & (y < -.7) & (y > -1.1), on(sd(cr([(-1.008,.690),(-.995,.650),(-.970,.582,1),(-.798,.814,1),(-.86,.811),(-.895,.795),(-.985,.720)])), YZ)); put('gill', 'm_Trim', walls(gl, 0, .012)); put('gill', 'm_Black', move(gl, .022), walls(gl, .012, .022))
for l in ([(-.955,.722),(-.86,.735)], [(-.99,.676),(-.90,.690)], [(-.975,.60),(-.80,.812)]): f_ = on(band(np.array(l)), YZ); b, _ = cut(refine(gl, f_, .002, .018), f_, .009, False); put('gill', 'm_Trim', move(b, .002), walls(b, .020, .002))
hd = sup(.405, .843, .121, .054, 2.2, 40, .05); h = zone(lambda x, y, z: (x > .6) & (np.abs(y - .4) < .3) & (z > .7), on(sd(hd), YZ))
cu, _ = cut(h, on(sd(hd), YZ), -.004); d = on(sd(hd), YZ)(h[0]); q = h[0].copy(); q[..., 0] -= .022 * (1 - np.clip(1 + d / .045, 0, 1) ** 2); n = nrm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])); put('handle', 'm_Paint', (q, nrm(h[1] + .0 * n[:, None])))
hx = float(h[0][..., 0].max()); put('handle', 'm_Paint', out(loft([[(hx + o - .006 * (abs(s) ** 3) + dx, .405 + s * .112, .846 + s * .006 + dz) for dx, dz in sup(0, 0, .009, .0165 * (1 - .45 * abs(s) ** 3), 2.6, 12)] for o in (.004,) for s in np.linspace(-1, 1, 13)], True, True)))

# ---- gaps
E = surf.EL
groove(lambda x, y, z: (y < -.70) & (z > .69) & (x < .9), on(sl(np.concatenate([[(-.1, -2.166)], cr([(0,-2.166),(.19,-2.163),(.33,-2.151),(.42,-2.121),(.57,-2.076),(.67,-1.996),(.757,-1.912)], False)[:-1], E[(E[:, 0] < -.7)][:, [1, 0]]])), XY))
groove(lambda x, y, z: (x > .5) & (y > -.95) & (y < .8) & (z > .2), on(sd(cr([(-.69,.975,1),(-.695,.915),(-.745,.855),(-.768,.77),(-.777,.65),(-.772,.5),(-.755,.34),(-.748,.281,1),(-.5,.286),(0,.293),(.25,.299),(.4,.317),(.47,.347),(.53,.402),(.585,.52),(.625,.65),(.645,.77),(.635,.85),(.61,.93),(.587,.985),(.584,1.03,1)])), YZ))
groove(lambda x, y, z: (x > .5) & (y > -1.80) & (y < -1.5) & (z > .55), on(sl(cr([(-1.735,.742),(-1.70,.727),(-1.60,.650)], False)), YZ))
groove(lambda x, y, z: (x > .5) & (y > 1.55) & (y < 2.2) & (z > .5) & (z < .9), on(sl(cr([(1.60,.632),(1.665,.645),(1.8,.672),(1.95,.700),(2.05,.733),(2.09,.77),(2.12,.83)], False)), YZ))
groove(lambda x, y, z: (y > 1.8) & (y < 2.36) & (z > .98), on(sl(np.concatenate([[(.54, 1.84)], E[E[:, 0] > 1.87][:, [1, 0]], [(.60, 2.5)]])), XY))
groove(lambda x, y, z: (y > 2.1) & (z > .55) & (z < 1.03) & (x < .72), on(sl(cr([(.600,1.06),(.603,.99),(.601,.935),(.580,.850),(.552,.765),(.50,.697),(.42,.662),(.30,.652),(0,.650),(-.1,.650)], False)), XZ))
groove(lambda x, y, z: (x > .5) & (y > -.6) & (y < 1.1) & (z > .24) & (z < .35), lambda P: P[..., 2] - np.interp(P[..., 1], (-1.05, 0, .75, 1.05), (.243, .256, .276, .262)) - .0, .0015)
put('skin', 'm_Paint', paint)
c_ = S['wall'][0].mean(1); inside, _ = pick(S['wall'], (c_[:, 2] > .93) & (c_[:, 1] > -.72) & (c_[:, 1] < 1.95) & (c_[:, 0] < .86) & (sd(cr(belt))(c_[:, YZ]) > .012)); put('interior trim', 'm_Black', flip(move(inside, .012))); put('interior trim', 'm_Black', flip(move(R, .015)))

# ---- spoiler, mirrors, roof fin
def across(fn, xs, ang=35, closed=True): return out(loft([[(x, y, z) for y, z in fn(x)] for x in xs], closed, True, ang))
ip = lambda x, a, b: float(surf.ak(a, b, x))
def spoil(x):
    yr, zb = ip(x, [0,.3,.47,.6,.62], [2.414,2.402,2.369,2.30,2.285]), ip(x, [0,.3,.47,.6,.62], [1.030,1.028,1.020,1.008,1.004]); h = ip(x, [0,.14,.21,.40,.52,.595,.62], [.024,.025,.038,.036,.028,.008,.0]); l = .065 - .02 * (x / .6) ** 2; return [(yr - l, zb + .006), (yr - l * .4, zb + .009 + h * .42), (yr - .002, zb + .004 + h), (yr + .002, zb + h - .002), (yr - .004, zb + h * .5), (yr - .006, zb - .004), (yr - l * .5, zb - .004)]
put('spoiler', 'm_Trim', across(spoil, [0,.05,.10,.14,.17,.21,.28,.35,.42,.48,.53,.57,.60,.62]))
mir = []
for x, cy, cz, a, b, p, t in ((.795,-.525,1.030,.020,.012,2.4,0),(.815,-.505,1.035,.040,.045,2.6,0),(.835,-.492,1.038,.055,.062,3,0),(.87,-.470,1.039,.066,.069,3.4,0),(.91,-.445,1.039,.069,.070,3.6,0),(.95,-.418,1.038,.066,.068,3.6,0),(.985,-.394,1.036,.058,.064,3.4,0),(1.010,-.377,1.034,.046,.055,3,0),(1.024,-.366,1.034,.030,.042,2.6,0),(1.030,-.361,1.034,.012,.018,2.2,0)): mir.append([(x, y, z) for y, z in sup(cy, cz + .008, a, b, p, 24, t)])
M_ = out(loft(mir, True, True, 40)); face, M_ = pick(M_, (M_[1].mean(1)[:, 1] > .75) & (M_[0].mean(1)[:, 0] > .82)); put('mirror', 'm_Trim', M_); g = move(face, .006, (0, 1, 0)); put('mirror', 'm_Metal', g); put('mirror', 'm_Black', walls(face, 0, .006, (0, 1, 0)))
put('mirror', 'm_Trim', out(loft([[(x, y, z) for y, z in sup(cy, cz, a, b, 3, 12)] for x, cy, cz, a, b in ((.775,-.50,.962,.050,.012),(.82,-.495,.975,.048,.011),(.86,-.48,.985,.045,.012))], True, True)))
put('roof fin', 'm_Black', out(loft([[(x, y, z) for x, z in [(0, zt), (w * .30, zt - (zt - zb) * .06), (w * .62, zt - (zt - zb) * .45), (w * .85, zb + .003), (w, zb - .003), (0, zb - .012)]] for y, zt, zb, w in ((1.005,1.372,1.369,.004),(1.04,1.383,1.363,.013),(1.08,1.394,1.356,.019),(1.12,1.399,1.347,.022),(1.150,1.397,1.339,.021),(1.168,1.372,1.334,.016),(1.182,1.334,1.331,.004))], True, True, 40)))

# ---- diffuser and exhausts
PL = lambda x: ip(x, [0,.2,.4,.5,.6,.66], [2.495,2.491,2.472,2.455,2.425,2.40]) - 2.495                      # how the tail curves away in plan
xs = [0,.1,.2,.3,.4,.48,.54,.585]
put('diffuser', 'm_Trim', across(lambda x: [(y + PL(x), z - .008 * (x / .5) ** 2) for y, z in ((2.440,.484),(2.482,.490),(2.508,.484),(2.512,.472),(2.500,.457),(2.470,.450),(2.440,.450))], xs))
put('diffuser', 'm_Trim', out(loft([[(x + dx, y + dy, z) for dx, dy in ((-.030,.0),(.030,-.012),(.034,-.10),(-.030,-.10))] for x, y, z in ((.570,2.470,.482),(.592,2.462,.440),(.604,2.447,.36),(.606,2.432,.300),(.600,2.425,.278))], True, True)))
put('diffuser', 'm_Trim', across(lambda x: [(2.36 + PL(x), .452), (2.482 + PL(x), .452), (2.478 + PL(x), .40), (2.452 + PL(x), .290), (2.36 + PL(x), .285)], [0,.1,.183]))
put('diffuser', 'm_Black', across(lambda x: [(2.30, .47), (2.405 + PL(x), .47), (2.385 + PL(x), .285), (2.30, .20)], xs))
put('diffuser', 'm_Black', across(lambda x: [(2.10, .30), (2.43 + PL(x), .288), (2.40 + PL(x), .196), (2.30, .186), (2.10, .180)], [0,.1,.2,.3,.4,.46,.505]))
for x, z0, z1, y1 in ((.192,.285,.455,2.500),(.474,.285,.450,2.482)): put('diffuser', 'm_Trim', out(hexa([(x-.006,2.36,z0),(x+.006,2.36,z0),(x+.004,y1-.028+PL(x)*.6,z0),(x-.004,y1-.028+PL(x)*.6,z0),(x-.006,2.36,z1),(x+.006,2.36,z1),(x+.004,y1+.006+PL(x)*.6,z1),(x-.004,y1+.006+PL(x)*.6,z1)])))
for x in (.068, .192, .280, .390): put('diffuser', 'm_Trim', out(hexa([(x-.010,2.20,.182),(x+.010,2.20,.182),(x+.006,2.412+PL(x),.186),(x-.006,2.412+PL(x),.186),(x-.010,2.20,.28),(x+.010,2.20,.28),(x+.006,2.448+PL(x),.284),(x-.006,2.448+PL(x),.284)])))
EXH = [(.275, .326), (.388, .326)]; EY = lambda x: 2.518 + PL(x)
for x, z in EXH:
    y1 = EY(x); put('exhaust', 'm_Metal', at(turn([(2.30, .0500), (y1 - .030, .0505), (y1 - .006, .0530), (y1 - .001, .0525), (y1, .0508), (y1 - .012, .0415), (y1 - .018, .0400), (y1 - .045, .0400)], 32, 50, 'y'), (x, 0, z))); put('exhaust', 'm_Black', at(turn([(y1 - .045, .0400), (y1 - .078, .0400), (y1 - .078, .0005)], 32, 40, 'y'), (x, 0, z)))
put('plate', 'm_Plate', out(box((0, 2.413, .785), (.26, 2.419, .895)))); put('plate', 'm_Black', out(box((0, 2.380, .780), (.265, 2.415, .900))))

# ---- chin, floor, cabin
X, Wg, _ = surf.LAST['s']; b0 = X[Wg[:, 0]]; nf = surf.NF
ch = b0[:nf + 8]; ch = ch[ch[:, 1] < -1.825]; tg = np.gradient(ch[:, :2], axis=0); tg[0, 1] = 0; tg = nrm(tg); inw = np.stack([-tg[:, 1], tg[:, 0]], 1)
put('chin', 'm_Black', flip(loft([[(x + d * n[0], y + d * n[1], z if z0 is None else min(z, z0)) for (x, y, z), n in zip(ch, inw)] for d, z0 in ((.012, None), (.018, .172), (.030, .156), (.10, .150))], False, False, 50)))
ch = ch[np.r_[True, np.diff(ch[:, 1]) > 0]]
ys = np.unique(np.concatenate([np.linspace(-2.2, 2.30, 40), [-AX - .392, -AX + .392, AX - .392, AX + .392]])); sx = b0[nf:surf.NC - nf + 1]; V, F = [], []
def half(y, inwell): w = float(np.interp(y, sx[:, 1], sx[:, 0], left=None)) if sx[0, 1] < y < sx[-1, 1] else float(np.interp(y, ch[:, 1], ch[:, 0])) if y < 0 else .55; return min(w, .60) if inwell else w - .004
fz = lambda y: float(np.interp(y, (-2.2, -1.9, 1.0, 1.9, 2.3), (.160, .156, .160, .172, .205)))
fe = lambda y, inwell: fz(y) if inwell else max(fz(y), float(np.interp(y, np.r_[ch[:, 1], sx[:, 1]], np.r_[ch[:, 2], sx[:, 2]])) + .004)
for a, b in zip(ys, ys[1:]):
    w = min(abs((a + b) / 2 - AX), abs((a + b) / 2 + AX)) < .392; k = len(V); V += [(0, a, fz(a)), (0, b, fz(b)), (half(b, w), b, fe(b, w)), (half(a, w), a, fe(a, w))]; F.append((k, k + 1, k + 2, k + 3))
fl = mesh(V, F, 60); put('floor', 'm_Black', fl if fl[1][0, 0, 2] < 0 else flip(fl))
tub = [[(0, y0, .36), (.70 * k, y0, .36), (.755 * k, y0, .60), (.77 * k, y0, z)] for y0, z, k in ((-.80, .90, 1), (.0, .945, 1), (.9, .985, 1), (1.01, .99, .98), (1.03, .99, .76), (1.35, 1.02, .76))]; t = loft(tub, False, False, 30); put('interior tub', 'm_Black', t if t[1][0, 0, 2] > 0 else flip(t))
put('interior dash', 'm_Black', across(lambda x: [(-.80,.90),(-.62,.972),(-.42,.955 + .012 * (abs(x - .37) < .2)),(-.36,.90),(-.38,.74),(-.60,.40),(-.80,.40)], [0,.16,.20,.37,.54,.58,.70]))
put('interior dash', 'm_Black', out(box((0, -.45, .36), (.12, .75, .60)))); put('interior shelf', 'm_Black', out(hexa([(0,1.25,.80),(.70,1.25,.80),(.55,1.92,.90),(0,1.92,.90),(0,1.30,.985),(.66,1.30,.985),(.52,1.90,1.035),(0,1.90,1.035)])))
def seat(cx, y, k=1., rear=False):
    s = 0. if rear else 1.
    back_ = [[(cx + a, yy + b * .9, z + b * .35) for a, b in sup(0, 0, w, t, 3.5, 16)] for yy, z, w, t in ((y + .20, .48, .235, .055), (y + .235, .62, .25, .06), (y + .285, .80, .245, .055), (y + .33, .95, .205, .045), (y + .355, 1.04, .13, .035), (y + .365, 1.09, .125, .04), (y + .385, 1.17, .115, .04), (y + .395, 1.21, .07, .025))]
    put('interior seat', 'm_Accent', out(loft(back_, True, True, 50))); put('interior seat', 'm_Accent', out(loft([[(cx + a, yy, z + b) for a, b in sup(0, 0, w, .06, 3.5, 14)] for yy, z, w in ((y - .27, .50, .20), (y - .22, .53, .235), (y, .50, .245), (y + .20, .47, .235))], True, True, 50)))
    if not rear:
        for sg in (-1, 1): put('interior seat', 'm_Black', out(loft([[(cx + sg * .235 + a, yy + b, z) for a, b in sup(0, 0, .030, w, 2.6, 10)] for yy, z, w in ((y + .16, .50, .09), (y + .19, .65, .10), (y + .25, .82, .08), (y + .31, .93, .04))], True, True, 50)))
seat(.37, .17); seat(.34, .93, rear=True)
PARTS_L = {}                                                                          # driver's side only: the steering wheel
a = np.linspace(0, 2 * np.pi, 28, endpoint=False); c_ = np.array([.37, -.26, .86]); u_, v_ = np.array([1., 0, 0]), nrm(np.array([0, .42, .9])); n_ = np.cross(u_, v_)
ringm = out(loft([[c_ + (.178 + .014 * np.cos(b)) * (np.cos(t) * u_ + np.sin(t) * v_) + .014 * np.sin(b) * n_ for b in np.linspace(0, 2 * np.pi, 8, endpoint=False)] for t in np.append(a, 2 * np.pi)], True, False, 60)); put('interior wheel', 'm_Black', ringm, half=False); put('interior wheel', 'm_Black', out(hexa([c_ + p * u_ + q * v_ + r * n_ for r in (-.012, .012) for p, q in ((-.17, -.03), (.17, -.03), (.17, .03), (-.17, .03))])), out(hexa([c_ + p * u_ + q * v_ + r * n_ for r in (-.012, .012) for p, q in ((-.03, -.17), (.03, -.17), (.03, 0), (-.03, 0))])), half=False)

# ---- front wheel: 275 wide, forged ten-spoke star, polished faces
TR, TW, RR = .340, .275, .252
wh = lambda n, m, *s: put(n, m, *s, col='wheel', half=False)
wh('tyre', 'm_Tyre', turn([(.108, RR - .004), (.122, RR + .004), (.1345, .285), (.1365, .305), (.131, .324), (.118, .3345)][::-1], 60, 50), turn([(-.108, RR - .004), (-.122, RR + .004), (-.1345, .285), (-.1365, .305), (-.131, .324), (-.118, .3345)], 60, 50))
tp = [(-.118, .3345)]
for g in (-.075, -.027, .027, .075): tp += [(g - .0055, TR), (g - .0045, TR - .007), (g + .0045, TR - .007), (g + .0055, TR)]
wh('tyre', 'm_Tread', turn([(-.118, .3345), (-.105, .3385)] + tp[1:] + [(.105, .3385), (.118, .3345)], 60, 30))
wh('rim', 'm_RimEdge', turn([(.120, RR - .002), (.122, RR + .003), (.114, RR + .004)][::-1], 60, 30)); wh('rim', 'm_Rim', flip(turn([(.1195, RR - .002), (.104, RR - .012), (.085, RR - .020), (-.02, .222), (-.11, .232), (-.120, RR)][::-1], 60, 40)), turn([(-.122, RR + .003), (-.115, RR + .003)], 60)) 
def bar(p, q, wp, wq, xp, xq, dp=.032, dq=.032):
    "spoke piece between two points (y, z), polished on its face, sloping sides"
    p, q = np.array(p), np.array(q); d = (q - p) / np.linalg.norm(q - p); n = np.array([-d[1], d[0]]); V = [(x - dd, *(c + s * n * w * 1.45)) for c, w, x, dd in ((p, wp, xp, dp), (q, wq, xq, dq)) for s in (-1, 1)] + [(x, *(c + s * n * w)) for c, w, x, dd in ((p, wp, xp, dp), (q, wq, xq, dq)) for s in (-1, 1)]
    sd_ = mesh(V, [(0, 2, 6, 4), (1, 5, 7, 3)], 10); tp_ = mesh(V, [(4, 6, 7, 5)], 10); f = lambda s, ref: s if (s[1][0, 0] @ ref) > 0 else flip(s); m = np.array([0, *n]); wh('rim', 'm_RimEdge', f(tp_, np.array([1., 0, 0]))); a_, b_ = pick(sd_, np.arange(len(sd_[0])) < 2); wh('rim', 'm_Rim', f(a_, -m), f(b_, m))
pol = lambda r, a: (r * np.cos(np.radians(a)), r * np.sin(np.radians(a)))
for k in range(10):
    a0 = 36 * k + 18 * 0; s_ = pol(.202, a0); bar(pol(.246, a0), s_, .0085, .0075, .110, .100)
    for sg in (-1, 1): nd = pol(.113, a0 + 18 * sg - 1.5 * sg); bar(s_, nd, .0048, .0055, .100, .080); bar(pol(.116, a0 + 18 * sg - 1.5 * sg), pol(.055, a0 + 9 * sg), .0055, .0085, .080, .070)
wh('rim', 'm_Rim', turn([(.072, .0005), (.074, .026), (.070, .030), (.068, .064), (.030, .072)][::-1], 30, 30))
for k in range(5): wh('rim', 'm_Metal', at(turn([(.078, .0005), (.078, .008), (.066, .009)][::-1], 6, 20), (0, *pol(.050, 90 + 72 * k))))
wh('disc', 'm_Disc', turn([(-.018, .115), (.016, .115)], 48) if 0 else turn([(.020, .110), (.020, .188), (-.012, .188), (-.012, .110)][::-1], 48, 30)); wh('disc', 'm_Black', turn([(.034, .0005), (.034, .095), (.018, .112)][::-1], 30, 30))
sec = lambda t, r0, r1, x0, x1: [(x, r * np.cos(t), r * np.sin(t)) for x, r in ((x0, r0), (x1 - .006, r0), (x1, r0 + .008), (x1, r1 - .008), (x1 - .006, r1), (x0, r1))]
put('caliper', 'm_Caliper', out(loft([sec(t, .118 + e, .204 - e, -.050, .052) for t, e in zip(np.radians(np.linspace(-32, 32, 11)), [.02, .008, .002, 0, 0, 0, 0, 0, .002, .008, .02])], True, True, 35)), col='caliper', half=False)

# ---- hand over
MIR = np.array([-1, 1, 1.]); OUT = {}
for (col, name, mat, hf_), s in PARTS.items():
    P, N = clean(cat(*s))
    if col == 'body': P = P + (0, 0, DZ)
    if hf_: P, N = np.concatenate([P, (P * MIR)[:, ::-1]]), np.concatenate([N, (N * MIR)[:, ::-1]])
    OUT.setdefault((col, name, mat), []).append((P, N))
OUT = {k: cat(*v) for k, v in OUT.items()}; b = np.concatenate([v[0].reshape(-1, 3) for k, v in OUT.items() if k[0] == 'body']); cnt = {}
for k, v in OUT.items(): cnt[k[0]] = cnt.get(k[0], 0) + len(v[0])
spec = {'name': 'BMW M4 Competition', 'length': round(float(np.ptp(b[:, 1])), 3), 'width': 1.887, 'height': round(float(b[:, 2].max()), 3), 'wheelbase': 2.857, 'front': {'x': .803, 'r': TR, 'w': TW}, 'rear': {'x': .796, 'r': .342, 'w': .285},
        'lamps': [[s * a, s * c, h + DZ, y, t] for s in (1, -1) for a, c, h, y, t in ((.33, .61, .885, 2.36, .011), (.66, .83, .835, 2.30, .016))], 'exhaust': [[s * x, round(EY(x), 3), z + DZ] for s in (1, -1) for x, z in EXH]}
for l in spec['lamps']: l[0], l[1] = sorted(l[:2])
json.dump(spec, open('spec.json', 'w'), indent=1); print('triangles', cnt, '| size', np.ptp(b, axis=0).round(3), 'z from', b[:, 2].min().round(3)); print(sorted(((len(v[0]), k[1] + ' ' + k[2]) for k, v in OUT.items()), reverse=True)[:14])
try: import bpy
except ImportError: bpy = None
if bpy is None:
    names = sorted({k[2] for k in OUT}); PL_ = []
    def place(c):
        for (col, _, mat), (P, N) in OUT.items():
            if col != c: continue
            if c == 'body': PL_.append((P, N, names.index(mat))); continue
            for end, y in (('front', -AX), ('rear', AX)):
                e = spec[end]; g = np.array([e['w'] / TW, e['r'] / TR, e['r'] / TR])
                for s in (1, -1): r_ = np.array([s, s, 1]); PL_.append((P * g * r_ + (s * e['x'], y, e['r']), N * r_, names.index(mat)))
    for c in ('body', 'wheel', 'caliper'): place(c)
    np.savez('out/parts.npz', P=np.concatenate([p[0] for p in PL_]), N=np.concatenate([p[1] for p in PL_]), M=np.concatenate([np.full(len(p[0]), p[2]) for p in PL_]), names=np.array(names))
else:
    bpy.ops.wm.read_factory_settings(use_empty=True); mats = {}
    for c in ('body', 'wheel', 'caliper'): bpy.context.scene.collection.children.link(bpy.data.collections.new(c))
    for (c, name, mat), (P, N) in OUT.items():
        q = np.round(P.reshape(-1, 3) * 1e5).astype(np.int64); _, first, inv = np.unique(q, axis=0, return_index=True, return_inverse=True); T = inv.reshape(-1, 3); ok = (T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2]); T, N = T[ok], N[ok]
        me = bpy.data.meshes.new(name); me.from_pydata(P.reshape(-1, 3)[first].tolist(), [], T.tolist()); me.polygons.foreach_set('use_smooth', [True] * len(T)); me.normals_split_custom_set(nrm(N).reshape(-1, 3).tolist())
        if mat not in mats: mats[mat] = bpy.data.materials.new(mat)
        me.materials.append(mats[mat]); o = bpy.data.objects.new(f'{name} {mat[2:]}', me); bpy.data.collections[c].objects.link(o)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('car.blend'), compress=True); print('SAVED car.blend')
