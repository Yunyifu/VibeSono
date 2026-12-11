"""Score-to-picture engine: a JSON score in, a music bed (and stems) out.

The score names sync points (seconds, frames, voice words, subtitle cues) and splits the piece
into sections. Each section's tempo is fitted so its end lands exactly on a bar downbeat, which
is where the next section starts, so the punchline, chapter card or final chord falls on the
music's strongest beat. See references/score-format.md for every field.
"""
from __future__ import annotations

import json
import zlib
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .audio import SR, db, fade, midi_hz, n_of, place, write_wav
from . import dsp, instruments as ins, loudness, sfx as sfxlib, styles, theory
from .timing import Timing

BUSES = ("drums", "bass", "keys", "pad", "lead", "fx")
END_KINDS = ("ring", "cut", "riser", "tape-stop", "fade", "final")
START_KINDS = ("none", "hit", "swell", "soft")


@dataclass
class SectionPlan:
    index: int
    name: str
    style: styles.Style
    t0: float
    t1: float
    bpm: float
    bpb: int
    beats: float
    bars: int
    fitted: bool
    land: str
    key: theory.Key
    chords: list
    progression: str
    energy: tuple
    start: list
    end: list
    gap_beats: float
    seed: int
    layers: dict = field(default_factory=dict)
    mute: list = field(default_factory=list)
    solo: list = field(default_factory=list)
    humanize: float = 0.004
    melody: str = "duck"
    lead_duck_db: float = -8.0
    gain_db: float = 0.0
    bus_gains: dict = field(default_factory=dict)
    riser_beats: float = 4.0
    bpm_hint: float = 0.0

    @property
    def beat_sec(self) -> float:
        return 60.0 / self.bpm

    @property
    def cut_at(self) -> float | None:
        return self.t1 - self.gap_beats * self.beat_sec if "cut" in self.end else None


@dataclass
class Plan:
    duration: float
    fps: float | None
    markers: dict
    sections: list
    hits: list
    master: dict
    timing: Timing
    speech: list
    seed: int
    warnings: list = field(default_factory=list)


# ---------------------------------------------------------------- planning
def load_spec(src) -> tuple[dict, Path]:
    if isinstance(src, dict):
        return src, Path(".")
    p = Path(src)
    return json.loads(p.read_text(encoding="utf-8")), p.resolve().parent


def _as_list(v, default):
    if v is None:
        return list(default)
    return [v] if isinstance(v, str) else list(v)


def fit_tempo(span: float, hint: float, lo: float, hi: float, unit_beats: float) -> tuple[float, int]:
    """Pick a whole number of units (bars, half bars or beats) so the span fits near `hint` BPM."""
    est = max(1.0, span * hint / 60.0 / unit_beats)
    cands = {max(1, int(np.floor(est)) + d) for d in (-1, 0, 1, 2)}

    def score(units):
        bpm = units * unit_beats * 60.0 / span
        return (0 if lo - 1e-6 <= bpm <= hi + 1e-6 else 1, abs(np.log(bpm / hint)))
    units = min(sorted(cands), key=score)
    return units * unit_beats * 60.0 / span, units


