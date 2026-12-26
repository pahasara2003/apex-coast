// Post-processing (motion blur, bloom, film response), particles and skid marks.
import * as THREE from '../vendor/three.module.min.js';
import { U, AIR } from './light.js';
import { smooth, clamp, lerp, EDGE } from './track.js';
import { MARKS } from './hud.js';
const { Vector3: V3, WebGLRenderTarget: RT, ShaderMaterial, Vector2, Matrix4 } = THREE;
const VS = 'varying vec2 v; void main(){ v=uv; gl_Position=vec4(position.xy,0.,1.); }';

const HDR = { format: THREE.RGBFormat, type: THREE.UnsignedInt101111Type, internalFormat: 'R11F_G11F_B10F' };   // half the bandwidth of RGBA16F, which is what laptops run out of
// Panels of frosted glass behind the interface: each bends and blurs the finished picture, so no CSS blur has to run over the canvas.
// Any element with data-glass gets one; its value is the corner radius in em, or "dial" and "force" for the two round instruments.
// The first places belong to the name tags of the other cars, which follow them without touching the page.
const TAGS = 5, PLAIN = '"Apex Sans",system-ui,sans-serif';
export class Glass {
  constructor(max = 18 + TAGS) {
    const g = this.g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, -1, 1, 0, 1, 1, 0]), 3)); g.setIndex([0, 1, 2, 2, 1, 3]); this.a = new THREE.InstancedBufferAttribute(new Float32Array(max * 4), 4); this.b = new THREE.InstancedBufferAttribute(new Float32Array(max * 4), 4); g.setAttribute('box', this.a); g.setAttribute('kind', this.b); this.c = new THREE.InstancedBufferAttribute(new Float32Array(max * 4), 4); g.setAttribute('tag', this.c); g.instanceCount = 0;
    this.tag = Array.from({ length: TAGS }, (_, i) => ({ i: i + 1, a: 0, p: 0, z: 0, w: 0, wait: 0, stuck: 0, held: 0 })); this.row = []; this.cars = []; this.ink = document.createElement('canvas'); this.names = Object.assign(new THREE.CanvasTexture(this.ink), { generateMipmaps: false, minFilter: THREE.LinearFilter, premultiplyAlpha: true }); this.em = 0; this.clear = []; document.fonts.ready.then(() => this.sig = '');
    this.u = { t: { value: null }, R: { value: new Vector2(1, 1) }, px: { value: new Vector2 }, dial: { value: new THREE.Vector4 }, g: { value: new Vector2 }, on: { value: 0 }, wl: { value: new THREE.Vector4 }, ws: { value: new THREE.Vector4 }, tx: { value: this.names }, ts: { value: new THREE.Vector3 }, see: { value: null }, mr: { value: null }, mg: { value: new THREE.Vector3(1.4, 1.4, 1.5) }, mwarn: { value: 0 } };
    const m = new THREE.Mesh(g, new ShaderMaterial({ uniforms: this.u, transparent: true, premultipliedAlpha: true, depthTest: false, depthWrite: false,
      vertexShader: 'attribute vec4 box,kind,tag; varying vec2 p; varying vec4 k,g4; varying vec2 h; uniform vec2 R; uniform sampler2D see; void main(){ k=kind; g4=tag; h=box.zw; p=position.xy*(h+k.y*1.6); if(k.z>2.5&&k.z<3.5){ k.w*=smoothstep(.15,.65,texelFetch(see,ivec2(int(tag.x+.5),0),0).r); if(position.y<0.) p.y-=tag.y; p.x=position.x<0.?min(p.x,tag.w-k.y):max(p.x,tag.w+k.y); if(k.w<.004){ gl_Position=vec4(2.,2.,2.,1.); return; } } gl_Position=vec4((box.xy+p)/R*2.-1.,0.,1.); }',
      fragmentShader: `varying vec2 p,h; varying vec4 k,g4; uniform sampler2D t,tx,mr; uniform vec3 ts,mg; uniform vec2 R,px,g; uniform vec4 dial,wl,ws; uniform float on,mwarn;
        const vec3 HOT=vec3(1.,.353,.122);
        float seg(vec2 p,vec2 a,vec2 b,float r){ vec2 lo=min(a,b)-r,hi=max(a,b)+r,d=max(lo-p,p-hi); return length(max(d,0.))+min(max(d.x,d.y),0.); }
        float rbox(vec2 p,vec2 b){ vec2 d=abs(p)-b; return length(max(d,0.))+min(max(d.x,d.y),0.); }
        vec4 ink(vec2 o){ return texture2D(tx,vec2((8.+(p.x+o.x+h.x)*ts.z/k.y)*ts.x,1.-((g4.x*2.+1.)*ts.z-(p.y+o.y)*ts.z/k.y)*ts.y)); }
        vec3 mfilm(vec3 c){ c=mat3(.59719,.076,.0284,.35458,.90834,.13383,.04823,.01566,.83777)*c; c=(c*(c+.0245786)-.000090537)/(c*(.983729*c+.4329510)+.238081); c=clamp(mat3(1.60475,-.10208,-.00327,-.53108,1.10813,-.07276,-.07367,-.00605,1.07602)*c,0.,1.); float l=dot(c,vec3(.2126,.7152,.0722)); c=mix(vec3(l),c,1.16); c=mix(c,c*c*(3.-2.*c),.14); return mix(12.92*c,1.055*pow(max(c,vec3(.0031308)),vec3(1./2.4))-.055,step(.0031308,c)); }
        void main(){ float em=k.y,rad=k.z>2.5&&k.z<3.5?em*.12:k.x; vec2 q=abs(p)-h+rad; float sd=length(max(q,0.))+min(max(q.x,q.y),0.)-rad,cov=clamp(.5-sd,0.,1.),sh=.26*exp(-max(sd,0.)/(em*.5))*smoothstep(em*1.6,0.,sd);
          if(cov<=0.&&k.z>2.5&&k.z<3.5){ vec2 A=vec2(g4.z,-h.y),B=vec2(g4.w,-h.y-g4.y),u=p-B; float ey=-h.y-k.x,sw=em*.065,ah=max(max((abs(u.x)-.68*max(u.y,0.))*.82,u.y-em*.58),-u.y);
            float w=min(ah,min(seg(p,vec2(A.x,A.y+em*.22),vec2(A.x,ey),sw),min(seg(p,vec2(A.x,ey),vec2(B.x,ey),sw),seg(p,vec2(B.x,ey),vec2(B.x,B.y+em*.32),sw)))),s=clamp(.5-w,0.,1.);
            gl_FragColor=vec4(texture2D(tx,vec2(4.*ts.x,1.-(g4.x*2.+1.)*ts.z*ts.y)).rgb*s,s+(1.-s)*max(sh,.42*exp(-max(w,0.)/(em*.16))*step(p.y,-h.y)*smoothstep(em*.7,0.,w)))*k.w; return; }
          if(cov<=0.){ gl_FragColor=vec4(0.,0.,0.,sh*k.w); return; }
          vec2 n=q.x>0.&&q.y>0.?normalize(q)*sign(p):q.x>q.y?vec2(sign(p.x),0.):vec2(0.,sign(p.y)); float d=-sd,b=clamp(1.-d/(em*.85),0.,1.); b*=b;
          vec2 uv=(gl_FragCoord.xy-n*b*em*2.2)/R; vec3 c=(texture2D(t,uv+px*vec2(.5,.5)).rgb+texture2D(t,uv+px*vec2(-.5,.5)).rgb+texture2D(t,uv+px*vec2(.5,-.5)).rgb+texture2D(t,uv-px*vec2(.5,.5)).rgb)*.25;
          float l=dot(c,vec3(.2126,.7152,.0722)); c=max(mix(vec3(l),c,1.4),0.)*mix(.62,.33,smoothstep(.05,.85,l))+vec3(.014,.018,.026)+.045*smoothstep(-h.y,h.y,p.y);
          float f=dot(n,normalize(vec2(-.5,1.))); c+=smoothstep(em*.11,0.,d)*(.07+.40*max(f,0.)*max(f,0.)+.13*max(-f,0.));
          if(k.z>3.5){ float pad=em*.22,bar=em*1.9; vec2 lo=vec2(-h.x+pad,-h.y+bar),hi=vec2(h.x-pad,h.y-pad),mu=(p-lo)/(hi-lo);
            if(mu.x>=0.&&mu.x<=1.&&mu.y>=0.&&mu.y<=1.){ vec3 mc=mfilm(texture2D(mr,vec2(1.-mu.x,mu.y)).rgb*mg); float vig=1.-dot((mu-.5)*vec2(1.,1.35),(mu-.5)*vec2(1.,1.35))*.28; c=mc*vig; }
            if(mwarn>.01){ float ed=smoothstep(em*.24,0.,d); c=mix(c,HOT,ed*.9*mwarn); } }
          else if(k.z>2.5){ vec4 w=(ink(vec2(.125,.375))+ink(vec2(-.375,.125))+ink(vec2(-.125,-.375))+ink(vec2(.375,-.125)))*.25; c=c*(1.-w.a)+w.rgb; }
          else if(k.z>.5){ vec2 qe=p/em,He=h/em; float ft=He.y-qe.y,fb=qe.y+He.y,pxe=1./em;
            if(k.z<1.5){                                                                                         // drive cluster: segmented RPM strip, throttle/brake/nitro bars, dividers
              float w=2.*He.x-1.8,rx=(qe.x+He.x-.9)/max(w,.1);
              if(rx>=0.&&rx<=1.&&ft>=.65&&ft<=1.65){ float cell=fract(rx*28.),idx=floor(rx*28.)/28.,top=mix(1.08,.68,smoothstep(0.,.75,idx));
                if(ft>=top&&cell<.76){ float hot=step(.78,idx),lit=step(idx,dial.x-.005); vec3 rc=mix(vec3(1.),HOT,max(hot,step(.94,dial.x))); c=mix(c,rc,mix(mix(.13,.28,hot),1.,lit)); } }
              if(abs(qe.x)<He.x-.9){ c=mix(c,vec3(1.),.12*clamp(1.-abs(fb-4.15)/pxe,0.,1.)); c=mix(c,vec3(1.),.12*clamp(1.-abs(fb-2.08)/pxe,0.,1.)); }
              if(rx>=0.&&rx<=1.&&fb>=2.48&&fb<=2.92){ float bg=.14;
                if(rx<=.31){ float u=rx/.31; c=mix(c,vec3(1.),u<dial.y?.95:bg); }
                else if(rx>=.345&&rx<=.655){ float u=(rx-.345)/.31; c=mix(c,u<dial.z?HOT:vec3(1.),u<dial.z?.95:bg); }
                else if(rx>=.69){ float u=(rx-.69)/.31; vec3 nc=mix(vec3(1.),HOT,.35+.65*on); c=mix(c,u<dial.w?nc:vec3(1.),u<dial.w?.95:bg); } }
              if(ft<.14&&abs(qe.x)<He.x){ c=mix(c,HOT,max(.35,on*.65+step(.93,dial.x)*.65)); }
            } else {                                                                                             // chassis module: 4-wheel tyre load/slip diagram + G-force reticle
              if(abs(qe.x)<He.x-.85){ c=mix(c,vec3(1.),.12*(clamp(1.-abs(ft-2.05)/pxe,0.,1.)+clamp(1.-abs(fb-2.05)/pxe,0.,1.))); }
              c=mix(c,vec3(1.),.10*clamp(1.-abs(qe.x-.15)/pxe,0.,1.)*step(abs(qe.y),3.1));
              vec2 tc=vec2(-3.05,0.); float sk=min(seg(qe,tc+vec2(0.,-1.8),tc+vec2(0.,1.8),.05),min(seg(qe,tc+vec2(-1.45,1.75),tc+vec2(1.45,1.75),.05),seg(qe,tc+vec2(-1.45,-1.75),tc+vec2(1.45,-1.75),.05)));
              c=mix(c,vec3(1.),.18*clamp(.5-sk/pxe,0.,1.));
              vec2 ch=qe-(tc+vec2(0.,2.55)); float nv=max(abs(ch.x)+ch.y*.9-.34,-ch.y-.18); c=mix(c,HOT,.75*clamp(.5-nv/pxe,0.,1.));
              for(int i=0;i<4;i++){ vec2 wp=tc+vec2(i==0||i==2?-1.55:1.55,i<2?1.75:-1.75),th=vec2(.52,1.06),lp=qe-wp; float td=rbox(lp,th);
                if(td<pxe*1.5){ float ld=i==0?wl.x:i==1?wl.y:i==2?wl.z:wl.w,sl=i==0?ws.x:i==1?ws.y:i==2?ws.z:ws.w;
                  vec3 wc=mix(vec3(.95,.96,.98),HOT,smoothstep(.08,.75,sl)); float edge=clamp(1.-abs(td)/pxe,0.,1.),inb=clamp(.5-td/pxe,0.,1.);
                  float fill=step(lp.y,-th.y+2.*th.y*ld); c=mix(c,wc,inb*(.11+.84*fill)); c=mix(c,mix(vec3(1.),HOT,smoothstep(.15,.75,sl)),edge*.48); } }
              vec2 gc=vec2(3.35,0.),gp=qe-gc; float gr=length(gp),R2=2.35,R1=1.175;
              float cr=clamp(1.-min(abs(gp.x),abs(gp.y))/pxe,0.,1.)*step(gr,R2);
              float rg=clamp(1.-abs(gr-R1)/pxe,0.,1.)+clamp(1.-abs(gr-R2)/pxe,0.,1.);
              c=mix(c,vec3(1.),.18*min(1.,cr+rg));
              vec2 gv=g*R1; float gln=length(gv); if(gln>R2-.18) gv*=(R2-.18)/gln;
              float lvec=seg(gp,vec2(0.),gv,.03); c=mix(c,HOT,.45*clamp(.5-lvec/pxe,0.,1.));
              float dotd=rbox(gp-gv,vec2(.22)); vec3 dc=mix(vec3(1.),HOT,smoothstep(.9,1.5,length(g))); c=mix(c,dc,clamp(.5-dotd/pxe,0.,1.));
            } }
          c+=(fract(52.98292*fract(dot(gl_FragCoord.xy,vec2(.06711,.00584))))-.5)/200.; float a=cov+(1.-cov)*sh; gl_FragColor=vec4(c*cov,a)*k.w; }` })); m.frustumCulled = false;
    this.scene = new THREE.Scene(); this.scene.add(m); this.max = max; this.el = [...document.querySelectorAll('[data-glass]')]; const o = new ResizeObserver(() => this.stale = true); for (const e of this.el) o.observe(e); new MutationObserver(l => { if (l.some(m => (m.oldValue === null) === m.target.hidden)) this.stale = true; }).observe(document.body, { attributes: true, attributeOldValue: true, attributeFilter: ['hidden'], subtree: true }); this.stale = true;                       // hiding what is hidden already also counts as a mutation, and the race does that every frame
  }
  layout(W, H) {                                                                                               // reads the page only after something changed size or was shown
    this.stale = false; const s = W / innerWidth; let n = TAGS; this.em = parseFloat(getComputedStyle(document.body).fontSize) * s; this.clear = [document.getElementById('map'), ...this.el].map(e => e.getBoundingClientRect()).filter(r => r.width >= 4).map(r => [(r.left + r.width / 2) * s, H - (r.top + r.height / 2) * s, r.width / 2 * s, r.height / 2 * s]); for (const e of this.el) { const r = e.getBoundingClientRect(); if (r.width < 4 || n === this.max) continue; const em = parseFloat(getComputedStyle(e).fontSize) * s, k = e.dataset.glass, round = k === 'dial' ? 1 : k === 'force' ? 2 : k === 'mirror' ? 4 : 0; this.a.setXYZW(n, (r.left + r.width / 2) * s, H - (r.top + r.height / 2) * s, r.width / 2 * s, r.height / 2 * s); this.b.setXYZW(n++, round ? 0 : Math.min(parseFloat(k) * em, r.height / 2 * s), em, round, 1); }
    this.g.instanceCount = n; this.a.needsUpdate = this.b.needsUpdate = true; this.u.R.value.set(W, H);
  }
  // Emblem and name of every car, one row each, at twice the size they are shown; the first eight pixels of a row hold the driver's colour for the pointer
  write(info) {
    const e = Math.ceil(this.em * 2.5), c = this.ink, x = c.getContext('2d'), font = `700 expanded ${e}px ${PLAIN}`; c.width = 8 + e * 17; c.height = e * 2 * info.length; x.font = font; x.fillStyle = '#fff';
    info.forEach((d, i) => { const y = (i * 2 + 1) * e, w = Math.min(x.measureText(d.name).width, e * 14); x.fillStyle = d.tone; x.fillRect(0, y - e, 8, e * 2); x.save(); x.translate(8 + e * .55, y - e * .5); x.scale(e / 16, e / 16); x.fill(new Path2D(MARKS[d.seat]), 'evenodd'); x.restore(); x.fillStyle = '#fff'; x.fillText(d.name, 8 + e * 1.95, y + e * .35, e * 14); const t = this.tag.find(t => t.i === i); if (t) t.w = w / e + 2.6; });
    this.names.dispose(); this.names.needsUpdate = true; this.u.ts.value.set(1 / c.width, 1 / c.height, e);
  }
  // Puts a tag above every other car. Alone it stays close to its car. In a pack the panels stand side by side like a fan, left to right in the order of the cars, each with a line down to its own; where the row is too wide the two outer ones stand one step lower.
  tags(cars, info, cam, dt, on) {
    const { a, b, c, tag, u } = this, { x: W, y: H } = u.R.value; this.busy = on && this.em > 0; if (!this.busy) { for (const t of tag) { t.a = t.p = t.wait = 0; t.out = false; } this.row = []; for (let k = 0; k < TAGS; k++) b.setW(k, 0); b.needsUpdate = true; return; }
    const sig = this.em + info.map(d => d.name + d.tone + d.seat).join('\n'); if (sig !== this.sig) { this.sig = sig; this.write(info); }
    cam.updateMatrixWorld(); for (const t of tag) t.z = cars[t.i].p.distanceTo(cam.position); for (let k = 1; k < TAGS; k++) if (tag[k - 1].z > tag[k].z + 2) [tag[k - 1], tag[k]] = [tag[k], tag[k - 1]];                       // two metres of play, so cars side by side do not trade ranks all the time
    const px = H / 2 * cam.projectionMatrix.elements[5], put = v => { v.applyMatrix4(cam.matrixWorldInverse); const deep = -v.z; v.applyMatrix4(cam.projectionMatrix); return [(v.x + 1) / 2 * W, (v.y + 1) / 2 * H, deep]; };
    this.cars = cars.map(o => { const r = [1e9, -1e9, 1e9, -1e9]; for (let n = 0; n < 8; n++) { const [x, y, z] = put(at.set(n & 1 ? .95 : -.95, n & 2 ? .82 : -.42, n & 4 ? 2.3 : -2.3).applyQuaternion(o.q).add(o.p)); if (z < .4) return null; r[0] = Math.min(r[0], x); r[1] = Math.max(r[1], x); r[2] = Math.min(r[2], y); r[3] = Math.max(r[3], y); } return r; });      // the bodywork on the screen: no panel may cover it
    let sx = 0, sy = 0, n = 0; for (const t of tag) {
      const [X, Y, deep] = put(at.copy(cars[t.i].p).setY(cars[t.i].p.y + 1.06)); t.want = smooth(160, 120, t.z) * smooth(2.5, 4.5, deep) * (deep > .5 && X > 0 && X < W ? 1 : 0); if (this.row.includes(t) && t.want) { sx += X - t.X; sy += Y - t.Y; n++; }
      const e = t.e = this.em * lerp(1.25, .92, smooth(8, 110, t.z)); t.X = X; t.Y = Y; t.hw = t.w * e / 2; t.hh = e; t.lean = Math.max(.95 * px / Math.max(deep, .5), e * .8);
    }
    if (n && Math.hypot(sx, sy) / n > this.em * 6) { this.row = []; n = 0; for (const t of tag) { t.a = t.p = t.wait = 0; t.out = false; } }                                                     // another camera or a respawn: start afresh
    // Who stands in the row. To change its place a tag fades out first, so panels and lines never pass through each other; one that has just moved waits until the cars have sorted themselves out.
    let row = this.row; for (const t of tag) {
      t.wait -= dt; t.held += dt; if (!t.want || t.out && t.a <= 0) { if (t.out) t.wait = Math.max(t.wait, t.held < 3 ? 1.2 : .1); row = row.filter(q => q !== t); t.a = t.p = 0; t.out = false; }
      else if (!row.includes(t) && t.wait <= 0) { row = this.best(row, t, W, H); t.a = t.p = t.stuck = 0; t.fresh = true; t.held = this.row.length ? 0 : 3; t.gx = t.gy = null; }
      if (row.includes(t)) t.p = Math.min(1, t.p + dt * 5);
    } this.row = row;
    while (row.length && !this.fan(row, W, H)) { const t = tag.findLast(t => row.includes(t)); t.out = true; t.wait = 1.5; t.a = Math.max(0, t.a - dt * 10); row = row.filter(q => q !== t); }                                                       // no room for all: the farthest goes without
    const goal = row.map(t => this.at(t, .12)); route(goal); for (let i = 0; i < goal.length; i++) for (let j = i + 1; j < goal.length; j++) if (clash(goal[i], goal[j])) { const t = tag.findLast(t => t === row[i] || t === row[j]); t.out = true; }                       // two cars have changed sides: the farther one's tag moves over
    const pull = Math.exp(-dt * 11), glide = (t, k, to) => { const d = t[k] - to, v = (t['v' + k] + 11 * d) * dt; t['v' + k] = (t['v' + k] - 11 * v) * pull; t[k] = to + (d + v) * pull; };
    for (const t of this.row) {
      const { e, hw: w, hh: h } = t; if (t.fresh) { t.fresh = false; t.x = t.gx ?? t.X; t.y = t.gy ?? t.Y; t.vx = t.vy = 0; } else { t.x += n ? sx / n : 0; t.y += n ? sy / n : 0; if (row.includes(t)) { glide(t, 'x', t.gx); glide(t, 'y', t.gy); } }      // moves with the picture and glides to its place at the same pace as the others, which keeps them apart
      t.y = Math.max(t.y, t.Y + e * .6 + h); t.tip = clamp(t.x, t.X - t.lean, t.X + t.lean); t.sx = clamp(t.tip, t.x - w + e * .7, t.x + w - e * .7); t.sy = t.y - h;
    }
    route(this.row); const shown = []; for (const t of tag) {
      const slot = t.i - 1; if (!this.row.includes(t)) { b.setW(slot, 0); continue; } const { e, hw: w, hh: h } = t;
      let room = Math.min(smooth(0, e * .5, Math.min(t.x - w, W - t.x - w)), smooth(0, e * .5, H - t.y - h)), hit = false; for (const [cx, cy, cw, ch] of this.clear) room = Math.min(room, smooth(0, e * .5, Math.max(Math.abs(t.x - cx) - cw - w, Math.abs(t.y - cy) - ch - h)));      // gone before it would slide under the race display
      for (const r of this.cars) if (r) room = Math.min(room, smooth(-e * .5, 0, Math.max(r[0] - t.x - w, t.x - w - r[1], r[2] - t.y - h, t.y - h - r[3])));
      for (const q of shown) { const m = Math.max(e, q.e), gap = Math.max(Math.abs(t.x - q.x) - w - q.hw, Math.abs(t.y - q.y) - h - q.hh); room = Math.min(room, smooth(m, m * 1.15, gap)); if (clash(t, q)) hit = true; }
      t.stuck = hit || room < .1 ? t.stuck + dt : 0; if (t.stuck > 1.3) { t.out = true; t.wait = .4; } t.a = clamp(hit || t.out || !row.includes(t) ? 0 : t.want * room * smooth(0, 1, t.p), t.a - dt * 14, t.a + dt * 5); t.a = Math.min(t.a, room); if (t.a > 0) shown.push(t);
      a.setXYZW(slot, t.x, t.y, w, h); b.setXYZW(slot, t.sy - t.ey, e, 3, t.a); c.setXYZW(slot, t.i, t.sy - t.Y, t.sx - t.x, t.tip - t.x);
    } a.needsUpdate = b.needsUpdate = c.needsUpdate = true;
  }
  // A tag as it will stand; early: how far, in letters, the tip leans back to its car's middle, so a change of sides is noticed just before two lines touch
  at(t, early) { const lean = Math.max(0, t.lean - early * t.e), tip = clamp(t.nx, t.X - lean, t.X + lean); return { ...t, x: t.nx, y: t.ny, tip, sx: clamp(tip, t.nx - t.hw + t.e * .7, t.nx + t.hw - t.e * .7), sy: t.ny - t.hh }; }
  // The row with t added where no lines cross and the panels stay nearest to their cars
  best(row, t, W, H) {
    const two = this.two; let least = 1e9, out = null;
    for (let k = 0; k <= row.length; k++) {
      const l = row.toSpliced(k, 0, t), gx = l.map(q => [q.gx, q.gy]), fits = this.fan(l, W, H); let sum = fits ? 0 : 1e6; const at = l.map(q => this.at(q, .5)); route(at);
      at.forEach((q, i) => { sum += Math.abs(q.x - q.X); for (const r of at.slice(i + 1)) if (clash(q, r)) sum += 1e4; }); l.forEach((q, i) => { [q.gx, q.gy] = gx[i]; }); this.two = two; if (sum < least) { least = sum; out = l; }
    } return out;
  }
  // Works out where the panels of a row belong (gx, gy). False if there is no room for them.
  fan(row, W, H) {
    const g = Math.max(...row.map(t => t.e)) * 1.3, n = row.length, all = t => t.gy ?? t.Y + t.e * 2.5;
    const side = t => { let lo = g * .5, hi = W - g * .5; for (const [cx, cy, cw, ch] of this.clear) if (Math.abs(all(t) - cy) < t.hh + ch + t.e * .6) { if (cx + cw < W * .45) lo = Math.max(lo, cx + cw + t.e * .6); else if (cx - cw > W * .55) hi = Math.min(hi, cx - cw - t.e * .6); } return [lo + t.hw, hi - t.hw]; };      // free between the panels of the race display at this height
    // Side by side, each as near to its car as the others allow; near cars give way least
    const line = (list, slack) => {
      const off = [0]; for (let i = 1; i < list.length; i++) off[i] = off[i - 1] + (list[i - 1].hw + list[i].hw + g); const lim = list.map(side), lo = [], hi = []; list.forEach((t, i) => { lo[i] = Math.max(i ? lo[i - 1] : -1e9, lim[i][0] - off[i]); }); for (let i = list.length - 1; i >= 0; i--) hi[i] = Math.min(i < list.length - 1 ? hi[i + 1] : 1e9, lim[i][1] - off[i]);
      if (list.some((t, i) => lo[i] > hi[i] - slack)) return false; const heap = []; list.forEach((t, i) => { let s = { v: t.X - off[i], w: 1 / (20 + t.z), n: 1 }; while (heap.length && heap.at(-1).v > s.v) { const q = heap.pop(); s = { v: (q.v * q.w + s.v * s.w) / (q.w + s.w), w: q.w + s.w, n: q.n + s.n }; } heap.push(s); });
      let i = 0; for (const s of heap) for (let j = 0; j < s.n; j++, i++) list[i].nx = clamp(s.v, lo[i], hi[i]) + off[i]; return true;
    };
    const lay = t => { const tip = clamp(t.nx, t.X - t.lean, t.X + t.lean), sx = clamp(tip, t.nx - t.hw + t.e * .7, t.nx + t.hw - t.e * .7); return [Math.min(tip, sx), Math.max(tip, sx)]; };
    // Over every car the panel would cover, and high enough for nested right-angled elbows; neighbours stand level
    const rise = list => {
      const spans = list.map(t => { const tip = clamp(t.nx, t.X - t.lean, t.X + t.lean), sx = clamp(tip, t.nx - t.hw + t.e * .7, t.nx + t.hw - t.e * .7); return { sx, tip, jog: Math.abs(tip - sx) > t.e * .12 }; });
      list.forEach((t, i) => { const own = t.Y + t.e * .6 + t.hh, sp = spans[i], dx = Math.abs(sp.tip - sp.sx); let tier = sp.jog ? 1 : 0;
        if (sp.jog) list.forEach((q, j) => { if (j === i || !spans[j].jog) return; if (sp.tip > sp.sx && j < i && sp.sx <= spans[j].tip + t.e * .5) tier++; if (sp.tip < sp.sx && j > i && sp.sx >= spans[j].tip - t.e * .5) tier++; });
        t.ny = own; for (const q of this.cars) if (q && q[3] > own - t.hh * 2 - t.e * .6) t.ny = Math.max(t.ny, own + Math.max(0, q[3] + t.e * .5 + t.hh - own) * smooth(t.e * 1.5, 0, Math.max(q[0] - t.nx - t.hw, t.nx - t.hw - q[1])));
        t.ny += Math.max(t.e * 2 * smooth(0, t.e * 3, dx), tier ? (.6 + tier * .5) * t.e : 0); });
      for (const d of [1, -1]) for (let i = d > 0 ? 1 : list.length - 2; i >= 0 && i < list.length; i += d) { const t = list[i], q = list[i - d]; t.ny = Math.max(t.ny, lerp(t.ny, q.ny, smooth(g * 3, g * 1.05, Math.abs(t.nx - q.nx) - t.hw - q.hw))); }
    };
    const one = line(row, this.two ? g * 2 : 0); if (one) { this.two = false; rise(row); }
    else {
      if (n < 2) return false; const near = row[0].z < row.at(-1).z, L = n > 2 || near ? row[0] : null, R = n > 2 || !near ? row.at(-1) : null, top = row.filter(t => t !== L && t !== R), low = [L, R].filter(Boolean); this.two = true; if (!line(top, 0)) return false;
      if (L) { L.nx = Math.max(side(L)[0], Math.min(L.X, lay(top[0])[0] - g - L.hw)); if (L.nx + L.hw > lay(top[0])[0] - g * .8) return false; } if (R) { R.nx = Math.min(side(R)[1], Math.max(R.X, lay(top.at(-1))[1] + g + R.hw)); if (R.nx - R.hw < lay(top.at(-1))[1] + g * .8) return false; }
      rise(low); rise(top); for (const t of top) for (const q of low) t.ny = Math.max(t.ny, lerp(t.ny, q.ny + q.hh + g + t.hh, smooth(g * 3, g, Math.abs(t.nx - q.nx) - t.hw - q.hw))); for (const t of top) t.ny = Math.max(...top.map(q => q.ny));
    }
    for (const t of row) { t.gx = t.nx; t.gy = t.ny; } return true;
  }
}
// Orthogonal pointer routing (vertical + horizontal + vertical, right-angled elbows) so neighbouring stems never cross or lie on each other
function route(list) {
  for (let i = 1; i < list.length; i++) { const a = list[i - 1], b = list[i], sep = Math.max(a.e, b.e) * .45; if (b.tip - a.tip < sep) { const m = (a.tip + b.tip) * .5; a.tip = clamp(m - sep * .5, a.X - a.lean, a.X + a.lean); b.tip = clamp(Math.max(m + sep * .5, a.tip + sep), b.X - b.lean, b.X + b.lean); a.sx = clamp(a.tip, a.x - a.hw + a.e * .7, a.x + a.hw - a.e * .7); b.sx = clamp(b.tip, b.x - b.hw + b.e * .7, b.x + b.hw - b.e * .7); } }
  const R = [], L = [];
  for (const t of list) { if (Math.abs(t.tip - t.sx) <= t.e * .12) { t.sx = t.tip; t.ey = (t.sy + t.Y) * .5; } else if (t.tip > t.sx) R.push(t); else L.push(t); }
  const place = (arr, dir) => {
    for (let j = 0; j < arr.length; j++) { let lo = arr[j].Y + arr[j].e * .75; for (let i = 0; i < j; i++) if (dir > 0 ? arr[j].sx <= arr[i].tip + arr[j].e * .5 : arr[j].sx >= arr[i].tip - arr[j].e * .5) lo = Math.max(lo, arr[i]._lo + Math.max(arr[i].e, arr[j].e) * .44); arr[j]._lo = lo; }
    for (let j = arr.length - 1; j >= 0; j--) { let hi = arr[j].sy - arr[j].e * .32; for (let m = j + 1; m < arr.length; m++) if (dir > 0 ? arr[m].sx <= arr[j].tip + arr[j].e * .5 : arr[m].sx >= arr[j].tip - arr[j].e * .5) hi = Math.min(hi, arr[m]._hi - Math.max(arr[m].e, arr[j].e) * .44); arr[j]._hi = hi; }
    for (let j = arr.length - 1; j >= 0; j--) { let top = arr[j].sy - arr[j].e * .32; for (let m = j + 1; m < arr.length; m++) if (dir > 0 ? arr[m].sx <= arr[j].tip + arr[j].e * .5 : arr[m].sx >= arr[j].tip - arr[j].e * .5) top = Math.min(top, arr[m].ey - Math.max(arr[m].e, arr[j].e) * .44); arr[j].ey = clamp((arr[j]._lo + Math.min(arr[j]._hi, top)) * .5, arr[j]._lo, Math.max(arr[j]._lo, top)); }
  };
  place(R, 1); place(L.reverse(), -1);
}
const segs = t => Math.abs(t.sx - t.tip) <= t.e * .12 ? [[t.sx, t.sy, t.sx, t.Y]] : [[t.sx, t.sy, t.sx, t.ey], [t.sx, t.ey, t.tip, t.ey], [t.tip, t.ey, t.tip, t.Y]];
const hitSeg = (a, b, m) => Math.max(Math.min(a[0], a[2]), Math.min(b[0], b[2])) <= Math.min(Math.max(a[0], a[2]), Math.max(b[0], b[2])) + m && Math.max(Math.min(a[1], a[3]), Math.min(b[1], b[3])) <= Math.min(Math.max(a[1], a[3]), Math.max(b[1], b[3])) + m;
const through = (t, q) => { const x = q.hw + q.e * .15, y = q.hh + q.e * .15; return segs(t).some(s => Math.max(s[0], s[2]) > q.x - x && Math.min(s[0], s[2]) < q.x + x && Math.max(s[1], s[3]) > q.y - y && Math.min(s[1], s[3]) < q.y + y); };
const clash = (t, q) => { const m = Math.max(t.e, q.e) * .18; return segs(t).some(a => segs(q).some(b => hitSeg(a, b, m))) || through(t, q) || through(q, t); };

