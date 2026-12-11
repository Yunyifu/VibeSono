"""Audio buffers, WAV I/O and small helpers.

Buffers are float32 numpy arrays: stereo is shaped (2, n), mono is (n,).
Everything runs at one sample rate, SR (48 kHz), which is the video standard.
"""
from __future__ import annotations

import shutil
import struct
import subprocess
from pathlib import Path

import numpy as np

SR = 48000


# ---------------------------------------------------------------- units
def n_of(sec: float, sr: int = SR) -> int:
    """Seconds -> sample count (rounded, never negative)."""
    return max(0, int(round(float(sec) * sr)))


def t_axis(sec: float, sr: int = SR) -> np.ndarray:
    return np.arange(n_of(sec, sr)) / sr


def db(x):
    """Decibels -> linear gain."""
    return 10.0 ** (np.asarray(x, dtype=np.float64) / 20.0)


def to_db(x) -> float:
    """Peak of a linear amplitude or buffer -> decibels (floored at -240 dB)."""
    return float(20.0 * np.log10(max(float(np.max(np.abs(x))), 1e-12)))


def midi_hz(m) -> float:
    return 440.0 * 2.0 ** ((np.asarray(m, dtype=np.float64) - 69.0) / 12.0)


# ---------------------------------------------------------------- buffers
def silence(sec: float, channels: int = 2) -> np.ndarray:
    n = n_of(sec)
    return np.zeros((channels, n) if channels > 1 else n, dtype=np.float32)


def as_stereo(x) -> np.ndarray:
    """Mono or multichannel -> (2, n) float32 (multichannel keeps the first two)."""
    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 1:
        return np.vstack([x, x])
    if x.shape[0] == 1:
        return np.vstack([x[0], x[0]])
    return x[:2]


def stereo(x, pan: float = 0.0) -> np.ndarray:
    """Mono -> stereo with a constant-power pan (-1 left .. +1 right).

    Centre keeps unity gain in both channels; stereo input is balanced the same way.
    """
    a = (float(np.clip(pan, -1.0, 1.0)) + 1.0) * np.pi / 4.0
    gl, gr = np.cos(a) * np.sqrt(2.0), np.sin(a) * np.sqrt(2.0)
    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 1:
        return np.vstack([x * gl, x * gr]).astype(np.float32)
    x = as_stereo(x)
    return np.vstack([x[0] * gl, x[1] * gr]).astype(np.float32)


def place(dst: np.ndarray, src, at: float, gain_db: float = 0.0, pan: float | None = None) -> np.ndarray:
    """Mix `src` into the stereo buffer `dst` starting at `at` seconds (may be negative)."""
    src = np.asarray(src, dtype=np.float32)
    src = stereo(src, pan or 0.0) if (pan is not None or src.ndim == 1) else as_stereo(src)
    start = int(round(at * SR))
    if start < 0:
        src = src[:, -start:]
        start = 0
    n = min(src.shape[1], dst.shape[1] - start)
    if n > 0:
        dst[:, start:start + n] += src[:, :n] * np.float32(db(gain_db))
    return dst


def fit(x: np.ndarray, n: int) -> np.ndarray:
    """Pad with zeros or cut so the last axis has exactly n samples."""
    if x.shape[-1] >= n:
        return x[..., :n]
    pad = [(0, 0)] * (x.ndim - 1) + [(0, n - x.shape[-1])]
    return np.pad(x, pad)


def fade(x, fade_in: float = 0.0, fade_out: float = 0.0) -> np.ndarray:
    """Equal-power fades (copy)."""
    y = np.array(x, dtype=np.float32, copy=True)
    n = y.shape[-1]
    i, o = min(n, n_of(fade_in)), min(n, n_of(fade_out))
    if i:
        y[..., :i] *= np.sin(np.linspace(0, np.pi / 2, i, dtype=np.float32))
    if o:
        y[..., n - o:] *= np.cos(np.linspace(0, np.pi / 2, o, dtype=np.float32))
    return y


def trim(x, threshold_db: float = -60.0) -> np.ndarray:
    """Cut leading and trailing samples quieter than threshold_db (relative to full scale)."""
    x = np.asarray(x, dtype=np.float32)
    level = np.max(np.abs(x), axis=0) if x.ndim == 2 else np.abs(x)
    idx = np.nonzero(level > db(threshold_db))[0]
    if not len(idx):
        return x[..., :0]
    return x[..., idx[0]:idx[-1] + 1]


def normalize(x, peak_db: float = -1.0) -> np.ndarray:
    x = np.asarray(x, dtype=np.float32)
    p = float(np.max(np.abs(x))) if x.size else 0.0
    return x if p < 1e-12 else (x * np.float32(db(peak_db) / p))