def plan(spec: dict, base_dir: Path | str = ".") -> Plan:
    base = Path(base_dir)
    timing = Timing(voice=spec.get("voice"), srt=spec.get("srt"), fps=spec.get("fps"),
                    duration=spec.get("duration"), markers=spec.get("markers"),
                    quantize=spec.get("quantize", True), base_dir=base)
    duration = timing.duration
    seed = int(spec.get("seed", 1))
    warnings: list[str] = []
    raw = spec.get("sections") or [{"style": "warm"}]
    sections = []
    prev_t1 = 0.0
    for i, s in enumerate(raw):
        t0 = timing.resolve(s["from"]) if "from" in s else prev_t1
        nxt = raw[i + 1] if i + 1 < len(raw) else None
        t1 = timing.resolve(s.get("to", nxt.get("from", "end") if nxt else "end"))
        t1 = min(t1, duration)
        if t1 - t0 < 0.2:
            raise ValueError(f"section {i + 1} is too short ({t0:.2f}s -> {t1:.2f}s)")
        if t0 < prev_t1 - 1e-6:
            warnings.append(f"section {i + 1} starts {prev_t1 - t0:.2f}s before the previous one ends (overlap)")
        st = styles.get(s.get("style", "warm"))
        k = theory.key(s.get("key", st.key))
        bpb = int(s.get("beats_per_bar", 4))
        end = _as_list(s.get("end"), ["final"] if (nxt is None and t1 < duration - 0.5) else ["ring"])
        start = _as_list(s.get("start"), ["none"])
        for e in end:
            if e not in END_KINDS:
                raise ValueError(f"section {i + 1}: end {e!r} not in {END_KINDS}")
        for e in start:
            if e not in START_KINDS:
                raise ValueError(f"section {i + 1}: start {e!r} not in {START_KINDS}")
        hint = float(s.get("bpm", st.bpm))
        lo, hi = s.get("bpm_range") or ((hint * 0.88, hint * 1.12) if "bpm" in s else st.bpm_range)
        span = t1 - t0
        at_end = t1 >= duration - 1e-6 and "final" not in end
        land = s.get("land", "free" if at_end else "auto")
        units_of = {"bar": bpb, "half": bpb / 2, "beat": 1}
        if land not in ("auto", "free") and land not in units_of:
            raise ValueError(f"section {i + 1}: land {land!r} not in auto, bar, half, beat, free")
        if "bars" in s and land != "free":
            land = "bar"
            bpm, fitted = int(s["bars"]) * bpb * 60.0 / span, True
        elif land == "free":
            bpm, fitted = hint, False
        else:
            # auto: the strongest line (bar, then half bar, then beat) whose fitted tempo stays in range
            tries = ["bar", "half", "beat"] if land == "auto" else [land]
            first = None
            for cand in tries:
                bpm, _ = fit_tempo(span, hint, lo, hi, units_of[cand])
                first = first or (cand, bpm)
                if lo - 1e-6 <= bpm <= hi + 1e-6:
                    land = cand
                    break
            else:
                land, bpm = first
                warnings.append(f"section {i + 1}: fitted {bpm:.1f} BPM is outside {lo:.0f}-{hi:.0f} "
                                f"({span:.2f}s is short); widen bpm_range, change bpm or merge sections")
            fitted = True
        beats = span * bpm / 60.0
        prog_text = s.get("progression", st.progression)
        chords = theory.progression(prog_text, k, bpb)
        e = s.get("energy", st.default_energy)
        energy = (float(e[0]), float(e[-1])) if isinstance(e, (list, tuple)) else (float(e), float(e))
        sec_seed = zlib.crc32(f"{seed}:{i}:{st.name}".encode()) % (2 ** 31)
        sections.append(SectionPlan(
            index=i + 1, name=s.get("name", f"{i + 1}"), style=st, t0=t0, t1=t1, bpm=bpm, bpb=bpb, beats=beats,
            bars=int(np.ceil(beats / bpb - 1e-6)), fitted=fitted, land=land, key=k, chords=chords,
            progression=prog_text if isinstance(prog_text, str) else " ".join(prog_text),
            energy=energy, start=start, end=end, gap_beats=float(s.get("gap", 0.5)), seed=sec_seed,
            layers=dict(s.get("layers", {})), mute=list(s.get("mute", [])), solo=list(s.get("solo", [])),
            humanize=float(s.get("humanize", 0.004)), melody=s.get("melody", spec.get("melody", "duck")),
            lead_duck_db=float(s.get("lead_duck_db", -8.0)), gain_db=float(s.get("gain_db", 0.0)),
            bus_gains=dict(s.get("mix", {})), riser_beats=float(s.get("riser_beats", 4.0)), bpm_hint=hint))
        prev_t1 = t1
    hits = []
    for h in spec.get("hits", []):
        hits.append({**h, "t": timing.resolve(h["at"])})
    speech = timing.speech() if timing.segments or timing.cues else []
    master = {"lufs": -16.0, "true_peak": -1.0, "pocket": bool(speech) or bool(spec.get("voice")),
              "fade_out": 0.4, "highpass": 30.0, **spec.get("master", {})}
    return Plan(duration, timing.fps, timing.markers(), sections, hits, master, timing, speech, seed, warnings)


