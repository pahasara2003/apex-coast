# Builds car.blend: feature curves traced from the blueprint, Coons patches between them, mirrored.
import bpy, bmesh, math, json, os
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree
A = np.array
SPEC = {"name": "Lamborghini Aventador", "length": 4.78, "width": 2.03, "height": 1.136, "wheelbase": 2.7, "front": {"x": 0.86, "r": 0.3305, "w": 0.255}, "rear": {"x": 0.85, "r": 0.3545, "w": 0.335}, "lamps": [[0.44, 0.84, 0.765, 2.09, 0.018], [-0.84, -0.44, 0.765, 2.09, 0.018]], "exhaust": [[0, 2.23, 0.32]]}; json.dump(SPEC, open('spec.json', 'w'), indent=1)

# ---------------------------------------------------------------- materials
MATS = dict(m_Paint=((.75,.12,.01),0,.25), m_Trim=((.012,.012,.012),0,.15), m_Black=((.012,.012,.013),0,.7), m_Carbon=((.03,.03,.032),0,.35),
 m_Glass=((.015,.018,.02),0,.05), m_Lens=((.9,.92,.95),0,.03), m_Accent=((.35,.1,.02),0,.7), m_Metal=((.8,.8,.8),1,.15), m_Headlight=((1,1,1),0,.3),
 m_Brakelight=((1,.03,.02),0,.3), m_Signal=((.95,.6,.3),0,.3), m_Plate=((.8,.8,.78),0,.5), m_Rim=((.03,.03,.033),.6,.3), m_RimEdge=((.5,.5,.52),1,.25),
 m_Disc=((.3,.3,.3),1,.35), m_Tyre=((.012,.012,.012),0,.85), m_Tread=((.01,.01,.01),0,.95), m_Caliper=((.85,.35,.02),0,.35))
bpy.ops.wm.read_factory_settings(use_empty=True)
M = {}
for n, (c, me, ro) in MATS.items():
    m = bpy.data.materials.new(n); m.use_nodes = True; b = next(x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (*c, 1); b.inputs['Metallic'].default_value = me; b.inputs['Roughness'].default_value = ro; m.diffuse_color = (*c, 1)
    if n in ('m_Glass', 'm_Lens'): b.inputs['Alpha'].default_value = .82 if n == 'm_Glass' else .18; m.surface_render_method = 'BLENDED'
    if n == 'm_Paint': b.inputs['Coat Weight'].default_value = 1
    if n in ('m_Headlight', 'm_Brakelight'): b.inputs['Emission Color'].default_value = (*c, 1); b.inputs['Emission Strength'].default_value = 3
    M[n] = m
COL = {}
for n in ('body', 'wheel', 'caliper'):
    COL[n] = bpy.data.collections.new(n); bpy.context.scene.collection.children.link(COL[n])

def make(name, verts, faces, mats, col='body', angle=28, mirror=False):
    """faces with one material name each; mirror doubles the part to x<0"""
    verts = [tuple(v) for v in verts]
    if isinstance(mats, str): mats = [mats] * len(faces)
    if mirror:
        k = len(verts); verts = verts + [(-x, y, z) for x, y, z in verts]; faces = list(faces) + [tuple(i + k for i in reversed(f)) for f in faces]; mats = mats * 2
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], [tuple(f) for f in faces]); names = sorted(set(mats))
    for n in names: me.materials.append(M[n])
    me.polygons.foreach_set('material_index', [names.index(m) for m in mats]); me.polygons.foreach_set('use_smooth', [True] * len(faces))
    me.set_sharp_from_angle(angle=math.radians(angle)); me.update()
    o = bpy.data.objects.new(name, me); COL[col].objects.link(o); return o

# ---------------------------------------------------------------- curves (x out, y back, z up; None after a point = corner there)
P = dict(
 # nose and bonnet
 n0=(0,-2.487,.407), nH=(.42,-2.366,.432), nG=(.475,-2.376,.425), P1=(.755,-2.2,.465), P2=(.845,-2.05,.243), P3=(.735,-2.2,.148), P4=(.44,-2.385,.145), P5=(.338,-2.3,.275),
 h0=(0,-2.285,.558), hH=(.4,-2.2,.553), G1=(.527,-2.155,.58), F0=(.615,-2.03,.628), K0=(.788,-2.12,.53), Eh=(.845,-1.83,.668), HBL=(.65,-2.2,.517),
 c0=(0,-1.59,.768), cH=(.285,-1.57,.772), G2=(.61,-1.585,.777), Fv=(.795,-1.45,.79), We=(.832,-1.30,.8), A0=(.848,-1.19,.782), w0=(0,-1.53,.768),
 # roof
 t0=(0,-.53,1.082), tA=(.41,-.507,1.082), tB=(.59,-.485,1.066), e0=(0,.82,1.071), eA=(.28,.76,1.087), Be=(.557,.69,1.074), X0=(.645,.55,1.043), Cw=(.622,.42,1.028),
 # belt and side
 D1=(.885,-.83,.724), D3=(.765,.26,.85), Dw=(.69,.525,.888), D0=(.96,-.97,.622), D4=(.95,.35,.797), sF=(.928,-.92,.26), K1=(.935,.16,.305), S1=(.965,.51,.387),
 E1=(.915,-1.35,.774), a0=(.94,-1.69,.13), a0b=(.957,-1.718,.243), a1=(.988,-1.66,.54), a2=(.991,-1.615,.60), a3=(.991,-1.35,.703), a4=(.985,-1.07,.60), a5=(.955,-.985,.26), a6=(.935,-1.02,.13),
 r0=(.95,1.005,.125), rm=(.98,.985,.33), r1=(1.012,1.06,.615), r3=(1.015,1.35,.74), r5=(.99,1.735,.435), r6=(.965,1.735,.275),
 I2=(1.008,.745,.717), Z0=(.85,.635,.715), Z1=(.83,.45,.40), M1=(.86,.915,.893), M2=(.735,1.72,.902), M3=(.69,1.88,.875), E2=(.943,1.35,.885),
 # tail
 q1=(.61,1.6,.945), fr1=(.462,1.65,.94), fr2=(.5,1.95,.895), fe=(.41,.86,1.066), R0=(0,2.035,.863), Rm=(.345,1.99,.858), V0=(0,2.23,.828), V1=(.37,2.19,.818), V2=(.53,2.2,.833),
 T2=(.857,2.01,.80), T3=(.925,1.91,.54), V3=(.872,1.965,.713), V4=(.385,2.172,.78), b0=(0,2.13,.53), b1=(.385,2.11,.522), W2=(.885,1.95,.505), y0=(0,1.82,.877),
 U1=(.905,2.0,.5), U3=(.56,2.235,.5), U5=(0,2.292,.52), U2=(.945,1.965,.28), L3=(.56,2.2,.322), L5=(0,2.225,.43), nc=(0,-2.39,.268), g0=(0,-2.405,.172), sp0=(0,-2.478,.162), spu=(0,-2.44,.13), P4u=(.44,-2.35,.13))