def resample(x, sr_in: int, sr_out: int = SR) -> np.ndarray:
    if sr_in == sr_out:
        return np.asarray(x, dtype=np.float32)
    from math import gcd
    from scipy.signal import resample_poly
    g = gcd(int(sr_in), int(sr_out))
    return resample_poly(np.asarray(x, dtype=np.float64), sr_out // g, sr_in // g, axis=-1).astype(np.float32)


# ---------------------------------------------------------------- WAV I/O (stdlib only)
_PCM, _FLOAT, _EXTENSIBLE = 1, 3, 0xFFFE


def decode_wav(data: bytes) -> tuple[np.ndarray, int]:
    """Parse RIFF/WAVE bytes: PCM 8/16/24/32-bit and IEEE float 32/64, incl. WAVE_FORMAT_EXTENSIBLE."""
    if data[:4] not in (b"RIFF", b"RF64") or data[8:12] != b"WAVE":
        raise ValueError("not a RIFF/WAVE file")
    pos, fmt, audio = 12, None, None
    while pos + 8 <= len(data):
        cid = data[pos:pos + 4]
        size = struct.unpack_from("<I", data, pos + 4)[0]
        body = pos + 8
        if cid == b"fmt ":
            tag, ch, sr, _, block, bits = struct.unpack_from("<HHIIHH", data, body)
            if tag == _EXTENSIBLE and size >= 26:
                tag = struct.unpack_from("<H", data, body + 24)[0]
            fmt = (tag, ch, sr, bits, block)
        elif cid == b"data":
            if size == 0xFFFFFFFF or body + size > len(data):  # streamed or RF64: take the rest
                size = len(data) - body
            audio = data[body:body + size]
        if fmt is not None and audio is not None:
            break
        pos = body + size + (size & 1)
    if fmt is None or audio is None:
        raise ValueError("WAV has no fmt or data chunk")
    tag, ch, sr, bits, block = fmt
    raw = audio[:len(audio) // block * block]
    if tag == _PCM and bits == 8:
        x = (np.frombuffer(raw, np.uint8).astype(np.float32) - 128.0) / 128.0
    elif tag == _PCM and bits == 16:
        x = np.frombuffer(raw, "<i2").astype(np.float32) / 32768.0
    elif tag == _PCM and bits == 24:
        b = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(np.int32)
        v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        v = np.where(v >= 1 << 23, v - (1 << 24), v)
        x = v.astype(np.float32) / 8388608.0
    elif tag == _PCM and bits == 32:
        x = np.frombuffer(raw, "<i4").astype(np.float32) / 2147483648.0
    elif tag == _FLOAT and bits in (32, 64):
        x = np.frombuffer(raw, "<f4" if bits == 32 else "<f8").astype(np.float32)
    else:
        raise ValueError(f"unsupported WAV encoding (format {tag}, {bits} bit)")
    return np.ascontiguousarray(x.reshape(-1, ch).T), int(sr)


def read_wav(path) -> tuple[np.ndarray, int]:
    """Read a WAV file -> ((channels, n) float32, sample_rate)."""
    return decode_wav(Path(path).read_bytes())


def write_wav(path, x, sr: int = SR, bits: int = 24) -> Path:
    """Write mono/stereo float audio as 16/24-bit PCM or 32-bit float WAV."""
    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 1:
        x = x[None]
    ch = x.shape[0]
    inter = x.T
    if bits == 16:
        payload, tag = np.round(np.clip(inter, -1, 1) * 32767).astype("<i2").tobytes(), _PCM
    elif bits == 24:
        v = np.round(np.clip(inter, -1, 1) * 8388607).astype("<i4").reshape(-1)
        payload, tag = v.view(np.uint8).reshape(-1, 4)[:, :3].tobytes(), _PCM
    elif bits == 32:
        payload, tag = inter.astype("<f4").tobytes(), _FLOAT
    else:
        raise ValueError("bits must be 16, 24 or 32 (float)")
    block = ch * bits // 8
    header = (b"RIFF" + struct.pack("<I", 36 + len(payload) + (len(payload) & 1)) + b"WAVE"
              + b"fmt " + struct.pack("<IHHIIHH", 16, tag, ch, sr, sr * block, block, bits)
              + b"data" + struct.pack("<I", len(payload)))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        f.write(header)
        f.write(payload)
        if len(payload) & 1:
            f.write(b"\0")
    return path


def have_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None


def load(path, sr: int = SR) -> np.ndarray:
    """Load any audio file as (2, n) float32 at `sr`. WAV is read natively; other formats need ffmpeg."""
    path = Path(path)
    try:
        x, file_sr = read_wav(path)
    except (ValueError, struct.error):
        if not have_ffmpeg():
            raise ValueError(f"{path.name}: not a readable WAV and ffmpeg is not installed")
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "wav", "-acodec", "pcm_f32le",
                            "-ar", str(sr), "-"], capture_output=True)
        if r.returncode:
            raise ValueError(f"ffmpeg could not decode {path}: {r.stderr.decode(errors='ignore')[-400:]}")
        x, file_sr = decode_wav(r.stdout)
    return as_stereo(resample(x, file_sr, sr))