# ---------------------------------------------------------------- section context
class Ctx:
    """What a style pattern sees: beats, chords, energy, and `add()` to place sounds."""

    def __init__(self, sec: SectionPlan, p: Plan, origin: float, n: int):
        self.s, self.plan, self.style = sec, p, sec.style
        self.key, self.bpb = sec.key, sec.bpb
        self.origin = origin
        self.n = n
        self.body = {b: np.zeros((2, n), np.float32) for b in BUSES}
        self.accent = {b: np.zeros((2, n), np.float32) for b in BUSES}
        self.rng = np.random.default_rng(sec.seed)
        self._hum = np.random.default_rng(sec.seed + 1)
        self._last_voicing: dict = {}
        self._voicings: dict = {}
        self._motifs: dict = {}
        self.kick_times: list[float] = []

    # time ------------------------------------------------------------------
    def sec(self, beats: float) -> float:
        return beats * self.s.beat_sec

    def time(self, beat: float) -> float:
        whole = np.floor(beat + 1e-9)
        frac = beat - whole
        sw = self.style.swing
        if sw != 0.5:
            if self.style.swing16:
                q = frac * 2
                qw = np.floor(q + 1e-9)
                if abs(q - qw - 0.5) < 1e-6:
                    frac = (qw + sw) / 2
            elif abs(frac - 0.5) < 1e-6:
                frac = sw
        return self.s.t0 + (whole + frac) * self.s.beat_sec

    def energy(self, beat: float) -> float:
        e0, e1 = self.s.energy
        return e0 + (e1 - e0) * float(np.clip(beat / max(self.s.beats, 1e-9), 0, 1))

    def on(self, layer: str, beat: float) -> bool:
        if layer in self.s.mute or (self.s.solo and layer not in self.s.solo):
            return False
        thr = self.s.layers.get(layer, self.style.layers.get(layer, 0.0))
        return self.energy(beat) >= thr - 1e-9

    # harmony ---------------------------------------------------------------
    def _bar_chords(self, bar: int):
        return self.s.chords[bar % len(self.s.chords)]

    def spans(self, bar: int):
        out = []
        bc = self._bar_chords(bar)
        for i, (off, ch) in enumerate(bc):
            nxt = bc[i + 1][0] if i + 1 < len(bc) else self.bpb
            beat = bar * self.bpb + off
            length = min(nxt - off, self.s.beats - beat)
            if length > 1e-6:
                out.append((beat, length, ch))
        return out

    def _chord_and_start(self, beat: float):
        bar = int(np.floor(beat / self.bpb + 1e-9))
        off = beat - bar * self.bpb
        cur = None
        for o, ch in self._bar_chords(bar):
            if off + 1e-9 >= o or cur is None:
                cur, start = ch, bar * self.bpb + o
        return cur, start

    def chord(self, beat: float) -> theory.Chord:
        return self._chord_and_start(beat)[0]

    def voicing(self, beat: float, low: int, high: int, max_notes: int = 4) -> list[int]:
        ch, start = self._chord_and_start(beat)
        k = (round(start, 4), low, high, max_notes)
        if k not in self._voicings:
            prev = self._last_voicing.get((low, high, max_notes))
            v = theory.voice(ch, prev, low, high, max_notes)
            self._last_voicing[(low, high, max_notes)] = v
            self._voicings[k] = v
        return self._voicings[k]

    def bass_midi(self, beat: float) -> int:
        return theory.bass_note(self.chord(beat), 28, 43)

    def motif(self, steps: int, density: float, step: float) -> theory.Motif:
        k = (steps, round(density, 3), step)
        if k not in self._motifs:
            self._motifs[k] = theory.Motif.make(self.s.seed * 31 + steps * 7 + int(density * 100), steps, density, step)
        return self._motifs[k]

    # placing ---------------------------------------------------------------
    def add(self, bus: str, audio, beat: float, gain_db: float = 0.0, pan: float | None = 0.0,
            layer: str | None = None, humanize: bool = True):
        if beat < -1e-9 or beat >= self.s.beats - 1e-6:
            return
        t = self.time(beat)
        cut = self.s.cut_at
        if cut is not None and t >= cut - 1e-6:
            return
        h = self.s.humanize
        if humanize and h > 0 and layer != "kick":
            t += float(np.clip(self._hum.normal(0, h), -2 * h, 2 * h))
            gain_db += float(np.clip(self._hum.normal(0, 0.7), -1.5, 1.5))
        if bus == "lead" and self.plan.speech and self.s.melody != "on":
            if self.s.melody == "off":
                return
            if any(a - 0.1 <= t < b for a, b in self.plan.speech):
                if self.s.melody == "gaps":
                    return
                gain_db += self.s.lead_duck_db
        if layer == "kick":
            self.kick_times.append(t)
        place(self.body[bus], audio, t - self.origin, gain_db, pan)

    def add_at(self, bus: str, audio, t: float, gain_db: float = 0.0, pan: float | None = 0.0):
        """Place an accent (start hit, final chord, riser) at an absolute time, outside the body."""
        place(self.accent[bus], audio, t - self.origin, gain_db, pan)

    def pump(self, depth_db: float = 6.0) -> np.ndarray:
        """Sidechain-style gain curve that dips on every kick and recovers within about half a beat."""
        g = np.zeros(self.n)
        rec = n_of(0.6 * self.s.beat_sec)
        pre = n_of(0.004)
        shape = -depth_db * (1 - np.linspace(0, 1, rec)) ** 2
        for kt in self.kick_times:
            s = n_of(kt - self.origin) if kt >= self.origin else 0
            e = min(self.n, s + rec)
            if e > s:
                g[s:e] = np.minimum(g[s:e], shape[:e - s])
            a = max(0, s - pre)
            if s > a:
                g[a:s] = np.minimum(g[a:s], np.linspace(0, -depth_db, s - a))
        return db(g).astype(np.float32)


