"""Loudness per ITU-R BS.1770-4 / EBU R128 (integrated, momentary, short-term, LRA, true peak).

Implemented from the published standards so no meter library is needed. Channel weights are
1.0 for left and right; mono input is measured as dual mono.
"""
from __future__ import annotations

import numpy as np
from scipy import signal

from .audio import SR, as_stereo, db
from .dsp import limit

PRESETS = {
    # name: (integrated LUFS, true-peak ceiling dBTP, max LRA LU or None)
    "video": (-15.0, -1.5, 3.5),        # short-form narrated video: steady level on phone speakers
    "streaming": (-14.0, -1.0, None),   # YouTube / Spotify style normalisation targets
    "podcast": (-16.0, -1.5, None),
    "broadcast": (-23.0, -1.0, None),   # EBU R128
    "bed": (-18.0, -1.0, None),         # a music bed rendered on its own, before the final mix
}


def _k_sos(sr: int) -> np.ndarray:
    """K-weighting (shelf + RLB high-pass) for any sample rate, via the bilinear-transform parameters."""
    f0, gain, q = 1681.974450955533, 3.999843853973347, 0.7071752369554196
    k = np.tan(np.pi * f0 / sr)
    vh, vb = 10 ** (gain / 20), (10 ** (gain / 20)) ** 0.4996667741545416
    a0 = 1 + k / q + k * k
    shelf = [(vh + vb * k / q + k * k) / a0, 2 * (k * k - vh) / a0, (vh - vb * k / q + k * k) / a0,
             1.0, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0]
    f0, q = 38.13547087602444, 0.5003270373238773
    k = np.tan(np.pi * f0 / sr)
    a0 = 1 + k / q + k * k
    hp = [1.0, -2.0, 1.0, 1.0, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0]
    return np.array([shelf, hp])


def k_weight(x, sr: int = SR) -> np.ndarray:
    return signal.sosfilt(_k_sos(sr), as_stereo(x).astype(np.float64), axis=-1)


def _powers(xk: np.ndarray, sr: int, win_s: float, hop_s: float) -> np.ndarray:
    """Channel-summed mean square of K-weighted audio over sliding windows."""
    win, hop = int(round(win_s * sr)), max(1, int(round(hop_s * sr)))
    n = xk.shape[1]
    if n < win:
        xk = np.pad(xk, ((0, 0), (0, win - n)))
        n = win
    cs = np.concatenate([np.zeros((xk.shape[0], 1)), np.cumsum(xk ** 2, axis=1)], axis=1)
    starts = np.arange(0, n - win + 1, hop)
    return ((cs[:, starts + win] - cs[:, starts]) / win).sum(axis=0)


def _lufs(z) -> np.ndarray:
    return -0.691 + 10 * np.log10(np.maximum(z, 1e-20))


def integrated(x, sr: int = SR) -> float:
    """Gated integrated loudness in LUFS (-inf for silence)."""
    z = _powers(k_weight(x, sr), sr, 0.4, 0.1)
    lev = _lufs(z)
    z1 = z[lev > -70.0]
    if not len(z1):
        return float("-inf")
    rel = _lufs(z1.mean()) - 10.0
    z2 = z[(lev > -70.0) & (lev > rel)]
    return float(_lufs(z2.mean())) if len(z2) else float("-inf")


def momentary(x, sr: int = SR, hop: float = 0.1) -> np.ndarray:
    """Momentary loudness (400 ms windows) every `hop` seconds; window i starts at i * hop."""
    return _lufs(_powers(k_weight(x, sr), sr, 0.4, hop))


def short_term(x, sr: int = SR, hop: float = 0.1) -> np.ndarray:
    """Short-term loudness (3 s windows) every `hop` seconds."""
    return _lufs(_powers(k_weight(x, sr), sr, 3.0, hop))


def loudness_range(x, sr: int = SR) -> float:
    """EBU Tech 3342 loudness range in LU (10th to 95th percentile of gated short-term loudness)."""
    x = as_stereo(x)
    if x.shape[1] < 3 * sr:
        return 0.0
    st = short_term(x, sr)
    st = st[st > -70.0]
    if len(st) < 2:
        return 0.0
    rel = _lufs(np.mean(10 ** ((st + 0.691) / 10))) - 20.0
    st = st[st > rel]
    return float(np.percentile(st, 95) - np.percentile(st, 10)) if len(st) > 1 else 0.0


def sample_peak_db(x) -> float:
    p = float(np.max(np.abs(x))) if np.size(x) else 0.0
    return 20 * np.log10(max(p, 1e-12))


def true_peak_db(x, sr: int = SR) -> float:
    """Inter-sample peak estimate by 4x polyphase oversampling."""
    x = as_stereo(x)
    if not x.size:
        return -240.0
    up = 4 if sr < 96000 else 2
    y = signal.resample_poly(x.astype(np.float64), up, 1, axis=1)
    return 20 * np.log10(max(float(np.max(np.abs(y))), 1e-12))


def section_loudness(x, start: float, end: float, sr: int = SR) -> float:
    """Ungated K-weighted loudness of a span (works for spans shorter than 400 ms)."""
    x = as_stereo(x)
    seg = x[:, int(start * sr):int(end * sr)]
    if seg.shape[1] < 16:
        return float("-inf")
    xk = k_weight(seg, sr)
    return float(_lufs(np.mean(xk ** 2, axis=1).sum()))


def measure(x, sr: int = SR) -> dict:
    """Integrated loudness, LRA, true/sample peak, max momentary and short-term, duration."""
    x = as_stereo(x)
    m = momentary(x, sr)
    s = short_term(x, sr) if x.shape[1] >= 3 * sr else np.array([-np.inf])
    return {
        "duration": round(x.shape[1] / sr, 3),
        "integrated_lufs": round(integrated(x, sr), 2),
        "lra_lu": round(loudness_range(x, sr), 2),
        "true_peak_dbtp": round(true_peak_db(x, sr), 2),
        "sample_peak_dbfs": round(sample_peak_db(x), 2),
        "max_momentary_lufs": round(float(np.max(m)), 2) if len(m) else None,
        "max_short_term_lufs": round(float(np.max(s)), 2) if len(s) else None,
    }


def master(x, lufs: float = -15.0, true_peak: float = -1.5, max_iter: int = 5) -> tuple[np.ndarray, dict]:
    """Normalise to an integrated loudness with a true-peak-safe look-ahead limiter.

    Gain and limiting are iterated so both targets hold together; returns (audio, measurement).
    """
    y = as_stereo(x)
    ceiling = true_peak - 0.3
    for _ in range(max_iter):
        cur = integrated(y)
        if not np.isfinite(cur):
            break
        y = limit(y * np.float32(db(lufs - cur)), ceiling)
        tp = true_peak_db(y)
        if tp > true_peak + 0.05:
            ceiling -= tp - true_peak + 0.05
            y = limit(y, ceiling)
        if abs(integrated(y) - lufs) < 0.1 and true_peak_db(y) <= true_peak + 0.05:
            break
    return y, measure(y)
