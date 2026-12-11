"""Synthesised instruments: drums, basses, keys, mallets, plucks, pads and textures.

Every function returns a float32 buffer peaking at 1.0 (mono unless noted), so levels are set
only where a sound is placed. Results are cached by their arguments, which keeps long
arrangements fast; the returned arrays are read-only, so copy before editing in place.
"""
from __future__ import annotations

import inspect
from functools import lru_cache, wraps

import numpy as np
from scipy import signal

from .audio import SR, n_of
from . import dsp


def _peak1(x) -> np.ndarray:
    x = np.asarray(x, dtype=np.float32)
    p = float(np.max(np.abs(x))) if x.size else 0.0
    return x if p < 1e-12 else x / np.float32(p)


def cached(fn):
    """lru_cache keyed on rounded arguments; returns read-only arrays."""
    sig = inspect.signature(fn)

    @lru_cache(maxsize=384)
    def inner(*args):
        out = _peak1(fn(*args))
        out.setflags(write=False)
        return out

    @wraps(fn)
    def wrapper(*args, **kwargs):
        bound = sig.bind(*args, **kwargs)
        bound.apply_defaults()
        key = tuple(round(float(v), 4) if isinstance(v, (float, np.floating)) else
                    (tuple(v) if isinstance(v, list) else v) for v in bound.arguments.values())
        return inner(*key)
    return wrapper


def _t(sec):
    return np.arange(n_of(sec)) / SR


def _release(t, dur, rel):
    """1 until the note ends at `dur`, then a quick fade over `rel` seconds."""
    return np.clip(1.0 - (t - dur) / max(rel, 1e-4), 0.0, 1.0) ** 2


def _sweep_sine(f, sec):
    return np.sin(2 * np.pi * np.cumsum(np.broadcast_to(f, (n_of(sec),))) / SR)


def _metal(sec, scale=1.0):
    """Six detuned square oscillators: the classic analogue cymbal source."""
    return sum(dsp.square(f * scale, sec) for f in (205.3, 304.4, 369.6, 522.7, 540.0, 800.0))


# ---------------------------------------------------------------- drums
@cached
def kick(decay=0.28, f_hi=150.0, f_lo=48.0, click=0.25, drive=1.6, seed=0):
    sec = decay * 4 + 0.05
    t = _t(sec)
    f = f_lo + (f_hi - f_lo) * np.exp(-t / 0.032)
    body = _sweep_sine(f, sec) * np.minimum(t / 0.0015, 1) * np.exp(-t / decay)
    x = dsp.saturate(body, drive).astype(np.float64)
    clk = dsp.highpass(dsp.noise(0.005, seed), 2500) * dsp.env_exp(0.005, 0.0012, 0.0002)
    x[:len(clk)] += click * clk / (np.max(np.abs(clk)) + 1e-9)
    return x


@cached
def snare(tone=185.0, snappy=0.7, decay=0.16, seed=0):
    sec = decay * 3 + 0.05
    t = _t(sec)
    f = tone * (1 + 0.35 * np.exp(-t / 0.012))
    body = _sweep_sine(f, sec) * np.exp(-t / 0.06) + 0.5 * _sweep_sine(f * 1.62, sec) * np.exp(-t / 0.04)
    nz = dsp.bandpass(dsp.noise(sec, seed), 1200, 9000) * np.exp(-t / decay)
    return (0.55 * body + snappy * nz / (np.max(np.abs(nz)) + 1e-9)) * np.minimum(t / 0.001, 1)


@cached
def clap(decay=0.2, seed=0):
    sec = 0.03 + decay * 3
    x = np.zeros(n_of(sec))
    for k, at in enumerate((0.0, 0.009, 0.019)):
        b = dsp.bandpass(dsp.noise(0.012, seed + k), 900, 5000) * dsp.env_exp(0.012, 0.004, 0.0005)
        s = n_of(at)
        x[s:s + len(b)] += b
    tail = dsp.bandpass(dsp.noise(sec - 0.028, seed + 9), 1000, 4500) * dsp.env_exp(sec - 0.028, decay * 0.45, 0.001)
    s = n_of(0.028)
    x[s:s + len(tail)] += tail * 1.2
    return x


@cached
def snap(seed=0):
    sec = 0.12
    t = _t(sec)
    nz = dsp.bandpass(dsp.noise(sec, seed), 1800, 7000) * np.exp(-t / 0.018)
    return nz / (np.max(np.abs(nz)) + 1e-9) + 0.35 * np.sin(2 * np.pi * 2200 * t) * np.exp(-t / 0.008)


@cached
def rim(seed=0):
    sec = 0.08
    t = _t(sec)
    tone = np.sin(2 * np.pi * 1700 * t) * np.exp(-t / 0.012) + 0.6 * np.sin(2 * np.pi * 820 * t) * np.exp(-t / 0.02)
    nz = dsp.bandpass(dsp.noise(sec, seed), 2000, 8000) * np.exp(-t / 0.006)
    return tone + 0.5 * nz / (np.max(np.abs(nz)) + 1e-9)