# ---------------------------------------------------------------- accents
def _keys_note(kind, m: int, dur: float, vel: float = 0.6):
    f = float(midi_hz(m))
    if callable(kind):  # a style may bring its own instrument: fn(hz, dur, vel) -> audio
        return kind(f, dur, vel)
    if kind == "piano":
        return ins.piano(f, dur, vel)
    if kind == "marimba":
        return ins.marimba(f, dur, vel)
    return ins.epiano(f, dur, vel)


def _start_hit(ctx: Ctx):
    s, t = ctx.s, ctx.s.t0
    ch = ctx.chord(0)
    ctx.add_at("drums", ins.kick(0.3, 150.0, 45.0, 0.2), t, -3)
    ctx.add_at("drums", ins.crash(1.8, s.seed), t, -14, -0.2)
    ctx.add_at("bass", ins.bass(float(midi_hz(theory.bass_note(ch))), ctx.sec(2), 0.2, 1.5), t, -5)
    for i, m in enumerate(theory.voice(ch, None, 55, 76, 4)):
        ctx.add_at("keys", _keys_note(ctx.style.keys, m, ctx.sec(1.5)), t, -9, (i - 1.5) * 0.25)


def _start_swell(ctx: Ctx):
    sw = sfxlib.make("reverse_swell")
    off = sfxlib.anchor_offset("reverse_swell", sw)
    ctx.add_at("fx", sw, ctx.s.t0 - off, -10)