P = {k: A(v, float) for k, v in P.items()}
CDEF = {}
def C(name, a, mid, b): CDEF[name] = [P[a]] + [None if m is None else A(m, float) for m in mid] + [P[b]]
# bonnet
C('n1','n0',[(.1,-2.462,.41),(.2,-2.436,.415),(.31,-2.402,.423)],'nH'); C('n2','nH',[],'nG'); C('n3','nG',[(.62,-2.292,.445)],'P1')
C('h1','h0',[(.1,-2.288,.549),(.25,-2.245,.55)],'hH'); C('h2','hH',[],'G1')
C('cn','n0',[(0,-2.4,.475)],'h0'); C('cHn','nH',[(.415,-2.29,.495)],'hH'); C('cGn','nG',[(.5,-2.27,.505)],'G1')
C('ch','h0',[(0,-2.0,.66),(0,-1.8,.717)],'c0'); C('cH','hH',[(.363,-2.0,.648),(.325,-1.8,.712)],'cH'); C('cG','G1',[(.55,-2.0,.643),(.58,-1.8,.713)],'G2')
C('r1','c0',[(.1,-1.587,.769)],'cH'); C('r2','cH',[(.45,-1.58,.776)],'G2'); C('r3','G2',[(.7,-1.525,.787)],'Fv')
C('F1','F0',[(.7,-1.77,.715),(.76,-1.58,.769)],'Fv'); C('F2','Fv',[(.818,-1.37,.798)],'We'); C('F3','We',[(.842,-1.24,.793)],'A0')
C('GF','G1',[(.555,-2.12,.602)],'F0'); C('FE','F0',[(.72,-1.945,.652)],'Eh'); C('Ea','K0',[(.822,-1.97,.605)],'Eh')
C('Eb','Eh',[(.878,-1.65,.727),(.905,-1.5,.76)],'E1'); C('Ec','E1',[(.913,-1.15,.762),(.903,-1.0,.742)],'D1')
C('HB','G1',[(.58,-2.18,.545),None],'HBL') ; C('HC','HBL',[(.72,-2.165,.518)],'K0'); C('P1K','P1',[],'K0')
# fender side
C('J','P1',[(.86,-2.02,.495),(.94,-1.83,.52)],'a1'); C('K','K0',[(.88,-1.95,.555),(.95,-1.78,.58)],'a2')
C('i1','P1',[],'P2'); C('i2','P2',[],'P3'); C('i3','P4',[(.6,-2.29,.146)],'P3'); C('iL1','nH',[(.388,-2.335,.40)],'P5'); C('iL2','P5',[],'P4')
C('s1','P2',[(.91,-1.88,.243)],'a0b'); C('s2','P3',[(.84,-2.04,.135),(.91,-1.86,.13)],'a0')
C('ar0','a0',[],'a0b'); C('ar1','a0b',[(.973,-1.712,.38),(.984,-1.693,.47)],'a1'); C('ar2','a1',[],'a2'); C('ar3','a2',[(.991,-1.55,.65),(.991,-1.45,.69)],'a3')
C('ar4','a3',[(.991,-1.23,.685),(.99,-1.13,.645)],'a4'); C('ar5','a4',[(.982,-1.02,.5),(.972,-.99,.38)],'a5'); C('ar6','a5',[],'a6')
C('Ex','E1',[(.955,-1.35,.76),(.982,-1.35,.735)],'a3'); C('aD','a4',[],'D0'); C('D0D1','D0',[(.93,-.9,.675)],'D1')
C('df','D0',[(.944,-.945,.45)],'sF'); C('sl0','a5',[],'sF')
# cabin
C('wb','w0',[(.15,-1.522,.768),(.3,-1.5,.77),(.5,-1.45,.777),(.7,-1.375,.79)],'We'); C('wm','c0',[],'w0')
C('wc','w0',[(0,-1.3,.845),(0,-1.0,.94),(0,-.75,1.018)],'t0'); C('wt1','t0',[(.2,-.525,1.084)],'tA'); C('wt2','tA',[],'tB')
C('B1','We',[(.732,-1.0,.905),(.665,-.76,.985)],'tB'); C('B2','tB',[(.567,-.3,1.088),(.553,-.1,1.102),(.548,.15,1.108),(.55,.4,1.096)],'Be')
C('Ac','tA',[(.39,-.3,1.114),(.37,-.1,1.13),(.352,.1,1.136),(.335,.26,1.132),(.295,.55,1.108)],'eA'); C('rc','t0',[(0,-.3,1.108),(0,-.1,1.122),(0,.1,1.127),(0,.35,1.118),(0,.6,1.097)],'e0')
C('C1','A0',[(.79,-1.0,.862),(.72,-.8,.94),(.67,-.6,.998),(.637,-.4,1.032),(.618,-.2,1.053),(.606,0,1.062),(.607,.2,1.052)],'Cw'); C('C2','Cw',[(.632,.48,1.038)],'X0')
C('Wr','Cw',[(.655,.47,.965)],'Dw'); C('Da','A0',[(.862,-1.05,.752),(.872,-.93,.731)],'D1')
C('Db','D1',[(.872,-.7,.73),(.845,-.4,.77),(.81,-.05,.813)],'D3'); C('Dc','D3',[(.735,.4,.871)],'Dw')
C('Br','Be',[],'X0'); C('Xm','X0',[(.71,.68,.998)],'M1'); C('Dm','Dw',[(.72,.66,.905)],'M1'); C('eB','eA',[(.42,.725,1.085)],'Be')
# door, quarter
C('Ed','D0',[(.966,-.5,.69),(.966,0,.755)],'D4'); C('D34','D3',[(.88,.31,.83)],'D4'); C('dr','D4',[(.945,.3,.70),(.938,.23,.5)],'K1')
C('sl1','sF',[(.93,-.4,.28)],'K1'); C('sl2','K1',[(.95,.36,.34)],'S1'); C('sl3','S1',[(.975,.82,.34)],'rm'); C('sb','a6',[(.94,-.5,.13),(.945,.5,.13)],'r0')
C('Ma','D3',[(.80,.5,.878),(.835,.72,.888)],'M1'); C('Mb','M1',[(.843,1.15,.912),(.82,1.4,.918)],'M2'); C('Mc','M2',[],'M3')
C('Ee','D4',[(.955,.6,.835),(.953,1.0,.872)],'E2'); C('Ef','E2',[(.92,1.6,.87),(.895,1.8,.84)],'T2')
C('it','D4',[(.985,.6,.757),None],'I2'); C('Q','I2',[(1.012,.9,.668)],'r1'); C('E2r','E2',[(.985,1.35,.845),(1.01,1.35,.79)],'r3')
C('rr0','r0',[],'rm'); C('rr1','rm',[(.995,.995,.47),(1.004,1.02,.545)],'r1'); C('rr2','r1',[(1.014,1.14,.69),(1.015,1.24,.73)],'r3'); C('rr3','r3',[(1.015,1.48,.725),(1.012,1.6,.66),(1.003,1.68,.56)],'r5'); C('rr4','r5',[],'r6')
C('bl','I2',[],'S1'); C('zt','D4',[],'Z0'); C('zb','K1',[],'Z1'); C('zz','Z0',[],'Z1'); C('zi','I2',[],'Z0'); C('zs','S1',[],'Z1')
C('B3','Be',[(.575,1.0,1.04),(.592,1.35,.99)],'q1'); C('qm','q1',[],'M2'); C('MT','M3',[],'T2'); C('r5T','r5',[],'T3'); C('T32','T3',[(.895,1.965,.68)],'T2')
# tail
C('en','e0',[(.14,.79,1.08)],'eA'); C('ef','eA',[],'fe'); C('fr','fe',[(.437,1.25,1.008)],'fr1'); C('frb','fr1',[],'fr2'); C('qf','q1',[],'fr1'); C('mf','M3',[],'fr2')
C('Rr1','R0',[],'Rm'); C('Rr2','Rm',[],'fr2'); C('vv0','R0',[],'V0'); C('vv1','Rm',[],'V1'); C('vv2','fr2',[],'V2'); C('vt1','V0',[],'V1'); C('vt2','V1',[],'V2'); C('vt3','V2',[(.70,2.115,.817)],'T2')
C('yt','y0',[(.3,1.77,.888),None],'fr1'); C('yc','y0',[],'R0'); C('ec','e0',[(0,1.3,.985)],'y0')
C('l1','V1',[],'V4'); C('lb','V4',[(.53,2.13,.724),None],'V3'); C('lr','T2',[],'V3'); C('gr','V3',[(.885,1.955,.62)],'W2'); C('gl','V4',[(.41,2.147,.665),None],'b1'); C('tc','V0',[(0,2.205,.8),(0,2.17,.7)],'b0'); C('tb','b0',[],'b1')
C('gb','b1',[(.56,2.09,.51)],'W2'); C('UW','U1',[],'W2'); C('TU','T3',[],'U1'); C('uu1','U5',[(.37,2.242,.52),None],'U3'); C('uu2','U3',[(.73,2.13,.5)],'U1'); C('bU','b0',[],'U5')
C('u21','U1',[(.93,2.005,.4)],'U2'); C('r6U','r6',[],'U2'); C('ll2','L3',[(.86,2.045,.305),None],'U2'); C('ll1','L5',[(.365,2.205,.424),None],'L3'); C('uc','U5',[(0,2.28,.48)],'L5'); C('u33','U3',[(.56,2.235,.455)],'L3')
# lower front
C('ncc','n0',[(0,-2.44,.335)],'nc'); C('ncb','nc',[(.2,-2.35,.268)],'P5'); C('gc','nc',[],'g0'); C('gb0','g0',[(.25,-2.40,.165)],'P4'); C('sp','sp0',[(.22,-2.45,.156)],'P4'); C('spc','g0',[],'sp0')

