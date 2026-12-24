// Post-processing (motion blur, bloom, film response), particles and skid marks.
import * as THREE from '../vendor/three.module.min.js';
import { U } from './light.js';
const { WebGLRenderTarget: RT, ShaderMaterial, Vector2, Matrix4 } = THREE;
const VS = 'varying vec2 v; void main(){ v=uv; gl_Position=vec4(position.xy,0.,1.); }';

const HDR = { format: THREE.RGBFormat, type: THREE.UnsignedInt101111Type, internalFormat: 'R11F_G11F_B10F' };   // half the bandwidth of RGBA16F, which is what laptops run out of
// Panels of frosted glass behind the interface: each bends and blurs the finished picture, so no CSS blur has to run over the canvas.
// Any element with data-glass gets one; its value is the corner radius in em, or "dial" and "force" for the two round instruments.
export class Glass {
  constructor(max = 10) {
    const g = this.g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, -1, 1, 0, 1, 1, 0]), 3)); g.setIndex([0, 1, 2, 2, 1, 3]); this.a = new THREE.InstancedBufferAttribute(new Float32Array(max * 4), 4); this.b = new THREE.InstancedBufferAttribute(new Float32Array(max * 4), 4); g.setAttribute('box', this.a); g.setAttribute('kind', this.b); g.instanceCount = 0;
    this.u = { t: { value: null }, R: { value: new Vector2(1, 1) }, px: { value: new Vector2 }, dial: { value: new THREE.Vector4 }, g: { value: new Vector2 }, on: { value: 0 } };
    const m = new THREE.Mesh(g, new ShaderMaterial({ uniforms: this.u, transparent: true, premultipliedAlpha: true, depthTest: false, depthWrite: false,
      vertexShader: 'attribute vec4 box,kind; varying vec2 p; varying vec4 k; varying vec2 h; uniform vec2 R; void main(){ k=kind; h=box.zw; p=position.xy*(h+k.y*1.6); gl_Position=vec4((box.xy+p)/R*2.-1.,0.,1.); }',
      fragmentShader: `varying vec2 p,h; varying vec4 k; uniform sampler2D t; uniform vec2 R,px,g; uniform vec4 dial; uniform float on;
        const float O=.7854,SW=4.7124; vec2 at(float a,float r){ return vec2(-sin(a),-cos(a))*r; }                      // angles run clockwise from the bottom
        float arc(float th,float a0,float a1,float r,float w){ float d=th>a0&&th<a1?abs(length(p)-r):min(length(p-at(a0,r)),length(p-at(a1,r))); return clamp(w-d+.5,0.,1.); }
        void main(){ float em=k.y; vec2 q=abs(p)-h+k.x; float sd=length(max(q,0.))+min(max(q.x,q.y),0.)-k.x,cov=clamp(.5-sd,0.,1.),sh=.26*exp(-max(sd,0.)/(em*.5))*smoothstep(em*1.6,0.,sd);
          if(cov<=0.){ gl_FragColor=vec4(0.,0.,0.,sh*k.w); return; }
          vec2 n=q.x>0.&&q.y>0.?normalize(q)*sign(p):q.x>q.y?vec2(sign(p.x),0.):vec2(0.,sign(p.y)); float d=-sd,b=clamp(1.-d/(em*.85),0.,1.); b*=b;
          vec2 uv=(gl_FragCoord.xy-n*b*em*2.2)/R; vec3 c=(texture2D(t,uv+px*vec2(.5,.5)).rgb+texture2D(t,uv+px*vec2(-.5,.5)).rgb+texture2D(t,uv+px*vec2(.5,-.5)).rgb+texture2D(t,uv-px*vec2(.5,.5)).rgb)*.25;
          float l=dot(c,vec3(.2126,.7152,.0722)); c=max(mix(vec3(l),c,1.4),0.)*mix(.62,.33,smoothstep(.05,.85,l))+vec3(.014,.018,.026)+.045*smoothstep(-h.y,h.y,p.y);
          float f=dot(n,normalize(vec2(-.5,1.)));  c+=smoothstep(em*.11,0.,d)*(.07+.40*max(f,0.)*max(f,0.)+.13*max(-f,0.));
          if(k.z>.5){ float r=h.x,s=length(p),th=mod(-atan(p.x,-p.y)+6.28319,6.28319),x=(th-O)/SW,w=r*.030;
            if(k.z<1.5){                                                                                         // revs outside, nitro inside, brake and throttle in the gap below
              float red=step(.885,x); vec3 rv=dial.x>.93?vec3(1.,.23,.16):vec3(1.); c=mix(c,mix(vec3(1.),vec3(1.,.23,.16),red),arc(th,O,O+SW,r*.90,w)*mix(.16,.55,red)); c=mix(c,rv,arc(th,O,O+max(.001,SW*dial.x),r*.90,w));
              float tk=abs(fract(x*9.+.5)-.5)/9.*SW*s; c=mix(c,vec3(1.),.55*clamp(em*.05-tk+.5,0.,1.)*step(-.002,x)*step(x,1.002)*step(r*.80,s)*step(s,r*.845));
              c=mix(c,vec3(1.),.12*arc(th,O,O+SW,r*.725,w)); c=mix(c,mix(vec3(.25,.66,1.),vec3(.82,.95,1.),on),arc(th,O,O+max(.001,SW*dial.w),r*.725,w)*step(.004,dial.w));
              float u=th>3.14159?th-6.28319:th; c=mix(c,vec3(1.),.16*(arc(u,.09,O-.14,r*.90,w)+arc(u,.14-O,-.09,r*.90,w))); c=mix(c,vec3(1.,.30,.24),arc(u,.09,.09+(O-.23)*dial.z,r*.90,w)*step(.02,dial.z)); c=mix(c,vec3(.24,.86,.47),arc(u,-.09-(O-.23)*dial.y,-.09,r*.90,w)*step(.02,dial.y));
            } else { float ln=min(abs(p.x),abs(p.y)); c=mix(c,vec3(1.),.16*(clamp(1.-ln,0.,1.)*step(s,r*.80)+clamp(1.-abs(s-r*.40),0.,1.)+clamp(1.-abs(s-r*.80),0.,1.))); c=mix(c,vec3(1.),clamp(r*.115-length(p-g*r*.40)+.5,0.,1.)); } }
          c+=(fract(52.98292*fract(dot(gl_FragCoord.xy,vec2(.06711,.00584))))-.5)/200.; float a=cov+(1.-cov)*sh; gl_FragColor=vec4(c*cov,a)*k.w; }` })); m.frustumCulled = false;
    this.scene = new THREE.Scene(); this.scene.add(m); this.max = max; this.el = [...document.querySelectorAll('[data-glass]')]; const o = new ResizeObserver(() => this.stale = true); for (const e of this.el) o.observe(e); new MutationObserver(() => this.stale = true).observe(document.body, { attributes: true, attributeFilter: ['hidden'], subtree: true }); this.stale = true;
  }
  layout(W, H) {                                                                                               // reads the page only after something changed size or was shown
    this.stale = false; const s = W / innerWidth; let n = 0; for (const e of this.el) { const r = e.getBoundingClientRect(); if (r.width < 4 || n === this.max) continue; const em = parseFloat(getComputedStyle(e).fontSize) * s, k = e.dataset.glass, round = k === 'dial' ? 1 : k === 'force' ? 2 : 0; this.a.setXYZW(n, (r.left + r.width / 2) * s, H - (r.top + r.height / 2) * s, r.width / 2 * s, r.height / 2 * s); this.b.setXYZW(n++, round ? r.width / 2 * s : Math.min(parseFloat(k) * em, r.height / 2 * s), em, round, 1); }
    this.g.instanceCount = n; this.a.needsUpdate = this.b.needsUpdate = true; this.u.R.value.set(W, H);
  }
}

