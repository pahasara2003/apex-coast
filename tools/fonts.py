# python3 tools/fonts.py MonaSans[wdth,wght].ttf : the interface typeface, cut down, with a plain zero as wide as the other digits
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from fontTools import subset
import copy,os,sys
t=instancer.instantiateVariableFont(TTFont(sys.argv[1]),{'wght':(400,800),'wdth':(100,125)})
K=.95; g=t['glyf']; hm=t['hmtx']; z=copy.deepcopy(g['zero']); assert not z.isComposite(); dx=round((hm['zero.tf'][0]-hm['zero'][0]*K)/2); z.coordinates=type(z.coordinates)([(round(x*K)+dx,y) for x,y in z.coordinates]); z.recalcBounds(g); g['zero.tf']=z; hm['zero.tf']=(hm['zero.tf'][0],z.xMin)
v=copy.deepcopy(t['gvar'].variations['zero'])
for q in v: q.coordinates=[None if c is None else ((round(c[0]*K),c[1]) if i<len(q.coordinates)-4 else c) for i,c in enumerate(q.coordinates)]
t['gvar'].variations['zero.tf']=v; 
o=subset.Options(); o.flavor='woff2'; o.layout_features=['kern','tnum','ccmp','locl','mark']; o.name_IDs=['*']; o.hinting=False; s=subset.Subsetter(o); s.populate(unicodes=[*range(32,127),0xA0,0xA9,0xB7,0xD7,0x2013,0x2018,0x2019,0x201C,0x201D,0x2212]); s.subset(t)
N={1:'Saltline Sans',3:'SaltlineSans',4:'Saltline Sans',6:'SaltlineSans',16:'Saltline Sans',25:'SaltlineSans'}
for r in list(t['name'].names):
    if r.nameID in N: t['name'].setName(N[r.nameID],r.nameID,r.platformID,r.platEncID,r.langID)
t['name'].setName('Modified from Mona Sans: reduced weight, width and character range, plain tabular zero.',10,3,1,0x409); p=os.path.join(os.path.dirname(os.path.abspath(__file__)),'../assets/fonts/SaltlineSans.woff2'); t.flavor='woff2'; t.save(p); print(os.path.getsize(p))