def _final(ctx: Ctx):
    s, p = ctx.s, ctx.plan
    t = s.t1
    ring = float(np.clip(p.duration - t + 0.3, 1.0, 9.0))
    tonic = theory.chord("Iadd9" if not s.key.is_minor else "iadd9", s.key)
    notes = theory.voice(tonic, None, 50, 79, 5)
    for i, m in enumerate(sorted(set(notes + [notes[0] + 12]))):
        ctx.add_at("keys", _keys_note(ctx.style.keys, m, ring, 0.55), t, -13, (i - 2.5) * 0.2)
    ctx.add_at("pad", ins.pad(tuple(float(midi_hz(m)) for m in notes[:4]), ring, 0.2, 1.0, 1400.0), t, -9, None)
    ctx.add_at("bass", ins.bass(float(midi_hz(theory.bass_note(tonic))), ring * 0.8, 0.2, 2.0), t, -10)
    if s.style.name not in ("ambient", "rest"):
        ctx.add_at("drums", ins.kick(0.3, 140.0, 45.0, 0.2), t, -7)
        ctx.add_at("drums", ins.crash(2.2, s.seed + 3), t, -16, 0.2)


def _riser(ctx: Ctx):
    s = ctx.s
    target = s.cut_at if s.cut_at is not None else s.t1
    length = min(ctx.sec(s.riser_beats), target - s.t0)
    if length < 0.3:
        return
    sweep = dsp.band_sweep(length, 300, 7000, s.seed, 1.0, 1.6)
    sweep = sweep * np.linspace(0, 1, sweep.shape[1], dtype=np.float32) ** 2.2
    ctx.add_at("fx", sweep, target - length, -13 + 4 * ctx.energy(s.beats))


# ---------------------------------------------------------------- rendering
def _render_section(sec: SectionPlan, p: Plan) -> tuple[float, dict]:
    pre = 3.0
    tail = (p.duration - sec.t1 + 0.5) if "final" in sec.end else (6.0 if sec.style.name == "ambient" else 4.0)
    origin = sec.t0 - pre
    end_abs = min(p.duration + 0.5, sec.t1 + tail)
    ctx = Ctx(sec, p, origin, n_of(end_abs - origin))
    for bar in range(sec.bars):
        sec.style.pattern(ctx, bar)
    if "hit" in sec.start:
        _start_hit(ctx)
    if "swell" in sec.start:
        _start_swell(ctx)
    if "final" in sec.end:
        _final(ctx)
    if "riser" in sec.end:
        _riser(ctx)
    out = {}
    for b in BUSES:
        body, acc = ctx.body[b], ctx.accent[b]
        has_body, has_acc = bool(np.any(body)), bool(np.any(acc))
        if not (has_body or has_acc):
            continue
        fx = sec.style.fx.get(b, lambda x, c: x)
        if has_body:
            body = fx(body, ctx)
            if "soft" in sec.start:
                s0 = n_of(sec.t0 - origin)
                body[:, s0:s0 + n_of(ctx.sec(1))] *= np.linspace(0, 1, len(body[0, s0:s0 + n_of(ctx.sec(1))]))
            if sec.cut_at is not None:
                c = n_of(sec.cut_at - origin)
                f = n_of(0.025)
                body[:, max(0, c - f):c] *= np.linspace(1, 0, c - max(0, c - f))
                body[:, c:] = 0
            if "tape-stop" in sec.end:
                length = min(0.7, ctx.sec(1.5))
                body = dsp.tape_stop(body, sec.t1 - length - origin, length)
            if "fade" in sec.end:
                e = n_of(sec.t1 - origin)
                f = min(e, n_of(ctx.sec(sec.bpb)))
                body[:, e - f:e] *= np.linspace(1, 0, f) ** 1.5
                body[:, e:] = 0
        if has_acc:
            acc = fx(acc, ctx)
        x = (body if has_body else 0) + (acc if has_acc else 0)
        x = np.asarray(x, dtype=np.float32)[:, :ctx.n]
        x *= np.float32(db(sec.style.gains.get(b, 0.0) + sec.bus_gains.get(b, 0.0) + sec.gain_db))
        x = fade(x, 0, 0.05)
        out[b] = x
    return origin, out