export class Post {
  constructor(renderer, cars) {
    this.r = renderer; this.scene = new THREE.Scene(); this.cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1); this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2)); this.quad.frustumCulled = false; this.scene.add(this.quad);
    this.main = new RT(4, 4, { ...HDR, samples: 2 }); this.main.depthTexture = new THREE.DepthTexture(4, 4, THREE.UnsignedIntType); this.mips = Array.from({ length: 4 }, () => new RT(4, 4, { ...HDR, depthBuffer: false }));
    const mk = (fs, u, o) => new ShaderMaterial({ vertexShader: VS, fragmentShader: fs, uniforms: u, depthTest: false, depthWrite: false, ...o });
    this.down = mk(`varying vec2 v; uniform sampler2D t; uniform vec2 px; uniform float first; vec3 s(vec2 o){ return min(texture2D(t,v+o*px).rgb,vec3(40.)); }
      void main(){ vec3 c=(s(vec2(-1,-1))+s(vec2(1,-1))+s(vec2(-1,1))+s(vec2(1,1)))*.125+s(vec2(0))*.5; if(first>.5){ float l=max(c.r,max(c.g,c.b)); c*=smoothstep(.9,2.6,l)/(1.+l*.05); } gl_FragColor=vec4(c,1.); }`, { t: { value: null }, px: { value: new Vector2 }, first: { value: 0 } });
    this.upM = mk(`varying vec2 v; uniform sampler2D t; uniform vec2 px; void main(){ vec3 c=vec3(0.); for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++){ float w=(x==0?2.:1.)*(y==0?2.:1.); c+=texture2D(t,v+vec2(x,y)*px).rgb*w; } gl_FragColor=vec4(c/16.*.8,1.); }`, { t: { value: null }, px: { value: new Vector2 } }, { blending: THREE.AdditiveBlending, transparent: true });
    this.flat = new RT(4, 4, { depthBuffer: false, generateMipmaps: false });
    // Stretches the finished picture to the canvas, sharpening still areas by local contrast; alpha marks motion blur, whose sampling noise is smoothed instead.
    this.up = mk(`varying vec2 v; uniform sampler2D t; uniform vec2 px; void main(){ vec4 s=texture2D(t,v); vec3 c=s.rgb,a=texture2D(t,v+vec2(px.x,0.)).rgb,b=texture2D(t,v-vec2(px.x,0.)).rgb,d=texture2D(t,v+vec2(0.,px.y)).rgb,e=texture2D(t,v-vec2(0.,px.y)).rgb;
      vec3 lo=min(c,min(min(a,b),min(d,e))),hi=max(c,max(max(a,b),max(d,e))); vec3 w=-sqrt(clamp(min(lo,1.-hi)/max(hi,vec3(.004)),0.,1.))*.13; w=mix(w,vec3(.6),s.a); gl_FragColor=vec4(clamp((c+(a+b+d+e)*w)/(1.+4.*w),0.,1.),1.); }`, { t: { value: this.flat.texture }, px: { value: new Vector2 } });
    this.soft = Array.from({ length: 3 }, () => new RT(4, 4, { depthBuffer: false, generateMipmaps: false })); this.frost = mk(`varying vec2 v; uniform sampler2D t; uniform vec2 px; void main(){ vec3 c=vec3(0.); for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++) c+=texture2D(t,v+vec2(x,y)*px).rgb*(x==0?2.:1.)*(y==0?2.:1.); gl_FragColor=vec4(c/16.,1.); }`, { t: { value: null }, px: { value: new Vector2 } }); this.glass = null;
    this.prev = new Matrix4; this.vp = new Matrix4; this.n = cars; this.last = Array.from({ length: cars }, () => new Matrix4); const mats = () => ({ value: Array.from({ length: cars }, () => new Matrix4) });
    this.fin = mk(`varying vec2 v; uniform sampler2D t,b,z; uniform mat4 inv,prev,ci[${cars}],cm[${cars}]; uniform vec3 cc[${cars}]; uniform vec4 cg[${cars}]; uniform vec2 res; uniform float shut,uLI; uniform vec3 gain,eye,uLP,uLD;
      // Lighthouse beam b: light the mist scatters to the eye along sight line d, up to the first surface. A soft-edged cone from a virtual tip HB behind the lens, spreading SP per metre.
      const float SP=.034,HB=24.,LB=620.;
      float lit(vec3 p,float z){ float e=max(0.,1.-(dot(p,p)-z*z)/(z*z*SP*SP)),f=max(0.,1.-(z-HB)/LB); return e*e*f*f*HB*HB/(z*z)*exp((HB-z)/420.); }
      float shaft(vec3 d,float far,vec3 b){ vec3 o=eye-uLP+b*HB; float C=1./(1.+SP*SP),db=dot(d,b),ob=dot(o,b),a=db*db-C,h=db*ob-C*dot(d,o),q=h*h-a*(ob*ob-C*dot(o,o)); if(q<=0.) return 0.; q=sqrt(q); float s=(-h-q)/a,e=(-h+q)/a,t=min(s,e); e=max(s,e); s=t;
        if(a>0.){ if(db>0.){ s=e; e=far; } else { e=s; s=0.; } } float u=(HB-ob)/db,w=(HB+LB-ob)/db; s=max(max(s,0.),min(u,w)); e=min(min(e,far),max(u,w)); if(e<=s) return 0.;
        float sum=0.,k=(e-s)/14.; for(int i=0;i<14;i++){ t=s+(float(i)+.5)*k; vec3 p=o+d*t; sum+=lit(p,dot(p,b))*exp(-t/1100.); } return sum*k*(.75/pow(1.25+db,1.5)+.12); }                                       // the last factor: mist throws most light forwards, so a beam coming at you is the bright one
      float ld(float d){ return 2.*.25*9000./(9000.+.25-(d*2.-1.)*(9000.-.25)); }
      vec3 film(vec3 c){ c=mat3(.59719,.076,.0284,.35458,.90834,.13383,.04823,.01566,.83777)*c; c=(c*(c+.0245786)-.000090537)/(c*(.983729*c+.4329510)+.238081); return clamp(mat3(1.60475,-.10208,-.00327,-.53108,1.10813,-.07276,-.07367,-.00605,1.07602)*c,0.,1.); }
      void main(){ float d=texture2D(z,v).r; vec4 w=inv*vec4(v*2.-1.,d*2.-1.,1.); vec3 p=w.xyz/w.w; vec3 q=p;
        if(d<1.) for(int i=0;i<${cars};i++){ vec3 e=p-cc[i]; if(dot(e,e)<7.5){ vec3 l=(ci[i]*vec4(p,1.)).xyz; vec2 k=(l.xz+vec2(.98,1.244))/vec2(1.96,2.8); vec4 g=cg[i]; if(abs(l.x)<1.16&&l.y>mix(mix(g.w,g.z,k.x),mix(g.y,g.x,k.x),k.y)+.06&&l.y<1.2&&abs(l.z)<2.45) q=(cm[i]*vec4(p,1.)).xyz; } }
        vec4 o=prev*vec4(q,1.); vec2 vel=o.w>0.?(v-(o.xy/o.w*.5+.5))*shut:vec2(0.); float m=length(vel*vec2(res.x/res.y,1.)); vel*=min(1.,.038/max(m,1e-5));
        float n=fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715)))), D=ld(d); vec3 c=texture2D(t,v).rgb; float W=1.;
        if(m*res.y>1.2) for(int i=0;i<8;i++){ vec2 u=v+vel*((float(i)+n)/8.-.5); float k=step(D*.82-.4,ld(texture2D(z,u).r)); c+=texture2D(t,u).rgb*k; W+=k; } c/=W;
        if(uLI>0.){ vec3 e=p-eye; float far=length(e),t,h; e/=far; if(d<1.){ vec3 l=p-uLP; t=dot(l,uLD); if(abs(t)>4.){ vec3 a=l+uLD*HB*sign(t); c*=1.+uLI*min(9.,70.*lit(a,abs(t)+HB))*vec3(1.,.70,.30); } }
          t=dot(uLP-eye,e); h=max(.5,length(uLP-eye-e*t)); c+=uLI*vec3(1.,.64,.20)*(.065*(shaft(e,far,uLD)+shaft(e,far,-uLD))+.006*(atan((far-t)/h)+atan(t/h))/h); }
        vec2 r=v-.5; float e=dot(r,r); c+=texture2D(b,v).rgb*.085; c*=1.-e*.62; c=film(c*gain); float g=dot(c,vec3(.2126,.7152,.0722)); c=mix(vec3(g),c,1.2); c=mix(c,c*c*(3.-2.*c),.16);
        c=mix(12.92*c,1.055*pow(max(c,vec3(.0031308)),vec3(1./2.4))-.055,step(.0031308,c)); gl_FragColor=vec4(c+(n-.5)/255.,smoothstep(1.,5.,m*res.y)); }`,
      { t: { value: this.main.texture }, b: { value: this.mips[0].texture }, z: { value: this.main.depthTexture }, inv: { value: new Matrix4 }, prev: { value: this.prev }, ci: mats(), cm: mats(), cc: { value: Array.from({ length: cars }, () => new THREE.Vector3) }, cg: { value: Array.from({ length: cars }, () => new THREE.Vector4) }, res: { value: new Vector2 }, shut: { value: 0 }, eye: { value: new THREE.Vector3 }, uLP: U.uLP, uLD: U.uLD, uLI: U.uLI, gain: { value: new THREE.Vector3(1.3, 1.34, 1.44) } });
  }
  gain(v) { this.fin.uniforms.gain.value.copy(v); }
  size(w, h) { U.uPx.value = h; this.main.setSize(w, h); this.flat.setSize(w, h); this.up.uniforms.px.value.set(1 / w, 1 / h); this.mips.forEach((m, i) => m.setSize(Math.max(2, w >> i + 2), Math.max(2, h >> i + 2))); this.fin.uniforms.res.value.set(w, h); this.soft.forEach((m, i) => m.setSize(Math.max(2, w >> (i ? 3 : 2)), Math.max(2, h >> (i ? 3 : 2)))); if (this.glass) this.glass.stale = true; }
  pass(m, target, clear = true) { this.quad.material = m; this.r.setRenderTarget(target); this.r.autoClear = clear; this.r.render(this.scene, this.cam); this.r.autoClear = true; }
  render(scene, cam, roots, dt, blur) {
    const { r, mips, down, upM, fin } = this, u = fin.uniforms; r.setRenderTarget(this.main); r.render(scene, cam);
    let src = this.main; down.uniforms.first.value = 1; for (const m of mips) { down.uniforms.t.value = src.texture; down.uniforms.px.value.set(1 / src.width, 1 / src.height); this.pass(down, m); down.uniforms.first.value = 0; src = m; }
    for (let i = mips.length - 1; i > 0; i--) { upM.uniforms.t.value = mips[i].texture; upM.uniforms.px.value.set(1 / mips[i].width, 1 / mips[i].height); this.pass(upM, mips[i - 1], false); }
    this.vp.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse); u.inv.value.copy(this.vp).invert(); u.prev.value = this.prev; u.eye.value.setFromMatrixPosition(cam.matrixWorld);
    roots.forEach((o, i) => { u.ci.value[i].copy(o.matrixWorld).invert(); u.cm.value[i].multiplyMatrices(this.last[i], u.ci.value[i]); u.cc.value[i].setFromMatrixPosition(o.matrixWorld);
      const e = u.ci.value[i].elements; u.cg.value[i].fromArray(o.userData.wheels.map(w => e[1] * w.x + e[5] * w.h + e[9] * w.z + e[13])); });                                                    // road height under each wheel, seen from the car: what lies below is ground, not car
    u.shut.value = blur ? Math.min(1, .55 / 60 / Math.max(dt, .004)) : 0; this.pass(fin, this.flat); this.pass(this.up, null);
    const G = this.glass; if (G) { const C = r.domElement; if (G.stale) G.layout(C.width, C.height); if (G.g.instanceCount) { let s = this.flat; this.soft.forEach((m, i) => { const f = this.frost.uniforms; f.t.value = s.texture; f.px.value.set((i ? 1.5 : 2) / s.width, (i ? 1.5 : 2) / s.height); this.pass(this.frost, m); s = m; }); G.u.t.value = s.texture; G.u.px.value.set(1 / s.width, 1 / s.height); r.setRenderTarget(null); r.autoClear = false; r.render(G.scene, this.cam); r.autoClear = true; } }
    this.prev.copy(this.vp); roots.forEach((o, i) => this.last[i].copy(o.matrixWorld));
  }
}