PATCH = []
def patch(name, top, right, bottom, left, mat='m_Paint', **k): PATCH.append(dict(name=name, e=[top, right, bottom, left], mat=mat, **k))
# four sides in order round the patch; a word per curve, '-' = run backwards, '.' = this side is a single point
patch('nose1','n1','cHn','-h1','-cn'); patch('nose2','n2','cGn','-h2','-cHn'); patch('nose3','n3','P1K','-HC -HB','-cGn')
patch('hood1','h1','cH','-r1','-ch'); patch('hood2','h2','cG','-r2','-cH'); patch('hood3','GF','F1','-r3','-cG')
patch('lampF','HB HC','Ea','-FE -GF','.',mat='lampF')
patch('fendT','FE','Eb Ec','-Da','-F3 -F2 -F1')
patch('fs1','J','-ar1','-s1','-i1'); patch('fs2','s1','-ar0','-s2','-i2'); patch('fs3','K','-ar2','-J','P1K'); patch('fs4','K','ar3','-Ex','-Eb -Ea')
patch('fs5','Ex','ar4','aD D0D1','-Ec'); patch('fs6','aD','df','-sl0','-ar5')
patch('intF','n2 n3','i1 i2','-i3','-iL2 -iL1',mat='intF')
patch('chin','n1','iL1','-ncb','-ncc'); patch('grlF','ncb','iL2','-gb0','-gc',mat='grlF'); patch('split','gb0','.','-sp','-spc',mat='m_Black')
patch('cowl','r1 r2 r3','F2','-wb','-wm',mat='m_Black'); patch('screen','wb','B1','-wt2 -wt1','-wc',mat='m_Glass')
patch('roof1','wt1','Ac','-en','-rc'); patch('roof2','wt2','B2','-eB','-Ac'); patch('pillar','F3','C1 C2','-Br','-B2 -B1',mat='m_Paint')
patch('window','Da Db Dc','-Wr','-C1','.',mat='m_Glass'); patch('cvent','C2','Xm','-Dm','-Wr',mat='m_Black'); patch('ledge','Ma','.','-Dm -Dc','.')
patch('doorT','Db','D34','-Ed','D0D1'); patch('door','Ed','dr','-sl1','-df'); patch('sill','sl0 sl1 sl2 sl3','-rr0','-sb','-ar6')
patch('qtop','Ma Mb Mc','MT','-Ef -Ee','-D34'); patch('butt','Mb','-qm','-B3 Br','Xm')
patch('q1','Ee','E2r','-rr2','-Q -it'); patch('q2','Ef','-T32 -r5T','-rr3','-E2r'); patch('q3','Q','-rr1','-sl3','-bl')
patch('scoop','dr','zb','-zz','-zt',mat='scoop',out=(1,0,0)); patch('sctop','it','zi','-zt','.',mat='m_Paint',out=(0,0,-1)); patch('scbot','sl2','zs','-zb','.',out=(0,0,1)); patch('blade','bl','zs','-zz','-zi',mat='m_Trim',out=(0,-1,0))
patch('deck1','eB','B3','qf','-fr -ef'); patch('deck2','qm','Mc','mf','-frb -qf')
patch('tpanel','yt','frb','-Rr2 -Rr1','-yc'); patch('sp1','Rr1','vv1','-vt1','-vv0'); patch('sp2','Rr2','vv2','-vt2','-vv1'); patch('sp3','mf','vv2','vt3','-MT')
patch('lampR','vt2 vt3','lr','-lb','-l1',mat='lampR',out=(0,1,0)); patch('grlR','lb','gr','-gb','-gl',mat='grlR',out=(0,1,0)); patch('tface','vt1','l1 gl','-tb','-tc',out=(0,1,0))
patch('rside','T32 lr','gr','-UW','-TU',mat='m_Paint',out=(.3,1,0)); patch('shelf','tb gb','-UW','-uu2 -uu1','-bU',out=(0,0,1))
patch('bump1','uu1','u33','-ll1','-uc',out=(0,1,0)); patch('bump2','uu2','u21','-ll2','-u33',out=(0,1,0)); patch('bump3','r5T TU','u21','-r6U','-rr4',out=(1,0,0))
patch('ebay','en ef','fr','-yt','-ec',mat='ebay',out=(0,0,1))

