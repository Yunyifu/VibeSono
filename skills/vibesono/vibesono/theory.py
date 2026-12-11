"""Notes, keys, chord symbols, roman-numeral progressions, voice leading and motifs."""
from __future__ import annotations

import itertools
import re
from dataclasses import dataclass, field

import numpy as np

_LETTER = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]

SCALES = {
    "major": [0, 2, 4, 5, 7, 9, 11],
    "minor": [0, 2, 3, 5, 7, 8, 10],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "mixolydian": [0, 2, 4, 5, 7, 9, 10],
    "lydian": [0, 2, 4, 6, 7, 9, 11],
    "phrygian": [0, 1, 3, 5, 7, 8, 10],
    "harmonic minor": [0, 2, 3, 5, 7, 8, 11],
}
PENTATONIC = {"major": [0, 2, 4, 7, 9], "minor": [0, 3, 5, 7, 10]}

QUALITIES = {
    "": [0, 4, 7], "maj": [0, 4, 7], "M": [0, 4, 7], "m": [0, 3, 7], "min": [0, 3, 7], "-": [0, 3, 7],
    "dim": [0, 3, 6], "°": [0, 3, 6], "o": [0, 3, 6], "aug": [0, 4, 8], "+": [0, 4, 8],
    "5": [0, 7], "sus2": [0, 2, 7], "sus4": [0, 5, 7], "sus": [0, 5, 7],
    "6": [0, 4, 7, 9], "m6": [0, 3, 7, 9], "7": [0, 4, 7, 10], "maj7": [0, 4, 7, 11], "M7": [0, 4, 7, 11],
    "m7": [0, 3, 7, 10], "min7": [0, 3, 7, 10], "-7": [0, 3, 7, 10], "m7b5": [0, 3, 6, 10], "ø": [0, 3, 6, 10],
    "dim7": [0, 3, 6, 9], "mmaj7": [0, 3, 7, 11], "7sus4": [0, 5, 7, 10], "add9": [0, 4, 7, 14],
    "madd9": [0, 3, 7, 14], "9": [0, 4, 7, 10, 14], "maj9": [0, 4, 7, 11, 14], "m9": [0, 3, 7, 10, 14],
    "6/9": [0, 4, 7, 9, 14], "11": [0, 4, 7, 10, 14, 17], "m11": [0, 3, 7, 10, 14, 17],
}
# roman numerals: lowercase takes the minor version of these suffixes
_MINOR_SUFFIX = {"": "m", "7": "m7", "9": "m9", "6": "m6", "add9": "madd9", "11": "m11", "maj7": "mmaj7"}


def note(n, default_octave: int = 4) -> int:
    """'C4' -> 60, 'F#3' -> 54, 'Bb' -> 70 (octave 4), ints pass through."""
    if isinstance(n, (int, np.integer)):
        return int(n)
    if isinstance(n, float):
        return int(round(n))
    m = re.fullmatch(r"\s*([A-Ga-g])([#b♯♭]*)(-?\d+)?\s*", str(n))
    if not m:
        raise ValueError(f"not a note name: {n!r}")
    pc = _LETTER[m.group(1).upper()] + m.group(2).count("#") + m.group(2).count("♯") \
        - m.group(2).count("b") - m.group(2).count("♭")
    octave = int(m.group(3)) if m.group(3) else default_octave
    return 12 * (octave + 1) + pc


def pc_of(name: str) -> int:
    return note(name, 4) % 12


def name_of(midi: int) -> str:
    return f"{_NAMES[midi % 12]}{midi // 12 - 1}"


@dataclass(frozen=True)
class Key:
    tonic: int          # pitch class 0..11
    mode: str = "major"

    @property
    def scale(self) -> list[int]:
        return [(self.tonic + s) % 12 for s in SCALES[self.mode]]

    @property
    def pentatonic(self) -> list[int]:
        kind = "minor" if self.mode in ("minor", "dorian", "phrygian", "harmonic minor") else "major"
        return [(self.tonic + s) % 12 for s in PENTATONIC[kind]]

    @property
    def is_minor(self) -> bool:
        return SCALES[self.mode][2] == 3

    def __str__(self) -> str:
        return f"{_NAMES[self.tonic]} {self.mode}"