// Lamps and rear lights are bars thinner than a pixel from a few dozen metres on, and would blink. So each is also drawn here as a bar that keeps its direction but never gets thinner than two pixels, only fainter.
export class Bars {
  constructor(scene, n) {
    const g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, -1, 1, 0, 1, 1, 0]), 3)); g.setIndex([0, 1, 2, 2, 1, 3]); g.instanceCount = n;
    this.at = ['a', 'b', 'c', 'f'].map(k => { const q = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4); g.setAttribute(k, q); return q; });
    const m = new THREE.Mesh(g, new ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: U,
      vertexShader: `attribute vec4 a,b,c,f; uniform float uPx,uNight; uniform vec2 uFd; uniform vec3 uF,uGl,uS; varying vec3 k; varying vec4 q; ${AIR}
        void main(){ vec3 m=(a.xyz+b.xyz)*.5,e=cameraPosition-m; float z=length(e); e/=z; vec3 o=e*min(.6,z*.2); vec4 A=projectionMatrix*viewMatrix*vec4(a.xyz+o,1.),B=projectionMatrix*viewMatrix*vec4(b.xyz+o,1.),M=(A+B)*.5; gl_Position=vec4(2.,2.,2.,1.); if(A.w<.5||B.w<.5) return;
          vec2 R=vec2(projectionMatrix[1][1]/projectionMatrix[0][0],1.)*uPx*.5,s=A.xy/A.w*R,t=B.xy/B.w*R,d=t-s; float full=uPx*.5*projectionMatrix[1][1]*a.w/M.w,r=max(full,1.1),L=length(d),l=max(L,r*3.); vec2 x=L>.01?d/L:vec2(1.,0.);
          k=c.rgb*mix(1.,uNight,c.w)*full*(L+full)/(r*(l+r))*mix(b.w,1.,smoothstep(0.,.35,dot(e,f.xyz)))*smoothstep(f.w*.33,f.w,z)*clear(m); if(max(k.r,k.b)<.003) return;                       // the same light, spread over more pixels
          q.zw=vec2(l*.5,r*2.2); q.xy=position.xy*vec2(q.z+q.w,q.w); gl_Position=vec4(((s+t)*.5+x*q.x+vec2(-x.y,x.x)*q.y)/R*M.w,M.z,M.w); }`,
      fragmentShader: 'varying vec3 k; varying vec4 q; void main(){ float u=length(vec2(max(abs(q.x)-q.z,0.),q.y))/q.w,v=max(0.,1.-u*u); gl_FragColor=vec4(k*v*v*v,1.); }' })); m.frustumCulled = false; m.matrixAutoUpdate = false; m.renderOrder = 3; scene.add(m);
  }
  // a, b: ends; r: half thickness; night: 1 if it only burns after dark; f: the way it shines; least: how much of it shows from elsewhere; near: distance from which it replaces the real lamp
  set(i, a, b, r, col, night, f, least, near) { const [A, B, C, F] = this.at; A.setXYZW(i, a.x, a.y, a.z, r); B.setXYZW(i, b.x, b.y, b.z, least); C.setXYZW(i, ...col, night); F.setXYZW(i, f.x, f.y, f.z, near); for (const q of this.at) q.needsUpdate = true; }
}
// The light a street lamp throws down through the mist: summed along each line of sight, so there is no surface to see
export class Shafts {
  constructor(scene, list) {
    const g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, -1, 1, 0, 1, 1, 0]), 3)); g.setIndex([0, 1, 2, 2, 1, 3]); g.instanceCount = list.length; g.setAttribute('o', new THREE.InstancedBufferAttribute(new Float32Array(list.flatMap(p => [p.x, p.y, p.z])), 3));
    const m = this.mesh = new THREE.Mesh(g, new ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: U,
      vertexShader: `attribute vec3 o; uniform float uNight; uniform vec2 uFd; uniform vec3 uF,uGl,uS; varying vec3 w,l; varying vec2 q; varying float k; ${AIR}
        void main(){ vec3 e=cameraPosition-o; e.y=0.; float z=length(e); e/=max(z,.1); q=position.xy; l=o; w=o+vec3(e.z,0.,-e.x)*q.x*7.5+vec3(0.,q.y*4.4-4.,0.); k=uNight*smoothstep(4.,14.,z)*smoothstep(420.,220.,z)*clear(o); gl_Position=k<.01?vec4(2.,2.,2.,1.):projectionMatrix*viewMatrix*vec4(w,1.); }`,
      fragmentShader: `varying vec3 w,l; varying vec2 q; varying float k; void main(){ vec3 d=normalize(w-cameraPosition),c=cameraPosition-l; float b=-dot(c,d),D=max(length(c+d*b),.3),s=0.;
        for(int i=0;i<7;i++){ float t=b+D*tan(-1.2+.4*float(i)); if(t<0.) continue; vec3 x=c+d*t; s+=smoothstep(.45,.95,-x.y/length(x))*smoothstep(-8.6,-5.,x.y); }
        gl_FragColor=vec4(vec3(1.,.62,.28)*.10*k*s/(7.*D)*(1.-q.x*q.x)*smoothstep(1.,.7,abs(q.y)),1.); }` })); m.frustumCulled = false; m.matrixAutoUpdate = false; m.renderOrder = 3; scene.add(m);
  }
}