# ---------------------------------------------------------------- sampling
def dense(pts):
    """centripetal Catmull-Rom through the points, split at corners"""
    segs, cur = [], []
    for p in pts:
        if p is None: segs.append(cur); cur = [cur[-1]]
        else: cur.append(p)
    segs.append(cur); out = []
    for s in segs:
        if len(s) == 2: out += list(np.linspace(s[0], s[1], 24)); continue
        s = [2 * s[0] - s[1]] + s + [2 * s[-1] - s[-2]]
        for i in range(1, len(s) - 2):
            p0, p1, p2, p3 = s[i-1:i+3]; t = [0]
            for a, b in ((p0, p1), (p1, p2), (p2, p3)): t.append(t[-1] + max(1e-6, np.linalg.norm(b - a)) ** .5)
            for u in np.linspace(t[1], t[2], 24):
                f = lambda a, b, ta, tb: a * ((tb - u) / (tb - ta)) + b * ((u - ta) / (tb - ta))
                a1, a2, a3 = f(p0, p1, t[0], t[1]), f(p1, p2, t[1], t[2]), f(p2, p3, t[2], t[3])
                out.append(f(f(a1, a2, t[0], t[2]), f(a2, a3, t[1], t[3]), t[1], t[2]))
    return A(out)
DEN = {k: dense(v) for k, v in CDEF.items()}
def length(d): return np.linalg.norm(np.diff(d, axis=0), axis=1).sum()
STEP = .036
N = {k: max(2, round(length(d) / STEP)) for k, d in DEN.items()}
def names(e): return [] if e == '.' else [w.lstrip('-') for w in e.split()]
for it in range(4000):                                       # opposite sides need equal counts: grow the shorter one
    bad = False
    for q in PATCH:
        for i in (0, 1):
            a, b = names(q['e'][i]), names(q['e'][i + 2])
            if not a or not b: continue
            na, nb = sum(N[k] for k in a), sum(N[k] for k in b)
            if na != nb:
                bad = True; s = a if na < nb else b
                for _ in range(abs(na - nb)): k = max(s, key=lambda k: length(DEN[k]) / N[k]); N[k] += 1
    if not bad: break
else: raise SystemExit('counts do not settle')
def resample(d, n, pts):
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(d, axis=0), axis=1))]); t = np.linspace(0, s[-1], n + 1)
    for i, p in enumerate(pts[:-1]):                         # corners must be sample points
        if pts[i + 1] is None: c = s[np.argmin(np.linalg.norm(d - p, axis=1))]; j = np.argmin(abs(t[1:-1] - c)) + 1; t[:j+1] = np.linspace(0, c, j + 1); t[j:] = np.linspace(c, s[-1], n - j + 1)
    return np.stack([np.interp(t, s, d[:, i]) for i in range(3)], 1)
CUR = {k: resample(DEN[k], N[k], CDEF[k]) for k in DEN}
def side(e):
    out = None
    for w in e.split():
        c = CUR[w.lstrip('-')]; c = c[::-1] if w[0] == '-' else c
        if out is not None and np.linalg.norm(out[-1] - c[0]) > 1e-6: raise SystemExit(f'side "{e}" breaks at {w}')
        out = c if out is None else np.vstack([out, c[1:]])
    return out
