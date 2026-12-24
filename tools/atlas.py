# python3 atlas.py <tile dir> <out dir> : EXR tiles -> trees.webp (colour + coverage), trees_n.webp (surface direction, half size), trees.json
import os; os.environ['OPENCV_IO_ENABLE_OPENEXR'] = '1'
import sys, json, cv2, numpy as np
from PIL import Image
src, out = sys.argv[1:3]; names = sys.argv[3:] or ['fir_a', 'fir_b', 'sap_a', 'sap_b', 'fern', 'bush', 'grass']
def bleed(c, a):                                                          # push edge colours outwards so mip levels never pick up black
    acc, w = c * a, a[..., 0].copy()[..., None]
    for s in (3, 9, 31, 101):
        b, bw = cv2.blur(acc, (s, s)), cv2.blur(w[..., 0], (s, s))[..., None]; m = (w < .02) & (bw > 1e-4); acc = np.where(m, b / np.maximum(bw, 1e-4) * .99, acc); w = np.where(m, .99, w)
    return np.where(a > .05, c, acc / np.maximum(w, 1e-3))
C, Nn, meta, y = [], [], [], 0
for n in names:
    j = json.load(open(f'{src}/{n}.json')); rc, rn = [], []
    for k in range(8):
        t = cv2.imread(f'{src}/{n}_c{k}.exr', -1).astype(np.float32); a = np.clip(t[..., 3:], 0, 1); c = np.clip(bleed(t[..., 2::-1] / np.maximum(a, 1e-3), a), 0, 1); rc.append(np.dstack([c, a]))          # this Blender build reads the textures undecoded, so the values are already sRGB
        t = cv2.imread(f'{src}/{n}_n{k}.exr', -1).astype(np.float32); t[..., 0] = t[..., 3] - t[..., 0]; a = np.clip(t[..., 3:], 0, 1);          # Cycles' camera looks along +z: turn it to face the viewer
        rn.append(cv2.resize(np.clip(bleed(t[..., 2::-1] / np.maximum(a, 1e-3), a), 0, 1), None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA))
    al = np.max([t[..., 3] for t in rc], 0) > .12; reach = np.where(al, np.abs(np.arange(al.shape[1]) + .5 - al.shape[1] / 2), 0).max(1)[::-1] / (al.shape[1] / 2); b = [x.max() for x in np.array_split(reach, 5)]      # outline, bottom to top: less empty picture to draw
    hull = [round(float(min(1, max(b[max(0, i - 1)], b[min(4, i)]) + .02)), 3) for i in range(6)]
    C.append(np.hstack(rc)); Nn.append(np.hstack(rn)); meta.append({'name': n, 'y': y, 'hull': hull, **{k: round(v, 3) for k, v in j.items()}}); y += j['px']
    m = (np.hstack(rc)[..., 3] > .5); q = cv2.resize(np.hstack(rn), (m.shape[1], m.shape[0]))[m]; print(n, 'mean direction right/up/out', (q.mean(0) * 2 - 1).round(2), 'mean colour', np.hstack(rc)[m][:, :3].mean(0).round(2), 'cover %.2f' % m.mean())
c = (np.vstack(C) * 255 + .5).astype(np.uint8); Image.fromarray(c, 'RGBA').save(f'{out}/trees.webp', quality=84, alpha_quality=88, method=4, exact=True)
Image.fromarray((np.vstack(Nn) * 255 + .5).astype(np.uint8)).save(f'{out}/trees_n.webp', quality=82, method=4)
json.dump({'height': y, 'kinds': meta}, open(f'{out}/trees.json', 'w')); print(c.shape, *(f'{f} {os.path.getsize(f"{out}/{f}") // 1024} KB' for f in ('trees.webp', 'trees_n.webp')))