const at = new THREE.Vector3, mf = new THREE.Vector3, mu = new THREE.Vector3, ml = new THREE.Vector3;

export class Post {
  constructor(renderer, cars) {
    this.r = renderer; this.scene = new THREE.Scene(); this.cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1); this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2)); this.quad.frustumCulled = false; this.scene.add(this.quad);
    this.main = new RT(4, 4, HDR); this.main.depthTexture = new THREE.DepthTexture(4, 4, THREE.UnsignedIntType); this.mips = Array.from({ length: 4 }, () => new RT(4, 4, { ...HDR, depthBuffer: false }));
    this.mirror = new RT(224, 68, { ...HDR, generateMipmaps: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter }); this.mcam = new THREE.PerspectiveCamera(38, 224 / 68, .6, 125); this.mTick = 0; this.mWas = false; this.mOff = false;
    const mk = (fs, u, o) => new ShaderMaterial({ vertexShader: VS, fragmentShader: fs, uniforms: u, depthTest: false, depthWrite: false, ...o });
    this.down = mk(`varying vec2 v; uniform sampler2D t; uniform vec2 px; uniform float first; vec3 s(vec2 o){ return min(texture2D(t,v+o*px).rgb,vec3(40.)); }
      void main(){ vec3 c=(s(vec2(-1,-1))+s(vec2(1,-1))+s(vec2(-1,1))+s(vec2(1,1)))*.125+s(vec2(0))*.5; if(first>.5){ float l=max(c.r,max(c.g,c.b)); c*=smoothstep(.9,2.6,l)/(1.+l*.05); } gl_FragColor=vec4(c,1.); }`, { t: { value: null }, px: { value: new Vector2 }, first: { value: 0 } });
    this.upM = mk(`varying vec2 v; uniform sampler2D t; uniform vec2 px; void main(){ vec3 c=vec3(0.); for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++){ float w=(x==0?2.:1.)*(y==0?2.:1.); c+=texture2D(t,v+vec2(x,y)*px).rgb*w; } gl_FragColor=vec4(c/16.*.8,1.); }`, { t: { value: null }, px: { value: new Vector2 } }, { blending: THREE.AdditiveBlending, transparent: true });
    this.flat = new RT(4, 4, { depthBuffer: false, generateMipmaps: false });
    // Stretches the finished picture to the canvas, sharpening still areas by local contrast; alpha marks motion blur, whose sampling noise is smoothed instead.
    this.up = mk(`varying vec2 v; uniform sampler2D t; uniform vec2 px; void main(){ vec4 s=texture2D(t,v); vec3 c=s.rgb,a=texture2D(t,v+vec2(px.x,0.)).rgb,b=texture2D(t,v-vec2(px.x,0.)).rgb,d=texture2D(t,v+vec2(0.,px.y)).rgb,e=texture2D(t,v-vec2(0.,px.y)).rgb;
      vec3 lo=min(c,min(min(a,b),min(d,e))),hi=max(c,max(max(a,b),max(d,e))); vec3 w=-sqrt(clamp(min(lo,1.-hi)/max(hi,vec3(.004)),0.,1.))*.19; w=mix(w,vec3(.6),s.a); gl_FragColor=vec4(clamp((c+(a+b+d+e)*w)/(1.+4.*w),0.,1.),1.); }`, { t: { value: this.flat.texture }, px: { value: new Vector2 } });
    this.soft = Array.from({ length: 3 }, () => new RT(4, 4, { depthBuffer: false, generateMipmaps: false })); this.frost = mk(`varying vec2 v; uniform sampler2D t; uniform vec2 px; void main(){ vec3 c=vec3(0.); for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++) c+=texture2D(t,v+vec2(x,y)*px).rgb*(x==0?2.:1.)*(y==0?2.:1.); gl_FragColor=vec4(c/16.,1.); }`, { t: { value: null }, px: { value: new Vector2 } }); this.glass = null;
    this.prev = new Matrix4; this.vp = new Matrix4; this.n = cars; this.last = Array.from({ length: cars }, () => new Matrix4); const mats = () => ({ value: Array.from({ length: cars }, () => new Matrix4) });
    // Where the thing seen at p was one frame ago: a car moved with its own body, everything else stood still
    const WAS = `uniform mat4 inv,prev,ci[${cars}],cm[${cars}]; uniform vec3 cc[${cars}]; uniform vec4 cg[${cars}]; 
      vec3 was(vec3 p,float d){ vec3 q=p; if(d<1.) for(int i=0;i<${cars};i++){ vec3 e=p-cc[i]; if(dot(e,e)<9.6){ vec3 l=(ci[i]*vec4(p,1.)).xyz; vec2 k=(l.xz+vec2(.98,1.244))/vec2(1.96,2.8); vec4 g=cg[i]; if(abs(l.x)<1.16&&l.y>mix(mix(g.w,g.z,k.x),mix(g.y,g.x,k.x),k.y)+.06&&l.y<1.2&&abs(l.z)<2.75) q=(cm[i]*vec4(p,1.)).xyz; } } return q; }`;
    // Each frame is drawn shifted by a part of a pixel and averaged with the earlier ones, every point followed to where it was. Leaves and rails thinner than a pixel then keep an even tone instead of switching on and off.
    this.calm = mk(`varying vec2 v; uniform sampler2D t,h,z; uniform vec2 px,jit; uniform float keep; ${WAS}
      vec3 enc(vec3 c){ c/=1.+max(c.r,max(c.g,c.b)); return vec3(dot(c,vec3(.25,.5,.25)),(c.r-c.b)*.5,dot(c,vec3(-.25,.5,-.25))); }
      vec3 dec(vec3 c){ c=max(vec3(c.x+c.y-c.z,c.x+c.z,c.x-c.y-c.z),0.); return c/max(1.-max(c.r,max(c.g,c.b)),.004); }
      void main(){ vec3 c=vec3(0.),m=c,s=c,lo=vec3(9.),hi=-lo; float W=0.,d=1.; vec2 at=vec2(0.);
        for(int x=-1;x<=1;x++) for(int y=-1;y<=1;y++){ vec2 o=vec2(x,y); vec3 k=enc(texture2D(t,v+o*px).rgb); float w=exp(-2.3*dot(o+jit,o+jit)); c+=k*w; W+=w; m+=k; s+=k*k; lo=min(lo,k); hi=max(hi,k); if(x*y!=0||x==y){ float e=texture2D(z,v+o*px).r; if(e<d){ d=e; at=o; } } }
        c/=W; m/=9.; s=sqrt(max(s/9.-m*m,0.))*1.25;
        vec2 a=v+at*px; vec4 w=inv*vec4(a*2.-1.,d*2.-1.,1.),o=prev*vec4(was(w.xyz/w.w,d),1.); vec2 u=v+o.xy/o.w*.5+.5-a;
        if(keep>0.&&o.w>0.&&u==clamp(u,vec2(0.),vec2(1.))){ vec2 g=u/px-.5,f=fract(g),b=(floor(g)+.5)*px,w0=f*(-.5+f*(1.-.5*f)),w1=1.+f*f*(-2.5+1.5*f),w3=f*f*(-.5+.5*f),w2=1.-w0-w1-w3,q=w1+w2,e=b+px*w2/q,l=b-px,r=b+2.*px;                  // sharp (Catmull-Rom) lookup in five taps
          vec4 H=vec4(texture2D(h,e).rgb,1.)*q.x*q.y+vec4(texture2D(h,vec2(l.x,e.y)).rgb,1.)*w0.x*q.y+vec4(texture2D(h,vec2(r.x,e.y)).rgb,1.)*w3.x*q.y+vec4(texture2D(h,vec2(e.x,l.y)).rgb,1.)*q.x*w0.y+vec4(texture2D(h,vec2(e.x,r.y)).rgb,1.)*q.x*w3.y;
          vec3 p=clamp(enc(max(H.rgb/H.a,0.)),lo,hi)-m; float n=max(1.,max(abs(p.x)/(s.x+.002),max(abs(p.y)/(s.y+.002),abs(p.z)/(s.z+.002)))); c=mix(m+p/n,c,.1); }                                              // the past only counts as far as it fits what is around the pixel now
        gl_FragColor=vec4(dec(c),1.); }`, { t: { value: this.main.texture }, h: { value: null }, z: { value: this.main.depthTexture }, px: { value: new Vector2 }, jit: { value: new Vector2 }, keep: { value: 0 } });
    this.fin = mk(`varying vec2 v; uniform sampler2D t,b,z; ${WAS}uniform vec2 res; uniform float shut,uLI,lens; uniform vec3 gain,eye,uLP,uLD;
      // Lighthouse beam b: light the mist scatters to the eye along sight line d, up to the first surface. A soft-edged cone from a virtual tip HB behind the lens, spreading SP per metre.
      const float SP=.034,HB=24.,LB=620.;
      float lit(vec3 p,float z){ float e=max(0.,1.-(dot(p,p)-z*z)/(z*z*SP*SP)),f=max(0.,1.-(z-HB)/LB); return e*e*f*f*HB*HB/(z*z)*exp((HB-z)/420.); }
      float shaft(vec3 d,float far,vec3 b){ vec3 o=eye-uLP+b*HB; float C=1./(1.+SP*SP),db=dot(d,b),ob=dot(o,b),a=db*db-C,h=db*ob-C*dot(d,o),q=h*h-a*(ob*ob-C*dot(o,o)); if(q<=0.) return 0.; q=sqrt(q); float s=(-h-q)/a,e=(-h+q)/a,t=min(s,e); e=max(s,e); s=t;
        if(a>0.){ if(db>0.){ s=e; e=far; } else { e=s; s=0.; } } float u=(HB-ob)/db,w=(HB+LB-ob)/db; s=max(max(s,0.),min(u,w)); e=min(min(e,far),max(u,w)); if(e<=s) return 0.;
        float sum=0.,k=(e-s)/14.; for(int i=0;i<14;i++){ t=s+(float(i)+.5)*k; vec3 p=o+d*t; sum+=lit(p,dot(p,b))*exp(-t/1100.); } return sum*k*(.75/pow(1.25+db,1.5)+.12); }                                       // the last factor: mist throws most light forwards, so a beam coming at you is the bright one
      float coc(float D){ return clamp((1./lens-1./D)*18.,0.,1.); }                                                 // how far out of focus: only what lies behind the subject
      float ld(float d){ return 2.*.25*9000./(9000.+.25-(d*2.-1.)*(9000.-.25)); }
      vec3 film(vec3 c){ c=mat3(.59719,.076,.0284,.35458,.90834,.13383,.04823,.01566,.83777)*c; c=(c*(c+.0245786)-.000090537)/(c*(.983729*c+.4329510)+.238081); return clamp(mat3(1.60475,-.10208,-.00327,-.53108,1.10813,-.07276,-.07367,-.00605,1.07602)*c,0.,1.); }
      void main(){ float d=texture2D(z,v).r; vec4 w=inv*vec4(v*2.-1.,d*2.-1.,1.); vec3 p=w.xyz/w.w; vec2 vel=vec2(0.); if(shut>0.){ vec4 o=prev*vec4(was(p,d),1.); if(o.w>0.) vel=(v-(o.xy/o.w*.5+.5))*shut; } float m=length(vel*vec2(res.x/res.y,1.)); vel*=min(1.,.038/max(m,1e-5));
        float n=fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715)))), D=ld(d); vec3 c=texture2D(t,v).rgb; float W=1.,j=mix(.5,n,smoothstep(20.,40.,m*res.y));                                                  // the random offset hides the steps of a long blur; on a short one it would only fray the edges
        if(m*res.y>1.2) for(int i=0;i<8;i++){ vec2 u=v+vel*((float(i)+j)/8.-.5); float h=ld(texture2D(z,u).r),k=max(step(D*.82-.4,h),step(45.,h)); c+=texture2D(t,u).rgb*k; W+=k; } c/=W;
        float B=lens>0.?coc(D):0.; if(B>.03) { W=1./(1.+dot(c,vec3(.3))); c*=W; for(int i=0;i<22;i++){ float r=sqrt((float(i)+n)/22.)*B,a=float(i)*2.39996+n*2.4; vec2 u=v+vec2(cos(a)*res.y/res.x,sin(a))*r*.0125; float k=smoothstep(r-.12,r,coc(ld(min(texture2D(z,u+1.2/res).r,texture2D(z,u-1.2/res).r)))); vec3 s=texture2D(t,u).rgb; k/=1.+dot(s,vec3(.3)); c+=s*k; W+=k; } c/=W; }
        if(uLI>0.){ vec3 e=p-eye; float far=length(e),t,h; e/=far; if(d<1.){ vec3 l=p-uLP; t=dot(l,uLD); if(abs(t)>4.){ vec3 a=l+uLD*HB*sign(t); c*=1.+uLI*min(9.,70.*lit(a,abs(t)+HB))*vec3(1.,.70,.30); } }
          t=dot(uLP-eye,e); h=max(.5,length(uLP-eye-e*t)); c+=uLI*vec3(1.,.64,.20)*(.065*(shaft(e,far,uLD)+shaft(e,far,-uLD))+.006*(atan((far-t)/h)+atan(t/h))/h); }
        vec2 r=v-.5; float e=dot(r,r); c+=texture2D(b,v).rgb*.085; c*=1.-e*.62; c=film(c*gain); float g=dot(c,vec3(.2126,.7152,.0722)); c=mix(vec3(g),c,1.2); c=mix(c,c*c*(3.-2.*c),.16);
        c=mix(12.92*c,1.055*pow(max(c,vec3(.0031308)),vec3(1./2.4))-.055,step(.0031308,c)); gl_FragColor=vec4(c+(n-.5)/255.,max(B,smoothstep(1.,5.,m*res.y))); }`,
      { t: { value: this.main.texture }, b: { value: this.mips[0].texture }, z: { value: this.main.depthTexture }, inv: { value: new Matrix4 }, prev: { value: this.prev }, ci: mats(), cm: mats(), cc: { value: Array.from({ length: cars }, () => new THREE.Vector3) }, cg: { value: Array.from({ length: cars }, () => new THREE.Vector4) }, res: { value: new Vector2 }, shut: { value: 0 }, lens: { value: 0 }, eye: { value: new THREE.Vector3 }, uLP: U.uLP, uLD: U.uLD, uLI: U.uLI, gain: { value: new THREE.Vector3(1.3, 1.34, 1.44) } });
    for (const k of ['inv', 'prev', 'ci', 'cm', 'cc', 'cg']) this.calm.uniforms[k] = this.fin.uniforms[k];
    // How much each car can be seen, one pixel per car, for the name tags: fifteen points on it against the depth picture. Hidden behind another car still counts as seen. It takes most of a second to fade, so a passing tree goes unnoticed.
    this.look = mk(`uniform mat4 vp,inv; uniform vec3 eye,cc[${cars}]; uniform sampler2D z,o; uniform float dt; void main(){ int i=int(gl_FragCoord.x); vec3 c=cc[i],r=normalize(cross(c-eye,vec3(0.,1.,0.))); float n=0.,s=0.,was=texelFetch(o,ivec2(i,0),0).r;
      for(int x=-2;x<=2;x++) for(int y=0;y<=2;y++){ vec3 p=c+r*float(x)*.4+vec3(0.,float(y)*.3,0.); vec4 q=vp*vec4(p,1.); vec2 u=q.xy/q.w*.5+.5; if(q.w<.5||u!=clamp(u,vec2(0.),vec2(1.))) continue; n++;
        float d=texture2D(z,u).r; vec4 w=inv*vec4(u*2.-1.,d*2.-1.,1.); w.xyz/=w.w; bool free=d>=1.||distance(w.xyz,eye)>distance(p,eye)-3.; for(int j=0;j<${cars};j++) free=free||distance(w.xyz,cc[j])<2.7; if(free) s++; }
      gl_FragColor=vec4(n>0.?clamp(was+(s>n*.12?dt/.25:-dt/.9),0.,1.):was); }`, { vp: { value: this.vp }, inv: this.fin.uniforms.inv, eye: this.fin.uniforms.eye, cc: this.fin.uniforms.cc, z: this.fin.uniforms.z, o: { value: null }, dt: { value: 0 } });
    this.seen = [0, 1].map(() => new RT(cars, 1, { type: THREE.HalfFloatType, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, depthBuffer: false, generateMipmaps: false }));
    this.past = [0, 1].map(() => new RT(4, 4, { type: THREE.HalfFloatType, depthBuffer: false, generateMipmaps: false })); this.tick = 0;
  }
  gain(v) { this.fin.uniforms.gain.value.copy(v); }
  size(w, h) { U.uPx.value = h; this.main.setSize(w, h); this.flat.setSize(w, h); this.past.forEach(m => m.setSize(w, h)); this.calm.uniforms.px.value.set(1 / w, 1 / h); this.calm.uniforms.keep.value = 0; this.up.uniforms.px.value.set(1 / w, 1 / h); this.mips.forEach((m, i) => m.setSize(Math.max(2, w >> i + 2), Math.max(2, h >> i + 2))); this.fin.uniforms.res.value.set(w, h); this.soft.forEach((m, i) => m.setSize(Math.max(2, w >> (i ? 3 : 2)), Math.max(2, h >> (i ? 3 : 2)))); if (this.glass) this.glass.stale = true; }
  pass(m, target, clear = true) { this.quad.material = m; this.r.setRenderTarget(target); this.r.autoClear = clear; this.r.render(this.scene, this.cam); this.r.autoClear = true; }
  render(scene, cam, roots, dt, blur, rear = null) {
    const { r, mips, down, upM, fin, calm } = this, u = fin.uniforms, c = calm.uniforms, P = cam.projectionMatrix.elements, n = this.tick++ % 8 + 1, [x, y] = [P[8], P[9]], halton = b => { let f = 1, q = 0; for (let i = n; i; i = i / b | 0) q += (f /= b) * (i % b); return q - .5; };
    this.vp.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse); u.inv.value.copy(this.vp).invert(); u.prev.value = this.prev; u.eye.value.setFromMatrixPosition(cam.matrixWorld);
    roots.forEach((o, i) => { u.ci.value[i].copy(o.matrixWorld).invert(); u.cm.value[i].multiplyMatrices(this.last[i], u.ci.value[i]); u.cc.value[i].setFromMatrixPosition(o.matrixWorld);
      const e = u.ci.value[i].elements; u.cg.value[i].fromArray(o.userData.wheels.map(w => e[1] * w.x + e[5] * w.h + e[9] * w.z + e[13])); });                                                    // road height under each wheel, seen from the car: what lies below is ground, not car
    c.jit.value.set(halton(2), halton(3)); P[8] += 2 * c.jit.value.x * c.px.value.x; P[9] += 2 * c.jit.value.y * c.px.value.y; r.setRenderTarget(this.main); r.render(scene, cam); P[8] = x; P[9] = y;
    if (rear && !this.mOff) {
      if (!this.mWas || (this.mTick++ & 1) === 0) {
        const mc = this.mcam, sm = r.shadowMap.autoUpdate, oldPx = U.uPx.value, vis = roots[0].visible;
        mf.set(0, 0, 1).applyQuaternion(rear.q); mu.set(0, 1, 0).applyQuaternion(rear.q); mc.position.copy(rear.p).addScaledVector(mu, 1.32).addScaledVector(mf, -.2); ml.copy(mc.position).addScaledVector(mf, -25); ml.y -= .35; mc.up.set(0, 1, 0); mc.lookAt(ml); mc.updateMatrixWorld();
        r.shadowMap.autoUpdate = false; U.uPx.value = 68; roots[0].visible = false; r.setRenderTarget(this.mirror); r.render(scene, mc); roots[0].visible = vis; U.uPx.value = oldPx; r.shadowMap.autoUpdate = sm;
      }
      this.mWas = true;
    } else this.mWas = false;
    const [now, was] = this.past; this.past.reverse(); c.h.value = was.texture; this.pass(calm, now); c.keep.value = 1; u.t.value = now.texture;
    let src = now; down.uniforms.first.value = 1; for (const m of mips) { down.uniforms.t.value = src.texture; down.uniforms.px.value.set(1 / src.width, 1 / src.height); this.pass(down, m); down.uniforms.first.value = 0; src = m; }
    for (let i = mips.length - 1; i > 0; i--) { upM.uniforms.t.value = mips[i].texture; upM.uniforms.px.value.set(1 / mips[i].width, 1 / mips[i].height); this.pass(upM, mips[i - 1], false); }
    u.shut.value = blur ? Math.min(1, .55 / 60 / Math.max(dt, .004)) : 0; this.pass(fin, this.flat); this.pass(this.up, null);
    const G = this.glass; if (G) { G.u.mr.value = this.mirror.texture; G.u.mg.value.copy(u.gain.value); if (G.busy) { const [to, old] = this.seen; this.seen.reverse(); this.look.uniforms.o.value = old.texture; this.look.uniforms.dt.value = dt; this.pass(this.look, to); G.u.see.value = to.texture; } const C = r.domElement; if (G.stale) G.layout(C.width, C.height); if (G.g.instanceCount) { let s = this.flat; this.soft.forEach((m, i) => { const f = this.frost.uniforms; f.t.value = s.texture; f.px.value.set((i ? 1.5 : 2) / s.width, (i ? 1.5 : 2) / s.height); this.pass(this.frost, m); s = m; }); G.u.t.value = s.texture; G.u.px.value.set(1 / s.width, 1 / s.height); r.setRenderTarget(null); r.autoClear = false; r.render(G.scene, this.cam); r.autoClear = true; } }
    this.prev.copy(this.vp); roots.forEach((o, i) => this.last[i].copy(o.matrixWorld));
  }
}