class Surf:
    def __init__(s, q):
        e = q['e']; s.name = q['name']; sd = [None if x == '.' else side(x) for x in e]
        for i in range(4):
            if sd[i] is None: o = sd[(i + 2) % 4]; sd[i] = np.repeat(sd[i-1][-1:], 2 if o is None else len(o), 0)
        for i in range(4):
            if np.linalg.norm(sd[i][-1] - sd[(i + 1) % 4][0]) > 1e-6: raise SystemExit(f'{s.name}: side {i} does not meet side {i+1}: {sd[i][-1]} {sd[(i+1)%4][0]}')
        s.t, s.r, s.b, s.l = sd[0], sd[1], sd[2][::-1], sd[3][::-1]; s.nu, s.nv = len(s.t) - 1, len(s.r) - 1
        u, v = np.linspace(0, 1, s.nu + 1), np.linspace(0, 1, s.nv + 1); s.G = s.at(*np.meshgrid(u, v, indexing='ij'))
        n = np.cross(s.G[1:, 1:] - s.G[:-1, :-1], s.G[:-1, 1:] - s.G[1:, :-1]).sum((0, 1)); c = s.G.mean((0, 1))
        o = q.get('out'); o = A(o, float) if o is not None else c - A([0, np.clip(c[1], -1.6, 1.6), .45]); s.flip = n @ o < 0; s.n = n / np.linalg.norm(n) * (-1 if s.flip else 1)
    def at(s, u, v):
        f = lambda c, t: np.stack([np.interp(t, np.linspace(0, 1, len(c)), c[:, i]) for i in range(3)], -1)
        U, V = np.asarray(u, float)[..., None], np.asarray(v, float)[..., None]
        return (1-V)*f(s.t, u) + V*f(s.b, u) + (1-U)*f(s.l, v) + U*f(s.r, v) - ((1-U)*(1-V)*s.t[0] + U*(1-V)*s.t[-1] + (1-U)*V*s.b[0] + U*V*s.b[-1])
SV, SF, SM = [], [], []
def grid(G, mat, flip):
    nu, nv = G.shape[0], G.shape[1]; k = len(SV); SV.extend(G.reshape(-1, 3))
    for i in range(nu - 1):
        for j in range(nv - 1):
            f = (k+i*nv+j, k+(i+1)*nv+j, k+(i+1)*nv+j+1, k+i*nv+j+1); SF.append(f[::-1] if flip else f); SM.append(mat(i / (nu-1), j / (nv-1)) if callable(mat) else mat)
def loop(nu, nv, a, b, c, d):
    """parameters round the rectangle a<u<b, c<v<d"""
    u, v = np.linspace(a, b, nu + 1), np.linspace(c, d, nv + 1)
    return np.concatenate([u, np.full(nv, b), u[::-1][1:], np.full(nv, a)]), np.concatenate([np.full(nu + 1, c), v[1:], np.full(nu, d), v[::-1][1:]])
def pocket(s, m, depth, frame, wall, floor):
    """a frame of width m (a, b, c, d in patch units), then straight in by the depth vector, then a floor"""
    a, b, c, d = m; o = s.at(*loop(s.nu, s.nv, 0, 1, 0, 1)); i = s.at(*loop(s.nu, s.nv, a, 1-b, c, 1-d)); dv = A(depth, float)
    grid(np.stack([o, i], 1), frame, s.flip); grid(np.stack([i, i + dv], 1), wall, s.flip)
    u, v = np.linspace(a, 1-b, s.nu + 1), np.linspace(c, 1-d, s.nv + 1); grid(s.at(*np.meshgrid(u, v, indexing='ij')) + dv, floor, s.flip)
SURF = {}
for q in PATCH:
    s = SURF[q['name']] = Surf(q); m = q['mat']
    if m == 'intF': pocket(s, (.10,.13,.10,.16), (0,.13,0), 'm_Paint', 'm_Black', 'm_Black')
    elif m == 'grlF': pocket(s, (0,0,0,0), (0,.1,0), 'm_Black', 'm_Black', 'm_Black')
    elif m == 'grlR': pocket(s, (.08,.05,.16,.05), (0,-.07,0), 'm_Trim', 'm_Black', 'm_Black')
    elif m == 'lampF': pocket(s, (.02,.03,.04,.04), s.n * -.05, 'm_Trim', 'm_Trim', 'm_Trim')
    elif m == 'lampR': pocket(s, (.02,.02,.06,.06), s.n * -.035, 'm_Trim', 'm_Trim', 'm_Trim')
    elif m == 'ebay': pocket(s, (0,.05,.04,.02), (0,0,-.07), 'm_Paint', 'm_Black', 'm_Black')
    elif m == 'scoop': grid(s.G, lambda u, v: 'm_Paint' if v < .55 else 'm_Black', s.flip)
    else: grid(s.G, m, s.flip)

# ---------------------------------------------------------------- weld, soften, grooves, mirror
bm = bmesh.new(); vs = [bm.verts.new(v) for v in SV]; mi = sorted(MATS)
for f, m in zip(SF, SM): F = bm.faces.new([vs[i] for i in f]); F.material_index = mi.index(m); F.smooth = True
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-4); bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges)
def near(curves, r):
    pts = np.vstack([CUR[c] for c in curves]); t = KDTree(len(pts)); [t.insert(p, i) for i, p in enumerate(pts)]; t.balance()
    return {v: max(0, 1 - t.find(v.co)[2] / r) for v in bm.verts}
paint = mi.index('m_Paint')
def soften(curves, r, n):
    w = {v: k for v, k in near(curves, r).items() if k > 0 and v.co.x > 1e-4 and not v.is_boundary and all(f.material_index == paint for f in v.link_faces)}
    for _ in range(n):
        new = {v: v.co.lerp(sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges), .5 * k ** .5) for v, k in w.items()}
        for v, c in new.items(): v.co = c