def key(text) -> Key:
    """'F major', 'Am', 'D', 'C# minor', 'Bb dorian' -> Key."""
    if isinstance(text, Key):
        return text
    s = str(text).strip()
    m = re.fullmatch(r"([A-Ga-g][#b♯♭]?)\s*(.*)", s)
    if not m:
        raise ValueError(f"not a key: {text!r}")
    mode = m.group(2).strip().lower() or "major"
    mode = {"m": "minor", "min": "minor", "maj": "major", "major": "major", "minor": "minor"}.get(mode, mode)
    if mode not in SCALES:
        raise ValueError(f"unknown mode {mode!r}; use one of {', '.join(SCALES)}")
    return Key(pc_of(m.group(1)), mode)


@dataclass(frozen=True)
class Chord:
    root: int                 # pitch class
    intervals: tuple          # semitones above the root
    bass: int = -1            # slash-chord bass pitch class (-1 = root)
    symbol: str = ""

    @property
    def pcs(self) -> list[int]:
        return sorted({(self.root + i) % 12 for i in self.intervals})

    @property
    def bass_pc(self) -> int:
        return self.root if self.bass < 0 else self.bass

    @property
    def third(self) -> int:
        return next(((self.root + i) % 12 for i in self.intervals if i in (3, 4)), (self.root + 7) % 12)

    @property
    def fifth(self) -> int:
        return next(((self.root + i) % 12 for i in self.intervals if i in (6, 7, 8)), self.root)


_ROMAN = {"I": 0, "II": 1, "III": 2, "IV": 3, "V": 4, "VI": 5, "VII": 6}
_ROMAN_RE = re.compile(r"([b#♭♯]?)(VII|VI|IV|V|III|II|I|vii|vi|iv|v|iii|ii|i)([°oø+]?)(.*)")


def chord(sym: str, in_key: Key | str | None = None) -> Chord:
    """Parse 'Fmaj7', 'C/E', 'Bbadd9', or a roman numeral ('vi7', 'bVII', 'V7/vii') in a key."""
    s = str(sym).strip()
    bass = -1
    body = s
    if "/" in s and not s.endswith("6/9"):
        body, b = s.rsplit("/", 1)
        bass_sym = b
    else:
        bass_sym = None
    k = key(in_key) if in_key is not None else None
    m = _ROMAN_RE.fullmatch(body)
    if m and k is not None and m.group(2).upper() in _ROMAN:
        acc, numeral, mark, suffix = m.groups()
        degree = _ROMAN[numeral.upper()]
        root = (k.tonic + SCALES[k.mode][degree] + acc.count("#") + acc.count("♯")
                - acc.count("b") - acc.count("♭")) % 12
        upper = numeral.isupper()
        if mark in ("°", "o"):
            q = "dim7" if suffix == "7" else "dim"
        elif mark == "ø":
            q = "m7b5"
        elif mark == "+":
            q = "aug"
        elif upper or suffix in ("sus2", "sus4", "sus", "5", "7sus4"):
            q = suffix
        else:
            q = _MINOR_SUFFIX.get(suffix, suffix if suffix.startswith("m") else "m" + suffix)
        if q not in QUALITIES:
            raise ValueError(f"unknown chord quality in {sym!r}")
        if bass_sym is not None:
            bass = chord(bass_sym, k).root if _ROMAN_RE.fullmatch(bass_sym) else pc_of(bass_sym)
        return Chord(root, tuple(QUALITIES[q]), bass, s)
    m = re.fullmatch(r"([A-G][#b♯♭]?)(.*)", body)
    if not m or m.group(2) not in QUALITIES:
        raise ValueError(f"cannot parse chord {sym!r}" + ("" if k else " (roman numerals need a key)"))
    if bass_sym is not None:
        bass = pc_of(bass_sym)
    return Chord(pc_of(m.group(1)), tuple(QUALITIES[m.group(2)]), bass, s)


