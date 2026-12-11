# Score and cue-sheet format

Both files are JSON. Relative paths inside them resolve from the file's own folder. Unknown keys (for example `"_comment"`) are ignored.

## Time references

Anywhere a time is expected (`from`, `to`, `markers`, `hits[].at`, `cues[].at`) you can write:

| Form | Meaning |
| --- | --- |
| `12.5`, `"12.5s"` | seconds |
| `"f:375"`, `"375f"` | video frame (needs `fps`) |
| `"start"`, `"end"` | 0 / the piece's duration |
| `"panic"` | a name from `markers` (markers may refer to each other) |
| `"s03"`, `"s03.end"`, `"s03.speech"` | voice segment start / end / first word |
| `"s23:慌"`, `"s23:慌.end"` | first word in segment s23 whose text contains 慌 (start / end of that text) |
| `"cue:5"`, `"cue:5.end"` | subtitle cue 5 from the SRT (1-based) |
| `{"seg": "s23", "word": "慌", "edge": "start", "offset": -0.05}` | object form, with an offset in seconds |
| `{"marker": "panic", "offset": 0.5}`, `{"frame": 375}`, `{"cue": 5}`, `{"at": 12.5}` | |

With `fps` set (and `"quantize": true`, the default), every resolved time snaps to the frame grid, so the music hits the same frame your visuals use (`round(t * fps) / fps`).

## Score

```json
{
  "voice": "public/audio/voice/voice.json",
  "fps": 30,
  "seed": 5,
  "markers": {"panic": "s23:慌", "ch2": "s25", "final": "s37:有的是"},
  "sections": [
    {"style": "bounce", "to": "panic", "key": "F major", "bpm": 112, "energy": [0.45, 0.85], "end": "cut"},
    {"style": "ambient", "to": "ch2", "key": "D major", "energy": 0.45, "start": "hit"},
    {"style": "warm", "to": "final", "key": "D major", "progression": "Imaj7 V vi7 IV",
     "bpm": 96, "energy": [0.35, 0.8], "end": "final"}
  ],
  "hits": [{"at": "ch2", "sfx": "impact_soft", "gain_db": -10}],
  "master": {"lufs": -16, "true_peak": -1}
}
```

### Top level

| Key | Default | Meaning |
| --- | --- | --- |
| `duration` | voice duration | seconds (required without `voice`/`srt`) |
| `voice` | — | voice.json: `segments[{id, start, end, words[{text or word, start, end}]}]`, optional `duration`. Whisper-style JSON works. |
| `srt` | — | subtitle file, for `cue:N` references and speech detection |
| `fps` | — | enables frame references and frame snapping |
| `quantize` | `true` | snap resolved times to frames |
| `seed` | `1` | change for a different take (melodies, humanize, noise) |
| `markers` | `{}` | named sync points |
| `sections` | one `warm` section | see below |
| `hits` | `[]` | one-shots on markers: `{"at", "sfx": name}` or `{"at", "inst": "crash"|"kick"|"sub"}`, plus `gain_db` (−6), `pan`, `seed`, `pitch` |
| `melody` | `"duck"` | default for sections: `duck` (−8 dB under speech), `gaps` (rest under speech), `on`, `off` |
| `master` | `{"lufs": -16, "true_peak": -1}` | also `pocket` (carve 420 Hz / 3 kHz for the voice; on when there is a voice), `fade_out` (0.4 s), `highpass` (30 Hz) |
| `out` | `<score name>.wav` | default output path |

### Sections

Each section runs from `from` (default: previous section's end, or 0) to `to` (default: next section's `from`, or `end`).