t = KDTree(len(bm.verts)); vv = list(bm.verts); [t.insert(v.co, i) for i, v in enumerate(vv)]; t.balance()
CV = {c: [vv[t.find(p)[1]] for p in CUR[c]] for c in CUR}     # vertices on each curve, before softening moves them
soften(['Eb', 'Ec', 'Ex', 'E2r', 'Ee', 'Ef'], .13, 10)
def edges_of(curves):
    out = set()
    for c in curves:
        for a, b in zip(CV[c], CV[c][1:]):
            e = a != b and bm.edges.get((a, b))
            if e: out.add(e)
    return out
SHUT = ['h1','h2','GF','F1','dr','D34','sl1','df','D0D1','eB','Br','frb','fr','ef']
bm.normal_update()
g = [e for e in edges_of([c for c in SHUT if c in CUR]) if len(e.link_faces) == 2]
r = bmesh.ops.bevel(bm, geom=g, offset=.0045, segments=2, profile=.5, affect='EDGES', clamp_overlap=False)
bm.normal_update(); newf = set(r['faces'])
mid = [v for v in r['verts'] if v.is_valid and v.link_faces and all(f in newf for f in v.link_faces)]
mv = [(v, v.normal.copy()) for v in mid]
for v, n in mv: v.co -= n * .011
for f in newf: f.material_index = mi.index('m_Black')
old = set(bm.faces); bmesh.ops.mirror(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], axis='X', merge_dist=1e-4)
bmesh.ops.reverse_faces(bm, faces=[f for f in bm.faces if f not in old])       # mirroring turns them inside out
me = bpy.data.meshes.new('shell'); bm.to_mesh(me); bm.free()
for n in mi: me.materials.append(M[n])
me.set_sharp_from_angle(angle=math.radians(16)); 
vv = [tuple(v.co) for v in me.vertices]; sharp = {tuple(sorted(e.vertices)) for e in me.edges if e.use_edge_sharp}
nrm = [tuple(n.vector) for n in me.corner_normals]
for i, m in enumerate(mi):                                   # one object per material, with the normals of the whole shell
    ps = [p for p in me.polygons if p.material_index == i]
    if not ps: continue
    ids = sorted({v for p in ps for v in p.vertices}); at = {v: k for k, v in enumerate(ids)}
    o = make('shell_' + m, [vv[v] for v in ids], [[at[v] for v in p.vertices] for p in ps], m, angle=180)
    o.data.normals_split_custom_set([nrm[l] for p in ps for l in p.loop_indices])

# ---------------------------------------------------------------- parts
def tube(name, path, w, h, mat, col='body', mirror=False, up=(0,0,1), closed=False):
    """flat bar with a rectangular section along a path"""
    path = [A(p, float) for p in path]; V, F = [], []; n = len(path); up = A(up, float)
    for i, p in enumerate(path):
        t = (path[(i+1) % n] - path[i-1]) if closed else path[min(i+1, n-1)] - path[max(i-1, 0)]; s = np.cross(t, up); s /= np.linalg.norm(s) + 1e-9; q = np.cross(s, t); q /= np.linalg.norm(q) + 1e-9
        V += [p + s*w/2 + q*h/2, p - s*w/2 + q*h/2, p - s*w/2 - q*h/2, p + s*w/2 - q*h/2]
    for i in range(n if closed else n - 1):
        for j in range(4): a, b = i*4, ((i+1) % n)*4; F.append((a+j, a+(j+1) % 4, b+(j+1) % 4, b+j))
    if not closed: F += [(3,2,1,0), (n*4-4, n*4-3, n*4-2, n*4-1)]
    return make(name, V, F, mat, col, 28, mirror)
def loft(name, rings, mat, col='body', mirror=False, caps=True, angle=35):
    n = len(rings[0]); V = [p for r in rings for p in r]; F = [(i*n+j, i*n+(j+1) % n, (i+1)*n+(j+1) % n, (i+1)*n+j) for i in range(len(rings)-1) for j in range(n)]
    if caps: F += [tuple(range(n))[::-1], tuple(range((len(rings)-1)*n, len(rings)*n))]
    o = make(name, V, F, mat, col, angle, False); b = bmesh.new(); b.from_mesh(o.data); 
    if mirror: bmesh.ops.mirror(b, geom=b.verts[:] + b.edges[:] + b.faces[:], axis='X', merge_dist=-1)
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    b.to_mesh(o.data); b.free(); return o
def box(name, lo, hi, mat, mirror=False): (a, b, c), (d, e, f) = lo, hi; return loft(name, [[(x,b,c),(x,e,c),(x,e,f),(x,b,f)] for x in (a, d)], mat, mirror=mirror)
def onsurf(sn, uv, off): s = SURF[sn]; return [s.at(u, v) + s.n * off for u, v in uv]
def bar(sn, uv, w, off, mat, name, h=.008): return tube(name, onsurf(sn, uv, off), w, h, mat, mirror=True, up=SURF[sn].n)
def cover(sn, m, off, mat, name):
    s = SURF[sn]; u, v = np.linspace(m, 1-m, s.nu + 1), np.linspace(m, 1-m, s.nv + 1); G = s.at(*np.meshgrid(u, v, indexing='ij')) + s.n * off; nv = s.nv + 1
    F = [(i*nv+j, (i+1)*nv+j, (i+1)*nv+j+1, i*nv+j+1) for i in range(s.nu) for j in range(s.nv)]; make(name, G.reshape(-1, 3), [f[::-1] for f in F] if s.flip else F, mat, mirror=True)
# lamps
cover('lampF', .015, -.004, 'm_Lens', 'lensF'); cover('lampR', .015, -.004, 'm_Lens', 'lensR')
bar('lampF', [(.30,.25),(.52,.42),(.80,.72)], .014, -.03, 'm_Headlight', 'drl1'); bar('lampF', [(.52,.42),(.42,.85)], .014, -.03, 'm_Headlight', 'drl2'); bar('lampF', [(.62,.12),(.9,.12)], .012, -.03, 'm_Signal', 'sigF')
for i, u in enumerate((.40, .62, .84)):
    bar('lampR', [(min(.98,u+.18),.5),(u,.5),(u-.055,.14)], .014, -.02, 'm_Brakelight', f'tailA{i}'); bar('lampR', [(u,.5),(u-.055,.86)], .014, -.02, 'm_Brakelight', f'tailB{i}')
