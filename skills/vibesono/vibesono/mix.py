"""Final mix: voice + music bed + SFX stem -> one mastered file and a report.

The bed is set relative to the voice and ducked *ahead* of each phrase (word timings are known,
so there is no sidechain attack lag swallowing the first syllable). Short pauses stay ducked to
avoid pumping. Loudness and true peak are hit together by an iterative master stage.
"""
from __future__ import annotations

import numpy as np

from .audio import SR, as_stereo, db, fit, load, n_of
from . import dsp, loudness
from .timing import Timing


def detect_speech(voice, threshold_db: float = -40.0, hold: float = 0.25) -> list[tuple[float, float]]:
    """Find talking spans from the voice audio itself (when no word timings are given)."""
    x = as_stereo(voice)
    hop = n_of(0.01)
    m = (x[0] + x[1]) * 0.5
    nb = len(m) // hop
    if nb == 0:
        return []
    rms = np.sqrt(np.mean(m[:nb * hop].reshape(nb, hop).astype(np.float64) ** 2, axis=1) + 1e-12)
    lev = 20 * np.log10(rms)
    active = lev > max(threshold_db, float(np.max(lev)) - 35.0)
    spans, start = [], None
    for i, a in enumerate(active):
        t = i * 0.01
        if a and start is None:
            start = t
        elif not a and start is not None:
            spans.append([start, t])
            start = None
    if start is not None:
        spans.append([start, nb * 0.01])
    merged = []
    for a, b in spans:
        if merged and a - merged[-1][1] <= hold:
            merged[-1][1] = b
        elif b - a >= 0.06:
            merged.append([a, b])
    return [(a, b) for a, b in merged]


def duck_curve(n: int, spans, depth_db: float, lookahead: float = 0.2, attack: float = 0.15,
               release: float = 0.45, bridge: float = 0.6) -> np.ndarray:
    """Gain curve (linear) that dips by depth_db under speech.

    The dip starts `lookahead` seconds before each phrase and reaches full depth `attack` later,
    so the bed is already down when the first syllable arrives.
    """
    merged: list[list[float]] = []
    for a, b in sorted(spans):
        if merged and a - merged[-1][1] <= bridge:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    rate = 1000
    m = int(np.ceil(n / SR * rate)) + 1
    target = np.zeros(m)
    for a, b in merged:
        target[max(0, int((a - lookahead) * rate)):min(m, int(b * rate) + 1)] = 1.0
    up, down = 1.0 / max(attack * rate, 1), 1.0 / max(release * rate, 1)
    g = np.empty(m)
    cur = 0.0
    for i, v in enumerate(target.tolist()):
        cur = min(v, cur + up) if v > cur else max(v, cur - down)
        g[i] = cur
    shaped = 0.5 - 0.5 * np.cos(np.pi * g)  # ease in/out
    curve = np.interp(np.arange(n) / SR, np.arange(m) / rate, shaped)
    return db(-depth_db * curve).astype(np.float32)


def ride(x, amount: float = 0.5, max_db: float = 6.0, smooth: float = 1.5) -> np.ndarray:
    """Automatic gain rider on 3-second short-term loudness: pulls loud stretches down and quiet ones up.

    `amount` 0..1 is the share of each deviation from the median that is removed. This acts on the
    same windows the loudness range (LRA) is computed from, so it narrows LRA without squashing
    transients the way a fast compressor would.
    """
    x = as_stereo(x)
    hop = 0.1
    st = loudness.short_term(x, hop=hop)
    if len(st) < 3:
        return x
    valid = st > -70.0
    if not np.any(valid):
        return x
    ref = float(np.median(st[valid]))
    rel_gate = ref - 20.0
    dev = np.where(valid & (st > rel_gate), st - ref, 0.0)
    gain = np.clip(-amount * dev, -max_db, max_db)
    k = max(1, int(round(smooth / hop)))
    gain = np.convolve(np.pad(gain, (k, k), mode="edge"), np.ones(k) / k, mode="same")[k:-k]
    centres = np.arange(len(gain)) * hop + 1.5  # short-term window i covers [i*hop, i*hop + 3 s]
    g = np.interp(np.arange(x.shape[1]) / SR, centres, gain)
    return (x * db(g)).astype(np.float32)


def voice_chain(v) -> np.ndarray:
    """Clean, present narration: rumble cut, de-mud, presence lift, gentle levelling."""
    v = dsp.highpass(as_stereo(v), 75, order=2)
    v = dsp.eq(v, [("peak", 280.0, -2.0, 1.2), ("peak", 3800.0, 2.0, 1.4), ("highshelf", 10000.0, 1.0, 0.7)])
    lev = loudness.integrated(v)
    if np.isfinite(lev):
        v = v * np.float32(db(-20.0 - lev))
    return dsp.compress(v, -26.0, 3.0, 4, 90, 6.0)