def progression(text, in_key, beats_per_bar: int = 4) -> list[list[tuple[float, Chord]]]:
    """'I vi IV V' -> one chord per bar. 'IV,V' splits a bar; '.' repeats the previous bar.

    Returns per bar a list of (beat offset within bar, Chord).
    """
    tokens = text if isinstance(text, (list, tuple)) else re.split(r"[\s|]+", str(text).strip())
    bars, prev = [], None
    for tok in tokens:
        if not tok or tok == "-":
            continue
        if tok in (".", "%"):
            if prev is None:
                raise ValueError("'.' needs a previous bar")
            bars.append(prev)
            continue
        parts = [p for p in tok.split(",") if p]
        step = beats_per_bar / len(parts)
        prev = [(i * step, chord(p, in_key)) for i, p in enumerate(parts)]
        bars.append(prev)
    if not bars:
        raise ValueError("empty progression")
    return bars


# ---------------------------------------------------------------- voicing
def voice(ch: Chord, prev: list[int] | None = None, low: int = 52, high: int = 76,
          max_notes: int = 4, centre: int = 64) -> list[int]:
    """Choose octaves for the chord tones with smooth voice leading from `prev`."""
    pcs = [(ch.root + i) % 12 for i in ch.intervals]
    pcs = list(dict.fromkeys(pcs))
    if len(pcs) > max_notes:  # drop the fifth first, then the root (the bass plays it)
        for drop in (ch.fifth, ch.root):
            if len(pcs) > max_notes and drop in pcs and drop != ch.third:
                pcs.remove(drop)
        pcs = pcs[:max_notes]
    options = [[p for p in range(low, high + 1) if p % 12 == pc][:3] or [low + (pc - low) % 12] for pc in pcs]
    best, best_cost = None, None
    for combo in itertools.product(*options):
        notes = sorted(combo)
        spread = notes[-1] - notes[0]
        if spread > 16 or any(b - a < 2 for a, b in zip(notes, notes[1:])):
            continue
        if prev:
            cost = sum(min(abs(n - p) for p in prev) for n in notes) + 0.1 * abs(np.mean(notes) - np.mean(prev))
        else:
            cost = abs(np.mean(notes) - centre)
        cost += 0.05 * spread
        if best_cost is None or cost < best_cost:
            best, best_cost = notes, cost
    return best or sorted(o[0] for o in options)


def bass_note(ch: Chord, low: int = 28, high: int = 47) -> int:
    pc = ch.bass_pc
    return next(p for p in range(low, high + 13) if p % 12 == pc)


def nearest(pitch: float, pcs, low: int = 0, high: int = 127) -> int:
    """Nearest MIDI note whose pitch class is in pcs, inside [low, high]."""
    cands = [p for p in range(low, high + 1) if p % 12 in pcs]
    return min(cands, key=lambda p: (abs(p - pitch), p)) if cands else int(round(pitch))


# ---------------------------------------------------------------- motifs
@dataclass
class Motif:
    """A rhythm plus a contour; re-realised against each chord so it always fits the harmony."""
    notes: list = field(default_factory=list)   # (step, length_steps, contour)
    steps: int = 16

    @classmethod
    def make(cls, seed: int, steps: int = 16, density: float = 0.45, step_beats: float = 0.5) -> "Motif":
        rng = np.random.default_rng(seed)
        onsets = [0]
        for s in range(1, steps):
            strong = (s * step_beats) % 1 == 0
            if rng.random() < density * (1.25 if strong else 0.55):
                onsets.append(s)
        if len(onsets) > 2 and rng.random() < 0.7:  # leave breathing room at the end of the phrase
            onsets = [o for o in onsets if o < steps - 2] or onsets
        notes, c = [], 0
        for i, s in enumerate(onsets):
            nxt = onsets[i + 1] if i + 1 < len(onsets) else steps
            if i:
                c = int(np.clip(c + rng.choice([-2, -1, -1, 1, 1, 2, 0]), -4, 5))
            notes.append((s, max(1, min(nxt - s, 4)), c))
        return cls(notes, steps)

    def realise(self, chord_at, scale_pcs, start_beat: float, step_beats: float = 0.5,
                centre: int = 76, low: int = 69, high: int = 88) -> list[tuple[float, int, float]]:
        """-> [(beat, midi, length_beats)]; strong steps land on chord tones."""
        out = []
        for step, length, c in self.notes:
            beat = start_beat + step * step_beats
            ch = chord_at(beat)
            target = centre + c * 2
            strong = (step * step_beats) % 1 == 0
            pcs = ch.pcs if strong else sorted(set(scale_pcs) | set(ch.pcs))
            out.append((beat, nearest(target, pcs, low, high), length * step_beats))
        return out