@cached
def hat(open=False, decay=0.0, seed=0):
    d = decay or (0.3 if open else 0.045)
    sec = d * 4 + 0.01
    m = dsp.highpass(_metal(sec), 7000, order=4)
    nz = dsp.highpass(dsp.noise(sec, seed), 8000, order=2)
    x = 0.6 * m / (np.max(np.abs(m)) + 1e-9) + 0.5 * nz / (np.max(np.abs(nz)) + 1e-9)
    return x * dsp.env_exp(sec, d, 0.0007)


@cached
def shaker(decay=0.05, seed=0):
    sec = decay * 4 + 0.02
    nz = dsp.bandpass(dsp.noise(sec, seed), 4500, 11000, order=2)
    return nz * dsp.env_exp(sec, decay, 0.012)


@cached
def crash(decay=1.6, seed=0):
    sec = decay * 2.5
    m = dsp.highpass(_metal(sec, 1.6), 4000, order=2)
    nz = dsp.highpass(dsp.noise(sec, seed), 5000, order=2)
    x = 0.5 * m / (np.max(np.abs(m)) + 1e-9) + 0.7 * nz / (np.max(np.abs(nz)) + 1e-9)
    return dsp.onepole(x * dsp.env_exp(sec, decay, 0.002), 11000)


@cached
def tom(freq=110.0, decay=0.35, seed=0):
    sec = decay * 3
    t = _t(sec)
    f = freq * (1 + 0.6 * np.exp(-t / 0.05))
    body = _sweep_sine(f, sec) * np.exp(-t / decay) * np.minimum(t / 0.002, 1)
    nz = dsp.bandpass(dsp.noise(0.03, seed), 300, 3000) * dsp.env_exp(0.03, 0.008)
    body[:len(nz)] += 0.25 * nz / (np.max(np.abs(nz)) + 1e-9)
    return dsp.saturate(body, 1.3)


@cached
def tick(pitch=1900.0, seed=0):
    """Woodblock / clock tick."""
    sec = 0.09
    t = _t(sec)
    x = np.sin(2 * np.pi * pitch * t) * np.exp(-t / 0.016) + 0.45 * np.sin(2 * np.pi * pitch * 1.46 * t) * np.exp(-t / 0.01)
    clk = dsp.highpass(dsp.noise(0.003, seed), 3000)
    x[:len(clk)] += 0.4 * clk / (np.max(np.abs(clk)) + 1e-9)
    return x


@cached
def crackle(sec=4.0, density=14.0, seed=0):
    """Vinyl-style dust: sparse clicks over a faint hiss."""
    rng = np.random.default_rng(seed)
    n = n_of(sec)
    x = np.zeros(n)
    count = int(sec * density)
    pos = rng.integers(0, max(1, n - 8), count)
    x[pos] = rng.standard_normal(count) * rng.uniform(0.2, 1.0, count) ** 2
    x = dsp.bandpass(x, 900, 7000).astype(np.float64)
    hiss = dsp.lowpass(dsp.noise(sec, seed + 1), 5000) * 0.03
    return x / (np.max(np.abs(x)) + 1e-9) + hiss


# ---------------------------------------------------------------- bass
@cached
def sub(freq=55.0, dur=1.0, drive=1.2):
    sec = dur + 0.06
    t = _t(sec)
    x = np.sin(2 * np.pi * freq * t) + 0.15 * np.sin(4 * np.pi * freq * t)
    env = np.minimum(t / 0.005, 1) * np.exp(-t / 3.0) * _release(t, dur, 0.05)
    return dsp.saturate(x * env, drive)


@cached
def bass(freq=55.0, dur=0.5, bright=0.3, decay=0.9):
    """Round electric-style bass."""
    sec = dur + 0.06
    t = _t(sec)
    body = np.sin(2 * np.pi * freq * t) + 0.25 * np.sin(4 * np.pi * freq * t)
    edge = dsp.lowpass(dsp.saw(freq, sec), freq * 5)
    x = body + bright * edge
    env = np.minimum(t / 0.004, 1) * np.exp(-t / decay) * _release(t, dur, 0.04)
    return dsp.saturate(x * env, 1.4)


@cached
def synth_bass(freq=55.0, dur=0.4, cutoff=500.0, env_amt=4.0, decay=0.18):
    """Saw + sub with a decaying filter envelope (dark-to-bright blend)."""
    sec = dur + 0.06
    t = _t(sec)
    raw = dsp.saw(freq, sec) + 0.6 * np.sin(2 * np.pi * freq * t)
    dark = dsp.lowpass(raw, cutoff, q=1.0)
    bright = dsp.lowpass(raw, min(cutoff * (1 + env_amt), 9000), q=1.0)
    fenv = np.exp(-t / decay)
    x = dark + (bright - dark) * fenv
    env = np.minimum(t / 0.003, 1) * _release(t, dur, 0.04)
    return dsp.saturate(x * env, 1.5)


