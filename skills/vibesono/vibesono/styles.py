"""Arrangement styles for background music under narration.

A style is a bar-by-bar pattern plus per-bus effects. Layers enter by energy (0..1), so one
style can go from a sparse intro to a full groove just by ramping a section's energy.
Melody parts are written to the "lead" layer, which ducks or rests under speech.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np

from .audio import midi_hz
from . import dsp, instruments as ins


@dataclass
class Style:
    name: str
    desc: str
    mood: str
    bpm: float
    bpm_range: tuple
    key: str
    progression: str
    layers: dict
    pattern: Callable
    fx: dict = field(default_factory=dict)        # bus -> fn(x, ctx) -> x
    gains: dict = field(default_factory=dict)     # bus -> dB
    swing: float = 0.5                            # 0.5 straight, ~0.6 swung
    swing16: bool = False
    keys: object = "epiano"                       # hits and final chord: epiano/piano/marimba or fn(hz, dur, vel)
    default_energy: float = 0.6
    pack: str = "core"                            # which add-on pack defined it (see packs.py)


def _hz(notes):
    return tuple(float(midi_hz(n)) for n in notes)


def _chord(ctx, bus, inst, beat, length, gain, low, high, layer, vel=0.6, spread=0.25, max_notes=4):
    notes = ctx.voicing(beat, low, high, max_notes)
    for i, n in enumerate(notes):
        pan = (i - (len(notes) - 1) / 2) * spread
        if inst == "epiano":
            a = ins.epiano(float(midi_hz(n)), ctx.sec(length), vel)
        elif inst == "piano":
            a = ins.piano(float(midi_hz(n)), ctx.sec(length), vel)
        elif inst == "marimba":
            a = ins.marimba(float(midi_hz(n)), ctx.sec(length), vel)
        elif inst == "pluck":
            a = ins.pluck(float(midi_hz(n)), ctx.sec(length), 0.5, 1.0, i)
        elif inst == "bell":
            a = ins.bell(float(midi_hz(n)), ctx.sec(length), vel)
        else:
            raise ValueError(inst)
        ctx.add(bus, a, beat, gain - 2.0 * np.log2(max(len(notes), 1)), pan, layer)


def _sustain(ctx, bus, kind, beat, length, gain, low, high, layer, **kw):
    notes = ctx.voicing(beat, low, high, kw.pop("max_notes", 4))
    dur = ctx.sec(length) + 0.05
    if kind == "strings":
        a = ins.strings(_hz(notes), dur, kw.get("attack", 0.35), kw.get("release", 0.6))
    else:
        a = ins.pad(_hz(notes), dur, kw.get("attack", 0.5), kw.get("release", 0.8), kw.get("cutoff", 1400.0))
    ctx.add(bus, a, beat, gain, None, layer, humanize=False)


def _melody(ctx, bar, inst, low, high, gain, step=0.5, density=0.45, phrase_bars=2, bright=0.6):
    if bar % phrase_bars:
        return
    steps = int(phrase_bars * ctx.bpb / step)
    motif = ctx.motif(steps, density, step)
    for beat, note, length in motif.realise(ctx.chord, ctx.key.scale, bar * ctx.bpb, step,
                                           (low + high) // 2, low, high):
        f = float(midi_hz(note))
        if inst == "pluck":
            a = ins.pluck(f, ctx.sec(length) + 0.2, bright, 1.0, note)
        elif inst == "marimba":
            a = ins.marimba(f, ctx.sec(length), 0.7)
        elif inst == "bell":
            a = ins.bell(f, ctx.sec(length), 0.6)
        elif inst == "piano":
            a = ins.piano(f, ctx.sec(length) + 0.3, 0.55)
        else:
            a = ins.soft_lead(f, ctx.sec(length))
        ctx.add("lead", a, beat, gain, 0.15, "lead")


def _bass_note(ctx, beat, length, gain, kind="bass", octave=0, layer="bass", **kw):
    m = ctx.bass_midi(beat) + 12 * octave
    f, dur = float(midi_hz(m)), ctx.sec(length)
    if kind == "synth":
        a = ins.synth_bass(f, dur, kw.get("cutoff", 500.0), kw.get("env_amt", 3.0), kw.get("decay", 0.18))
    elif kind == "sub":
        a = ins.sub(f, dur, kw.get("drive", 1.1))
    else:
        a = ins.bass(f, dur, kw.get("bright", 0.3), kw.get("decay", 0.9))
    ctx.add("bass", a, beat, gain, 0.0, layer)


# ---------------------------------------------------------------- warm
def _warm(ctx, bar):
    B = bar * ctx.bpb
    for beat, length, _ in ctx.spans(bar):
        if ctx.on("pad", beat):
            _sustain(ctx, "pad", "pad", beat, length, -5, 55, 72, "pad", cutoff=1300.0)
        if ctx.on("keys", beat):
            _chord(ctx, "keys", "epiano", beat, min(length, 3.5), -5, 57, 76, "keys", 0.5)
            if length >= 4 and ctx.on("comp", beat):
                _chord(ctx, "keys", "epiano", beat + 2.5, 0.6, -11, 57, 76, "keys", 0.32)
    if ctx.on("bass", B):
        _bass_note(ctx, B, 1.4, -5)
        _bass_note(ctx, B + 2.5, 0.45, -9)
    for e in range(8):
        b = B + e * 0.5
        if ctx.on("hats", b):
            ctx.add("drums", ins.hat(False, 0.0, bar * 8 + e), b, -15 if e % 2 else -19, 0.25 if e % 2 else -0.25, "hats")
    if ctx.on("kick", B):
        ctx.add("drums", ins.kick(0.22, 130.0, 46.0, 0.15), B, -4, 0, "kick")
        ctx.add("drums", ins.kick(0.22, 130.0, 46.0, 0.15), B + 2, -5, 0, "kick")
        if ctx.on("busy", B) and bar % 2:
            ctx.add("drums", ins.kick(0.22, 130.0, 46.0, 0.15), B + 2.5, -9, 0, "kick")
    if ctx.on("snare", B):
        for b in (B + 1, B + 3):
            ctx.add("drums", ins.snap(bar * 2 + int(b)), b, -9, 0.1, "snare")
            if ctx.on("busy", b):
                ctx.add("drums", ins.clap(0.18, bar * 2 + int(b)), b, -15, -0.1, "snare")
    if ctx.on("lead", B):
        _melody(ctx, bar, "pluck", 72, 88, -12)
    if ctx.on("shaker", B):
        for e in range(16):
            ctx.add("drums", ins.shaker(0.04, bar * 16 + e), B + e * 0.25, -22 if e % 2 else -25, 0.35, "shaker")


def _fx_keys_warm(x, ctx):
    x = dsp.chorus(x, 0.6, 1.8, 11, 0.25)
    x = dsp.delay(x, ctx.sec(0.75), 0.25, 0.12, extend=False)
    return dsp.reverb(x, 1.6, 0.24, tail=False)


# ---------------------------------------------------------------- lofi
def _lofi(ctx, bar):
    B = bar * ctx.bpb
    if ctx.on("texture", B):
        ctx.add("fx", ins.crackle(round(ctx.sec(ctx.bpb) + 0.2, 2), 14.0, bar), B, -27, 0, "texture", humanize=False)
    for beat, length, _ in ctx.spans(bar):
        if ctx.on("keys", beat):
            _chord(ctx, "keys", "epiano", beat, min(length, 3.0), -5, 52, 70, "keys", 0.42)
            if length >= 4 and ctx.on("comp", beat):
                _chord(ctx, "keys", "epiano", beat + 2.75, 0.7, -11, 52, 70, "keys", 0.3)
    if ctx.on("bass", B):
        _bass_note(ctx, B, 1.2, -5, bright=0.1)
        _bass_note(ctx, B + 2.5, 0.8, -8, bright=0.1)
    if ctx.on("kick", B):
        kick = ins.kick(0.2, 110.0, 50.0, 0.08, 1.4)
        ctx.add("drums", kick, B, -4, 0, "kick")
        ctx.add("drums", kick, B + 2.5, -6, 0, "kick")
        if ctx.on("busy", B) and bar % 2:
            ctx.add("drums", kick, B + 0.75, -10, 0, "kick")
        for b in (B + 1, B + 3):
            ctx.add("drums", ins.snare(200.0, 0.5, 0.14, bar), b, -8, 0.05, "kick")
        if bar % 2:
            ctx.add("drums", ins.rim(bar), B + 3.75, -16, -0.2, "kick")
    for e in range(8):
        b = B + e * 0.5
        if ctx.on("hats", b):
            ctx.add("drums", ins.hat(False, 0.03, bar * 8 + e), b, -17 - 3 * (e % 2) + ctx.rng.normal(0, 1.5), 0.2, "hats")
    if ctx.on("lead", B):
        _melody(ctx, bar, "bell", 74, 88, -15, density=0.3, phrase_bars=4)


def _fx_drums_lofi(x, ctx):
    return dsp.saturate(dsp.lowpass(x, 7500), 1.3)


def _fx_keys_lofi(x, ctx):
    x = dsp.lowpass(x, 4200)
    x = dsp.chorus(x, 0.35, 3.0, 14, 0.35)  # slow wow
    return dsp.reverb(x, 1.4, 0.22, tail=False)


# ---------------------------------------------------------------- bounce
def _bounce(ctx, bar):
    B = bar * ctx.bpb
    for beat, length, _ in ctx.spans(bar):
        if ctx.on("pad", beat):
            _sustain(ctx, "pad", "pad", beat, length, -9, 55, 72, "pad", cutoff=1200.0, attack=0.3)
    for e in range(8):
        b = B + e * 0.5
        if ctx.on("pizz", b):
            tones = ctx.voicing(b, 57, 74, 3)
            n = tones[(bar * 2 + e) % len(tones)] + (12 if e % 2 else 0)
            ctx.add("keys", ins.pizz(float(midi_hz(n)), ctx.sec(0.45), e), b, -6 if e % 2 == 0 else -8,
                    0.3 if e % 2 == 0 else -0.3, "pizz")
    if ctx.on("bass", B):
        _bass_note(ctx, B, 0.6, -6, bright=0.35, decay=0.3)
        _bass_note(ctx, B + 1.5, 0.35, -9, octave=1, bright=0.35, decay=0.25)
        _bass_note(ctx, B + 2, 0.6, -7, bright=0.35, decay=0.3)
    if ctx.on("snap", B):
        for b in (B + 1, B + 3):
            ctx.add("drums", ins.snap(bar * 2 + int(b)), b, -10, 0.1, "snap")
    if ctx.on("kick", B):
        for b in (B, B + 2):
            ctx.add("drums", ins.kick(0.14, 120.0, 50.0, 0.12), b, -7, 0, "kick")
    if ctx.on("shaker", B):
        sub = 4 if ctx.on("busy", B) else 2
        for e in range(ctx.bpb * sub):
            ctx.add("drums", ins.shaker(0.04, bar * 16 + e), B + e / sub, -19 if e % 2 else -23,
                    0.35 if e % 2 else -0.35, "shaker")
    if ctx.on("lead", B):
        _melody(ctx, bar, "marimba", 72, 88, -10, density=0.55)
    if ctx.on("glock", B):
        top = max(ctx.voicing(B, 72, 88, 3)) + 12
        ctx.add("lead", ins.bell(float(midi_hz(top)), 0.6, 0.6), B, -17, 0.3, "glock")


def _fx_keys_bounce(x, ctx):
    return dsp.reverb(x, 1.0, 0.18, tail=False)


def _fx_lead_echo(x, ctx):
    x = dsp.delay(x, ctx.sec(0.75), 0.22, 0.14, extend=False)
    return dsp.reverb(x, 1.4, 0.22, tail=False)


# ---------------------------------------------------------------- uplift
def _uplift(ctx, bar):
    B = bar * ctx.bpb
    for beat, length, _ in ctx.spans(bar):
        if ctx.on("strings", beat):
            _sustain(ctx, "pad", "strings", beat, length, -7, 55, 74, "strings")
        elif ctx.on("pad", beat):
            _sustain(ctx, "pad", "pad", beat, length, -7, 55, 72, "pad", cutoff=1700.0)
    for e in range(8):
        b = B + e * 0.5
        if ctx.on("arp", b):
            v = sorted(ctx.voicing(b, 60, 79, 3))
            seq = v + [v[0] + 12]
            n = seq[(0, 2, 1, 3, 0, 2, 1, 3)[e] % len(seq)]
            ctx.add("keys", ins.piano(float(midi_hz(n)), ctx.sec(0.9), 0.55), b, -9, 0.2 if e % 2 else -0.2, "arp")
    if ctx.on("bass", B):
        pulse = 0.5 if ctx.on("drive", B) else 1.0
        for k in range(int(ctx.bpb / pulse)):
            _bass_note(ctx, B + k * pulse, pulse * 0.8, -8 if k else -6, kind="synth", cutoff=600.0, env_amt=2.0)
    if ctx.on("kick", B):
        beats = range(4) if ctx.on("drive", B) else (0, 2)
        for k in beats:
            ctx.add("drums", ins.kick(0.25, 140.0, 47.0, 0.2), B + k, -4, 0, "kick")
    if ctx.on("clap", B):
        for b in (B + 1, B + 3):
            ctx.add("drums", ins.clap(0.2, bar + int(b)), b, -9, 0, "clap")
    for e in range(4):
        b = B + e + 0.5
        if ctx.on("hats", b):
            ctx.add("drums", ins.hat(True, 0.12, bar * 4 + e), b, -16, 0.2, "hats")
    if ctx.on("lead", B):
        _melody(ctx, bar, "bell", 76, 91, -13, density=0.4)
    if ctx.on("crash", B) and bar % 4 == 0:
        ctx.add("drums", ins.crash(1.6, bar), B, -17, -0.2, "crash")


def _fx_keys_uplift(x, ctx):
    x = dsp.delay(x, ctx.sec(0.75), 0.3, 0.15, extend=False)
    return dsp.reverb(x, 1.8, 0.22, tail=False)


# ---------------------------------------------------------------- hype
def _hype(ctx, bar):
    B = bar * ctx.bpb
    for beat, length, _ in ctx.spans(bar):
        if ctx.on("pad", beat):
            _sustain(ctx, "pad", "pad", beat, length, -9, 57, 72, "pad", cutoff=2200.0, attack=0.1)
    if ctx.on("kick", B):
        for k in range(ctx.bpb):
            ctx.add("drums", ins.kick(0.26, 160.0, 46.0, 0.3, 1.8), B + k, -2, 0, "kick", humanize=False)
    if ctx.on("bass", B):
        for k in range(ctx.bpb):
            _bass_note(ctx, B + k + 0.5, 0.4, -6, kind="synth", cutoff=700.0, env_amt=3.0)
    for k in range(ctx.bpb):
        if ctx.on("hats", B + k):
            ctx.add("drums", ins.hat(True, 0.18, bar * 4 + k), B + k + 0.5, -14, 0.2, "hats")
    if ctx.on("busy", B):
        for e in range(16):
            ctx.add("drums", ins.hat(False, 0.03, bar * 16 + e), B + e * 0.25, -21 if e % 2 else -24, -0.3, "hats")
    if ctx.on("clap", B):
        for b in (B + 1, B + 3):
            ctx.add("drums", ins.clap(0.2, bar + int(b)), b, -7, 0, "clap")
    if ctx.on("stabs", B):
        for k in range(ctx.bpb):
            for i, n in enumerate(ctx.voicing(B + k, 60, 76, 3)):
                ctx.add("keys", ins.supersaw(float(midi_hz(n)), ctx.sec(0.3), 7, 20.0, i), B + k + 0.5, -13,
                        None, "stabs")
    if ctx.on("lead", B):
        _melody(ctx, bar, "pluck", 72, 88, -11, density=0.6, bright=0.85)


def _pump(x, ctx, depth=6.0):
    return x * ctx.pump(depth)[None, :x.shape[1]]


# ---------------------------------------------------------------- ambient
def _ambient(ctx, bar):
    B = bar * ctx.bpb
    for beat, length, _ in ctx.spans(bar):
        if ctx.on("pad", beat):
            _sustain(ctx, "pad", "pad", beat, length, -4, 55, 74, "pad", attack=1.2, release=2.0, cutoff=1100.0)
        if ctx.on("strings", beat):
            _sustain(ctx, "pad", "strings", beat, length, -13, 55, 74, "strings", attack=0.8, release=1.2)
        if ctx.on("drone", beat):
            ctx.add("bass", ins.sub(float(midi_hz(ctx.bass_midi(beat))), ctx.sec(length) + 0.3, 1.0), beat, -13, 0,
                    "drone", humanize=False)
    if ctx.on("air", B):
        ctx.add("fx", ins.air(round(ctx.sec(ctx.bpb) + 1.0, 2), bar), B, -24, None, "air", humanize=False)
    if ctx.on("bells", B):
        for _ in range(int(ctx.rng.integers(1, 4))):
            b = B + float(ctx.rng.integers(0, ctx.bpb * 2)) / 2
            pcs = ctx.chord(b).pcs
            n = int(ctx.rng.choice([p for p in range(76, 94) if p % 12 in pcs]))
            ctx.add("lead", ins.bell(float(midi_hz(n)), 1.2, 0.5), b, -17, float(ctx.rng.uniform(-0.6, 0.6)), "bells")
    if ctx.on("lead", B):
        _melody(ctx, bar, "piano", 64, 81, -11, density=0.25, phrase_bars=4)


def _fx_big_room(x, ctx):
    return dsp.reverb(x, 3.5, 0.4, 0.03, 0.6, tail=False)


# ---------------------------------------------------------------- tension
def _tension(ctx, bar):
    B = bar * ctx.bpb
    for beat, length, _ in ctx.spans(bar):
        if ctx.on("pad", beat):
            _sustain(ctx, "pad", "pad", beat, length, -7, 50, 67, "pad", cutoff=900.0, attack=0.8)
    if ctx.on("pulse", B):
        for e in range(ctx.bpb * 2):
            _bass_note(ctx, B + e * 0.5, 0.4, -5 if e % 4 == 0 else -8, kind="synth", layer="pulse",
                       cutoff=380.0, env_amt=1.5, decay=0.12)
    for e in range(ctx.bpb * 2):
        b = B + e * 0.5
        if ctx.on("tick", b):
            ctx.add("drums", ins.tick(2300.0 if e % 2 == 0 else 1900.0, e), b, -21 if e % 2 else -19, 0.3, "tick")
    if ctx.on("kick", B):
        for b in (B, B + 2):
            ctx.add("drums", ins.kick(0.2, 100.0, 45.0, 0.05, 1.3), b, -7, 0, "kick")
    if ctx.on("hats", B):
        for e in range(16):
            ctx.add("drums", ins.hat(False, 0.025, bar * 16 + e), B + e * 0.25, -24, -0.3, "hats")
    if ctx.on("ostinato", B):
        pcs = sorted(set(ctx.chord(B).pcs) | set(ctx.key.pentatonic))
        notes = [p for p in range(64, 80) if p % 12 in pcs][:5]
        for e in range(16):
            n = notes[(0, 2, 1, 3, 4, 3, 2, 1)[e % 8] % len(notes)]
            ctx.add("lead", ins.pluck(float(midi_hz(n)), ctx.sec(0.3), 0.45, 0.4, e), B + e * 0.25, -14,
                    0.2 if e % 2 else -0.2, "ostinato")
    if ctx.on("riser", B) and bar % 4 == 3:
        sweep = dsp.band_sweep(ctx.sec(ctx.bpb), 400, 6000, bar, 1.0, 2.0)
        sweep = sweep * np.linspace(0, 1, sweep.shape[1], dtype=np.float32) ** 2
        ctx.add("fx", sweep, B, -20, None, "riser", humanize=False)


def _fx_tension(x, ctx):
    return dsp.reverb(x, 1.6, 0.22, tail=False)


def _fx_drums_glue(x, ctx):
    return dsp.compress(x, -16, 2.5, 8, 120)


def _fx_bass_dark(x, ctx):
    return dsp.lowpass(x, 900)


def _fx_pad_room(x, ctx):
    return dsp.reverb(x, 2.6, 0.32, 0.02, 0.6, tail=False)


def _fx_fx_room(x, ctx):
    return dsp.reverb(x, 2.0, 0.2, tail=False)


STYLES: dict[str, Style] = {}


def add(style: Style) -> Style:
    """Register a style. Add-on packs use this too; redefining an existing name is an error."""
    if style.name in STYLES:
        raise ValueError(f"style {style.name!r} is already defined")
    STYLES[style.name] = style
    return style


_add = add


_add(Style(
    "warm", "Warm electric-piano groove; calm, friendly explainer default.", "light",
    96, (84, 108), "C major", "IVmaj7 V7 iii7 vi7",
    {"pad": 0.0, "keys": 0.15, "bass": 0.35, "comp": 0.4, "hats": 0.45, "kick": 0.55, "snare": 0.55,
     "busy": 0.7, "lead": 0.75, "shaker": 0.85},
    _warm,
    fx={"drums": _fx_drums_glue, "bass": _fx_bass_dark, "keys": _fx_keys_warm, "pad": _fx_pad_room,
        "lead": _fx_lead_echo, "fx": _fx_fx_room},
    gains={"drums": -2, "bass": -3, "keys": -4, "pad": -6, "lead": -4, "fx": -4},
    swing=0.53, keys="epiano"))

_add(Style(
    "lofi", "Dusty swung beat with jazzy 7th/9th chords and vinyl crackle; relaxed study vibe.", "light",
    82, (70, 92), "F major", "ii9 V7 Imaj9 vi9",
    {"texture": 0.0, "keys": 0.1, "bass": 0.3, "comp": 0.35, "kick": 0.4, "hats": 0.45, "busy": 0.7, "lead": 0.7},
    _lofi,
    fx={"drums": _fx_drums_lofi, "bass": _fx_bass_dark, "keys": _fx_keys_lofi, "lead": _fx_lead_echo,
        "fx": lambda x, ctx: x},
    gains={"drums": -2, "bass": -3, "keys": -3, "lead": -5, "fx": 0},
    swing=0.6, swing16=False, keys="epiano"))

_add(Style(
    "bounce", "Playful pizzicato and marimba with snaps; light comedy, 'look at this' energy.", "light",
    112, (100, 124), "F major", "I vi IV V",
    {"pizz": 0.0, "pad": 0.0, "bass": 0.25, "snap": 0.35, "kick": 0.45, "shaker": 0.5, "lead": 0.6, "busy": 0.75,
     "glock": 0.85},
    _bounce,
    fx={"drums": _fx_drums_glue, "bass": _fx_bass_dark, "keys": _fx_keys_bounce, "pad": _fx_pad_room,
        "lead": _fx_lead_echo, "fx": _fx_fx_room},
    gains={"drums": -3, "bass": -3, "keys": -2, "pad": -6, "lead": -4, "fx": -4},
    keys="marimba"))

_add(Style(
    "uplift", "Bright piano arpeggios, claps and pads; tech / product / 'you can do it' optimism.", "light",
    110, (96, 124), "D major", "I V vi IV",
    {"pad": 0.0, "arp": 0.2, "bass": 0.4, "hats": 0.5, "kick": 0.55, "clap": 0.55, "strings": 0.7,
     "lead": 0.75, "drive": 0.8, "crash": 0.8},
    _uplift,
    fx={"drums": _fx_drums_glue, "bass": _fx_bass_dark, "keys": _fx_keys_uplift, "pad": _fx_pad_room,
        "lead": _fx_lead_echo, "fx": _fx_fx_room},
    gains={"drums": -2, "bass": -4, "keys": -3, "pad": -5, "lead": -4, "fx": -4},
    keys="piano"))

_add(Style(
    "hype", "Four-on-the-floor with offbeat bass and supersaw stabs, sidechain pump; showcase, hooks.", "neutral",
    126, (118, 132), "A minor", "i VI III VII",
    {"pad": 0.0, "kick": 0.2, "bass": 0.3, "hats": 0.4, "clap": 0.5, "stabs": 0.55, "busy": 0.7, "lead": 0.8},
    _hype,
    fx={"drums": _fx_drums_glue, "bass": lambda x, c: _pump(_fx_bass_dark(x, c), c, 5.0),
        "keys": lambda x, c: _pump(dsp.reverb(x, 1.2, 0.18, tail=False), c),
        "pad": lambda x, c: _pump(_fx_pad_room(x, c), c, 8.0), "lead": _fx_lead_echo, "fx": _fx_fx_room},
    gains={"drums": -1, "bass": -3, "keys": -4, "pad": -6, "lead": -5, "fx": -4},
    keys="piano", default_energy=0.7))

_add(Style(
    "ambient", "Slow pads, bells and air, no drums; reflective moments, secrets, before a reveal.", "light",
    70, (50, 90), "D major", "Iadd9 IVmaj7 vi9 IVmaj7",
    {"pad": 0.0, "air": 0.2, "bells": 0.3, "drone": 0.4, "lead": 0.55, "strings": 0.7},
    _ambient,
    fx={"bass": _fx_bass_dark, "pad": _fx_big_room, "lead": _fx_lead_echo, "fx": _fx_big_room},
    gains={"bass": -4, "pad": -3, "lead": -4, "fx": -2},
    keys="piano", default_energy=0.4))

_add(Style(
    "tension", "Pulsing bass, clock ticks and a dark pad; curious suspense without alarm sounds.", "neutral",
    100, (84, 120), "D minor", "i VI i VII",
    {"pad": 0.0, "pulse": 0.1, "tick": 0.25, "kick": 0.5, "hats": 0.6, "ostinato": 0.7, "riser": 0.85},
    _tension,
    fx={"drums": _fx_drums_glue, "bass": _fx_bass_dark, "pad": _fx_pad_room, "lead": _fx_tension,
        "fx": _fx_fx_room},
    gains={"drums": -3, "bass": -3, "pad": -5, "lead": -5, "fx": -4},
    keys="piano", default_energy=0.5))


def rest(ctx, bar):
    """No music (a deliberate hole)."""


_add(Style("rest", "Silence: leave a hole in the music (only hits and tails sound).", "light",
           90, (40, 200), "C major", "I", {}, rest))


def get(name: str) -> Style:
    if name not in STYLES:
        raise KeyError(f"unknown style {name!r}; choose from {', '.join(STYLES)}")
    return STYLES[name]