const puff = () => { const c = Object.assign(document.createElement('canvas'), { width: 128, height: 128 }), g = c.getContext('2d'); for (let i = 0; i < 46; i++) { const a = i * 2.4, r = 34 * Math.sqrt(i / 46), x = 64 + Math.cos(a) * r, y = 64 + Math.sin(a) * r, s = 14 + (i * 37 % 13), k = g.createRadialGradient(x, y, 0, x, y, s); k.addColorStop(0, `rgba(255,255,255,${.10 + (i * 17 % 10) / 100})`); k.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = k; g.fillRect(0, 0, 128, 128); } return new THREE.CanvasTexture(c); };
export class Smoke {
  constructor(scene, n = 700) {
    this.n = n; this.i = 0; this.d = new Float32Array(n * 6); this.life = new Float32Array(n); this.max = new Float32Array(n).fill(1); this.vel = new Float32Array(n * 3); this.base = new Float32Array(n * 2);
    const g = this.g = new THREE.BufferGeometry(); this.pos = new THREE.BufferAttribute(new Float32Array(n * 3), 3); this.col = new THREE.BufferAttribute(new Float32Array(n * 4), 4); this.sz = new THREE.BufferAttribute(new Float32Array(n * 2), 2); g.setAttribute('position', this.pos); g.setAttribute('col', this.col); g.setAttribute('sz', this.sz);
    const m = this.m = new ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { t: { value: puff() }, h: U.uPx }, vertexShader: 'attribute vec4 col; attribute vec2 sz; varying vec4 c; varying float r; uniform float h; void main(){ c=col; r=sz.y; vec4 p=modelViewMatrix*vec4(position,1.); gl_Position=projectionMatrix*p; c.a*=smoothstep(.8,3.,-p.z); gl_PointSize=min(h,sz.x*h*.5*projectionMatrix[1][1]/max(.5,-p.z)); }', fragmentShader: 'varying vec4 c; varying float r; uniform sampler2D t; void main(){ vec2 p=gl_PointCoord-.5; p=mat2(cos(r),-sin(r),sin(r),cos(r))*p*1.3+.5; float a=texture2D(t,p).a; vec2 q=abs(p-.5); if(max(q.x,q.y)>.5) discard; gl_FragColor=vec4(c.rgb*(.75+.4*a),a*c.a); }' });
    const p = new THREE.Points(g, m); p.frustumCulled = false; p.renderOrder = 5; scene.add(p);
  }
  emit(x, y, z, vx, vy, vz, size, life, a, r, g, b) { const i = this.i = (this.i + 1) % this.n; this.pos.setXYZ(i, x, y, z); this.vel.set([vx, vy, vz], i * 3); this.life[i] = this.max[i] = life; this.base.set([size, a], i * 2); this.col.setXYZW(i, r, g, b, a); this.sz.setXY(i, size, Math.random() * 6.3); }
  update(dt) {
    for (let i = 0; i < this.n; i++) { if (this.life[i] <= 0) { this.col.setW(i, 0); continue; } this.life[i] -= dt; const k = Math.max(0, this.life[i] / this.max[i]), v = this.vel, j = i * 3, d = Math.exp(-dt * 1.9); v[j] *= d; v[j + 1] *= d; v[j + 2] *= d;
      this.pos.setXYZ(i, this.pos.getX(i) + v[j] * dt, this.pos.getY(i) + v[j + 1] * dt, this.pos.getZ(i) + v[j + 2] * dt); this.sz.setX(i, this.base[i * 2] * (1 + (1 - k) * 4.2)); this.col.setW(i, this.base[i * 2 + 1] * k * Math.min(1, (1 - k) * 22)); }
    this.pos.needsUpdate = this.col.needsUpdate = this.sz.needsUpdate = true;
  }
}
export class Sparks {
  constructor(scene, n = 260) { this.n = n; this.i = 0; this.p = new Float32Array(n * 6); this.v = new Float32Array(n * 3); this.l = new Float32Array(n); const g = this.g = new THREE.BufferGeometry(); g.setAttribute('position', this.a = new THREE.BufferAttribute(this.p, 3)); g.setAttribute('color', this.c = new THREE.BufferAttribute(new Float32Array(n * 6), 3)); const m = new THREE.LineSegments(g, new THREE.LineBasicMaterial({ vertexColors: true, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, fog: false })); m.frustumCulled = false; scene.add(m); }
  emit(x, y, z, vx, vy, vz) { const i = this.i = (this.i + 1) % this.n; this.p.set([x, y, z, x, y, z], i * 6); this.v.set([vx, vy, vz], i * 3); this.l[i] = .25 + Math.random() * .5; }
  update(dt) { const { p, v, l } = this; for (let i = 0; i < this.n; i++) { const j = i * 6, k = i * 3; if (l[i] <= 0) { this.c.setXYZ(i * 2, 0, 0, 0); this.c.setXYZ(i * 2 + 1, 0, 0, 0); continue; } l[i] -= dt; v[k + 1] -= 9.8 * dt; for (let a = 0; a < 3; a++) { p[j + a] += v[k + a] * dt; p[j + 3 + a] = p[j + a] - v[k + a] * .022; } const h = Math.min(1, l[i] * 3); this.c.setXYZ(i * 2, 14 * h, 6.5 * h, 1.6 * h); this.c.setXYZ(i * 2 + 1, 3 * h, .8 * h, .1 * h); } this.a.needsUpdate = this.c.needsUpdate = true; }
}
export class Skids {
  constructor(scene, n = 3600) {
    this.n = n; this.i = 0; this.last = new Map(); const ix = new Uint16Array(n * 6); for (let i = 0; i < n; i++) ix.set([0, 2, 1, 1, 2, 3].map(k => k + i * 4), i * 6); const g = new THREE.BufferGeometry(); g.setIndex(new THREE.BufferAttribute(ix, 1)); g.setAttribute('position', this.p = new THREE.BufferAttribute(new Float32Array(n * 12), 3)); g.setAttribute('color', this.c = new THREE.BufferAttribute(new Float32Array(n * 16), 4));
    const m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3, side: THREE.DoubleSide })); m.frustumCulled = false; m.renderOrder = 1; scene.add(m);
  }
  mark(key, w, vx, vz) {
    const a = w.on && !w.rough ? Math.min(.62, (w.slip - .3) * .6) : 0, o = this.last.get(key); if (a <= .02) { if (o) o.on = false; return; }
    const l = Math.hypot(vx, vz) || 1, x = -vz / l * .13, z = vx / l * .13, y = w.h + .012, c = [w.x + x, y, w.z + z, w.x - x, y, w.z - z, a]; if (!o) { this.last.set(key, { on: true, c }); return; }
    if (o.on) { if (Math.hypot(w.x - (o.c[0] + o.c[3]) / 2, w.z - (o.c[2] + o.c[5]) / 2) < .28) return; const i = this.i = (this.i + 1) % this.n; this.p.array.set([...o.c.slice(0, 6), ...c.slice(0, 6)], i * 12); for (let k = 0; k < 4; k++) this.c.setXYZW(i * 4 + k, .006, .006, .007, k < 2 ? o.c[6] : a); this.p.addUpdateRange(i * 12, 12); this.c.addUpdateRange(i * 16, 16); this.p.needsUpdate = this.c.needsUpdate = true; } o.on = true; o.c = c;
  }
}