const puff = () => { const c = Object.assign(document.createElement('canvas'), { width: 128, height: 128 }), g = c.getContext('2d'); for (let i = 0; i < 46; i++) { const a = i * 2.4, r = 34 * Math.sqrt(i / 46), x = 64 + Math.cos(a) * r, y = 64 + Math.sin(a) * r, s = 14 + (i * 37 % 13), k = g.createRadialGradient(x, y, 0, x, y, s); k.addColorStop(0, `rgba(255,255,255,${.10 + (i * 17 % 10) / 100})`); k.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = k; g.fillRect(0, 0, 128, 128); } return new THREE.CanvasTexture(c); };
export class Smoke {
  constructor(scene, n = 700) {
    this.n = n; this.i = 0; this.d = new Float32Array(n * 6); this.life = new Float32Array(n); this.max = new Float32Array(n).fill(1); this.vel = new Float32Array(n * 3); this.base = new Float32Array(n * 2);
    const g = this.g = new THREE.BufferGeometry(); this.pos = new THREE.BufferAttribute(new Float32Array(n * 3), 3); this.col = new THREE.BufferAttribute(new Float32Array(n * 4), 4); this.sz = new THREE.BufferAttribute(new Float32Array(n * 2), 2); g.setAttribute('position', this.pos); g.setAttribute('col', this.col); g.setAttribute('sz', this.sz);
    const m = this.m = new ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { t: { value: puff() }, h: { value: 900 } }, vertexShader: 'attribute vec4 col; attribute vec2 sz; varying vec4 c; varying float r; uniform float h; void main(){ c=col; r=sz.y; vec4 p=modelViewMatrix*vec4(position,1.); gl_Position=projectionMatrix*p; c.a*=smoothstep(.8,3.,-p.z); gl_PointSize=min(900.,sz.x*h/max(.5,-p.z)); }', fragmentShader: 'varying vec4 c; varying float r; uniform sampler2D t; void main(){ vec2 p=gl_PointCoord-.5; p=mat2(cos(r),-sin(r),sin(r),cos(r))*p*1.3+.5; float a=texture2D(t,p).a; vec2 q=abs(p-.5); if(max(q.x,q.y)>.5) discard; gl_FragColor=vec4(c.rgb*(.75+.4*a),a*c.a); }' });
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