def _render_hit(h: dict, buses: dict, p: Plan):
    t, g, pan = h["t"], float(h.get("gain_db", -6.0)), h.get("pan")
    inst = h.get("inst")
    if inst == "crash":
        place(buses["drums"], ins.crash(1.8, int(h.get("seed", 0))), t, g, pan)
    elif inst == "kick":
        place(buses["drums"], ins.kick(0.3, 150.0, 45.0, 0.2), t, g, pan)
    elif inst == "sub":
        place(buses["bass"], ins.sub(45.0, 1.2, 1.4), t, g, pan)
    elif inst is not None:
        raise ValueError(f"unknown hit instrument {inst!r} (crash, kick, sub, or use 'sfx')")
    else:
        name = h.get("sfx", "impact_soft")
        a = sfxlib.make(name, int(h.get("seed", 0)), float(h.get("pitch", 1.0)))
        off = sfxlib.anchor_offset(name, a) if h.get("anchor", "auto") == "auto" else 0.0
        place(buses["fx"], a, t - off, g, pan)


def render(p: Plan, log=print) -> tuple[np.ndarray, dict, dict]:
    """Render the plan -> (master (2, n), stems {bus: (2, n)}, report)."""
    n = n_of(p.duration)
    buses = {b: np.zeros((2, n), np.float32) for b in BUSES}
    for sec in p.sections:
        log(f"  section {sec.index} {sec.style.name}: {sec.t0:.2f}-{sec.t1:.2f}s, {sec.bpm:.2f} BPM, {sec.bars} bars")
        origin, out = _render_section(sec, p)
        for b, x in out.items():
            place(buses[b], x, origin)
    for h in p.hits:
        _render_hit(h, buses, p)
    mix = sum(buses.values())
    m = p.master
    mix = dsp.highpass(mix, float(m["highpass"]), order=2)
    if m.get("pocket"):
        mix = dsp.eq(mix, [("peak", 3000.0, -2.5, 0.8), ("peak", 420.0, -1.5, 1.0)])
    pre = loudness.integrated(mix)
    if np.isfinite(pre):
        mix = mix * np.float32(db(-20.0 - pre))
        mix = dsp.compress(mix, -24.0, 1.6, 25, 250, 8.0)
    mix = fade(mix, 0.0, float(m.get("fade_out", 0.4)))
    raw = loudness.integrated(mix)
    out, meas = loudness.master(mix, float(m["lufs"]), float(m["true_peak"]))
    gain = db(meas["integrated_lufs"] - raw) if np.isfinite(raw) else 1.0
    if np.isfinite(pre):
        gain = gain * db(-20.0 - pre)
    stems = {b: (x * np.float32(gain)) for b, x in buses.items() if np.any(x)}
    report = {"duration": round(p.duration, 3), "markers": {k: round(v, 3) for k, v in p.markers.items()},
              "sections": [section_summary(s) for s in p.sections], "loudness": meas, "warnings": p.warnings}
    return out, stems, report


def section_summary(s: SectionPlan) -> dict:
    return {"section": s.index, "name": s.name, "style": s.style.name, "from": round(s.t0, 3), "to": round(s.t1, 3),
            "bpm": round(s.bpm, 2), "bpm_hint": s.bpm_hint, "beats": round(s.beats, 3), "bars": s.bars,
            "fitted": s.fitted, "land": s.land, "key": str(s.key), "progression": s.progression,
            "energy": list(s.energy), "start": s.start, "end": s.end,
            "cut_at": round(s.cut_at, 3) if s.cut_at is not None else None}


