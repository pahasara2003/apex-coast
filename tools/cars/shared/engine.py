"""Make the loops of one car, or compare them with a recording.  How to call it: SOUND_TOOLS.md
Self test: python3 engine.py --test"""
import argparse, json, os, subprocess, sys
import numpy as np
from scipy.signal import freqz
from orders import SR, HIGH, ORD, BANDS, HOP, load, phase, frame, spectrum, read, split, inside, span

EDGE = 0.2                                   # s of the same loop before its start and after its end


def check(e):
    n = e['cylinders']
    if 'fire' not in e:                      # from firing order, intervals and the cylinders on each pipe
        assert len(e['firing_order']) == len(e['intervals']) == n and sum(e['intervals']) == 720, \
            'engine.json: firing_order and intervals need one entry per cylinder, intervals add up to 720'
        e['fire'] = np.cumsum([0] + e['intervals'][:-1]).tolist()
        e['pipe'] = [next(i for i, p in enumerate(e['pipes']) if c in p) for c in e['firing_order']]
    for k in ('fire', 'pipe'):
        assert len(e[k]) == n, f'engine.json: "{k}" needs {n} entries, one per firing'
    assert all(0 <= a < 720 for a in e['fire']) and sorted(e['fire']) == list(e['fire']), \
        'engine.json: "fire" = crank angles of the firings, 0 to 720, rising'
    assert 0 < e['idle'] < e['limit']
    return e


def firing(e, seed=7):
    """complex sum of all firings per half order: what the crank and the pipes alone give"""
    rng = np.random.default_rng(seed)
    pipe, th = np.array(e['pipe']), np.radians(e['fire'])
    gain = np.where(pipe == pipe[0], 1.0, e.get('far_pipe', 0.75)) * (1 + rng.normal(0, 0.06, len(th)))
    late = pipe * 0.12 + rng.normal(0, 0.03, len(th))       # rad: the pipes are not equally long
    return (gain * np.exp(-1j * HIGH[:, None] * (th + late))).sum(1) / len(th)


def model(e, rpm, on):
    """no recording: a guess from the facts, in the same form as a row of orders.json"""
    up = np.clip((rpm - e['idle']) / (e['limit'] - e['idle']), 0, 1)

    def H(f):
        f = np.maximum(f, 1.0)
        top = (300 + 1300 * up) * (1 if on else 0.5)
        db = 20 * np.log10(f / np.hypot(f, 45)) - 10 * np.log10(1 + (f / (130 + 130 * up)) ** 2) * (1 - 0.25 * up) - 10 * np.log10(1 + (f / top) ** 2)
        for hz, width, more in e.get('formants', [[115, .35, 5], [240, .3, 4], [520, .3, 6], [1150, .35, 5], [2700, .4, 4]]):
            db += more * np.exp(-(np.log(f / hz) / width) ** 2)
        return db
    f = HIGH * rpm / 60
    db = 20 * np.log10(np.abs(firing(e)) + 1e-3) + H(f)
    level = -26 + 14 * np.log2(rpm / e['idle']) / np.log2(e['limit'] / e['idle']) - (0 if on else 9)
    db += level - 10 * np.log10((10 ** (db / 10)).sum())
    n = H(BANDS) * (0.9 - 0.3 * up) + 10 * np.log10(BANDS / 1000)        # third octaves widen with frequency
    n += level - (6 + 4 * min(1, 3 * up) - (0 if on else 2)) - 10 * np.log10((10 ** (n / 10)).sum())
    return {'rpm': rpm, 'level': level, 'high': db.tolist(), 'high_sure': [True] * len(db), 'noise': n.tolist()}


def between(rows, rpm):
    """the measured row at these revs; outside the measured range the nearest one, 6 dB quieter per halving"""
    rows = sorted(rows, key=lambda r: r['rpm'])
    r = [m['rpm'] for m in rows]
    x = float(np.clip(rpm, r[0], r[-1]))
    j = int(np.clip(np.searchsorted(r, x), 1, len(r) - 1)) if len(r) > 1 else 0
    a, b = rows[max(j - 1, 0)], rows[j]
    w = np.log(x / a['rpm']) / np.log(b['rpm'] / a['rpm']) if a is not b else 0
    n = min(len(a['high']), len(b['high']))
    mix = lambda k: (1 - w) * np.asarray(a[k], float) + w * np.asarray(b[k], float)
    a, b = ({**m, 'high': m['high'][:n]} for m in (a, b))
    sure = [np.array(m.get('high_sure', [True] * n)[:n]) for m in (a, b)]
    lift = 20 * np.log10(rpm / x)
    out = {'high': mix('high') + lift, 'noise': mix('noise') + lift, 'level': float(mix('level')) + lift,
           'sure': np.where(w < 0.5, *sure), 'measured': r[0] * 0.95 <= rpm <= r[-1] * 1.05}
    for k in ('brightness', 'noise_share'):
        if k in a and k in b:
            out[k] = float(mix(k))
    return out


