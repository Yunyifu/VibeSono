"""Procedural sound-effect library for motion graphics.

Each effect is a named generator with a category, a mood (light / neutral / heavy) and an
anchor: the moment that should land on the visual event (start of a click, peak of a whoosh,
end of a riser). `make()` returns stereo float32 normalised to a common loudness so cue
gains are comparable across effects. Variations come from `seed` and a small `pitch` change.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from .audio import SR, as_stereo, db, midi_hz, n_of
from . import dsp, instruments as ins
from .loudness import momentary

TARGET_MOMENTARY = -18.0   # LUFS, loudest 400 ms of every effect
PEAK_CEILING = -1.0        # dBFS


@dataclass
class Entry:
    fn: object
    category: str
    mood: str
    desc: str
    anchor: str  # start | peak | end
    pack: str = "core"


REGISTRY: dict[str, Entry] = {}
CATEGORIES = ("ui", "transition", "impact", "musical", "foley")
MOODS = ("light", "neutral", "heavy")
ANCHORS = ("start", "peak", "end")


def register(category: str, mood: str = "light", anchor: str = "start", name: str | None = None,
             pack: str = "core"):
    """Decorator that adds an effect generator `fn(seed=0, length=1.0)`; its docstring is the description."""
    if category not in CATEGORIES or mood not in MOODS or anchor not in ANCHORS:
        raise ValueError(f"register({category!r}, {mood!r}, {anchor!r}): category must be one of {CATEGORIES}, "
                         f"mood one of {MOODS}, anchor one of {ANCHORS}")

    def deco(fn):
        key = name or fn.__name__
        if key in REGISTRY:
            raise ValueError(f"sound effect {key!r} is already defined")
        REGISTRY[key] = Entry(fn, category, mood, (fn.__doc__ or "").strip(), anchor, pack)
        return fn
    return deco


# ---------------------------------------------------------------- helpers
def _t(sec):
    return np.arange(n_of(sec)) / SR


def _canvas(sec):
    return np.zeros(n_of(sec))


def _put(dst, src, at, gain=1.0):
    s = n_of(at)
    src = np.asarray(src, dtype=np.float64)
    n = min(len(src), len(dst) - s)
    if n > 0:
        dst[s:s + n] += src[:n] * gain
    return dst


def _unit(x):
    x = np.asarray(x, dtype=np.float64)
    return x / (np.max(np.abs(x)) + 1e-12)


def _glide(sec, f0, f1, shape=1.0):
    t = _t(sec)
    x = np.clip(t / max(sec, 1e-6), 0, 1) ** shape
    return np.sin(2 * np.pi * np.cumsum(f0 * (f1 / f0) ** x) / SR)


def _whoosh(sec, f0, f1, seed, attack=0.6, tail=1.4, width=1.0, pan=(-0.6, 0.6)):
    a = dsp.band_sweep(sec, f0, f1, seed, width).astype(np.float64)
    x = np.clip(_t(sec) / sec, 1e-4, 1)[: a.shape[1]]
    e = x ** attack * (1 - x) ** tail
    e /= e.max() + 1e-12
    ang = (np.linspace(pan[0], pan[1], len(x)) + 1) * np.pi / 4
    return np.vstack([a[0] * e * np.cos(ang), a[1] * e * np.sin(ang)]) * np.sqrt(2)


def _verb(x, decay=1.0, mix=0.18):
    return dsp.reverb(x, decay=decay, mix=mix, predelay=0.008)


def _bell(f, dur, vel=0.8):
    return np.asarray(ins.bell(f, dur, vel), dtype=np.float64)


# ---------------------------------------------------------------- UI
@register("ui")
def click(seed=0, length=1.0):
    """Mouse click: two tiny plastic ticks."""
    x = _canvas(0.12)
    _put(x, dsp.bandpass(dsp.noise(0.004, seed), 2000, 8000) * 3 + 0.5 * np.sin(2 * np.pi * 2400 * _t(0.004)), 0)
    _put(x, dsp.bandpass(dsp.noise(0.004, seed + 1), 1500, 6000) * 1.6, 0.045)
    return x


@register("ui")
def tap(seed=0, length=1.0):
    """Soft finger tap on glass."""
    t = _t(0.08)
    body = np.sin(2 * np.pi * 320 * t) * np.exp(-t / 0.012)
    nz = dsp.bandpass(dsp.noise(0.08, seed), 800, 3500) * np.exp(-t / 0.006)
    return body + 2 * nz


@register("ui")
def tick(seed=0, length=1.0):
    """Clock or step tick (bright woodblock)."""
    return ins.tick(2600.0, seed)


@register("ui")
def toggle(seed=0, length=1.0):
    """Switch flipped: click, tiny tone, release click."""
    x = _canvas(0.2)
    _put(x, dsp.bandpass(dsp.noise(0.005, seed), 1500, 6000) * 3, 0)
    _put(x, 0.6 * np.sin(2 * np.pi * 1200 * _t(0.03)) * dsp.env_exp(0.03, 0.008), 0.002)
    _put(x, dsp.bandpass(dsp.noise(0.005, seed + 1), 1500, 6000) * 2, 0.06)
    return x


def _pop(f0, f1, seed, sec=0.13):
    body = dsp.saturate(_glide(sec, f0, f1, 0.35), 1.6) * dsp.env_exp(sec, 0.035, 0.001)
    clk = np.zeros(n_of(sec))
    _put(clk, dsp.highpass(dsp.noise(0.004, seed), 4000), 0, 0.8)
    return body + clk


@register("ui")
def pop(seed=0, length=1.0):
    """Card or bubble pops in (round, mid pitch)."""
    return _pop(900, 260, seed)


@register("ui")
def pop_hi(seed=0, length=1.0):
    """Higher, brighter pop for small elements."""
    return _pop(1500, 620, seed)


@register("ui")
def bubble(seed=0, length=1.0):
    """Tiny rising bubble (likes, hearts, sparkles)."""
    sec = 0.09
    return _glide(sec, 700, 1500) * dsp.env_exp(sec, 0.03, 0.002)


@register("ui")
def blip(seed=0, length=1.0):
    """Short soft square blip (cursor, selection)."""
    sec = 0.07
    return dsp.lowpass(dsp.square(880, sec), 3000) * dsp.env_exp(sec, 0.025, 0.002)


@register("ui", name="type")
def keypress(seed=0, length=1.0):
    """One key press: press and release clicks with a little body."""
    x = _canvas(0.08)
    _put(x, dsp.highpass(dsp.noise(0.004, seed), 2500) * 3 + np.sin(2 * np.pi * 1800 * _t(0.004)), 0)
    _put(x, dsp.highpass(dsp.noise(0.004, seed + 1), 3000) * 1.5, 0.045)
    return x


@register("ui")
def typing(seed=0, length=1.0):
    """A burst of six key presses (about 0.5 s)."""
    rng = np.random.default_rng(seed)
    x = _canvas(0.6 * length)
    at = 0.0
    for k in range(int(6 * length)):
        _put(x, keypress(seed * 10 + k), at, 0.6 + 0.4 * rng.random())
        at += 0.06 + 0.035 * rng.random()
    return x


@register("ui")
def counter(seed=0, length=1.0):
    """Number counting up: rising run of blips."""
    x = _canvas(0.6 * length)
    steps = int(16 * length)
    for k in range(steps):
        f = 1100 * 2 ** (k / max(steps - 1, 1))
        _put(x, np.sin(2 * np.pi * f * _t(0.03)) * dsp.env_exp(0.03, 0.01, 0.0005), k * 0.032)
    return x


@register("ui")
def ding(seed=0, length=1.0):
    """Single clear bell (correct answer, highlight)."""
    return _verb(_bell(1568.0, 0.9), 1.2, 0.18)


@register("ui")
def success(seed=0, length=1.0):
    """Two-note rise (task done, check mark)."""
    x = _canvas(1.0)
    _put(x, _bell(midi_hz(84), 0.3), 0)
    _put(x, _bell(midi_hz(91), 0.6), 0.09)
    return _verb(x, 1.0, 0.16)


@register("ui")
def error(seed=0, length=1.0):
    """Gentle 'nope': two soft falling notes, no buzzer."""
    x = _canvas(0.45)
    for k, m in enumerate((64, 60)):
        t = _t(0.16)
        tone = np.sin(2 * np.pi * midi_hz(m) * t) + 0.3 * np.sin(4 * np.pi * midi_hz(m) * t)
        _put(x, tone * dsp.env_exp(0.16, 0.08, 0.004), k * 0.12)
    return dsp.lowpass(x, 3000)


@register("ui")
def notify(seed=0, length=1.0):
    """Phone notification: two bright bell blips."""
    x = _canvas(0.8)
    _put(x, _bell(1318.5, 0.3, 0.6), 0)
    _put(x, _bell(1760.0, 0.5, 0.6), 0.085)
    return _verb(x, 0.8, 0.16)


@register("ui")
def send(seed=0, length=1.0):
    """Message sent: short up-swoosh into a blip."""
    out = np.zeros((2, n_of(0.4)))
    w = _whoosh(0.18, 800, 5000, seed, 1.0, 0.6, pan=(0, 0)) * 0.5
    out[:, :w.shape[1]] += w
    f = np.interp(_t(0.1), [0, 0.04, 0.1], [900, 1400, 1400])
    blip_ = np.sin(2 * np.pi * np.cumsum(f) / SR) * dsp.env_exp(0.1, 0.04, 0.002)
    s = n_of(0.12)
    out[:, s:s + len(blip_)] += blip_
    return out


@register("ui")
def coin(seed=0, length=1.0):
    """Coin collected: two quick metallic rings."""
    x = _canvas(0.9)
    _put(x, _bell(midi_hz(95), 0.2), 0, 0.7)
    _put(x, _bell(midi_hz(100), 0.6), 0.07)
    return _verb(x, 0.8, 0.14)


@register("ui")
def cash(seed=0, length=1.0):
    """Cash register: drawer clunk and two bells."""
    x = _canvas(1.0)
    _put(x, dsp.lowpass(dsp.noise(0.05, seed), 1800) * dsp.env_exp(0.05, 0.015), 0, 1.5)
    _put(x, _bell(2637.0, 0.8), 0.05)
    _put(x, _bell(3520.0, 0.7), 0.11, 0.8)
    return _verb(x, 0.9, 0.15)


@register("ui")
def shutter(seed=0, length=1.0):
    """Camera shutter: mirror up, mirror down."""
    x = _canvas(0.2)
    for k, at in enumerate((0.0, 0.07)):
        burst = dsp.bandpass(dsp.noise(0.03, seed + k), 1000, 6500) * dsp.env_exp(0.03, 0.007, 0.0005)
        _put(x, burst, at, 1.0 if k == 0 else 0.8)
        _put(x, np.sin(2 * np.pi * 180 * _t(0.03)) * dsp.env_exp(0.03, 0.01), at, 0.15)
    return x


@register("ui")
def scan(seed=0, length=1.0):
    """Scanner beam: soft upward glide with flutter."""
    sec = 0.55 * length
    t = _t(sec)
    glide = _glide(sec, 500, 2400) * (0.6 + 0.4 * np.sin(2 * np.pi * 22 * t))
    air = dsp.bandpass(dsp.noise(sec, seed), 3000, 9000) * np.interp(t, [0, sec * 0.4, sec], [0, 1, 0])
    x = (0.6 * glide + 0.5 * _unit(air)) * np.interp(t, [0, 0.05, sec * 0.75, sec], [0, 1, 0.6, 0])
    return _verb(x, 1.0, 0.2)


@register("ui")
def swap(seed=0, length=1.0):
    """Swap / replace: quick flip and two rising blips."""
    out = np.zeros((2, n_of(0.5)))
    w = _whoosh(0.16, 900, 4200, seed, 0.8, 0.8) * 0.5
    out[:, :w.shape[1]] += w
    for f, at, d in ((midi_hz(79), 0.06, 0.25), (midi_hz(86), 0.14, 0.35)):
        b = _bell(f, d)
        s = n_of(at)
        n = min(len(b), out.shape[1] - s)
        out[:, s:s + n] += b[:n]
    return _verb(out, 0.8, 0.14)


# ---------------------------------------------------------------- transitions
@register("transition", anchor="peak")
def whoosh(seed=0, length=1.0):
    """Medium whoosh passing left to right (scene change, card fly-by)."""
    return _whoosh(0.55 * length, 2600, 350, seed)


@register("transition", anchor="end")
def whoosh_up(seed=0, length=1.0):
    """Short rising whoosh into an entrance."""
    return _whoosh(0.5 * length, 300, 5200, seed, 1.6, 0.4, pan=(0.4, -0.2))


@register("transition", anchor="peak")
def whoosh_big(seed=0, length=1.0):
    """Large sweep with low rumble (camera push, big reveal)."""
    sec = 1.0 * length
    big = _whoosh(sec, 4200, 220, seed, 0.5, 1.8, 1.3)
    rumble = _glide(sec, 120, 45) * dsp.env_exp(sec, 0.35 * length, 0.05)
    return _verb(big + 0.5 * rumble[None, :big.shape[1]], 1.4, 0.2)


@register("transition", anchor="peak")
def whip(seed=0, length=1.0):
    """Fast whip pan."""
    return _whoosh(0.28 * length, 6500, 700, seed, 0.15, 2.2, 0.9, pan=(0.8, -0.8))


@register("transition", anchor="peak")
def swipe(seed=0, length=1.0):
    """Light upward swipe (UI panel slides)."""
    return _whoosh(0.3 * length, 900, 7000, seed, 0.5, 1.2, 0.8, pan=(-0.3, 0.5))


@register("transition")
def slide(seed=0, length=1.0):
    """Soft panel slide: muted friction sweep."""
    sec = 0.28 * length
    t = _t(sec)
    a = dsp.band_sweep(sec, 400, 1500, seed, 0.8)
    return dsp.lowpass(a, 3000) * np.interp(t, [0, 0.03, sec * 0.7, sec], [0, 1, 0.7, 0])[: a.shape[1]]


@register("transition", anchor="end")
def riser(seed=0, length=1.0):
    """Two-second noise and tone riser that peaks at its end."""
    sec = 2.0 * length
    t = _t(sec)
    nz = dsp.band_sweep(sec, 300, 8000, seed, 1.0, 1.5)
    tone = _glide(sec, 200, 1200, 1.4) * 0.25
    env = np.clip(t / sec, 0, 1) ** 2.2
    x = (nz + tone[None, :nz.shape[1]]) * env[: nz.shape[1]]
    return _verb(x, 1.5, 0.2)


@register("transition")
def downer(seed=0, length=1.0):
    """Falling sweep after a hit (release tension)."""
    sec = 1.5 * length
    t = _t(sec)
    nz = dsp.band_sweep(sec, 6000, 200, seed, 1.0, 0.6)
    tone = _glide(sec, 900, 120, 0.7) * 0.25
    env = (1 - np.clip(t / sec, 0, 1)) ** 1.8 * np.minimum(t / 0.01, 1)
    return _verb((nz + tone[None, :nz.shape[1]]) * env[: nz.shape[1]], 1.5, 0.2)


@register("transition", anchor="end")
def reverse_swell(seed=0, length=1.0):
    """Reversed cymbal swelling into the hit."""
    c = np.asarray(ins.crash(1.2 * length, seed), dtype=np.float64)
    c = c[: n_of(1.5 * length)][::-1]
    return dsp.lowpass(c, 9000)


@register("transition")
def rewind(seed=0, length=1.0):
    """Tape rewind chatter that speeds up."""
    sec = 0.8 * length
    x = _canvas(sec)
    at, k = 0.0, 0
    while at < sec - 0.02:
        prog = at / sec
        chirp = _glide(0.02, 1500 + 3000 * prog, 600 + 2000 * prog) * dsp.env_exp(0.02, 0.006, 0.001)
        _put(x, chirp, at, 0.6 + 0.4 * prog)
        at += 0.045 * (1 - 0.75 * prog)
        k += 1
    return x + 0.3 * _unit(dsp.bandpass(dsp.noise(sec, seed), 2000, 6000)) * np.linspace(0.3, 1, len(x))


@register("transition")
def glitch(seed=0, length=1.0):
    """Digital stutter: short square tones and crushed noise."""
    rng = np.random.default_rng(seed + 7)
    x = _canvas(0.4)
    for k in range(9):
        sec = 0.012 + rng.random() * 0.03
        sq = np.sign(np.sin(2 * np.pi * (300 + rng.random() * 2400) * _t(sec)))
        crushed = np.round(dsp.noise(sec, seed + 40 + k) * 10) / 3
        _put(x, (0.6 * sq + 0.5 * crushed) * 0.7, k * 0.04 + rng.random() * 0.01)
    return dsp.lowpass(x, 9000)


@register("transition")
def flash(seed=0, length=1.0):
    """Bright burst for a white flash or reveal."""
    sec = 0.8
    t = _t(sec)
    x = _unit(dsp.highpass(dsp.noise(sec, seed), 5000)) * np.exp(-t / 0.06)
    for k, m in enumerate((88, 91, 95, 100)):
        _put(x, _bell(midi_hz(m), 0.5, 0.5), 0.01 * k, 0.35)
    return _verb(x, 1.6, 0.3)


@register("transition")
def card(seed=0, length=1.0):
    """Paper card flicked into place."""
    t = _t(0.1)
    nz = dsp.bandpass(dsp.noise(0.1, seed), 1200, 5200) * dsp.env_exp(0.1, 0.018, 0.001)
    return _unit(nz) + 0.5 * _glide(0.1, 620, 300) * dsp.env_exp(0.1, 0.02)


@register("transition")
def page(seed=0, length=1.0):
    """Page turn rustle."""
    sec = 0.4 * length
    t = _t(sec)
    grain = _unit(dsp.lowpass(np.abs(dsp.noise(sec, seed + 1)), 40))
    nz = dsp.bandpass(dsp.noise(sec, seed), 1500, 7000) * (0.3 + 0.7 * grain)
    return nz * np.interp(t, [0, sec * 0.3, sec * 0.6, sec], [0, 1, 0.8, 0])


# ---------------------------------------------------------------- impacts
@register("impact")
def thud(seed=0, length=1.0):
    """Soft low thud (object lands)."""
    t = _t(0.3)
    return dsp.saturate(_glide(0.3, 115, 52, 0.5), 1.5) * np.exp(-t / 0.1) + 0.4 * _unit(
        dsp.lowpass(dsp.noise(0.3, seed), 700)) * np.exp(-t / 0.03)


@register("impact")
def impact_soft(seed=0, length=1.0):
    """Friendly hit for chapter cards: round low end, no rumble."""
    k = np.asarray(ins.kick(0.22, 110.0, 45.0, 0.15, 1.3, seed), dtype=np.float64)
    x = _canvas(0.9)
    _put(x, k, 0)
    t = _t(0.25)
    _put(x, _unit(dsp.lowpass(dsp.noise(0.25, seed), 1800)) * np.exp(-t / 0.04), 0, 0.35)
    return _verb(x, 0.9, 0.16)


@register("impact", mood="neutral")
def impact(seed=0, length=1.0):
    """Solid cinematic hit with body and click."""
    t = _t(1.4)
    boom = dsp.saturate(_glide(1.4, 82, 34, 0.5), 1.5) * np.exp(-t / 0.45) * np.minimum(t / 0.004, 1)
    body = _unit(dsp.lowpass(dsp.noise(1.4, seed), 2200)) * np.exp(-t / 0.09)
    x = boom + 0.55 * body
    _put(x, dsp.highpass(dsp.noise(0.02, seed + 1), 3000) * 2, 0, 0.4)
    return _verb(x, 1.6, 0.22)


@register("impact", mood="heavy")
def boom(seed=0, length=1.0):
    """Deep heavy hit with long tail (use sparingly)."""
    t = _t(2.4)
    sub = dsp.saturate(_glide(2.4, 70, 28, 0.5), 2.2) * np.exp(-t / 0.8) * np.minimum(t / 0.004, 1)
    crunch = np.tanh(3 * _unit(dsp.lowpass(dsp.noise(2.4, seed), 1600)) * np.exp(-t / 0.12))
    return _verb(sub + 0.5 * crunch, 2.4, 0.3)


@register("impact")
def stamp(seed=0, length=1.0):
    """Rubber stamp lands."""
    t = _t(0.25)
    x = _glide(0.25, 150, 55, 0.4) * np.exp(-t / 0.07) + 0.7 * _unit(dsp.lowpass(dsp.noise(0.25, seed), 900)) * np.exp(-t / 0.03)
    return dsp.saturate(x, 1.8)


@register("impact", mood="neutral")
def slam(seed=0, length=1.0):
    """Heavier stamp / door slam with room."""
    t = _t(0.6)
    x = dsp.saturate(_glide(0.6, 190, 44, 0.35), 2.2) * np.exp(-t / 0.18) * np.minimum(t / 0.001, 1)
    x = x + 0.7 * _unit(dsp.bandpass(dsp.noise(0.6, seed), 700, 5000)) * np.exp(-t / 0.06)
    return _verb(dsp.compress(x, -12, 3), 1.0, 0.16)


@register("impact", mood="neutral")
def sub_drop(seed=0, length=1.0):
    """Falling sine boom under a cut."""
    sec = 1.3 * length
    t = _t(sec)
    f = 73.42 * (0.5) ** np.minimum(t / 0.7, 1.0)
    x = np.tanh(1.5 * np.sin(2 * np.pi * np.cumsum(f) / SR))
    return x * np.exp(-t / 0.45) * np.minimum(t / 0.004, 1)


@register("impact", mood="neutral")
def shatter(seed=0, length=1.0):
    """Glass or tiles breaking into shards."""
    rng = np.random.default_rng(seed + 80)
    x = _canvas(1.2)
    for _ in range(26):
        at = rng.random() ** 2 * 0.6
        _put(x, _bell(2500 + rng.random() * 5000, 0.3, 0.4), at, (0.3 + 0.7 * rng.random()) * (1 - at))
    t = _t(0.25)
    _put(x, _unit(dsp.highpass(dsp.noise(0.25, seed), 1800)) * np.exp(-t / 0.06), 0, 0.8)
    return _verb(x, 1.2, 0.25)


@register("impact")
def clank(seed=0, length=1.0):
    """Metal parts knock together."""
    t = _t(0.5)
    x = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t / d) for f, a, d in
            ((420, 1, 0.12), (1130, 0.7, 0.08), (2310, 0.5, 0.06), (3770, 0.3, 0.04)))
    _put(x, _unit(dsp.bandpass(dsp.noise(0.03, seed), 1500, 7000)) * dsp.env_exp(0.03, 0.008), 0, 0.6)
    return _verb(dsp.saturate(x, 1.5), 0.9, 0.18)


# ---------------------------------------------------------------- musical
@register("musical")
def chime(seed=0, length=1.0):
    """Ding-dong door chime (arrival, next stop)."""
    x = _canvas(2.0)
    _put(x, _bell(midi_hz(76), 1.2), 0)
    _put(x, _bell(midi_hz(72), 1.4), 0.42)
    return _verb(x, 1.6, 0.25)


@register("musical")
def shimmer(seed=0, length=1.0):
    """Bright rising sparkle (lights on, magic moment)."""
    x = _canvas(2.0)
    for k, m in enumerate((74, 78, 81, 86, 90, 93)):
        _put(x, _bell(midi_hz(m), 1.6), k * 0.045, 0.8 - k * 0.07)
    return _verb(dsp.chorus(x, 0.8, 2.0, 10, 0.3), 2.2, 0.35)


@register("musical")
def sparkle(seed=0, length=1.0):
    """Random high twinkles (about 0.8 s)."""
    rng = np.random.default_rng(seed + 3)
    x = _canvas(1.2)
    for _ in range(9):
        m = rng.choice([86, 88, 90, 93, 95, 98])
        _put(x, _bell(midi_hz(m), 0.4, 0.5), rng.random() * 0.6, 0.3 + 0.5 * rng.random())
    return _verb(x, 1.8, 0.3)


@register("musical", anchor="end")
def reveal(seed=0, length=1.0):
    """Rising arpeggio that lands on a shimmer (show the result)."""
    x = _canvas(2.2)
    notes = (67, 71, 74, 79, 83, 86)
    for k, m in enumerate(notes):
        _put(x, _bell(midi_hz(m), 0.5), k * 0.07, 0.6 + 0.07 * k)
    end = 0.07 * (len(notes) - 1)
    _put(x, _unit(dsp.highpass(dsp.noise(1.2, seed), 6000)) * dsp.env_exp(1.2, 0.3, 0.01), end, 0.3)
    return _verb(x, 2.0, 0.3)


@register("musical")
def tada(seed=0, length=1.0):
    """Bright major chord stab with bells (ta-da)."""
    out = np.zeros((2, n_of(1.6)))
    for m in (60, 64, 67, 72):
        s = np.asarray(ins.supersaw(midi_hz(m), 0.6, 7, 18.0, seed), dtype=np.float64)
        out[:, :s.shape[1]] += s * 0.35
    for k, m in enumerate((84, 88, 91)):
        b = _bell(midi_hz(m), 0.7)
        s0 = n_of(0.02 * k)
        out[:, s0:s0 + len(b)] += b[: out.shape[1] - s0] * 0.5
    t = _t(1.6)
    return _verb(out * np.minimum(t / 0.01, 1), 1.6, 0.25)


@register("musical")
def fail(seed=0, length=1.0):
    """Comedic 'wah-wah' of three falling notes (light, funny)."""
    x = _canvas(1.6)
    for k, m in enumerate((62, 61, 60)):
        d = 0.32 if k < 2 else 0.7
        t = _t(d)
        f = midi_hz(m) * (1 + 0.01 * np.sin(2 * np.pi * 6 * t) * (k == 2))
        tone = dsp.lowpass(dsp.saw(f, d), 1400) * np.minimum(t / 0.03, 1) * np.clip((d - t) / 0.08, 0, 1)
        _put(x, tone, k * 0.34)
    return _verb(x, 1.0, 0.15)


# ---------------------------------------------------------------- foley
@register("foley")
def scribble(seed=0, length=1.0):
    """Marker scribble or circle drawn on paper."""
    sec = 0.42 * length
    t = _t(sec)
    jitter = _unit(dsp.lowpass(np.abs(dsp.noise(sec, seed)), 30))
    sc = dsp.bandpass(dsp.noise(sec, seed + 1), 2400, 6500) * (0.55 + 0.45 * np.sin(2 * np.pi * 27 * t)) * (0.5 + 0.5 * jitter)
    return sc * np.interp(t, [0, 0.03, sec * 0.8, sec], [0, 1, 0.8, 0])


@register("foley")
def pencil(seed=0, length=1.0):
    """Pencil line: grainier and lower than the marker."""
    sec = 0.38 * length
    t = _t(sec)
    grain = 0.4 + 0.6 * _unit(dsp.lowpass(np.abs(dsp.noise(sec, seed)), 60))
    pe = dsp.bandpass(dsp.noise(sec, seed + 1), 1200, 4200) * (0.6 + 0.4 * np.sin(2 * np.pi * 18 * t)) * grain
    return pe * np.interp(t, [0, 0.02, sec * 0.8, sec], [0, 1, 0.8, 0])


@register("foley")
def paper(seed=0, length=1.0):
    """Paper rustle / document shuffle."""
    sec = 0.6 * length
    t = _t(sec)
    grain = _unit(dsp.lowpass(np.abs(dsp.noise(sec, seed + 2)), 25))
    nz = dsp.bandpass(dsp.noise(sec, seed), 900, 6000) * grain ** 1.5
    return nz * np.interp(t, [0, 0.05, sec * 0.7, sec], [0, 1, 0.6, 0])


@register("foley")
def clock(seed=0, length=1.0):
    """Tick-tock, four ticks over two seconds (countdowns)."""
    x = _canvas(2.0 * length)
    for k in range(int(4 * length)):
        _put(x, ins.tick(2300.0 if k % 2 == 0 else 1900.0, seed + k), k * 0.5)
    return x


@register("foley")
def power_up(seed=0, length=1.0):
    """Machine powers up: rising hum and a small chime."""
    sec = 0.9
    t = _t(sec)
    f = 55 * 3 ** (np.clip(t / 0.7, 0, 1) ** 0.7)
    ph = 2 * np.pi * np.cumsum(f) / SR
    hum = dsp.lowpass(np.tanh(1.5 * (np.sin(ph) + 0.4 * np.sin(2 * ph))), 900) * np.interp(t, [0, 0.1, 0.7, sec], [0, 0.7, 1, 0])
    _put(hum, _bell(midi_hz(81), 0.3), 0.62, 0.35)
    return _verb(hum, 1.0, 0.18)


@register("foley")
def power_down(seed=0, length=1.0):
    """Machine powers down: falling hum."""
    sec = 1.4
    t = _t(sec)
    f = 180 * (30 / 180) ** (np.clip(t / 1.2, 0, 1) ** 0.8)
    ph = 2 * np.pi * np.cumsum(f) / SR
    hum = dsp.lowpass(np.tanh(2 * (np.sin(ph) + 0.5 * np.sign(np.sin(2 * ph)))), 1200)
    return _verb(hum * np.interp(t, [0, 0.02, 1.1, sec], [0, 1, 0.6, 0]), 1.2, 0.2)


@register("foley")
def plug(seed=0, length=1.0):
    """Cable plugged in: plastic click and a low thump."""
    x = _canvas(0.3)
    _put(x, dsp.highpass(dsp.noise(0.006, seed), 1500) * 3, 0)
    _put(x, _glide(0.08, 380, 110) * dsp.env_exp(0.08, 0.03), 0.004)
    _put(x, dsp.bandpass(dsp.noise(0.04, seed + 1), 900, 3000) * dsp.env_exp(0.04, 0.01) * 1.2, 0.05)
    return np.tanh(1.5 * x)


@register("foley")
def rattle(seed=0, length=1.0):
    """Small objects rattling (pills, dice, beads)."""
    sec = 0.5 * length
    rng = np.random.default_rng(seed)
    x = _canvas(sec)
    at = 0.0
    while at < sec:
        c = dsp.bandpass(dsp.noise(0.004, int(rng.integers(1 << 30))), 2200, 7000) * dsp.env_exp(0.004, 0.0013, 0.0003)
        _put(x, c, at, 0.5 + 0.5 * rng.random())
        at += (1 / 60) * (1 + (rng.random() - 0.5) * 1.6)
    return x * np.interp(_t(sec), [0, 0.05, sec * 0.8, sec], [0, 1, 0.7, 0])


# ---------------------------------------------------------------- public API
def names(category: str | None = None, mood: str | None = None) -> list[str]:
    moods = {"light": ("light",), "neutral": ("light", "neutral"), "heavy": ("light", "neutral", "heavy")}
    allowed = moods.get(mood, None) if mood else None
    return [n for n, e in REGISTRY.items()
            if (category is None or e.category == category) and (allowed is None or e.mood in allowed)]


def _finish(x) -> np.ndarray:
    x = dsp.highpass(as_stereo(np.asarray(x, dtype=np.float32)), 20)
    tail = min(x.shape[1], n_of(0.004))
    if tail:
        x[:, -tail:] *= np.linspace(1, 0, tail)
    m = momentary(x)
    loud = float(np.max(m)) if len(m) else -70.0
    peak = float(np.max(np.abs(x))) + 1e-12
    gain = min(TARGET_MOMENTARY - loud, PEAK_CEILING - 20 * np.log10(peak))
    return (x * np.float32(db(gain))).astype(np.float32)


@lru_cache(maxsize=256)
def _make(name: str, seed: int, pitch: float, length: float) -> np.ndarray:
    if name not in REGISTRY:
        raise KeyError(f"unknown sfx {name!r}; run `vibesono sfx list`")
    x = REGISTRY[name].fn(seed=seed, length=length)
    x = np.asarray(x, dtype=np.float32)
    if abs(pitch - 1.0) > 1e-4:
        x = dsp.speed(x, pitch)
    out = _finish(x)
    out.setflags(write=False)
    return out


def make(name: str, seed: int = 0, pitch: float = 1.0, length: float = 1.0) -> np.ndarray:
    """Render an effect as stereo float32 at the library's common loudness."""
    return _make(name, int(seed), round(float(pitch), 4), round(float(length), 4))


def variant(name: str, k: int) -> np.ndarray:
    """Deterministic k-th variation (different noise, pitch within ±3%) to avoid machine-gun repeats."""
    if k == 0:
        return make(name)
    return make(name, seed=k, pitch=1 + 0.03 * (((k * 0.6180339) % 1) * 2 - 1))


def anchor_offset(name: str, audio: np.ndarray) -> float:
    """Seconds from the file start to the effect's sync moment.

    'start' effects sync on their first sample; 'peak' and 'end' effects (whooshes, risers,
    swells) sync on the loudest point of their smoothed envelope, which for a riser is the
    top of the rise rather than the end of its reverb tail.
    """
    if REGISTRY[name].anchor == "start":
        return 0.0
    w = n_of(0.03)
    env = np.convolve(np.max(np.abs(audio), axis=0), np.ones(w) / w, mode="same")
    return float(np.argmax(env) / SR)
