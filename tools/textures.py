# python3 textures.py <src dir> <out dir> : scans -> game textures; paints the road; synthesises a tileable sea
import sys, cv2, numpy as np
src, out = sys.argv[1:]; rng = np.random.default_rng(5)
rd = lambda n: cv2.imread(f'{src}/tex/{n}.jpg').astype(np.float32) / 255
def save(n, a, q=86): cv2.imwrite(f'{out}/{n}.webp', (np.clip(a, 0, 1) * 255 + .5).astype(np.uint8), [cv2.IMWRITE_WEBP_QUALITY, q])
fit = lambda a, s: cv2.resize(a, (s, s), interpolation=cv2.INTER_AREA)
def pnoise(h, w, cy, cx):                                   # tileable smooth noise 0..1
    g = rng.random((cy, cx)).astype(np.float32); g = np.pad(g, 3, mode='wrap'); s = cv2.resize(g, (w * (cx + 6) // cx, h * (cy + 6) // cy), interpolation=cv2.INTER_CUBIC)
    y, x = 3 * h // cy, 3 * w // cx; return np.clip(s[y:y + h, x:x + w], 0, 1)
def grade(a, sat, gain, tint=(1, 1, 1)): g = a.mean(2, keepdims=True); return np.clip((g + (a - g) * sat) * gain * np.array(tint[::-1], np.float32), 0, 1)
# ground: damp forest floor, pasture, lichen-covered rock
save('floor', grade(fit(rd('forest_leaves_02_diff'), 1024), .62, .74, (.92, 1.04, .86))); save('grass', grade(fit(rd('rocky_terrain_02_diff'), 1024), .72, 1.12, (1.06, 1, 1.02)))
save('rock', grade(fit(rd('mossy_rock_diff'), 1024), .62, .86)); save('rock_n', fit(rd('mossy_rock_nor'), 512)); save('floor_n', fit(rd('forest_leaves_02_nor'), 512)); save('asphalt_n', fit(rd('clean_asphalt_nor'), 512))
a = fit(rd('concrete_layers_02_diff'), 1024); save('concrete', a / a.mean() * .47); save('concrete_n', fit(rd('concrete_layers_02_nor'), 512))
flat = lambda a, s: a / cv2.GaussianBlur(np.pad(a, 128, mode='wrap'), (0, 0), s)[128:-128, 128:-128]
# road: red = stone grain, green = how worn and pale, blue = large soft blotches
g1, g2 = flat(fit(rd('asphalt_04_diff'), 1024).mean(2), 60), flat(fit(rd('asphalt_01_diff'), 1024).mean(2), 60); m = pnoise(1024, 1024, 4, 4) * .55 + pnoise(1024, 1024, 12, 12) * .3 + pnoise(1024, 1024, 40, 40) * .15
save('road', np.dstack([m, np.clip(fit(rd('asphalt_04_diff'), 1024).mean(2) * 1.05 - .1, 0, 1), np.clip(((g1 - 1) * 1.25 + (g2 - 1) * .9) + .5, 0, 1)]), 90)
# noise: four unrelated tileable scales, used everywhere to break up repeats
N = lambda c, s: (lambda a: np.clip((a - a.mean()) / a.std() * .19 + .5, 0, 1))(pnoise(512, 512, c, c) * .55 + pnoise(512, 512, c * s, c * s) * .3 + pnoise(512, 512, c * s * 3, c * s * 3) * .15)
save('noise', np.dstack([N(16, 3), N(5, 3), N(3, 3)]), 92)
# walls and roofs, stacked: neutral brightness, colour comes from the paint
strip = []
for n, sat in (('planks_brown_10', .35), ('weathered_planks', .3), ('wood_planks_grey', .4), ('roof_slates_02', .55), ('corrugated_iron_02', .3), ('rustic_stone_wall_02', .55), ('white_rough_plaster', .5), ('concrete_layers_02', 1), ('painted_metal_shutter', 1)):
    a = fit(rd(n + '_diff'), 512); g = a.mean(2, keepdims=True); a = (g + (a - g) * sat) / a.mean() * .5; strip.append(np.clip(.5 + (a - .5) * (.55 if n == 'white_rough_plaster' else 1), 0, 1))
save('walls', np.vstack(strip), 84)

for n in ('rock_face_01', 'boulder_01', 'namaqualand_cliff_02'):
    for m, s in (('diff', 1024), ('nor_gl', 512)): save(f'{n}_{m[:3]}', fit(cv2.imread(f'{src}/mod/{n}/textures/{n}_{m}_1k.jpg').astype(np.float32) / 255, s), 82)

# Sea: Phillips spectrum -> height -> normal map, tiles perfectly
N = 512; k = np.fft.fftfreq(N, 1 / N) * 2 * np.pi / 40; KX, KY = np.meshgrid(k, k); K = np.hypot(KX, KY); K[0, 0] = 1e-6
Lw = 7.5 ** 2 / 9.81; P = np.exp(-1 / (K * Lw) ** 2) / K ** 4 * (.25 + .75 * ((KX * .8 + KY * .6) / K) ** 2) * np.exp(-(K * .05) ** 2); P[0, 0] = 0
hgt = np.fft.ifft2(np.sqrt(P) * (rng.normal(size=(N, N)) + 1j * rng.normal(size=(N, N)))).real; hgt /= hgt.std()
gx, gy = (np.roll(hgt, -1, 1) - np.roll(hgt, 1, 1)), (np.roll(hgt, -1, 0) - np.roll(hgt, 1, 0)); s = .30 / np.sqrt((gx ** 2 + gy ** 2).mean())
n = np.dstack([-gx * s, -gy * s, np.ones_like(gx)]); n /= np.linalg.norm(n, axis=2, keepdims=True); save('water_n', (n * .5 + .5)[..., ::-1], 92)
cv2.imwrite(f'{out}/car_ao.webp', cv2.resize(cv2.imread(f'{src}/carimg/Image_2.png', 0), (1024, 1024), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_WEBP_QUALITY, 85])
