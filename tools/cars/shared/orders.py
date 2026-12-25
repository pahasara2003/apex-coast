"""Measure an engine recording: revs over time, strength of every half order, noise floor.
How to call it: SOUND_TOOLS.md.  Self test: python3 orders.py --test"""
import argparse, json, os, subprocess, sys
import numpy as np
from scipy.ndimage import map_coordinates, uniform_filter1d, median_filter
from scipy.signal import savgol_filter

SR = 48000
HOP = 0.02                                   # s between rev readings
ORD = np.arange(1, 49) / 2                   # half orders 0.5 .. 24
HIGH = np.arange(1, 241) / 2                 # up to order 120, for engine.py
BANDS = 1000 * 2 ** (np.arange(-15, 13) / 3)  # third octaves 31 Hz .. 16 kHz


def load(path, start=0, end=None):
    cmd = ['ffmpeg', '-v', 'error', '-ss', str(start)] + (['-t', str(end - start)] if end else [])
    raw = subprocess.run(cmd + ['-i', path, '-vn', '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'],
                         check=True, stdout=subprocess.PIPE).stdout
    return np.frombuffer(raw, np.float32)


def track(x, cyl, lo, hi, at=(), comb=None):
    """rev reading every HOP seconds: comb score per candidate, best smooth path, then refined"""
    d = 4
    s = np.convolve(x, np.hanning(4 * d + 1) / (2 * d), 'same')[::d]
    fs, n, hop = SR // d, 2048, int(HOP * SR / d)
    t = np.arange(0, len(x) / SR, HOP)
    nf = 8192
    pad = np.pad(s, 2 * n)
    w = np.hanning(n)
    cand = np.exp(np.arange(np.log(lo), np.log(hi), 0.006))
    fire = cand / 60 * (comb or cyl / 2)
    score = np.zeros((len(t), len(cand)), np.float32)
    k = np.arange(1, 11)
    fk, fm = np.outer(fire, k), np.outer(fire, k - 0.5)
    hk = np.outer(cand / 60, ORD[:24])
    gk = hk + (cand / 60 / 4)[:, None]
    wk = 1 / np.sqrt(k)
    ok = (fk < 3000) * wk
    good = (hk < 3000) * (cand / 60 * 0.5 > 6)[:, None]     # half orders only where the long window splits them
    w2 = np.hanning(2 * n)
    slow = (fire < 70)[:, None]                             # teeth too close for the short window
    for i in range(len(t)):
        a = int(i * hop + 1.5 * n)
        both = []
        for b, win in ((a, w), (a - n // 2, w2)):
            m = np.log(np.abs(np.fft.rfft(pad[b:b + len(win)] * win, nf)) + 1e-7)
            both.append(np.maximum(m - uniform_filter1d(m, 300), -1))
        g = lambda f, m: np.interp(f * nf / fs, np.arange(len(m)), m)
        tooth = np.where(slow, g(fk, both[1]) - 0.3 * g(fm, both[1]), g(fk, both[0]) - 0.3 * g(fm, both[0]))
        score[i] = (tooth * ok).sum(1) / ok.sum(1) \
            + ((g(hk, both[1]) - g(gk, both[1])) * good).sum(1) / np.maximum(good.sum(1), 1)
    for ta, r in at:
        near = np.abs(t - ta) < 0.06
        score[np.ix_(near, np.abs(np.log(cand / r)) > 0.06)] = -50
    c = np.arange(len(cand))
    cost = np.minimum(np.abs(c[:, None] - c) * 0.05, 3)     # smooth, but a gear change may jump
    best, back = score[0], []
    for q in score[1:]:
        z = best[None] - cost
        b = z.argmax(1)
        back.append(b)
        best = z[c, b] + q
    p = [int(best.argmax())]
    for b in back[::-1]:
        p.append(int(b[p[-1]]))
    p = p[::-1]
    conf = score[np.arange(len(t)), p]
    rpm = cand[p]
    if len(rpm) > 9:
        rpm = savgol_filter(rpm, 9, 2)
    for span in (0.03, 0.015, 0.008):
        rpm = np.clip(refine(x, t, rpm, cyl, span), lo * 0.97, hi * 1.03)
    return t, rpm, conf


def phase(x, t, rpm):
    ts = np.arange(len(x)) / SR
    return np.cumsum(np.interp(ts, t, rpm)) / 60 / SR       # revolutions


def frame(x, ph, centre, revs, per_rev):
    """one stretch of sound, resampled to constant revs; None if it runs over the edge"""
    th = centre + (np.arange(int(revs * per_rev)) / per_rev - revs / 2)
    if th[0] < ph[0] or th[-1] > ph[-1]:
        return None
    a, b = np.searchsorted(ph, [th[0], th[-1]])
    a, b = max(a - 8, 0), min(b + 8, len(ph))
    pos = np.interp(th, ph[a:b], np.arange(b - a))
    return map_coordinates(x[a:b], [pos], order=3, mode='nearest')


def refine(x, t, rpm, cyl, span):
    ph = phase(x, t, rpm)
    at = np.interp(t, np.arange(len(x)) / SR, ph)
    s = np.linspace(-span, span, 41)
    ks = np.unique(np.r_[ORD[:24], np.arange(1, 9) * cyl / 2])
    ks = ks[ks < 60]
    wt = np.where(ks % (cyl / 2) == 0, 1.0, 0.25)
    look = ks[:, None] * (1 + s)
    fix = np.zeros(len(t))
    revs, per = 8, 128
    w = np.hanning(revs * per)
    x4 = np.convolve(x, np.hanning(9) / 4, 'same')
    for i in range(len(t)):
        y = frame(x4, ph, at[i], revs, per)
        if y is None:
            fix[i] = np.nan
            continue
        m = np.log(np.abs(np.fft.rfft(y * w, 8 * len(y))) + 1e-7)
        z = (np.interp(look * revs * 8, np.arange(len(m)), m) * wt[:, None]).sum(0)
        j = int(z.argmax())
        fix[i] = s[j]
        if 0 < j < 40:
            q = z[j - 1] - 2 * z[j] + z[j + 1]
            fix[i] += (s[1] - s[0]) * 0.5 * (z[j - 1] - z[j + 1]) / q if q < 0 else 0
    if np.isnan(fix).all():
        return rpm
    g = ~np.isnan(fix)
    fix = np.interp(t, t[g], fix[g])
    fix = uniform_filter1d(median_filter(fix, 9), 5)
    return rpm * (1 + fix)


def spectrum(x, ph, centre, rpm, revs=16):
    """power per bin (1/revs order wide) of one stretch, or None"""
    per = int(np.ceil(SR * 60 / rpm))
    y = frame(x, ph, centre, revs, per)
    if y is None:
        return None
    w = np.hanning(len(y))
    return 2 * np.abs(np.fft.rfft(y * w)) ** 2 / (len(y) * (w ** 2).sum())


def read(P, rpm, revs=16):
    """order strengths and noise from the mean power spectrum P"""
    h = revs // 2                                           # bins per half order
    n = (len(P) - h) // h
    gap = np.array([P[h * i + h // 2 - 1:h * i + h // 2 + 2].mean() for i in range(n)])   # between orders i and i+1
    gap_hz = (np.arange(n) + 0.5) * 0.5 * rpm / 60
    k = np.arange(1, min(len(HIGH), n - 1) + 1)
    floor = (gap[k - 1] + gap[k]) / 2 * 5
    top = np.array([P[h * i - 2:h * i + 3].sum() for i in k])
    tone = top - floor
    sure = tone > floor
    db = 10 * np.log10(np.maximum(tone, floor * 0.5) + 1e-14)
    dens = gap / (rpm / 60 / revs)                          # power per Hz
    noise = []
    for f in BANDS:
        g = np.linspace(f * 2 ** (-1 / 6), f * 2 ** (1 / 6), 24)
        inside = gap[(gap_hz >= g[0]) & (gap_hz <= g[-1])] / (rpm / 60 / revs)
        noise.append((inside.mean() if len(inside) > 2 else np.interp(g, gap_hz, dens).mean()) * (g[-1] - g[0]))
    f = np.arange(len(P)) * rpm / 60 / revs
    use = (f > 25) & (f < 16000)
    total = P[use].sum()
    return {'level': round(10 * np.log10(total + 1e-14), 1),
            'noise_share': round(float(min(1, np.interp(f[use], gap_hz, gap).sum() / total)), 3),
            'brightness': round(float((f * P)[use].sum() / total)),
            'db': db[:48].round(1).tolist(), 'sure': sure[:48].tolist(),
            'high': db.round(1).tolist(), 'high_sure': sure.tolist(),
            'noise': (10 * np.log10(np.array(noise) + 1e-14)).round(1).tolist()}


def inside(t, spans):
    return np.any([(t >= a) & (t <= b) for a, b in spans], axis=0) if spans else np.zeros(len(t), bool)


def split(t, rpm, on, off):
    """True where on throttle, True where off; lifting off = revs falling for 0.3 s or more"""
    if on or off:
        return inside(t, on), inside(t, off)
    slope = np.gradient(uniform_filter1d(np.log(rpm), 11), HOP)
    down = slope < -0.05
    out = down.copy()
    edge = np.flatnonzero(np.diff(np.r_[0, down.astype(int), 0]))
    for a, b in zip(edge[::2], edge[1::2]):
        if b - a < 0.3 / HOP:
            out[a:b] = False
    return ~down, out                                       # short dips (gear changes) belong to neither


def measure(x, t, rpm, mask, targets, conf=None):
    ph = phase(x, t, rpm)
    at = np.interp(t, np.arange(len(x)) / SR, ph)
    res = []
    for r in targets:
        idx = np.flatnonzero(mask & (np.abs(rpm / r - 1) < 0.05))
        # neighbouring readings overlap almost fully: a quarter of a stretch apart is enough
        step = max(1, int(16 * 60 / r / 4 / HOP))
        acc, m = 0, 0
        for i in idx[::step][:60]:
            P = spectrum(x, ph, at[i], r)
            if P is not None:
                acc, m = acc + P, m + 1
        if m:
            res.append({'rpm': int(r), 'seconds': round(len(idx) * HOP, 2), **read(acc / m, r)})
    return res


def picture(x, t, rpm, on, off, cyl, path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(13, 6))
    ax.specgram(x + 1e-9, NFFT=8192, Fs=SR, noverlap=6144, cmap='magma', vmin=-150, vmax=-40)
    f = rpm / 60 * cyl / 2
    for m, c in ((on, 'cyan'), (off, 'lime'), (~(on | off), 'white')):
        ax.plot(t, np.where(m, f, np.nan), color=c, lw=1)
        ax.plot(t, np.where(m, 2 * f, np.nan), color=c, lw=0.5, ls=':')
    ax.set(ylim=(0, min(2500, 4.5 * f.max())), xlabel='s', ylabel='Hz',
           title='line = firing frequency (cyan on, green off throttle), dots = twice that; it must lie on a bright line')
    fig.savefig(path, dpi=80, bbox_inches='tight')
    plt.close(fig)


def run(path, cyl, lo, hi, start=0, end=None, at=(), on=(), off=(), revs=None, out=None, comb=None):
    x = load(path, start, end)
    if len(x) < SR * 0.7:
        sys.exit('less than 0.7 s of sound in that part')
    at = [(a - start, r) for a, r in at]
    on, off = ([(a - start, b - start) for a, b in s] for s in (on, off))
    t, rpm, conf = track(x, cyl, lo, hi, at, comb)
    m_on, m_off = split(t, rpm, on, off)
    targets = revs or np.unique((np.geomspace(lo, hi, 9) / 50).round() * 50)
    res = {'file': os.path.abspath(path), 'say_on': [[a + start, b + start] for a, b in on], 'say_off': [[a + start, b + start] for a, b in off], 'cyl': cyl, 'orders': ORD.tolist(), 'bands': BANDS.round(1).tolist(),
           'track': [[round(a + start, 2), round(float(r)), round(float(c), 2)] for a, r, c in zip(t, rpm, conf)],
           'on': measure(x, t, rpm, m_on, targets), 'off': measure(x, t, rpm, m_off, targets)}
    if out:
        json.dump(res, open(out, 'w'))
        picture(x, t, rpm, m_on, m_off, cyl, out.rsplit('.', 1)[0] + '.png')
    return res


def show(r):
    tr = r['track']
    print('revs:', '  '.join(f'{a:.1f}s {b}' for a, b, _ in tr[::max(1, len(tr) // 16)]))
    print(f"confidence {np.median([c for *_, c in tr]):.2f} (under 0.5: do not trust the revs, look at the picture)")
    for side in ('on', 'off'):
        if not r[side]:
            print(f'\n{side} throttle: nothing found')
            continue
        print(f'\n{side} throttle, dB under the strongest order ("<" = lost in the noise)\norder ' +
              ''.join(f"{m['rpm']:>8}" for m in r[side]))
        for i, o in enumerate(ORD):
            print(f'{o:5.1f} ' + ''.join(f"{('' if m['sure'][i] else '<') + format(m['db'][i] - max(m['db']), '.1f'):>8}"
                                        for m in r[side]))
        for name in ('seconds', 'level', 'noise_share', 'brightness'):
            print(f'{name[:5]:5} ' + ''.join(f'{m[name]:>8}' for m in r[side]) + f'   {name}')
        print('noise floor, dBFS per third octave')
        for i, f in enumerate(BANDS):
            print(f'{f:5.0f} ' + ''.join(f"{m['noise'][i]:>8}" for m in r[side]))


def test(only=None):
    import tempfile
    from scipy.io import wavfile
    rng = np.random.default_rng(1)
    for cyl, lo, hi in ((8, 800, 8000), (10, 900, 8700), (6, 900, 9000)):
        if only and cyl != only:
            continue
        fire = cyl / 2
        T = np.arange(16 * SR) / SR
        true = np.interp(T, [0, 1.5, 9.5, 10, 14, 16], [lo * 1.2, lo * 1.2, hi * .93, hi * .93, lo * 1.6, lo * 1.6])
        ph = np.cumsum(true) / 60 / SR
        on_db = -14 - 0.7 * ORD - rng.uniform(4, 16, 48) * (ORD % fire != 0)
        off_db = on_db - 12 + rng.uniform(-4, 4, 48)
        lift = np.interp(T, [9.9, 10.1], [0, 1])
        x = np.zeros(len(T))
        for o, a, b in zip(ORD, on_db, off_db):
            amp = np.sqrt(2) * 10 ** ((a + (b - a) * lift) / 20)
            x += amp * np.sin(2 * np.pi * (o * ph + rng.random()))
        X = np.fft.rfft(rng.standard_normal(len(T)))
        f = np.maximum(np.fft.rfftfreq(len(T), 1 / SR), 20)
        nb = -46.0                                          # pink: the same in every third octave
        X *= np.sqrt(10 ** (nb / 10) / np.log(2 ** (1 / 3)) / f * SR / 2)
        x += np.fft.irfft(X, len(T))
        p = tempfile.mktemp('.wav', dir=os.environ.get('SCRATCH', '.'))
        wavfile.write(p, SR, (x / 4).astype(np.float32))    # /4 = -12.04 dB
        try:
            r = run(p, cyl, lo, hi)
        finally:
            os.remove(p)
        t, rpm = np.array(r['track'])[:, :2].T
        err = np.abs(rpm / np.interp(t, T, true) - 1)[20:-20]
        print(f'{cyl} cylinders: revs off by {np.median(err):.2%} median, {err.max():.2%} worst')
        if err.max() > .03: print(t[20:-20][err > .03][::10], rpm[20:-20][err > .03][::10])
        assert np.median(err) < 0.003 and err.max() < 0.03
        assert len(r['on']) >= 6 and len(r['off']) >= 4
        for side, want in (('on', on_db), ('off', off_db)):
            for m in r[side]:
                sure = np.array(m['sure'])
                e = np.abs(np.array(m['db']) + 12.04 - want)[sure]
                ne = np.abs(np.array(m['noise']) + 12.04 - nb)[3:]
                print(f"  {side:3} {m['rpm']:5}: orders off by {np.median(e):.2f} dB median, {e.max():.2f} worst"
                      f" ({sure.sum()} of 48 heard), noise {np.median(ne):.2f} median, {ne.max():.2f} worst")
                strong = np.argsort(want)[-12:]
                d = (np.array(m['db']) + 12.04 - want)[strong]
                assert np.abs(d).max() < (2 if m['seconds'] >= 0.4 else 4), ('strong orders', m['seconds'], ORD[strong], d.round(1))
                assert np.median(ne) < 1.5, 'noise'
    print('all good')


def span(s):
    a, b = s.split('-')
    return float(a), float(b)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('wav', nargs='?')
    p.add_argument('--cyl', type=int)
    p.add_argument('--rpm', type=float, nargs=2, metavar=('LOW', 'HIGH'))
    p.add_argument('--start', type=float, default=0)
    p.add_argument('--end', type=float)
    p.add_argument('--at', nargs='*', default=[], metavar='SECOND:RPM')
    p.add_argument('--on', nargs='*', default=[], metavar='FROM-TO')
    p.add_argument('--off', nargs='*', default=[], metavar='FROM-TO')
    p.add_argument('--comb', type=float, metavar='ORDER', help='lowest order that is strong with all its multiples; default cylinders / 2')
    p.add_argument('--revs', type=float, nargs='*')
    p.add_argument('--out', default='orders.json')
    p.add_argument('--test', action='store_true')
    a = p.parse_args()
    if a.test:
        sys.exit(test(a.cyl))
    if not (a.wav and a.cyl and a.rpm):
        p.error('wav, --cyl and --rpm are needed')
    show(run(a.wav, a.cyl, *a.rpm, a.start, a.end, [tuple(map(float, s.split(':'))) for s in a.at],
             [span(s) for s in a.on], [span(s) for s in a.off], a.revs, a.out, a.comb))