// The start line lights up as you come round to it: a sheet of light across the road, orange for a lap, white with a chequered foot for the finish
export class StartLine {
  constructor(scene, T) {
    const w = T.halfAt(T.startS) + EDGE - .15, a = T.point(T.startS, -w, new V3()), b = T.point(T.startS, w, new V3()), along = new V3(T.tx[0], 0, T.tz[0]), p = [], uv = [], i = Math.floor(T.startS / T.ds); along.set(T.tx[i], 0, T.tz[i]);
    const quad = (q, k) => { for (const [c, x, y] of [[q[0], -1, 0], [q[1], 1, 0], [q[2], -1, 1], [q[2], -1, 1], [q[1], 1, 0], [q[3], 1, 1]]) { p.push(c.x, c.y, c.z); uv.push(x * w, y, k); } }, up = (v, h, d = 0) => v.clone().addScaledVector(along, d).setY(v.y + h);
    quad([up(a, .05), up(b, .05), up(a, 5.4), up(b, 5.4)], 0); quad([up(a, .05, -1.6), up(b, .05, -1.6), up(a, .05, 1.6), up(b, .05, 1.6)], 1);
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setAttribute('at', new THREE.Float32BufferAttribute(uv, 3));
    this.m = new ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: { a: { value: 0 }, end: { value: 0 }, t: { value: 0 }, w: { value: w }, uNight: U.uNight }, vertexShader: 'attribute vec3 at; varying vec3 v; void main(){ v=at; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }',
      fragmentShader: `varying vec3 v; uniform float a,end,t,w,uNight;
        void main(){ float x=v.x, y=v.y, side=smoothstep(.35,.0,w-abs(x)), l;
          if(v.z>.5){ float d=abs(y-.5)*2.; l=(1.-d)*(1.-d)*1.5+smoothstep(.12,.0,d)*2.; }
          else { float ray=.55+.25*sin(x*2.3+t*1.7)+.2*sin(x*5.1-t*2.6), chk=mod(floor(x/.6)+floor(y*5.4/.6),2.); l=exp(-y*2.4)*ray*1.1+side*(1.-y*.7)*2.2+smoothstep(.035,.0,y)*2.+end*chk*step(y,.222)*1.5; }
          gl_FragColor=vec4(mix(vec3(1.,.27,.05),vec3(1.,.96,.88),end)*l*a*mix(2.6,1.3,uNight),1.); }` });
    this.o = new THREE.Mesh(g, this.m); this.o.renderOrder = 4; this.o.visible = false; scene.add(this.o);
  }
  // metres still to go to the line, seconds since you last crossed it, is this the last lap, clock, and whether you have finished
  update(left, since, last, t, done) { const u = this.m.uniforms, k = done ? Math.exp(-Math.max(0, since - 4) * .5) : Math.max(1 - THREE.MathUtils.smoothstep(left, 180, 520), since < 6 && left < 1e8 ? Math.exp(-since) : 0) * (left < 1e8); u.a.value = k; u.t.value = t; if (left < 600 || done) u.end.value = +last; this.o.visible = k > .01; }
}
