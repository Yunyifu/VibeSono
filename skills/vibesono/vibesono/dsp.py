"""Oscillators, envelopes, filters and effects in numpy/scipy.

No plugins: reverb is convolution with a generated impulse response, dynamics run at a
control rate, and the limiter looks ahead so it never lets a sample past the ceiling.
All randomness takes an explicit seed, so renders are bit-for-bit repeatable.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from scipy import signal
from scipy.ndimage import minimum_filter1d, uniform_filter1d

from .audio import SR, as_stereo, db, n_of


# ---------------------------------------------------------------- oscillators
def _freq_array(freq, n: int) -> np.ndarray:
    f = np.asarray(freq, dtype=np.float64)
    if f.ndim == 0:
        return np.full(n, float(f))
    return f[:n] if len(f) >= n else np.pad(f, (0, n - len(f)), mode="edge")


def phase(freq, sec: float, phase0: float = 0.0):
    """Running phase in cycles for a constant or per-sample frequency; returns (phase, freq)."""
    n = n_of(sec)
    f = _freq_array(freq, n)
    ph = phase0 + np.concatenate([[0.0], np.cumsum(f[:-1])]) / SR if n else np.zeros(0)
    return ph, f


def sine(freq, sec: float, phase0: float = 0.0) -> np.ndarray:
    ph, _ = phase(freq, sec, phase0)
    return np.sin(2 * np.pi * ph).astype(np.float32)


def _blep(t: np.ndarray, dt: np.ndarray) -> np.ndarray:
    out = np.zeros_like(t)
    m = t < dt
    x = t[m] / dt[m]
    out[m] = x + x - x * x - 1.0
    m = t > 1.0 - dt
    x = (t[m] - 1.0) / dt[m]
    out[m] = x * x + x + x + 1.0
    return out


def saw(freq, sec: float, phase0: float = 0.0) -> np.ndarray:
    """Band-limited (PolyBLEP) sawtooth, -1..1."""
    ph, f = phase(freq, sec, phase0)
    t = ph % 1.0
    dt = np.clip(f / SR, 1e-6, 0.5)
    return (2.0 * t - 1.0 - _blep(t, dt)).astype(np.float32)


def square(freq, sec: float, width: float = 0.5, phase0: float = 0.0) -> np.ndarray:
    """Band-limited pulse wave (difference of two PolyBLEP saws), DC-free."""
    ph, f = phase(freq, sec, phase0)
    dt = np.clip(f / SR, 1e-6, 0.5)
    t1, t2 = ph % 1.0, (ph + width) % 1.0
    s1 = 2.0 * t1 - 1.0 - _blep(t1, dt)
    s2 = 2.0 * t2 - 1.0 - _blep(t2, dt)
    return ((s1 - s2) * 0.5).astype(np.float32)


def triangle(freq, sec: float, phase0: float = 0.0) -> np.ndarray:
    ph, _ = phase(freq, sec, phase0)
    return (4.0 * np.abs((ph % 1.0) - 0.5) - 1.0).astype(np.float32)


def noise(sec: float, seed: int = 0, color: str = "white") -> np.ndarray:
    """White, pink (1/f) or brown (1/f^2) noise with RMS 0.3."""
    n = n_of(sec)
    w = np.random.default_rng(seed).standard_normal(n)
    if color in ("pink", "brown") and n > 16:
        spec = np.fft.rfft(w)
        f = np.fft.rfftfreq(n, 1 / SR)
        f[0] = f[1]
        spec /= np.sqrt(f) if color == "pink" else f
        spec[0] = 0
        w = np.fft.irfft(spec, n)
    rms = float(np.sqrt(np.mean(w ** 2))) if n else 1.0
    return (w * (0.3 / max(rms, 1e-12))).astype(np.float32)


# ---------------------------------------------------------------- envelopes
def env_exp(sec: float, decay: float, attack: float = 0.002, hold: float = 0.0) -> np.ndarray:
    """Linear attack, optional hold, exponential decay (time constant `decay`)."""
    t = np.arange(n_of(sec)) / SR
    a = np.minimum(t / attack, 1.0) if attack > 0 else 1.0
    d = np.exp(-np.maximum(t - attack - hold, 0.0) / max(decay, 1e-5))
    return (a * d).astype(np.float32)


def env_adsr(sec: float, gate: float, a: float = 0.01, d: float = 0.15, s: float = 0.7, r: float = 0.25) -> np.ndarray:
    """ADSR over `sec` seconds with the note released at `gate` seconds."""
    t = np.arange(n_of(sec)) / SR
    a = max(a, 1e-4)
    level = np.where(t < a, t / a, s + (1 - s) * np.exp(-(t - a) / max(d, 1e-4)))
    g_level = float(np.interp(gate, t, level)) if len(t) else 0.0
    rel = g_level * np.exp(-(t - gate) * 5.0 / max(r, 1e-4))
    out = np.where(t < gate, level, rel)
    tail = min(len(out), n_of(0.004))
    if tail:
        out[-tail:] *= np.linspace(1, 0, tail)
    return out.astype(np.float32)


def env_points(sec: float, points) -> np.ndarray:
    """Piecewise-linear envelope through [(time, value), ...]."""
    t = np.arange(n_of(sec)) / SR
    ts, vs = zip(*points)
    return np.interp(t, ts, vs).astype(np.float32)


# ---------------------------------------------------------------- filters
def _biquad(kind: str, f: float, q: float = 0.7071, gain_db: float = 0.0) -> np.ndarray:
    """RBJ audio-EQ-cookbook biquad as one SOS row."""
    f = float(np.clip(f, 5.0, SR * 0.49))
    w = 2 * np.pi * f / SR
    cw, sw = np.cos(w), np.sin(w)
    alpha = sw / (2 * max(q, 1e-3))
    A = 10 ** (gain_db / 40)
    if kind == "lowpass":
        b, a = [(1 - cw) / 2, 1 - cw, (1 - cw) / 2], [1 + alpha, -2 * cw, 1 - alpha]
    elif kind == "highpass":
        b, a = [(1 + cw) / 2, -(1 + cw), (1 + cw) / 2], [1 + alpha, -2 * cw, 1 - alpha]
    elif kind == "bandpass":
        b, a = [alpha, 0.0, -alpha], [1 + alpha, -2 * cw, 1 - alpha]
    elif kind == "peak":
        b, a = [1 + alpha * A, -2 * cw, 1 - alpha * A], [1 + alpha / A, -2 * cw, 1 - alpha / A]
    elif kind in ("lowshelf", "highshelf"):
        sq = 2 * np.sqrt(A) * alpha
        if kind == "lowshelf":
            b = [A * ((A + 1) - (A - 1) * cw + sq), 2 * A * ((A - 1) - (A + 1) * cw), A * ((A + 1) - (A - 1) * cw - sq)]
            a = [(A + 1) + (A - 1) * cw + sq, -2 * ((A - 1) + (A + 1) * cw), (A + 1) + (A - 1) * cw - sq]
        else:
            b = [A * ((A + 1) + (A - 1) * cw + sq), -2 * A * ((A - 1) + (A + 1) * cw), A * ((A + 1) + (A - 1) * cw - sq)]
            a = [(A + 1) - (A - 1) * cw + sq, 2 * ((A - 1) - (A + 1) * cw), (A + 1) - (A - 1) * cw - sq]
    else:
        raise ValueError(f"unknown filter {kind}")
    b, a = np.array(b) / a[0], np.array(a) / a[0]
    return np.concatenate([b, a])[None]


def sosfilt(x, sos) -> np.ndarray:
    return signal.sosfilt(sos, np.asarray(x, dtype=np.float64), axis=-1).astype(np.float32)


def lowpass(x, f: float, q: float | None = None, order: int = 2) -> np.ndarray:
    """Lowpass: resonant biquad when `q` is given, otherwise Butterworth of `order`."""
    if q is not None:
        return sosfilt(x, _biquad("lowpass", f, q))
    return sosfilt(x, signal.butter(order, min(f, SR * 0.49), "lowpass", fs=SR, output="sos"))


def highpass(x, f: float, q: float | None = None, order: int = 2) -> np.ndarray:
    if q is not None:
        return sosfilt(x, _biquad("highpass", f, q))
    return sosfilt(x, signal.butter(order, max(f, 5.0), "highpass", fs=SR, output="sos"))


def bandpass(x, lo: float, hi: float, order: int = 2) -> np.ndarray:
    lo, hi = max(lo, 5.0), min(hi, SR * 0.49)
    return sosfilt(x, signal.butter(order, [lo, hi], "bandpass", fs=SR, output="sos"))


def resonator(x, f: float, q: float = 8.0) -> np.ndarray:
    """Constant-peak bandpass (good for tuned noise and formants)."""
    return sosfilt(x, _biquad("bandpass", f, q))


def eq(x, bands) -> np.ndarray:
    """Parametric EQ: bands = [(kind, freq, gain_db, q), ...] with kind peak/lowshelf/highshelf."""
    rows = [_biquad(k, f, q, g) for k, f, g, q in bands]
    return sosfilt(x, np.vstack(rows)) if rows else np.asarray(x, dtype=np.float32)


def onepole(x, f: float) -> np.ndarray:
    """Gentle 6 dB/oct lowpass."""
    a = float(np.exp(-2 * np.pi * f / SR))
    return signal.lfilter([1 - a], [1, -a], np.asarray(x, dtype=np.float64), axis=-1).astype(np.float32)


# ---------------------------------------------------------------- shaping
def saturate(x, drive: float = 1.5) -> np.ndarray:
    """tanh soft clip, unity gain for small signals at drive 1."""
    drive = max(drive, 1e-3)
    return (np.tanh(np.asarray(x, dtype=np.float64) * drive) / np.tanh(drive)).astype(np.float32)


def widen(x, amount: float = 1.2) -> np.ndarray:
    """Mid/side width: 0 = mono, 1 = unchanged, >1 = wider."""
    x = as_stereo(x)
    m, s = (x[0] + x[1]) * 0.5, (x[0] - x[1]) * 0.5 * amount
    return np.vstack([m + s, m - s]).astype(np.float32)


def speed(x, ratio: float) -> np.ndarray:
    """Varispeed (pitch and length change together), linear interpolation."""
    x = np.asarray(x, dtype=np.float32)
    n = x.shape[-1]
    m = max(1, int(n / ratio))
    pos = np.arange(m) * ratio
    if x.ndim == 1:
        return np.interp(pos, np.arange(n), x).astype(np.float32)
    return np.vstack([np.interp(pos, np.arange(n), c) for c in x]).astype(np.float32)


def tape_stop(x, at: float, length: float = 0.5, curve: float = 1.6) -> np.ndarray:
    """Slow the audio to a halt over `length` seconds starting at `at`; silence afterwards."""
    x = as_stereo(x).copy()
    s0, n = n_of(at), n_of(length)
    if s0 >= x.shape[1] or n < 2:
        return x
    rate = (1.0 - np.arange(n) / n) ** curve
    pos = s0 + np.cumsum(rate)
    idx = np.arange(x.shape[1])
    seg = np.vstack([np.interp(pos, idx, c) for c in x]) * np.linspace(1, 0, n) ** 0.5
    end = min(x.shape[1], s0 + n)
    x[:, s0:end] = seg[:, :end - s0]
    x[:, end:] = 0
    return x


def band_sweep(sec: float, f0: float, f1: float, seed: int = 0, width_oct: float = 1.0,
               shape: float = 1.0, color: str = "white") -> np.ndarray:
    """Noise through a band whose centre glides f0 -> f1 (log scale). Returns stereo, peak 1.

    f1 > f0 makes a riser, f1 < f0 a falling whoosh. `shape` bends the glide (>1 = late).
    """
    n = n_of(sec)
    chans = []
    for c in range(2):
        w = noise(sec, seed * 2 + c, color).astype(np.float64)
        f, t, Z = signal.stft(w, SR, nperseg=1024, noverlap=768)
        x = np.clip(t / max(sec, 1e-6), 0, 1) ** shape
        centre = f0 * (f1 / f0) ** x
        dist = np.log2(np.maximum(f[:, None], 20.0) / centre[None, :])
        Z *= np.exp(-0.5 * (dist / width_oct) ** 2)
        chans.append(signal.istft(Z, SR, nperseg=1024, noverlap=768)[1][:n])
    out = np.vstack([np.pad(c, (0, max(0, n - len(c)))) for c in chans])
    return (out / (np.max(np.abs(out)) + 1e-12)).astype(np.float32)


# ---------------------------------------------------------------- time effects
def delay(x, time: float, feedback: float = 0.35, mix: float = 0.2, damp: float = 5000.0,
          pingpong: bool = True, extend: bool = True) -> np.ndarray:
    """Feedback echo with darkening repeats. Ping-pong sends the echoes alternately left/right."""
    x = as_stereo(x)
    d = max(1, n_of(time))
    taps = 1 if feedback <= 0 else min(16, int(np.ceil(np.log(0.003) / np.log(min(feedback, 0.95)))))
    n_out = x.shape[1] + (d * taps if extend else 0)
    out = np.zeros((2, n_out), dtype=np.float32)
    out[:, :x.shape[1]] += x
    tap = ((x[0] + x[1]) * 0.5)[None] if pingpong else x
    for k in range(1, taps + 1):
        tap = onepole(tap, damp)
        g = mix * feedback ** (k - 1)
        s = k * d
        m = min(n_out - s, tap.shape[1])
        if m <= 0:
            break
        if pingpong:
            out[(k + 1) % 2, s:s + m] += tap[0, :m] * g * 1.4
        else:
            out[:, s:s + m] += tap[:, :m] * g
    return out


def chorus(x, rate: float = 0.8, depth_ms: float = 2.0, base_ms: float = 11.0, mix: float = 0.3) -> np.ndarray:
    """Two modulated delay lines in quadrature (left/right)."""
    x = as_stereo(x)
    n = x.shape[1]
    t = np.arange(n) / SR
    idx = np.arange(n)
    out = np.empty_like(x)
    for c, ph in enumerate((0.0, np.pi / 2)):
        d = (base_ms + depth_ms * np.sin(2 * np.pi * rate * t + ph)) * SR / 1000.0
        wet = np.interp(idx - d, idx, x[c], left=0.0)
        out[c] = (1 - mix) * x[c] + mix * wet
    return out


@lru_cache(maxsize=24)
def _impulse(decay: float, predelay: float, damping: float, width: float, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = n_of(decay * 1.15)
    t = np.arange(n) / SR
    chans = []
    for _ in range(2):
        w = rng.standard_normal(n)
        lo = lowpass(w, 500).astype(np.float64)
        hi = highpass(w, 4000).astype(np.float64)
        mid = w - lo - hi
        rt_hi = decay * max(0.15, 1.0 - 0.85 * damping)
        ir = (lo * 10 ** (-3 * t / (decay * 1.15)) + mid * 10 ** (-3 * t / decay)
              + hi * (1 - 0.5 * damping) * 10 ** (-3 * t / rt_hi))
        ir *= np.minimum(t / 0.008, 1.0)
        chans.append(ir)
    m, s = (chans[0] + chans[1]) / 2, (chans[0] - chans[1]) / 2
    ir = np.vstack([m + width * s, m - width * s])
    early = float(np.sqrt(np.mean(ir[:, :n_of(0.05)] ** 2)))
    for i in range(10):  # sparse early reflections, a little above the diffuse build-up
        at = n_of(rng.uniform(0.003, 0.05))
        if at < n:
            ir[i % 2, at] += rng.choice([-1.0, 1.0]) * rng.uniform(1.5, 3.0) * early * (1 - at / n_of(0.06))
    ir /= np.sqrt(np.sum(ir ** 2) / 2)
    ir = np.pad(ir, ((0, 0), (n_of(predelay), 0)))
    ir.setflags(write=False)
    return ir


def reverb(x, decay: float = 1.8, mix: float = 0.25, predelay: float = 0.015, damping: float = 0.5,
           width: float = 1.0, seed: int = 11, tail: bool = True) -> np.ndarray:
    """Convolution reverb with a generated room (decay = RT60 in seconds). Dry stays at unity."""
    x = as_stereo(x).astype(np.float64)
    ir = _impulse(round(decay, 3), round(predelay, 4), round(damping, 3), round(width, 3), int(seed))
    ins = (0.75 * x[0] + 0.25 * x[1], 0.25 * x[0] + 0.75 * x[1])
    wet = np.vstack([signal.oaconvolve(ins[c], ir[c]) for c in range(2)])
    n = wet.shape[1] if tail else x.shape[1]
    out = np.zeros((2, n))
    out[:, :x.shape[1]] += x[:, :n]
    out += mix * wet[:, :n]
    return out.astype(np.float32)


# ---------------------------------------------------------------- dynamics
def _smooth_db(target: np.ndarray, attack_blocks: float, release_blocks: float, start: float = 0.0) -> np.ndarray:
    ca = float(np.exp(-1.0 / max(attack_blocks, 1e-6)))
    cr = float(np.exp(-1.0 / max(release_blocks, 1e-6)))
    out = np.empty(len(target))
    g = start
    for i, v in enumerate(target.tolist()):
        c = ca if v < g else cr
        g = c * g + (1.0 - c) * v
        out[i] = g
    return out


def compress(x, threshold_db: float = -18.0, ratio: float = 3.0, attack_ms: float = 10.0,
             release_ms: float = 120.0, knee_db: float = 6.0, makeup_db: float = 0.0, key=None,
             block: int = 32) -> np.ndarray:
    """RMS compressor (soft knee). `key` is an optional sidechain signal."""
    x = as_stereo(x)
    n = x.shape[1]
    det = as_stereo(key) if key is not None else x
    nb = max(1, int(np.ceil(n / block)))
    det = np.pad(det[:, :n], ((0, 0), (0, nb * block - min(n, det.shape[1]))))
    ms = np.mean(det.reshape(2, nb, block).astype(np.float64) ** 2, axis=(0, 2))
    over = 10 * np.log10(ms + 1e-12) - threshold_db
    slope = 1.0 - 1.0 / max(ratio, 1.0)
    if knee_db > 0:
        gr = np.where(over <= -knee_db / 2, 0.0,
                      np.where(over >= knee_db / 2, -over * slope, -slope * (over + knee_db / 2) ** 2 / (2 * knee_db)))
    else:
        gr = np.minimum(0.0, -over * slope)
    blocks_per_ms = SR / 1000.0 / block
    sm = _smooth_db(gr, attack_ms * blocks_per_ms, release_ms * blocks_per_ms)
    gain = np.interp(np.arange(n), (np.arange(nb) + 0.5) * block, sm)
    return (x * db(gain + makeup_db)).astype(np.float32)


def limit(x, ceiling_db: float = -1.0, lookahead_ms: float = 4.0, release_ms: float = 60.0) -> np.ndarray:
    """Look-ahead brickwall limiter: no sample exceeds the ceiling, gain changes stay smooth."""
    x = as_stereo(x).astype(np.float64)
    n = x.shape[1]
    ceil = 10 ** (ceiling_db / 20)
    peak = np.max(np.abs(x), axis=0)
    req = np.minimum(1.0, ceil / np.maximum(peak, 1e-12))
    if n == 0 or req.min() >= 1.0:
        return x.astype(np.float32)
    L = max(1, n_of(lookahead_ms / 1000.0))
    m = minimum_filter1d(req, size=2 * L + 1, mode="nearest")
    blk = 16
    nb = int(np.ceil(n / blk))
    mb = np.pad(m, (0, nb * blk - n), constant_values=1.0).reshape(nb, blk).min(axis=1)
    coef = 1.0 - np.exp(-blk / (SR * release_ms / 1000.0))
    r = np.empty(nb)
    g = 1.0
    for i, v in enumerate(mb.tolist()):
        g = min(v, g + (1.0 - g) * coef)
        r[i] = g
    gain = uniform_filter1d(np.repeat(r, blk)[:n], size=L | 1, mode="nearest")
    return np.clip(x * gain, -ceil, ceil).astype(np.float32)


def automate(x, points, sec: float | None = None) -> np.ndarray:
    """Multiply by a gain curve given as [(time_s, gain_db), ...]."""
    x = np.asarray(x, dtype=np.float32)
    n = x.shape[-1]
    t = np.arange(n) / SR
    ts, gs = zip(*points)
    return (x * db(np.interp(t, ts, gs))).astype(np.float32)
