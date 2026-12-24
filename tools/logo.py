# Builds the logo files: the mark (a peak split by a coast road) and the name as outlines. python3 tools/logo.py assets/fonts/ApexSans.woff2 assets ; the favicon for phones is icon.svg at 180 pixels
import sys; from fontTools.ttLib import TTFont; from fontTools.varLib import instancer; from fontTools.pens.svgPathPen import SVGPathPen; from fontTools.pens.transformPen import TransformPen
L='M2 59 31 5H40.4C36 14 34.6 21.5 39.6 28 43.6 33.2 42.4 37.4 36 41 25.6 46.6 20 50.6 18.6 59Z'; R='M43.2 5H49L63 59H36.4C37 53.4 41.6 50.4 47.6 46.6 55 41.8 55.4 35.4 50.4 29.8 44.4 23.2 40.8 16 43.2 5Z'
f=instancer.instantiateVariableFont(TTFont(sys.argv[1]),{'wght':800,'wdth':125}); gs,cm,hm=f.getGlyphSet(),f.getBestCmap(),f['hmtx']; em=f['head'].unitsPerEm; cap=f['OS/2'].sCapHeight
def word(t,x,y,h,lean=.14,track=-.01):
    k=h/cap; out=[]
    for c in t:
        g=cm[ord(c)]; p=SVGPathPen(gs,lambda v:f'{v:.2f}'.rstrip('0').rstrip('.')); gs[g].draw(TransformPen(p,(k,0,lean*k,-k,x,y))); out.append(p.getCommands()); x+=(hm[g][0]+track*em)*k
    return ''.join(out),x
o=sys.argv[2]; m=lambda a,b,t='':f'<g{t}><path fill="{a}" d="{L}"/><path fill="{b}" d="{R}"/></g>'
open(o+'/icon.svg','w').write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><path fill="#0b0e14" d="M0 0h64v64H0z"/>{m("#fff","#ff5a1f",chr(32)+chr(116)+"ransform=\"translate(3.4 3.2) scale(.9)\"")}</svg>')
w,x=word('APEX COAST',74,50.5,37); open(o+'/logo.svg','w').write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-14 -12 {x+30:.0f} 88" role="img" aria-label="Apex Coast"><path fill="#0b0e14" d="M-14-12h{x+30:.0f}v88H-14z"/>{m("#fff","#ff5a1f")}<path fill="#fff" d="{w}"/></svg>'); print(round(x))
