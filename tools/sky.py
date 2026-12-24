# python3 sky.py <src dir> <out dir> : three HDRIs -> per time of day sky_*.jpg (dome) and env_*.hdr (reflections, sun removed), plus light.json (direction, energy, colours)
import sys, json, cv2, numpy as np
src, out = sys.argv[1:]
# file, azimuth to turn the light to, brightness, dome range, light energy (None = as measured), light elevation (None = as measured)
TIMES = {'day': ('kloofendal_28d_misty_puresky_4k', 36, .80, 3.0, [2.9, 2.75, 2.45], None),                  # haze scatters most of the sun: give some of it back as direct light
         'golden': ('belfast_sunset_puresky_4k', 118, .46, 3.0, [9.5, 4.9, 1.75], 8.5),                        # photographed as the sun touches the sea; lit as it was minutes earlier
         'night': ('qwantani_moon_noon_puresky_4k', 230, .085, .25, [.26, .36, .60], 48.0)}
omega = lambda h, w: (np.sin((np.arange(h) + .5) / h * np.pi) * np.pi / h * 2 * np.pi / w)[:, None]
info = {}
for name, (f, turn, gain, scale, E, elev) in TIMES.items():
    a = np.nan_to_num(cv2.imread(f'{src}/sky/{f}.hdr', -1)[..., ::-1].astype(np.float32)); h, w = a.shape[:2]
    y, x = np.unravel_index(cv2.GaussianBlur(a[:h // 2 + 20].mean(2), (15, 15), 0).argmax(), (h // 2 + 20, w)); el = np.pi / 2 - (y + .5) / h * np.pi
    x2 = int(((turn + 180) % 360) / 360 * w); a = np.roll(a, x2 - x, 1) * gain
    if name == 'golden': a = a * np.array([1.16, .97, .66], np.float32); m = a.mean(2, keepdims=True); a = np.maximum(m + (a - m) * 1.1, 0)                       # the photograph's violet cast, warmed
    e_ = np.pi / 2 - (np.arange(h) + .5) / h * np.pi; cap = {'day': 5, 'golden': 6, 'night': .12}[name]; b = np.minimum(a, cap)
    sky = (b[:h // 2] * omega(h, w)[:h // 2, :, None] * np.sin(e_[:h // 2])[:, None, None]).sum((0, 1)); hor = a[int(h * .455):int(h * .49)]
    cols = hor.mean(0); toward = np.arange(x2 - w // 14, x2 + w // 14) % w; sunside = np.minimum(cols[toward].mean(0), 3); away = cols[(np.arange(x2 + w // 4, x2 + 3 * w // 4)) % w].mean(0)
    s = np.clip(a[:int(h * .53)] / scale, 0, 1); s = np.where(s <= .0031308, s * 12.92, 1.055 * np.power(s, 1 / 2.4) - .055)
    cv2.imwrite(f'{out}/sky_{name}.jpg', (cv2.resize(s, (4096, int(h * .53) * 4096 // w), interpolation=cv2.INTER_AREA)[..., ::-1] * 255 + .5).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 90])
    b = cv2.resize(b, (512, 256), interpolation=cv2.INTER_AREA); e = np.linspace(90, -90, 256)[:, None, None]; E = np.array(E); elr = np.radians(elev or np.degrees(el))
    ground = np.array([.085, .10, .07]) * (sky + E * np.sin(elr)) / np.pi; b = np.where(e > 0, b, ground + (away * .6 - ground) * np.exp(e / 4)).astype(np.float32)      # dull forest floor below the horizon
    cv2.imwrite(f'{out}/env_{name}.hdr', b[..., ::-1])
    info[name] = {'elev': float(np.degrees(elr)), 'az': float((turn + 180) % 360), 'E': E.tolist(), 'sky': [float(v) for v in sky], 'fog': [float(v) for v in away], 'glow': [float(v) for v in sunside], 'skyScale': scale, 'skyV': int(h * .53) / h}
    print(name, 'photo elev %.1f' % np.degrees(el), 'sky irradiance', sky.round(3), 'away', away.round(3), 'glow', sunside.round(3))
json.dump(info, open(f'{out}/light.json', 'w'))
