# python3 tools/cars/collect.py : copies every built car and engine sound to assets/cars and writes cars.json in menu order
import json, os, shutil
here = os.path.dirname(os.path.abspath(__file__)); to = here + '/../../assets/cars'; old = {c['id']: c for c in json.load(open(f'{to}/cars.json'))}; L = []
for c in 'porsche ferrari lamborghini bugatti audi bmw concept'.split():
    f = [f'{here}/{c}/game/{c}{e}' for e in ('.json', '.glb', '_lo.glb')]
    if all(map(os.path.exists, f)): old[c] = {**old.get(c, {}), **json.load(open(f[0]))}; [shutil.copy(p, to) for p in f[1:]]
    s = f'{here}/{c}/game/{c}'
    if c in old and os.path.exists(s + '.sound.json'): old[c]['sound'] = json.load(open(s + '.sound.json')); shutil.copy(s + '.mp3', to)
    if c in old: L.append(old[c])
json.dump(L, open(f'{to}/cars.json', 'w'), separators=(',', ':')); print([c['id'] for c in L])
