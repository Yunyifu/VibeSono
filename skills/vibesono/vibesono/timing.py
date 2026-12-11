"""Time references: seconds, frames, voice segments and words, subtitle cues, named markers.

A reference can be written as:
  12.5 / "12.5s"              seconds
  "f:375" / "375f"            a video frame (needs fps)
  "start" / "end"             0 or the piece's duration
  "<marker name>"             a name from the spec's "markers"
  "s03" / "s03.end"           start (or end) of a voice segment
  "s23:慌" / "s23:慌.end"     the first word of a voice segment that contains this text
  "cue:5"                     start of subtitle cue 5 (1-based, from an SRT)
  {"seg": "s23", "word": "慌", "edge": "start", "offset": -0.05}
  {"marker": "panic", "offset": 0.5}, {"frame": 375}, {"cue": 5}, {"at": 12.5}

Voice timing comes from a voice.json with segments[{id, start, end, words[{text|word, start, end}]}]
(the format the doubao-tts skill writes; Whisper-style JSON also works) or from an SRT file.
With fps set, resolved times snap to the frame grid so audio lands on the same frame as the picture.
"""
from __future__ import annotations

import json
import re
from pathlib import Path


def _srt_time(s: str) -> float:
    h, m, rest = s.strip().replace(".", ",").split(":")
    sec, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000


def parse_srt(text: str) -> list[dict]:
    cues = []
    for block in re.split(r"\n\s*\n", text.strip().replace("\r\n", "\n")):
        lines = [ln for ln in block.split("\n") if ln.strip()]
        for i, ln in enumerate(lines):
            if "-->" in ln:
                a, b = ln.split("-->")
                cues.append({"start": _srt_time(a), "end": _srt_time(b.split()[0]), "text": " ".join(lines[i + 1:])})
                break
    return cues


