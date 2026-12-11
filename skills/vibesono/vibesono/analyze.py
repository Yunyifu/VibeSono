"""Verification, because the agent cannot listen: loudness, peaks, silence, stereo, sync points.

`sync_check` looks for a real onset (spectral flux peak plus a level jump) at every marker, so
"the hit lands on the punchline" becomes a measured claim instead of a hope.
"""
from __future__ import annotations

import numpy as np
from scipy import signal

from .audio import SR, as_stereo, load
from . import loudness
from .mix import silent_gaps


def onset_envelope(x, hop: float = 0.005) -> tuple[np.ndarray, np.ndarray]:
    """Spectral flux of the mono sum on a log-magnitude spectrogram -> (times, flux)."""
    mono = as_stereo(x).mean(axis=0).astype(np.float64)
    h = int(round(hop * SR))
    f, t, Z = signal.stft(mono, SR, nperseg=1024, noverlap=1024 - h, boundary=None, padded=False)
    mag = np.log1p(100 * np.abs(Z))
    flux = np.maximum(0, np.diff(mag, axis=1)).sum(axis=0)
    return t[1:], flux


def sync_check(x, markers: dict, window: float = 0.06, tolerance: float = 0.035) -> list[dict]:
    """For each marker, find the strongest onset within ±window and the level jump across it."""
    x = as_stereo(x)
    times, flux = onset_envelope(x)
    base = float(np.median(flux)) + 1e-9
    out = []
    for name, t in markers.items():
        sel = (times >= t - window) & (times <= t + window)
        if not np.any(sel):
            continue
        i = int(np.argmax(np.where(sel, flux, -1)))
        strength = float(flux[i] / base)
        before = max(-70.0, loudness.section_loudness(x, max(0.0, t - 0.25), max(0.0, t - 0.02)))
        after = max(-70.0, loudness.section_loudness(x, t, t + 0.2))
        jump = after - before
        delta = (times[i] - t) * 1000
        ok = strength >= 3.0 and abs(delta) <= tolerance * 1000
        out.append({"marker": name, "t": round(float(t), 3), "onset": round(float(times[i]), 3),
                    "delta_ms": round(float(delta), 1), "strength": round(strength, 1),
                    "jump_db": round(float(jump), 1) if np.isfinite(jump) else None, "ok": bool(ok)})
    return out


def report(src, markers: dict | None = None, sections: list | None = None, png: str | None = None,
           fps: float | None = None) -> dict:
    """Full QA report for a file or buffer. sections: [(label, t0, t1), ...]."""
    x = load(src) if not isinstance(src, np.ndarray) else as_stereo(src)
    meas = loudness.measure(x)
    clipped = int(np.sum(np.max(np.abs(x), axis=0) >= 0.9999))
    corr = float(np.corrcoef(x[0], x[1])[0, 1]) if np.std(x[0]) > 0 and np.std(x[1]) > 0 else 1.0
    mono = x.mean(axis=0)
    mono_drop = loudness.integrated(np.vstack([mono, mono])) - meas["integrated_lufs"]
    rep = {
        "loudness": meas,
        "clipped_samples": clipped,
        "dc_offset": [round(float(np.mean(c)), 5) for c in x],
        "lr_correlation": round(corr, 3),
        "mono_loudness_change_lu": round(float(mono_drop), 2) if np.isfinite(mono_drop) else None,
        "silent_gaps": silent_gaps(x),
        "starts_with_sound": bool(np.max(np.abs(x[:, :int(0.1 * SR)])) > 10 ** (-40 / 20)) if x.shape[1] else False,
    }
    if sections:
        rep["sections"] = [{"section": lbl, "from": round(a, 3), "to": round(b, 3),
                            "lufs": round(loudness.section_loudness(x, a, b), 1)} for lbl, a, b in sections]
    else:
        step = 1.0
        rep["per_second_lufs"] = [round(loudness.section_loudness(x, s, s + step), 1)
                                  for s in np.arange(0, x.shape[1] / SR - 0.5, step)]
    if markers:
        rep["sync"] = sync_check(x, markers, tolerance=(1.0 / fps) if fps else 0.035)
    if png:
        rep["png"] = plot(x, png, markers, sections)
    return rep