def _level(x, spans=None) -> float:
    """Loudness of x, over the given spans only when provided (speech-gated)."""
    if not spans:
        return loudness.integrated(x)
    parts = [x[:, n_of(a):n_of(b)] for a, b in spans if b - a > 0.05]
    parts = [p for p in parts if p.shape[1]]
    return loudness.integrated(np.concatenate(parts, axis=1)) if parts else loudness.integrated(x)


def mix(voice=None, music=None, sfx=None, extra=(), voice_json=None, srt=None, preset: str = "video",
        lufs: float | None = None, true_peak: float | None = None, bed_db: float = -6.0, duck_db: float = 7.0,
        sfx_db: float = 0.0, chain: bool = True, pocket: bool = True, duration: float | None = None,
        lra_max: float | None = None, bridge: float = 0.6, log=print) -> tuple[np.ndarray, dict]:
    """Mix the stems; levels are relative to the processed voice. Returns (audio, report)."""
    target, tp, preset_lra = loudness.PRESETS.get(preset, loudness.PRESETS["video"])
    target = lufs if lufs is not None else target
    tp = true_peak if true_peak is not None else tp
    lra_max = lra_max if lra_max is not None else preset_lra
    if lra_max is not None and lra_max <= 0:
        lra_max = None
    stems = {}
    for name, src in (("voice", voice), ("music", music), ("sfx", sfx)):
        if src is not None:
            stems[name] = load(src) if not isinstance(src, np.ndarray) else as_stereo(src)
    for i, src in enumerate(extra):
        stems[f"extra{i + 1}"] = load(src) if not isinstance(src, np.ndarray) else as_stereo(src)
    if not stems:
        raise ValueError("nothing to mix")
    n = n_of(duration) if duration else max(s.shape[1] for s in stems.values())
    stems = {k: fit(v, n) for k, v in stems.items()}

    spans = []
    if voice_json or srt:
        spans = Timing(voice=voice_json, srt=srt).speech()
    elif "voice" in stems:
        spans = detect_speech(stems["voice"])

    report = {"inputs": {k: round(loudness.integrated(v), 2) for k, v in stems.items()}, "speech_spans": len(spans)}
    total = np.zeros((2, n), np.float32)
    ref = -20.0
    if "voice" in stems:
        v = voice_chain(stems["voice"]) if chain else stems["voice"]
        ref = _level(v, spans)
        total += v
    if "music" in stems:
        m = stems["music"]
        if pocket and spans:
            m = dsp.eq(m, [("peak", 2600.0, -3.0, 1.0), ("peak", 450.0, -2.0, 1.0)])
        lev = loudness.integrated(m)
        if np.isfinite(lev):
            m = m * np.float32(db(ref + bed_db - lev))
        if spans and duck_db > 0:
            m = m * duck_curve(n, spans, duck_db, bridge=bridge)[None, :]
        total += m
        if spans:
            report["bed_under_voice_lu"] = round(_level(m, spans) - ref, 2)
            gaps = _complement(spans, n / SR)
            report["bed_in_gaps_lu"] = round(_level(m, gaps) - ref, 2) if gaps else None
    if "sfx" in stems:
        total += stems["sfx"] * np.float32(db(sfx_db))
    for k in stems:
        if k.startswith("extra"):
            total += stems[k]
    out, meas = loudness.master(total, target, tp)
    report["ride"] = 0.0
    if lra_max is not None and meas["lra_lu"] > lra_max:
        for amount in (0.35, 0.5, 0.65, 0.8):
            out, meas = loudness.master(ride(total, amount), target, tp)
            report["ride"] = amount
            if meas["lra_lu"] <= lra_max:
                break
    report["output"] = meas
    report["target"] = {"lufs": target, "true_peak": tp, "lra_max": lra_max, "preset": preset}
    report["silent_gaps"] = silent_gaps(out)
    checks = {
        "loudness": abs(meas["integrated_lufs"] - target) <= 0.5,
        "true_peak": meas["true_peak_dbtp"] <= tp + 0.1,
        "no_silence": not report["silent_gaps"],
    }
    if lra_max is not None:
        checks["lra"] = meas["lra_lu"] <= lra_max
    report["checks"] = checks
    return out, report


def _complement(spans, total: float) -> list[tuple[float, float]]:
    out, t = [], 0.0
    for a, b in sorted(spans):
        if a - t > 0.3:
            out.append((t, a))
        t = max(t, b)
    if total - t > 0.3:
        out.append((t, total))
    return out


def silent_gaps(x, threshold_lufs: float = -50.0, min_len: float = 0.5) -> list[list[float]]:
    """Stretches where momentary loudness stays under threshold for at least min_len seconds."""
    m = loudness.momentary(x, hop=0.05)
    quiet = m < threshold_lufs
    gaps, start = [], None
    for i, q in enumerate(quiet):
        t = i * 0.05
        if q and start is None:
            start = t
        elif not q and start is not None:
            if t - start >= min_len:
                gaps.append([round(start, 2), round(t + 0.4, 2)])
            start = None
    if start is not None and len(quiet) * 0.05 - start >= min_len:
        gaps.append([round(start, 2), round(len(quiet) * 0.05 + 0.4, 2)])
    return gaps