class Timing:
    def __init__(self, voice=None, srt=None, fps: float | None = None, duration: float | None = None,
                 markers: dict | None = None, quantize: bool = True, base_dir: Path | str = "."):
        self.base = Path(base_dir)
        self.fps = float(fps) if fps else None
        self.quantize = quantize and bool(self.fps)
        self.segments: list[dict] = []
        self.cues: list[dict] = []
        self.voice_duration = None
        if voice:
            data = voice if isinstance(voice, dict) else json.loads(self._path(voice).read_text(encoding="utf-8"))
            self._load_voice(data)
        if srt:
            self.cues = parse_srt(self._path(srt).read_text(encoding="utf-8"))
        self._duration = duration
        self.markers_spec = dict(markers or {})
        self._resolved: dict[str, float] = {}

    def _path(self, p) -> Path:
        p = Path(p)
        return p if p.is_absolute() else self.base / p

    def _load_voice(self, data: dict):
        segs = data.get("segments") or []
        if not segs and data.get("words"):
            segs = [{"id": "all", "words": data["words"]}]
        for i, s in enumerate(segs):
            words = [{"text": w.get("text", w.get("word", "")), "start": float(w["start"]), "end": float(w["end"])}
                     for w in s.get("words") or [] if "start" in w and "end" in w]
            start = float(s.get("start", words[0]["start"] if words else 0.0))
            end = float(s.get("end", words[-1]["end"] if words else start))
            self.segments.append({"id": str(s.get("id", f"s{i + 1:02d}")), "start": start, "end": end,
                                  "speechStart": float(s.get("speechStart", words[0]["start"] if words else start)),
                                  "speechEnd": float(s.get("speechEnd", words[-1]["end"] if words else end)),
                                  "text": s.get("text", "".join(w["text"] for w in words)), "words": words})
        self.voice_duration = float(data["duration"]) if "duration" in data else (
            max((s["end"] for s in self.segments), default=None))

    # ------------------------------------------------------------ duration
    @property
    def duration(self) -> float:
        if self._duration is not None:
            return float(self.resolve(self._duration)) if not isinstance(self._duration, (int, float)) else float(self._duration)
        if self.voice_duration:
            return self.voice_duration
        if self.cues:
            return max(c["end"] for c in self.cues)
        raise ValueError("duration unknown: set \"duration\" or give a voice/srt")

    def snap(self, t: float) -> float:
        return round(t * self.fps) / self.fps if self.quantize else t

    # ------------------------------------------------------------ lookups
    def segment(self, sid: str) -> dict:
        for s in self.segments:
            if s["id"] == sid:
                return s
        raise KeyError(f"voice segment {sid!r} not found")

    def word_time(self, sid: str, text: str, edge: str = "start") -> float:
        s = self.segment(sid)
        joined, owner = "", []
        for i, w in enumerate(s["words"]):
            joined += w["text"]
            owner += [i] * len(w["text"])
        idx = joined.find(text)
        if idx < 0:
            raise KeyError(f"text {text!r} not in segment {sid} ({s['text']!r})")
        if edge == "end":
            return s["words"][owner[idx + len(text) - 1]]["end"]
        return s["words"][owner[idx]]["start"]

    def resolve(self, ref, _stack=()) -> float:
        """Reference -> seconds (snapped to frames when fps is set)."""
        return self.snap(self._raw(ref, _stack))

    def _raw(self, ref, stack) -> float:
        if isinstance(ref, (int, float)):
            return float(ref)
        if isinstance(ref, dict):
            off = float(ref.get("offset", 0.0))
            if "at" in ref:
                base = self._raw(ref["at"], stack)
            elif "frame" in ref:
                base = self._frames(float(ref["frame"]))
            elif "cue" in ref:
                base = self._cue(int(ref["cue"]), ref.get("edge", "start"))
            elif "marker" in ref:
                base = self._raw(ref["marker"], stack)
            elif "seg" in ref:
                edge = ref.get("edge", "start")
                if "word" in ref:
                    base = self.word_time(str(ref["seg"]), str(ref["word"]), edge)
                else:
                    s = self.segment(str(ref["seg"]))
                    base = s["end"] if edge == "end" else (s["speechStart"] if edge == "speech" else s["start"])
            else:
                raise ValueError(f"cannot read time reference {ref!r}")
            return base + off
        s = str(ref).strip()
        if s == "start":
            return 0.0
        if s == "end":
            return self.duration
        m = re.fullmatch(r"(-?\d+(?:\.\d+)?)s?", s)
        if m:
            return float(m.group(1))
        m = re.fullmatch(r"f:(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)f", s)
        if m:
            return self._frames(float(m.group(1) or m.group(2)))
        m = re.fullmatch(r"cue:(\d+)(\.end)?", s)
        if m:
            return self._cue(int(m.group(1)), "end" if m.group(2) else "start")
        if s in self.markers_spec:
            if s in stack:
                raise ValueError(f"marker {s!r} refers to itself")
            if s not in self._resolved:
                self._resolved[s] = self._raw(self.markers_spec[s], stack + (s,))
            return self._resolved[s]
        m = re.fullmatch(r"([^:.]+)(?::(.+?))?(\.end|\.speech)?", s)
        if m and self.segments:
            sid, word, edge = m.group(1), m.group(2), (m.group(3) or ".start")[1:]
            if any(seg["id"] == sid for seg in self.segments):
                if word:
                    return self.word_time(sid, word, edge)
                return self._raw({"seg": sid, "edge": edge}, stack)
        raise KeyError(f"unknown time reference {ref!r}")

    def _frames(self, f: float) -> float:
        if not self.fps:
            raise ValueError("frame references need \"fps\"")
        return f / self.fps

    def _cue(self, i: int, edge: str) -> float:
        if not 1 <= i <= len(self.cues):
            raise KeyError(f"subtitle cue {i} not found ({len(self.cues)} cues)")
        return self.cues[i - 1]["end" if edge == "end" else "start"]

    def markers(self) -> dict[str, float]:
        return {name: self.resolve(name) for name in self.markers_spec}

    # ------------------------------------------------------------ speech
    def speech(self, bridge: float = 0.35) -> list[tuple[float, float]]:
        """Intervals where someone is talking (words merged across gaps shorter than `bridge`)."""
        spans = []
        for s in self.segments:
            if s["words"]:
                spans += [(w["start"], w["end"]) for w in s["words"]]
            else:
                spans.append((s["speechStart"], s["speechEnd"]))
        spans += [(c["start"], c["end"]) for c in self.cues]
        spans.sort()
        merged: list[list[float]] = []
        for a, b in spans:
            if merged and a - merged[-1][1] <= bridge:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        return [(a, b) for a, b in merged]

    def in_speech(self, t: float, spans=None) -> bool:
        for a, b in spans if spans is not None else self.speech():
            if a <= t < b:
                return True
        return False