# ---------------------------------------------------------------- keys and mallets
@cached
def epiano(freq=261.63, dur=1.0, vel=0.8):
    """FM electric piano: soft tine attack, warm body."""
    sec = dur + 0.4
    t = _t(sec)
    w = 2 * np.pi * freq * t
    idx = (0.9 + 1.4 * vel) * np.exp(-t / 0.25) + 0.2
    car = np.sin(w + idx * np.sin(w))
    tine = 0.12 * vel * np.sin(14.0 * w) * np.exp(-t / 0.025) if freq * 14 < SR * 0.45 else 0.0
    tc = float(np.clip(2.2 * (261.63 / freq) ** 0.4, 0.6, 3.5))
    env = np.minimum(t / 0.003, 1) * np.exp(-t / tc) * _release(t, dur, 0.35)
    return (car + tine) * env


@cached
def piano(freq=261.63, dur=1.0, vel=0.8):
    """Additive felt-ish piano: slightly stretched partials, two detuned strings, hammer thump."""
    sec = dur + 0.5
    t = _t(sec)
    k_max = int(min(24, 11000 // freq))
    b = 0.00035
    tau1 = float(np.clip(3.2 * (261.63 / freq) ** 0.5, 0.8, 6.0))
    x = np.zeros_like(t)
    for k in range(1, k_max + 1):
        fk = k * freq * np.sqrt(1 + b * k * k)
        amp = k ** -1.15 * np.exp(-(k - 1) * (1.05 - vel) * 0.35)
        tau = tau1 / (1 + 0.38 * (k - 1))
        beat = np.cos(2 * np.pi * fk * 0.0004 * t)  # two strings ±0.7 cent apart
        x += amp * np.sin(2 * np.pi * fk * t) * beat * np.exp(-t / tau)
    hammer = dsp.lowpass(dsp.noise(0.03, int(freq)), 2500) * dsp.env_exp(0.03, 0.005)
    x[:len(hammer)] += 0.12 * vel * hammer / (np.max(np.abs(hammer)) + 1e-9)
    damp = np.where(t > dur, np.exp(-(t - dur) / 0.12), 1.0)
    return x * np.minimum(t / 0.002, 1) * damp


@cached
def pluck(freq=261.63, dur=0.8, bright=0.5, decay=1.2, seed=0):
    """Karplus-Strong string with fractional-delay tuning (harp / guitar-ish)."""
    sec = dur + 0.15
    n = n_of(sec)
    period = SR / freq
    d = int(np.floor(period - 0.5 - 0.1))
    frac = period - 0.5 - d
    c = (1 - frac) / (1 + frac)
    g = 10 ** (-3 * (period / SR) / max(decay, 0.05))
    rng = np.random.default_rng(seed)
    exc = rng.uniform(-1, 1, int(period) + 2)
    a1 = float(np.exp(-2 * np.pi * (800 + 7000 * bright) / SR))
    exc = signal.lfilter([1 - a1], [1, -a1], exc)
    exc -= exc.mean()
    x = np.zeros(n)
    x[:min(n, len(exc))] = exc[:n]
    a = np.zeros(d + 3)
    a[0], a[1] = 1.0, c
    a[d] -= g * 0.5 * c
    a[d + 1] -= g * (0.5 + 0.5 * c)
    a[d + 2] -= g * 0.5
    y = signal.lfilter([1.0, c], a, x)
    t = _t(sec)
    return y * _release(t, dur, 0.12) * np.minimum(t / 0.001, 1)


def pizz(freq=261.63, dur=0.3, seed=0):
    """Pizzicato-like short dark pluck."""
    return pluck(freq, dur, 0.22, 0.35, seed)


@cached
def marimba(freq=523.25, dur=0.5, vel=0.8):
    sec = max(dur, 0.25) + 0.6
    t = _t(sec)
    tau1 = float(np.clip(0.55 * (440 / freq) ** 0.5, 0.15, 1.2))
    x = np.zeros_like(t)
    for ratio, amp, tau in ((1.0, 1.0, tau1), (3.99, 0.28 * vel, tau1 * 0.22), (10.7, 0.06 * vel, tau1 * 0.07)):
        if freq * ratio < SR * 0.45:
            x += amp * np.sin(2 * np.pi * freq * ratio * t) * np.exp(-t / tau)
    mallet = dsp.lowpass(dsp.noise(0.01, int(freq)), 2500) * dsp.env_exp(0.01, 0.002)
    x[:len(mallet)] += 0.15 * vel * mallet / (np.max(np.abs(mallet)) + 1e-9)
    return x * np.minimum(t / 0.001, 1)


@cached
def bell(freq=1046.5, dur=0.8, vel=0.8):
    """Glockenspiel / celesta-like struck bar."""
    sec = dur + 1.2
    t = _t(sec)
    scale = float(np.clip((1000 / freq) ** 0.3, 0.5, 1.6))
    x = np.zeros_like(t)
    for ratio, amp, tau in ((1.0, 1.0, 1.3), (2.756, 0.42, 0.45), (5.404, 0.22 * vel, 0.22), (8.933, 0.1 * vel, 0.1)):
        if freq * ratio < SR * 0.45:
            x += amp * np.sin(2 * np.pi * freq * ratio * t) * np.exp(-t / (tau * scale))
    return x * np.minimum(t / 0.0015, 1)


# ---------------------------------------------------------------- sustained (stereo)
@cached
def pad(freqs=(261.63, 329.63, 392.0), dur=2.0, attack=0.6, release=0.8, cutoff=1500.0, detune=9.0, seed=0):
    """Detuned-saw pad, stereo, filtered warm."""
    sec = dur + release
    rng = np.random.default_rng(seed)
    left = np.zeros(n_of(sec))
    right = np.zeros_like(left)
    for f in freqs:
        for j, cents in enumerate((-detune, 0.0, detune)):
            s = dsp.saw(f * 2 ** (cents / 1200), sec, rng.random())
            if j == 0:
                left += s
            elif j == 2:
                right += s
            else:
                left += 0.7 * s
                right += 0.7 * s
        tri = dsp.triangle(f, sec, rng.random()) * 0.8
        left += tri
        right += tri
    x = dsp.lowpass(np.vstack([left, right]), cutoff, order=2)
    t = _t(sec)
    env = np.minimum(t / max(attack, 0.005), 1) * _release(t, dur, release)
    return x * env


@cached
def strings(freqs=(261.63, 329.63, 392.0), dur=2.0, attack=0.35, release=0.6, seed=0):
    """Ensemble strings: saws with delayed vibrato, band-limited, stereo."""
    sec = dur + release
    t = _t(sec)
    rng = np.random.default_rng(seed)
    vib = 1 + (8 / 1200) * np.log(2) * np.sin(2 * np.pi * 5.2 * t) * np.clip((t - 0.3) / 0.5, 0, 1)
    chans = []
    for side in (-1, 1):
        acc = np.zeros_like(t)
        for f in freqs:
            for cents in (side * 6.0, side * 2.0):
                acc += dsp.saw(f * 2 ** (cents / 1200) * vib, sec, rng.random())
        chans.append(acc)
    x = dsp.highpass(dsp.lowpass(np.vstack(chans), 2800, order=2), 150)
    env = np.minimum(t / max(attack, 0.005), 1) * _release(t, dur, release)
    return x * env


@cached
def supersaw(freq=440.0, dur=0.3, voices=7, spread=22.0, seed=0):
    """Seven detuned saws spread across the stereo field."""
    sec = dur + 0.12
    rng = np.random.default_rng(seed)
    left = np.zeros(n_of(sec))
    right = np.zeros_like(left)
    for v in range(voices):
        cents = (v / (voices - 1) - 0.5) * 2 * spread if voices > 1 else 0.0
        s = dsp.saw(freq * 2 ** (cents / 1200), sec, rng.random())
        if v % 2:
            left += s
        else:
            right += s
    x = dsp.lowpass(dsp.highpass(np.vstack([left, right]), 120), 9000)
    t = _t(sec)
    return x * np.minimum(t / 0.004, 1) * _release(t, dur, 0.1)


@cached
def soft_lead(freq=659.25, dur=0.5):
    """Sine/triangle lead with gentle vibrato (whistle-like)."""
    sec = dur + 0.15
    t = _t(sec)
    vib = 1 + 0.004 * np.sin(2 * np.pi * 5.5 * t) * np.clip((t - 0.15) / 0.3, 0, 1)
    f = freq * vib
    x = dsp.sine(f, sec) + 0.3 * dsp.triangle(f, sec)
    return x * np.minimum(t / 0.02, 1) * _release(t, dur, 0.12)


@cached
def air(sec=4.0, seed=0):
    """Breathy high noise texture with slow movement, stereo."""
    chans = []
    t = _t(sec)
    for c in range(2):
        nz = dsp.bandpass(dsp.noise(sec, seed + c, "pink"), 1800, 9000)
        mod = 0.6 + 0.4 * np.sin(2 * np.pi * (0.13 + 0.05 * c) * t + c)
        chans.append(nz * mod)
    return np.vstack(chans) * np.minimum(t / 0.8, 1) * np.minimum((sec - t) / 0.8, 1)