def describe(p: Plan) -> str:
    """Human/agent-readable plan: where every section, downbeat and hit lands."""
    fps = p.fps
    fr = (lambda t: f" (f{round(t * fps)})") if fps else (lambda t: "")
    lines = [f"duration {p.duration:.3f}s{fr(p.duration)}, {len(p.sections)} section(s), "
             f"{len(p.speech)} speech span(s), master {p.master['lufs']} LUFS / {p.master['true_peak']} dBTP"]
    if p.markers:
        lines.append("markers: " + ", ".join(f"{k}={v:.3f}s{fr(v)}" for k, v in p.markers.items()))
    for s in p.sections:
        how = f"fitted {s.beats:.0f} beats, lands on a {s.land} line" if s.fitted else "free tempo"
        lines.append(f"§{s.index} {s.style.name:<8} {s.t0:7.3f}{fr(s.t0)} -> {s.t1:7.3f}{fr(s.t1)}  "
                     f"{s.bpm:6.2f} BPM (hint {s.bpm_hint:g}), {s.bars} bars, {how}; {s.key}: {s.progression}; "
                     f"energy {s.energy[0]:g}->{s.energy[1]:g}; start {'+'.join(s.start)}, end {'+'.join(s.end)}"
                     + (f"; gap from {s.cut_at:.3f}s" if s.cut_at is not None else ""))
    for h in p.hits:
        lines.append(f"hit {h.get('sfx', h.get('inst', 'impact_soft'))} at {h['t']:.3f}s{fr(h['t'])} ({h.get('gain_db', -6)} dB)")
    lines += [f"warning: {w}" for w in p.warnings]
    return "\n".join(lines)


def render_file(spec_path, out=None, stems_dir=None, log=print) -> dict:
    spec, base = load_spec(spec_path)
    p = plan(spec, base)
    log(describe(p))
    audio, stems, report = render(p, log)
    out = Path(out) if out else (base / spec.get("out", Path(str(spec_path)).with_suffix(".wav").name)).resolve()
    write_wav(out, audio)
    report["out"] = str(out)
    if stems_dir:
        for b, x in stems.items():
            write_wav(Path(stems_dir) / f"{b}.wav", x)
        report["stems"] = str(stems_dir)
    return report


# ---------------------------------------------------------------- SFX cue sheets
def render_cues(spec: dict, base_dir: Path | str = ".", log=print) -> tuple[np.ndarray, list]:
    """Render a cue sheet ({"cues": [{"at", "sfx", "gain_db", "pan", ...}]}) to one stereo stem."""
    timing = Timing(voice=spec.get("voice"), srt=spec.get("srt"), fps=spec.get("fps"),
                    duration=spec.get("duration"), markers=spec.get("markers"),
                    quantize=spec.get("quantize", True), base_dir=Path(base_dir))
    n = n_of(timing.duration)
    out = np.zeros((2, n), np.float32)
    defaults = spec.get("defaults", {})
    vary = bool(spec.get("vary", True))
    counts: dict[str, int] = {}
    placed = []
    for c in spec.get("cues", []):
        c = {**defaults, **c}
        name = c["sfx"]
        k = counts.get(name, 0)
        counts[name] = k + 1
        if "seed" in c or "pitch" in c or "length" in c:
            a = sfxlib.make(name, int(c.get("seed", 0)), float(c.get("pitch", 1.0)), float(c.get("length", 1.0)))
        else:
            a = sfxlib.variant(name, k if vary else 0)
        t = timing.resolve(c["at"])
        anchor = c.get("anchor", "auto")
        off = sfxlib.anchor_offset(name, a) if anchor == "auto" else (0.0 if anchor == "start" else float(anchor))
        place(out, a, t - off, float(c.get("gain_db", -8.0)), c.get("pan"))
        placed.append({"sfx": name, "at": round(t, 3), "starts": round(t - off, 3)})
    peak = float(np.max(np.abs(out))) if out.size else 0.0
    if peak > db(-1.0):
        log(f"  cue stem peaked at {20 * np.log10(peak):.1f} dBFS; limiting to -1 dBFS")
        out = dsp.limit(out, -1.0)
    return out, placed