| Key | Default | Meaning |
| --- | --- | --- |
| `style` | `warm` | `warm`, `lofi`, `bounce`, `uplift`, `hype`, `ambient`, `tension`, `rest` |
| `key` | style default | `"F major"`, `"Am"`, `"D minor"`, `"Bb dorian"` … |
| `progression` | style default | one chord per bar: `"I vi IV V"`; roman numerals (`ii7`, `Imaj7`, `bVII`, `V7`, `vi9`, `IVadd9`, `IV/I` for a slash bass) or names (`"Fmaj7 G Em7 Am7"`, `"C/E"`). `"IV,V"` splits a bar; `"."` repeats the previous bar. Lowercase numerals are minor. |
| `bpm` | style default | tempo hint |
| `bpm_range` | style range, or ±12 % around `bpm` | allowed fitted range |
| `land` | `"auto"` (`"free"` for a last section that runs to the end) | what the section end must land on: `auto` (a bar line if the tempo can stay in range, else half a bar, else a beat), `bar`, `half`, `beat`, or `free` (no fitting) |
| `bars` | — | force an exact bar count (tempo follows) |
| `energy` | style default | `0..1` or `[start, end]` linear ramp; layers enter at their thresholds (`references/styles.md`) |
| `layers` | — | override thresholds, e.g. `{"lead": 0.3, "kick": 1.1}` (above 1 = never) |
| `mute` / `solo` | — | layer names |
| `start` | `"none"` | `hit` (kick + crash + chord on the first downbeat), `swell` (reverse cymbal into it), `soft` (one-beat fade-in); string or list |
| `end` | `"ring"` (`"final"` for a last section ending before the piece does) | `ring` (tails overlap the next section), `cut` (music stops `gap` beats before the end, default 0.5), `riser` (noise riser over the last `riser_beats`, default 4), `tape-stop`, `fade` (last bar), `final` (tonic chord on the end point, ringing to the end of the piece); string or list, e.g. `["riser", "cut"]` |
| `gap` | `0.5` | beats of silence before the end with `cut` |
| `melody` | top-level `melody` | per-section override |
| `lead_duck_db` | `-8` | melody reduction under speech with `duck` |
| `humanize` | `0.004` | timing jitter (seconds, standard deviation); `0` for machine-tight |
| `gain_db` | `0` | whole-section trim |
| `mix` | — | per-bus trims, e.g. `{"drums": -3, "pad": 2}` (buses: drums, bass, keys, pad, lead, fx) |
| `name` | index | label in reports |

**How tempo fitting works.** For a section of length *L* seconds that must land on a bar line, VibeSono picks the whole number of bars whose tempo is inside the allowed range and closest to the hint. Example: 60.8 s with a 112 BPM hint → 28 bars at 110.53 BPM. The next section starts exactly there, on its own downbeat. Short sections automatically fall back to half-bar or beat landing. Use `vibesono plan` to see the result before rendering. If it still warns (a section only a second or two long), merge it into its neighbour, widen `bpm_range`, or change `bpm`.

## Cue sheet (sound effects)

```json
{
  "voice": "public/audio/voice/voice.json",
  "fps": 30,
  "markers": {"reveal": "s07:人话"},
  "defaults": {"gain_db": -10},
  "vary": true,
  "cues": [
    {"at": "f:0", "sfx": "whoosh_up", "gain_db": -14},
    {"at": "s03", "sfx": "pop"},
    {"at": "reveal", "sfx": "whoosh", "pan": -0.3},
    {"at": 12.4, "sfx": "riser", "length": 1.5},
    {"at": 20.0, "sfx": "ding", "seed": 4, "pitch": 1.05, "anchor": "start"}
  ]
}
```

| Key | Meaning |
| --- | --- |
| `duration`, `voice`, `srt`, `fps`, `markers` | as in the score; the stem is `duration` long |
| `defaults` | fields merged into every cue |
| `vary` | default `true`: repeated effects cycle through deterministic variations (different noise, ±3 % pitch) |
| `cues[].at` | the **sync moment** (any time reference) |
| `cues[].sfx` | effect name (`vibesono sfx list`) |
| `cues[].gain_db` | default −8; every effect is pre-normalised to the same loudness (−18 LUFS momentary peak, ≤ −1 dBFS), so gains are comparable |
| `cues[].pan` | −1..1 (mono effects); omit to keep the effect's own stereo image |
| `cues[].seed`, `pitch`, `length` | explicit variation; `length` stretches time-based effects (whooshes, risers, typing) |
| `cues[].anchor` | `auto` (effect's own anchor: start, peak or end), `start`, or seconds into the file |

The stem is limited to −1 dBFS only if overlapping cues would clip.