def length(rpm, secs):
    """whole engine cycles; samples a multiple of 160, so it is whole at 44.1 kHz too"""
    cyc = max(2, round(secs * rpm / 120))
    n = round(cyc * 120 / rpm * SR / 160) * 160
    return cyc, n, cyc * 120 * SR / n


def rings(rng, n, points):
    """smooth random curve that closes on itself, about unit spread"""
    p = rng.standard_normal(points)
    x = np.arange(n) / n * points
    i, f = x.astype(int) % points, x % 1
    f = f * f * (3 - 2 * f)
    return (1 - f) * p[i] + f * p[(i + 1) % points]


def rate(loop, rpm):
    """read a loop like orders.py reads a recording"""
    x = np.tile(loop, 2 + int(16 * 60 / rpm * SR / len(loop)) + 1)
    ph = np.arange(len(x)) * rpm / 60 / SR
    turns = len(loop) * rpm / 60 / SR
    mid = (ph[-1] - turns) / 2
    return read(np.mean([spectrum(x, ph, mid + turns * k / 6, rpm) for k in range(6)], 0), rpm)


def build(e, want, rpm, secs, seed, on=True):
    """one loop pulled to the wanted orders and noise"""
    rng = np.random.default_rng(seed)
    cyc, n, rpm = length(rpm, secs)
    cyl = e['cylinders']
    k = np.arange(1, len(want['high']) + 1)
    k = k[k * rpm / 120 < 15000]
    aim = np.where(want['sure'], want['high'], want['high'] - 9)[:len(k)]
    # pipes smear the bangs: without this every firing is one needle and it buzzes. By order, so all loops share it
    smear = np.interp(np.log(k), np.linspace(0, np.log(240), 28), np.random.default_rng(3).normal(0, 1.8, 28))
    ang = np.angle(firing(e))[:len(k)] + smear
    turn = 2 * np.pi * cyc * np.arange(n) / n               # half the crank angle
    slow = np.clip((e['idle'] * 1.6 - rpm) / (e['idle'] * 0.6), 0, 1) * e.get('rough', 1)
    wob, amp = rings(rng, n, cyc * cyl), rings(rng, n, cyc * cyl)
    lope = rings(rng, n, max(2, cyc // 2))
    hiss = np.fft.rfft(rng.standard_normal(n))
    f = np.maximum(np.fft.rfftfreq(n, 1 / SR), 1)
    since = np.min([(np.degrees(turn) * 2 - a) % 720 for a in e['fire']], 0) / (720 / cyl)   # 0..1 since last firing
    depth = e.get('breath', 0.6) if on else 0.35
    breath = 1 - depth + depth * 2.2 * np.exp(-3 * since) * (1 + 0.35 * amp)
    breath /= np.sqrt((breath ** 2).mean())
    og, ng, shake = np.zeros(len(k)), np.zeros(len(BANDS)), 1.0
    for turnround in range(5):
        warp = shake * np.radians(0.35 + 1.2 * slow) * wob  # crank jitter
        wave = np.zeros(4097, complex)                      # one engine cycle as a table, read along the jittered crank
        wave[k] = 10 ** ((aim + og) / 20) * np.sqrt(2) / 2 * 8192 * np.exp(1j * ang)
        wave = np.fft.irfft(wave)
        z = np.interp((turn + warp) / (2 * np.pi) * 8192, np.arange(8192), wave, period=8192)
        z *= 1 + shake * ((0.06 + 0.12 * slow) * amp + 0.12 * slow * lope)
        dens = want['noise'] + ng - 10 * np.log10(BANDS * (2 ** (1 / 6) - 2 ** (-1 / 6)))
        shape = 10 ** (np.interp(np.log(f), np.log(BANDS), dens) / 20) * np.sqrt(SR / 2)
        s = np.fft.irfft(hiss * shape * (f > 35), n) * breath
        y = z + s
        if turnround == 4:
            break
        got = rate(y, rpm)
        m = min(len(k), len(got['high']))
        d = aim[:m] - np.array(got['high'])[:m]
        d[~np.array(want['sure'][:m])] = 0
        og[:m] = np.clip(og[:m] + 0.8 * np.clip(d, -8, 8), -20, 12)
        over = np.array(got['noise']) - want['noise']
        ng = np.clip(ng - 0.7 * np.clip(over, -8, 8), -20, 6)
        if np.median(over[6:]) > 1.5:                       # the jitter alone makes too much noise
            shake *= 0.7
    if e.get('whistle') and on:                             # turbo: dB under the engine, assumed
        fw = e.get('whistle_hz', [3000, 9000])
        c = np.interp(rpm, [e['idle'], e['limit']], fw)
        w = np.fft.irfft(hiss[::-1] * np.exp(-(np.log(f / c) / 0.012) ** 2), n)
        y = y + w / w.std() * 10 ** ((want['level'] + e['whistle']) / 20)
    return y, rpm


def cut(x, t, rpm, mask, target, secs):
    """one loop out of the recording: whole cycles at constant revs, tail faded into the head; None if it does not fit"""
    cyc, n, real = length(target, secs)
    ph = phase(x, t, rpm)
    fade = n // 6
    turns = cyc * 2 * (n + fade) / n
    best = None
    for c in np.flatnonzero(mask & (np.abs(rpm / target - 1) < 0.04)):
        half = turns * 60 / rpm[c] / 2 / HOP
        a, b = int(c - half), int(c + half) + 1
        if a < 0 or b >= len(t) or not mask[a:b].all():
            continue
        spread = np.ptp(rpm[a:b]) / target
        if spread < 0.2 and (best is None or spread < best[0]):
            best = spread, c
    if not best:
        return None
    y = frame(x, ph, np.interp(t[best[1]], np.arange(len(x)) / SR, ph), turns, (n + fade) / turns)
    if y is None:
        return None
    y = y[:n + fade]
    q = [np.sqrt((part ** 2).mean()) for part in np.array_split(y, 4)]
    trend = np.polyfit(np.arange(4) / 3, np.log(np.maximum(q, 1e-6)), 1)[0]
    y = y * np.exp(-trend * (np.linspace(0, 1, len(y)) - 0.5))
    w = np.linspace(0, 1, len(y) - n)
    out = y[:n].copy()
    head, tail = y[:len(w)], y[n:]
    like = np.clip((head * tail).mean() / np.sqrt((head ** 2).mean() * (tail ** 2).mean() + 1e-20), 0, 1)
    out[:len(w)] = (head * w + tail * (1 - w)) / np.sqrt(w ** 2 + (1 - w) ** 2 + 2 * like * w * (1 - w))
    return out, real


def lufs(y):
    """loudness of a steady loop (BS.1770 weighting; no gate needed)"""
    f = np.fft.rfftfreq(len(y), 1 / SR)
    h = freqz([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, 0.73248077421585], f, fs=SR)[1] \
        * freqz([1, -2, 1], [1, -1.99004745483398, 0.99007225036621], f, fs=SR)[1]
    p = np.abs(np.fft.rfft(y) * h) ** 2
    return -0.691 + 10 * np.log10(2 * p.sum() / len(y) ** 2 + 1e-14)


def quiet(y, rpm):
    """turn down what lies between the half orders: the recordings' wind and microphone noise is measured along with the engine and is heard as static"""
    f = np.fft.rfftfreq(len(y), 1 / SR)
    cyc = max(1, round(len(y) / SR * rpm / 120))            # a whole number of engine cycles, so the tones are every cyc-th line
    i = np.arange(len(f))
    away = np.abs(i - np.round(i / cyc) * cyc)
    keep = np.exp(-(np.maximum(away - 1, 0) / max(0.6, 0.06 * cyc)) ** 2)      # the lines beside a tone are its unevenness from cycle to cycle
    keep[i < cyc / 2] = 0
    low = 10 ** (np.interp(np.log(np.maximum(f, 1)), np.log([80, 300, 1500]), [-10, -16, -22]) / 20)
    z = np.fft.irfft(np.fft.rfft(y) * (low + (1 - low) * keep), len(y))
    return z * 10 ** (min(5, lufs(y) - lufs(z)) / 20)


def pop(rng, e):
    n = int(0.3 * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    at = 0.004
    for _ in range(rng.integers(1, 4)):                     # one bang or a short rattle
        s = np.maximum(t - at, 0)
        go = t >= at
        hz = rng.uniform(90, 150)
        y += go * rng.uniform(.5, 1) * (np.sin(2 * np.pi * hz * s) * np.exp(-s * 38)
             + 0.7 * np.sin(2 * np.pi * hz * 3.7 * s) * np.exp(-s * 60)
             + 0.9 * np.convolve(rng.standard_normal(n), np.ones(5) / 5, 'same') * np.exp(-s * rng.uniform(60, 120)))
        at += rng.uniform(.03, .07)
    y *= np.minimum(1, (0.3 - t) / 0.05)
    return y / np.abs(y).max()


def make(e, o, name, out, secs=1.2, use_cut=False):
    """o: a list of orders.json contents, or empty"""
    say = []
    on_at = np.geomspace(e['idle'], e['limit'], 7)
    off_at = np.geomspace(e['idle'] * 1.15, e['limit'] * 0.95, 4)
    rows = {s: [m for q in o for m in q[s] if m['seconds'] >= 0.1] for s in ('on', 'off')}
    src = []
    if use_cut:
        for q in o:
            tr = np.array(q['track'])
            a, b = tr[0, 0], tr[-1, 0] + HOP
            x = load(q['file'], a, b)
            t, rpm = tr[:, 0] - a, tr[:, 1]
            src.append((x, t, rpm, *split(t, rpm, *[[(p - a, r - a) for p, r in q.get(k, [])] for k in ('say_on', 'say_off')])))
    loops = {'on': [], 'off': []}
    for side, revs in (('on', on_at), ('off', off_at)):
        for i, r in enumerate(revs):
            got = None
            for x, t, rpm, m_on, m_off in src:
                got = got or cut(x, t, rpm, m_on if side == 'on' else m_off, r, secs)
            how = 'cut from the recording'
            if not got:
                if rows[side]:
                    want = between(rows[side], r)
                    how = 'built, orders measured' if want['measured'] else 'built, nearest measured revs'
                elif rows['on']:                            # nothing measured off throttle
                    want = between(rows['on'], r)
                    hz = HIGH[:len(want['high'])] * r / 60
                    want['high'] = want['high'] - 8 - 4 * np.log2(1 + hz / 500)
                    want['noise'] = want['noise'] - 6 - 3 * np.log2(1 + BANDS / 1000)
                    want['level'] -= 9
                    how = 'built, off throttle ASSUMED from on'
                else:
                    want = between([model(e, r, side == 'on')], r)
                    how = 'built, everything ASSUMED (no recording)'
                got = build(e, want, r, secs, 100 * (side == 'off') + i, side == 'on')
            loops[side].append((quiet(*got), got[1]))
            say.append(f'{side:3} {got[1]:6.0f} rpm  {how}')
    # equally loud cars; no loop more than 16 dB under the loudest, or the coder eats it
    on = loops['on']
    ref = min(on, key=lambda l: abs(l[1] - 0.7 * e['limit']))
    base = -20 - lufs(ref[0])
    loud = {s: [lufs(y) + base for y, _ in loops[s]] for s in loops}
    top = max(max(v) for v in loud.values())
    parts, at = [np.zeros(4800)], 4800
    info = {'idle': e['idle'], 'limit': e['limit'], 'on': [], 'off': [], 'pops': []}

    def add(y):
        nonlocal at
        parts.append(y)
        at += len(y)
    n_say = 0
    edge = int(EDGE * SR)
    for s in ('on', 'off'):
        for (y, r), l in zip(loops[s], loud[s]):
            y = y * 10 ** ((base + max(0, top - 16 - l)) / 20)
            say[n_say] += f'   {max(l, top - 16):6.1f} LUFS'
            peak = np.abs(y).max()
            if peak > 0.67:                                 # round off only what is above -6 dB
                y = np.where(np.abs(y) < 0.5, y, np.sign(y) * (0.5 + 0.17 * np.tanh((np.abs(y) - 0.5) / 0.17)))
                say[n_say] += f'   peaks rounded off by {20 * np.log10(peak / np.abs(y).max()):.1f} dB'
            n_say += 1
            z = np.take(y, np.arange(-edge, len(y) + edge), mode='wrap')
            ramp = np.minimum(1, np.arange(len(z)) / 480)
            info[s].append([round(r), round((at + edge) / SR, 5), round((at + edge + len(y)) / SR, 5)])
            add(z * ramp * ramp[::-1])
    rng = np.random.default_rng(5)
    for i in range(6 if e.get('crackle') else 0):
        info['pops'].append([round(at / SR, 5), round(at / SR + 0.3, 5)])
        add(pop(rng, e) * 0.67 * min(1, e['crackle']) * rng.uniform(.6, 1))
        add(np.zeros(2400))
    os.makedirs(out, exist_ok=True)
    mp3 = f'{out}/{name}.mp3'
    pcm = np.concatenate(parts + [np.zeros(4800)]).astype(np.float32)
    for kbit in (128, 112, 96):
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-ar', '44100',
                        '-map_metadata', '-1', '-c:a', 'libmp3lame', '-b:a', f'{kbit}k', mp3], input=pcm.tobytes(), check=True)
        if os.path.getsize(mp3) < 350e3:
            break
    json.dump(info, open(f'{out}/{name}.sound.json', 'w'))
    print('\n'.join(say))
    info['cut'] = sum('cut from' in s for s in say)
    print(f'{mp3}: {len(pcm) / SR:.1f} s, {os.path.getsize(mp3) / 1e3:.0f} kB, {kbit} kbit, peak {20 * np.log10(np.abs(pcm).max()):.1f} dB')
    return info


def loops_of(folder, name):
    info = json.load(open(f'{folder}/{name}.sound.json'))
    x = load(f'{folder}/{name}.mp3')
    return info, {s: [(x[round(a * SR):round(b * SR)], r) for r, a, b in info[s]] for s in ('on', 'off')}


def play(loops, rpm_at, off_at, secs):
    """what the game's player does with the loops: bend and fade"""
    ts = np.arange(int(secs * SR)) / SR
    rpm = rpm_at(ts)
    y = np.zeros(len(ts))
    off = np.clip(off_at(ts), 0, 1)
    for side, g in (('on', np.sqrt(1 - off)), ('off', np.sqrt(off))):
        L = loops[side]
        lr = np.log([r for _, r in L])
        pos = np.interp(np.log(rpm), lr, np.arange(len(L)))
        for i, (l, r) in enumerate(L):
            w = np.sqrt(np.clip(1 - np.abs(pos - i), 0, 1))
            if (w * g).any():
                p = np.cumsum(rpm / r) % len(l)
                y += w * g * np.interp(p, np.arange(len(l) + 1), np.r_[l, l[0]])
    return y


def compare(folder, name, o, png, quiet=False):
    info, loops = loops_of(folder, name)
    lines, worst = [], []
    for s in ('on', 'off'):
        rows = [m for q in o for m in q[s] if m['seconds'] >= 0.1]
        for l, r in loops[s] if rows else []:
            ref = between(rows, r)
            if not ref['measured']:
                lines.append(f'{s:3} {r:5} rpm: these revs are not in the recording')
                continue
            got = rate(l, r)
            n = min(48, len(got['high']))
            want, have = ref['high'][:n], np.array(got['high'][:n])
            k = np.argsort(np.where(ref['sure'][:n], want, -200))[-12:]
            d = have[k] - want[k]
            d -= np.median(d)                               # the recording's volume means nothing
            worst += list(np.abs(d))
            i = np.abs(d).argmax()
            lines.append(f'{s:3} {r:5} rpm: {(np.abs(d) <= 4).sum():2} of 12 strongest orders within 4 dB, mean {np.abs(d).mean():.1f},'
                         f' worst {d[i]:+.1f} at order {ORD[k[i]]:g}; brightness {got["brightness"]} Hz (real {ref["brightness"]:.0f}),'
                         f' noise share {got["noise_share"]:.2f} (real {ref["noise_share"]:.2f})')
    if worst:
        lines.append(f'all: {np.mean(np.array(worst) <= 4):.0%} of the strong orders within 4 dB, mean {np.mean(worst):.1f} dB')
    text = '\n'.join(lines)
    if not quiet:
        print(text)
    open(png.rsplit('.', 1)[0] + '.txt', 'w').write(text + '\n')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    q = max(o, key=lambda q: len(q['track']))
    tr = np.array(q['track'])
    tr = tr[tr[:, 0] < tr[0, 0] + 25]
    t0, secs = tr[0, 0], tr[-1, 0] - tr[0, 0]
    _, off = split(tr[:, 0], tr[:, 1], q.get('say_on', []), q.get('say_off', []))
    soft = np.convolve(off, np.ones(7) / 7, 'same')
    real = load(q['file'], t0, t0 + secs)
    ours = play(loops, lambda t: np.interp(t + t0, tr[:, 0], tr[:, 1]), lambda t: np.interp(t + t0, tr[:, 0], soft), secs)
    fig, ax = plt.subplots(2, 2, figsize=(16, 10), sharex=True)
    for c, (x, title) in enumerate(((real, 'recording'), (ours, 'our loops, played along the same revs'))):
        x = x / (x.std() + 1e-9) * 0.1
        for r, (n, top) in enumerate(((2048, 12000), (8192, 1500))):
            ax[r, c].specgram(x + 1e-9 * np.random.default_rng(0).standard_normal(len(x)), NFFT=n, Fs=SR, noverlap=n * 3 // 4,
                              cmap='magma', vmin=-110, vmax=-35)
            ax[r, c].set(ylim=(0, top), title=title, ylabel='Hz')
    fig.tight_layout()
    fig.savefig(png, dpi=70)
    plt.close(fig)
    return worst


def test():
    """an invented V10 whose orders are known: make a recording, measure, rebuild, compare"""
    import tempfile
    import orders
    from scipy.io import wavfile
    e = check({'cylinders': 10, 'idle': 1000, 'limit': 8500, 'fire': [0, 54, 144, 198, 288, 342, 432, 486, 576, 630],
               'pipe': [0, 1] * 5, 'crackle': 1})
    with tempfile.TemporaryDirectory(dir=os.environ.get('SCRATCH', '.')) as d:
        L = {s: [build(e, between([model(e, r, s == 'on')], r), r, 1.2, i + 50, s == 'on') for i, r in enumerate(np.geomspace(1000, 8500, 9))]
             for s in ('on', 'off')}
        x = play(L, lambda t: np.interp(t, [0, 1, 8, 8.5, 13], [1050, 1050, 8300, 8300, 1200]), lambda t: (t > 8.5) * 1.0, 13)
        wavfile.write(f'{d}/ref.wav', SR, x.astype(np.float32))
        o = orders.run(f'{d}/ref.wav', 10, 950, 8700, out=f'{d}/orders.json', comb=2.5)
        tr = np.array(o['track'])
        off = np.abs(tr[:, 1] / np.interp(tr[:, 0], [0, 1, 8, 8.5, 13], [1050, 1050, 8300, 8300, 1200]) - 1)[20:-20]
        print(f'revs off by {np.median(off):.2%} median, {off.max():.2%} worst')
        if off.max() > .03: print(tr[20:-20][off > .03][::12].tolist())
        assert off.max() < 0.03, 'revs'
        make(e, [o], 'x', d)
        worst = compare(d, 'x', [o], f'{d}/compare.png')
        assert np.mean(np.array(worst) <= 4) > 0.9, 'orders not met'
        info, loops = loops_of(d, 'x')
        for s in loops:
            for l, r in loops[s]:                           # click at the joint: a jump far above the usual step
                step = np.abs(np.diff(l))
                assert abs(l[0] - l[-1]) < 1.5 * step.max(), f'click in {s} {r}'
        ref = min(loops['on'], key=lambda l: abs(l[1] - 0.7 * 8500))
        assert abs(lufs(ref[0]) + 20) < 0.5, 'loudness'
        print('\nnow cut from the recording'); n = make(e, [o], 'y', d, 0.8, True)['cut']
        assert n >= 2, 'hardly anything could be cut'
        worst = compare(d, 'y', [o], f'{d}/compare.png')
        assert np.mean(np.array(worst) <= 4) > 0.85, 'cut loops'
    print('all good')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('car', nargs='?', help="the car's folder, e.g. . or ../audi")
    p.add_argument('--orders', nargs='*', help='orders.json files; default sound/orders.json if there')
    p.add_argument('--cut', action='store_true', help='loops from the recording itself where it covers the revs')
    p.add_argument('--secs', type=float, default=1.2)
    p.add_argument('--test', action='store_true')
    a = p.parse_args()
    if a.test:
        sys.exit(test())
    if not a.car:
        p.error("which car's folder?")
    car = os.path.abspath(a.car)
    e = check(json.load(open(f'{car}/sound/engine.json')))
    std = f'{car}/sound/orders.json'
    files = a.orders if a.orders is not None else [std] if os.path.exists(std) else []
    o = [json.load(open(f)) for f in files]
    name = os.path.basename(car)
    make(e, o, name, f'{car}/game', a.secs, a.cut)
    if o:
        compare(f'{car}/game', name, o, f'{car}/sound/compare.png')
