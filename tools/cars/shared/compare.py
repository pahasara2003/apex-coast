#!/usr/bin/env python3
# Run in your own folder: python3 ../shared/compare.py [view ...]   Lays car.blend over the blueprint views named in views.json. See shared/README.md.
import json, os, subprocess, sys
import cv2, numpy as np
here = os.path.dirname(os.path.abspath(__file__))
os.makedirs('out', exist_ok=True)
if not os.path.exists('out/mesh.npz') or os.path.getmtime('out/mesh.npz') < max(os.path.getmtime('car.blend'), os.path.getmtime('spec.json')):
    r = subprocess.run([f'{here}/bl', f'{here}/dump.py'], capture_output=True, text=True)
    if r.returncode: sys.exit((r.stdout + r.stderr)[-3000:])
Z = np.load('out/mesh.npz'); V, F, M, G, names = Z['v'], Z['f'], Z['m'], Z['g'], list(Z['names'])
S, views = json.load(open('spec.json')), json.load(open('views.json'))
body = V[np.unique(F[G == 0])]; lo, hi = body.min(0), body.max(0); allv = V.max(0) - V.min(0)
print(f"size with mirrors: length {allv[1]:.3f} (spec {S['length']}), width {allv[0]:.3f} (spec {S['width']} without mirrors), height {V[:,2].max():.3f} (spec {S['height']}); lowest point {V[:,2].min():.3f}")
COL = {'m_Paint': (60, 60, 200), 'm_Glass': (120, 80, 40), 'm_Lens': (230, 220, 190), 'm_Headlight': (255, 255, 255), 'm_Brakelight': (40, 40, 255), 'm_Metal': (190, 190, 190), 'm_Carbon': (60, 60, 60), 'm_Trim': (50, 50, 50), 'm_Black': (35, 35, 35), 'm_Accent': (40, 90, 140), 'm_Rim': (140, 140, 140), 'm_RimEdge': (200, 200, 200), 'm_Disc': (170, 170, 170), 'm_Tyre': (45, 45, 45), 'm_Tread': (30, 30, 30), 'm_Caliper': (30, 160, 230), 'm_Signal': (0, 140, 255), 'm_Plate': (230, 230, 230)}
col = np.array([COL.get(n, (200, 0, 200)) for n in names], float)
AX = {'x': 0, 'y': 1, 'z': 2}
def axis(s): return AX[s[1]], (1 if s[0] == '+' else -1)

for name in (sys.argv[1:] or views):
    q = views[name]; img = cv2.imread(q['image'], cv2.IMREAD_UNCHANGED)
    if img is None: print(name, 'cannot read', q['image']); continue
    if img.ndim == 2: img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    if img.shape[2] == 4: a = img[..., 3:] / 255.; img = (img[..., :3] * a + 255 * (1 - a)).astype(np.uint8)
    x0, y0, x1, y1 = q.get('box', [0, 0, img.shape[1], img.shape[0]]); img = img[y0:y1, x0:x1]
    (ri, rs), (ui, us) = axis(q['right']), axis(q['up'])
    p, pr, b, br = [np.array(q[k], float) for k in ('p', 'p_real', 'q', 'q_real')]; p -= (x0, y0); b -= (x0, y0)
    s = np.hypot(*(b - p)) / np.hypot(*(br - pr)); k = max(1., 1400 / img.shape[1]); img = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC); p *= k; s *= k; h, w = img.shape[:2]
    if rs * np.sign(br[0] - pr[0]) * np.sign(b[0] - p[0]) < 0: print(f'{name}: p, q and "right" disagree about left and right, check views.json')
    P = np.stack([p[0] + s * rs * (V[:, ri] - pr[0]), p[1] - s * us * (V[:, ui] - pr[1])], 1)
    # model: painter's algorithm, seen from the side of right x up
    di = 3 - ri - ui; e = np.eye(3); d = np.cross(e[ri] * rs, e[ui] * us)[di]; t = V[F]; order = np.argsort((t[:, :, di] * d).mean(1))
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12; face = n[:, di] * d > -.02
    li = np.zeros(3); li[ui], li[di], li[ri] = us * .7, d * .6, rs * .35; sh = .35 + .65 * np.clip(n @ li, 0, 1)
    pic, mine = np.full((h, w, 3), 255, np.uint8), np.zeros((h, w), np.uint8); I = np.round(P * 8).astype(np.int32)
    for j in order:
        tri = I[F[j]]; cv2.fillConvexPoly(mine, tri, 255, cv2.LINE_8, 3)
        if face[j]: cv2.fillConvexPoly(pic, tri, (col[M[j]] * sh[j]).tolist(), cv2.LINE_AA, 3)
    # blueprint: everything the paper colour cannot reach from outside, or the outline given by hand
    if 'outline' in q: ref = np.zeros((h, w), np.uint8); cv2.fillPoly(ref, [np.round((np.array(q['outline'], float) - (x0, y0)) * k).astype(np.int32)], 255)
    elif 'mask' in q: ref = cv2.resize(cv2.imread(q['mask'], 0)[y0:y1, x0:x1], (w, h)); ref = (ref > 127).astype(np.uint8) * 255
    else:
        edge = np.concatenate([img[0], img[-1], img[:, 0], img[:, -1]]); bg = np.median(edge, 0); line = (np.abs(img.astype(int) - bg).max(2) > q.get('threshold', 60)).astype(np.uint8) * 255
        c = int(q.get('close', 5) * k); el = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * c + 1, 2 * c + 1)); big = cv2.copyMakeBorder(cv2.dilate(line, el), 2, 2, 2, 2, cv2.BORDER_CONSTANT, value=0); fl = np.zeros((h + 6, w + 6), np.uint8); cv2.floodFill(big, fl, (0, 0), 128)
        ref = cv2.erode(((big != 128) * 255).astype(np.uint8)[2:-2, 2:-2], el); num, lab, st, _ = cv2.connectedComponentsWithStats(ref)
        if num > 1: ref = (lab == 1 + np.argmax(st[1:, 4])).astype(np.uint8) * 255                                                     # the largest piece is the car
    a, r = mine > 0, ref > 0; iou = (a & r).sum() / max(1, (a | r).sum()); ys, xs = np.where(r)
    if len(xs): print(f'{name}: overlap {iou:.3f}; blueprint measures {(xs.max() - xs.min()) / s:.3f} x {(ys.max() - ys.min()) / s:.3f} m, model {np.ptp(P[:, 0]) / s:.3f} x {np.ptp(P[:, 1]) / s:.3f} m')
    ink = (np.abs(img.astype(int) - np.median(np.concatenate([img[0], img[-1]]), 0)).max(2) > 70)[..., None]
    lay = np.where(ink, (pic * .15 + np.array([200, 90, 0]) * .85), pic).astype(np.uint8); cv2.drawContours(lay, cv2.findContours(mine, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], -1, (0, 200, 0), 2)
    diff = np.full((h, w, 3), 255, np.uint8); diff[a & r] = (225, 225, 225); diff[a & ~r] = (60, 60, 230); diff[~a & r] = (230, 130, 40); diff[ink[..., 0]] = (90, 90, 90)
    cv2.imwrite(f'out/cmp_{name}.png', np.vstack([lay, diff])); cv2.imwrite(f'out/mask_{name}.png', ref); cv2.imwrite(f'out/model_{name}.png', pic)
