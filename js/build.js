// Small mesh builder: boxes and quads with texture coordinates in real metres.
import * as THREE from '../vendor/three.module.min.js';
const { BufferGeometry, Float32BufferAttribute: F32 } = THREE;
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];

export class Bin {
  constructor(more = 0, col = [1, 1, 1]) { this.more = more; this.col = col; this.p = []; this.n = []; this.u = []; this.c = []; this.e = []; this.ix = []; }
  // Corners in order round the face; `in` is any point behind it, so the winding never has to be thought about. o: uv (list or metres scale), col, ext
  face(pts, back, o = {}) {
    let n = cross(sub(pts[1], pts[0]), sub(pts[2], pts[0])); const l = Math.hypot(...n) || 1; n = n.map(x => x / l); const flip = dot(n, sub(pts[0], back)) < 0; if (flip) n = n.map(x => -x);
    const k = this.p.length / 3, a = sub(pts[1], pts[0]), W = Math.hypot(...a) || 1, ax = a.map(x => x / W), m = o.m || 1, [u0, v0] = o.off || [0, 0], col = o.col || this.col;
    pts.forEach((q, i) => { this.p.push(...q); this.n.push(...n); const r = sub(q, pts[0]), x = dot(r, ax), y = Math.sqrt(Math.max(0, dot(r, r) - x * x)); this.u.push(...(o.uv ? o.uv[i] : [(u0 + x) / m, (v0 + y) / m])); this.c.push(...(Array.isArray(col[0]) ? col[i] : col)); if (this.more) this.e.push(...o.ext); });
    for (let i = 1; i < pts.length - 1; i++) flip ? this.ix.push(k, k + i + 1, k + i) : this.ix.push(k, k + i, k + i + 1);
  }
  // f turns local [x, y, z] into world [x, y, z]
  box(f, x0, x1, y0, y1, z0, z1, o = {}) {
    const c = f((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), q = (...a) => this.face(a.map(v => f(...v)), c, o), skip = o.skip || '';
    q([x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0]); q([x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]); q([x0, y0, z0], [x0, y0, z1], [x0, y1, z1], [x0, y1, z0]); q([x1, y0, z0], [x1, y0, z1], [x1, y1, z1], [x1, y1, z0]);
    if (!skip.includes('t')) q([x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]); if (!skip.includes('b')) q([x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1]);
  }
  geometry(extName) { const g = new BufferGeometry(); g.setAttribute('position', new F32(this.p, 3)); g.setAttribute('normal', new F32(this.n, 3)); g.setAttribute('uv', new F32(this.u, 2)); g.setAttribute('color', new F32(this.c, 3)); if (this.more) g.setAttribute(extName, new F32(this.e, this.more)); g.setIndex(this.ix); return g; }
}