def plot(x, path: str, markers: dict | None = None, sections: list | None = None) -> str | None:
    """Waveform, spectrogram and momentary loudness with markers; needs matplotlib (optional)."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    from pathlib import Path
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    x = as_stereo(x)
    dur = x.shape[1] / SR
    fig, (w, s, lo) = plt.subplots(3, 1, figsize=(14, 7.5), sharex=True, gridspec_kw={"height_ratios": [1, 2, 1]})
    t = np.arange(x.shape[1]) / SR
    step = max(1, x.shape[1] // 20000)
    w.plot(t[::step], x[0, ::step], lw=0.4, color="#333")
    w.set_ylim(-1, 1)
    w.set_ylabel("wave")
    s.specgram(x.mean(axis=0), NFFT=2048, Fs=SR, noverlap=1024, cmap="magma", vmin=-120)
    s.set_yscale("symlog", linthresh=200)
    s.set_ylim(30, 16000)
    s.set_ylabel("Hz")
    m = loudness.momentary(x, hop=0.05)
    lo.plot(np.arange(len(m)) * 0.05 + 0.2, m, lw=0.8, color="#0a7")
    lo.set_ylim(-60, max(-5, float(np.max(m)) + 3) if len(m) else 0)
    lo.set_ylabel("LUFS-M")
    lo.set_xlim(0, dur)
    for lbl, a, b in sections or []:
        for ax in (w, lo):
            ax.axvspan(a, b, alpha=0.06, color="C%d" % (hash(lbl) % 10))
        lo.text(a, -58, str(lbl), fontsize=7)
    for name, mt in (markers or {}).items():
        for ax in (w, s, lo):
            ax.axvline(mt, color="#e33", lw=0.7, alpha=0.8)
        w.text(mt, 0.85, name, fontsize=7, color="#e33")
    plt.tight_layout()
    plt.savefig(path, dpi=90)
    plt.close(fig)
    return path


def format_report(rep: dict) -> str:
    L = rep["loudness"]
    lines = [f"{L['duration']:.2f}s  {L['integrated_lufs']} LUFS  LRA {L['lra_lu']} LU  "
             f"true peak {L['true_peak_dbtp']} dBTP  sample peak {L['sample_peak_dbfs']} dBFS  "
             f"max M {L['max_momentary_lufs']}  max S {L['max_short_term_lufs']}"]
    lines.append(f"clipped samples {rep['clipped_samples']}, DC {rep['dc_offset']}, L/R corr {rep['lr_correlation']}, "
                 f"mono change {rep['mono_loudness_change_lu']} LU, sound in first 0.1 s: {rep['starts_with_sound']}")
    gaps = rep["silent_gaps"]
    lines.append("silent gaps: " + (", ".join(f"{a}-{b}s" for a, b in gaps) if gaps else "none"))
    if "sections" in rep:
        lines.append("sections: " + "  ".join(f"[{s['section']}] {s['from']}-{s['to']}s {s['lufs']} LUFS"
                                              for s in rep["sections"]))
    if "per_second_lufs" in rep:
        vals = rep["per_second_lufs"]
        for i in range(0, len(vals), 10):
            lines.append(f"  {i:4d}s  " + " ".join(f"{v:6.1f}" for v in vals[i:i + 10]))
    for s in rep.get("sync", []):
        lines.append(f"sync {s['marker']:<14} {s['t']:8.3f}s  onset {s['delta_ms']:+6.1f} ms  "
                     f"strength {s['strength']:5.1f}  jump {s['jump_db']} dB  {'OK' if s['ok'] else 'CHECK'}")
    if rep.get("png"):
        lines.append(f"plot -> {rep['png']}")
    return "\n".join(lines)