# wheel wells
for nm, cs, x in (('wellF', 'ar0 ar1 ar2 ar3 ar4 ar5 ar6', .68), ('wellR', 'rr0 rr1 rr2 rr3 rr4', .66)):
    e = side(cs); i = e.copy(); i[:, 0] = x; c = A([x, i[:, 1].mean(), .3]); n = len(e); V = list(e) + list(i) + [c]
    F = [(k, k+1, n+k+1, n+k) for k in range(n-1)] + [(n+k, n+k+1, 2*n) for k in range(n-1)]
    o = make(nm, V, F, 'm_Black', angle=40, mirror=True)
    f = o.data.polygons[n // 2]                              # visible side looks towards the wheel (down)
    if f.normal.z > 0: o.data.flip_normals()
# floor
def slab(name, pts, z, mat='m_Black', mirror=True): make(name, [(x, y, z) for x, y in pts], [tuple(range(len(pts)))[::-1]], mat, mirror=mirror)
slab('floorC', [(0,-2.36),(.44,-2.35),(.68,-2.2),(.68,2.0),(0,2.1)], .131); slab('floorS', [(.68,-1.02),(.935,-1.02),(.95,1.005),(.68,1.005)], .131); slab('floorF', [(.44,-2.35),(.735,-2.2),(.91,-1.86),(.94,-1.69),(.68,-1.69)], .131)
# underside of the front lip down to the floor, so nothing shows from below
e = np.vstack([side('sp'), side('i3')[1:], side('s2')[1:]]); lo = e.copy(); lo[:, 2] = .1305; k = len(CUR['sp']); lo[:k, 1] = np.linspace(-2.36, -2.35, k); n = len(e)
make('lipunder', list(e) + list(lo), [(i, n+i, n+i+1, i+1) for i in range(n-1)], 'm_Black', mirror=True); print('lip normal', bpy.data.objects['lipunder'].data.polygons[2].normal[:])
# diffuser, exhaust
loft('diff', [[(0,2.16,.42),(0,2.0,.13),(0,1.7,.131),(0,1.7,.42)], [(.36,2.15,.41),(.36,2.0,.13),(.36,1.7,.131),(.36,1.7,.42)], [(.56,2.14,.325),(.62,1.98,.135),(.62,1.7,.135),(.56,1.7,.33)], [(.88,1.98,.30),(.90,1.90,.185),(.92,1.74,.175),(.92,1.74,.29)]], 'm_Black', mirror=True)
for i, x in enumerate((.10, .28, .46, .62)): loft(f'fin{i}', [[(x+d,2.0,.135),(x+d+.01,2.17,.20 if x < .5 else .19),(x+d+.005,2.17,.30),(x+d,1.95,.30)] for d in (0, .012)], 'm_Carbon', mirror=True)
hexa = lambda s, y: [(sx*x*s, y, .322+z*s) for sx, x, z in ((1,.14,.068),(1,.205,.012),(1,.19,-.062),(-1,.19,-.062),(-1,.205,.012),(-1,.14,.068))]
o = loft('exh', [hexa(.93,2.05), hexa(1,2.05), hexa(1,2.225), hexa(.9,2.23), hexa(.86,2.08)], 'm_Metal', caps=False); loft('exhin', [hexa(.86,2.085), hexa(.5,2.084)], 'm_Black')
box('plate', (-.26,2.168,.60), (.26,2.182,.71), 'm_Plate')
# engine cover slats
def deckz(y): c = CUR['ec']; return np.interp(y, c[:, 1], c[:, 2])
for i, (y0, y1, w) in enumerate(((.86,1.05,.36),(1.12,1.31,.375),(1.38,1.57,.39))):
    R = []
    for x, dy in ((0, 0), (w*.62, -.06), (w, -.02)):
        a, b = y0 + dy, y1 + dy; R.append([(x,a,deckz(a)-.028),(x,b,deckz(b)+.006),(x,b,deckz(b)-.008),(x,a,deckz(a)-.042)])
    loft(f'slat{i}', R, 'm_Trim', mirror=True)
# mirrors
def ring(x, zc, hz, yc, hy, n=16): return [(x, yc + hy*np.sign(math.cos(t))*abs(math.cos(t))**.7, zc + hz*np.sign(math.sin(t))*abs(math.sin(t))**.7) for t in np.linspace(0, 2*math.pi, n, endpoint=False)]
loft('mirror', [ring(*a) for a in ((.905,.862,.018,-.80,.05),(.935,.872,.044,-.79,.088),(1.0,.869,.05,-.785,.1),(1.08,.867,.046,-.77,.09),(1.12,.866,.034,-.75,.07),(1.14,.866,.01,-.735,.03))], 'm_Paint', mirror=True, angle=50)
loft('mglass', [[(x,-.682+dy,z) for z in (.835+k,.90-k)] + [(x,-.70+dy,z) for z in (.90-k,.835+k)] for x, k, dy in ((.94,.005,-.012),(1.09,.0,-.0),(1.12,.012,-.0))], 'm_Metal', mirror=True)
loft('mstalk', [[(x,y-.035,z),(x,y+.03,z),(x+.012,y+.03,z+.02),(x+.012,y-.035,z+.02)] for x, y, z in ((.865,-.80,.715),(.90,-.80,.765),(.94,-.80,.825))], 'm_Trim', mirror=True)
for c, z in (('C1', .004), ('Da Db Dc', .003)): e = side(c); tube('wtrim_' + c[:2], e + A([.003, 0, z]), .022, .008, 'm_Trim', mirror=True, up=(.75,0,.65))
# door handle, side markers
tube('handle', [(.971,.04,.728),(.972,.08,.735),(.969,.22,.752)], .004, .032, 'm_Black', mirror=True)
tube('mark1', [(.966,-1.80,.465),(.99,-1.70,.478)], .006, .018, 'm_Signal', mirror=True); tube('mark2', [(1.002,1.655,.655),(.975,1.77,.69)], .008, .016, 'm_Signal', mirror=True)
# cabin
box('interior_tub', (-.66,-1.2,.14), (.66,.5,.2), 'm_Black'); box('interior_bulk', (-.6,.42,.2), (.6,.47,.98), 'm_Black'); box('interior_tunnel', (-.12,-1.1,.2), (.12,.42,.46), 'm_Black')
loft('interior_dash', [[(x,-1.30,.70),(x,-.88,.72),(x,-.80,.66),(x,-.86,.45),(x,-1.30,.45)] for x in (-.78, .78)], 'm_Black')
for sx in (-1, 1):
    X = sx * .38
    loft(f'interior_seatb{sx}', [[(X-w,y-.06,z),(X-w*.6,y-.02,z),(X+w*.6,y-.02,z),(X+w,y-.06,z),(X+w,y+.08,z),(X-w,y+.08,z)] for w, y, z in ((.24,.05,.28),(.25,.12,.5),(.24,.20,.72),(.13,.25,.82),(.12,.28,.95))], 'm_Accent')
    loft(f'interior_seatc{sx}', [[(X-w,y,.2),(X+w,y,.2),(X+w,y,z+.05),(X+w*.65,y,z),(X-w*.65,y,z),(X-w,y,z+.05)] for w, y, z in ((.22,-.5,.33),(.24,-.45,.36),(.25,.08,.29))], 'm_Accent')
tube('interior_steer', [(.38+.165*math.cos(t), -.66+.05*math.sin(t), .68+.155*math.sin(t)) for t in np.linspace(0, 2*math.pi, 20, endpoint=False)], .025, .025, 'm_Black', up=(0,1,.3), closed=True)
# wipers
tube('wip1', [(.05,-1.50,.788),(.45,-1.40,.815)], .018, .012, 'm_Black'); tube('wip2', [(-.55,-1.41,.80),(-.02,-1.44,.805)], .018, .012, 'm_Black')

# ---------------------------------------------------------------- wheel (front left, outer face +X)
R, W = SPEC['front']['r'], SPEC['front']['w']; RR = .247
def lathe(name, prof, mats, col, n=48, angle=35):
    V = [(x, r*math.sin(t), r*math.cos(t)) for t in np.linspace(0, 2*math.pi, n, endpoint=False) for x, r in prof]; k = len(prof)
    F, mm = [], []
    for i in range(n):
        for j in range(k-1): a, b = i*k, ((i+1) % n)*k; F.append((a+j, a+j+1, b+j+1, b+j)); mm.append(mats[j] if isinstance(mats, list) else mats)
    return make(name, V, F, mm, col, angle)
h = W / 2
lathe('tyre', [(-h+.02,RR-.012),(-h+.006,RR+.02),(-h,R-.05),(-h+.012,R-.014),(-h+.03,R),(-.05,R),(-.047,R-.006),(-.041,R-.006),(-.038,R),(.038,R),(.041,R-.006),(.047,R-.006),(.05,R),(h-.03,R),(h-.012,R-.014),(h,R-.05),(h-.006,RR+.02),(h-.02,RR-.012)], ['m_Tyre']*3+['m_Tread']*11+['m_Tyre']*3, 'wheel', 56)
lathe('barrel', [(h-.02,RR-.012),(h-.012,RR),(h-.012,RR-.012),(h-.03,RR-.018),(-.02,RR-.035),(-h+.03,RR-.025),(-h+.02,RR-.012)], ['m_RimEdge','m_RimEdge','m_Rim','m_Rim','m_Rim','m_Rim'], 'wheel', 56)
lathe('disc', [(-.005,.07),(-.005,.19),(-.035,.19),(-.035,.07)], 'm_Disc', 'wheel', 40); lathe('hat', [(.0,.0),(.0,.075),(-.035,.08)], 'm_Black', 'wheel', 24)
lathe('hub', [(.075,.0),(.075,.028),(.066,.036),(.066,.062),(.045,.068),(-.01,.07)], 'm_Rim', 'wheel', 30)
def spoke(name, pts, mat, back):
    """pts: (radius, angle, half width, x front)"""
    Rg = []
    for r, a, w, x in pts:
        c = A([0, r*math.sin(a), r*math.cos(a)]); t = A([0, math.cos(a), -math.sin(a)]); f = A([1., 0, 0])
        Rg.append([c + t*w + f*(x-.008), c + t*w*.55 + f*x, c - t*w*.55 + f*x, c - t*w + f*(x-.008), c - t*w*.8 + f*(x-back), c + t*w*.8 + f*(x-back)])
    loft(name, Rg, mat, 'wheel', angle=20)
for i in range(5):
    a = i * 2 * math.pi / 5
    for s in (-1, 1):
        spoke(f'sp{i}{s}', [(.045,a+s*.18,.013,.068),(.10,a+s*.17,.013,.074),(.155,a+s*.12,.013,.084),(.185,a+s*.17,.014,.092),(RR-.012,a+s*.36,.016,.106)], 'm_Rim', .035)
    b = a + math.pi / 5
    spoke(f'nut{i}', [(.038,b,.008,.076),(.054,b,.008,.076)], 'm_Metal', .012)
def arc(r0, r1, a0, a1, x0, x1, n=7): return [[(x0, r0*math.sin(t), r0*math.cos(t)), (x1, r0*math.sin(t), r0*math.cos(t)), (x1, r1*math.sin(t), r1*math.cos(t)), (x0, r1*math.sin(t), r1*math.cos(t))] for t in np.linspace(a0, a1, n)]
loft('caliper', arc(.125, .212, math.radians(60), math.radians(118), -.06, .022, 9), 'm_Caliper', 'caliper')

tri = lambda c: sum(len(p.vertices) - 2 for o in COL[c].objects for p in o.data.polygons)
T = {c: tri(c) for c in COL}; print('TRIANGLES', T, 'groove faces', len(newf)); assert T['body'] <= 90000 and T['wheel'] <= 8000 and T['caliper'] <= 1000
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('car.blend'))
