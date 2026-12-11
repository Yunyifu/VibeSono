# Python API

Use it for a sound or arrangement the JSON score cannot express. The CLI is built on the same functions.

```python
import sys; sys.path.insert(0, "<skill folder>")      # the folder that contains SKILL.md
import numpy as np
import vibesono as vs
from vibesono import dsp, instruments as ins, sfx, theory, loudness

SR = vs.SR                                  # 48000
buf = np.zeros((2, vs.n_of(4.0)), np.float32)

# instruments return float32 peaking at 1.0 (stereo for pad/strings/supersaw/air); set level where you place them
vs.place(buf, ins.kick(), 0.0, gain_db=-4)
for i, m in enumerate(theory.voice(theory.chord("vi7", theory.key("D major")))):
    vs.place(buf, ins.epiano(vs.audio.midi_hz(m), 2.0, 0.6), 0.5, gain_db=-12, pan=(i - 1.5) * 0.25)
vs.place(buf, sfx.make("whoosh"), 1.8 - sfx.anchor_offset("whoosh", sfx.make("whoosh")), gain_db=-10)

buf = dsp.reverb(buf, decay=1.6, mix=0.2, tail=False)
out, meas = loudness.master(buf, lufs=-16, true_peak=-1)
vs.write_wav("sketch.wav", out)
print(meas)
```

## Modules

| Module | Main functions |
| --- | --- |
| `audio` | `SR`, `n_of`, `db`, `midi_hz`, `place(dst, src, at, gain_db, pan)`, `stereo`, `fade`, `trim`, `normalize`, `fit`, `read_wav`, `write_wav(bits=16/24/32)`, `load` (any format via ffmpeg) |
| `dsp` | oscillators `sine`, `saw`, `square`, `triangle` (band-limited), `noise(color=white/pink/brown)`; envelopes `env_exp`, `env_adsr`, `env_points`; filters `lowpass`, `highpass`, `bandpass`, `resonator`, `eq`, `onepole`; `saturate`, `widen`, `speed`, `tape_stop`, `band_sweep` (riser/whoosh core), `delay`, `chorus`, `reverb`, `compress(key=sidechain)`, `limit`, `automate` |
| `instruments` | drums `kick`, `snare`, `clap`, `snap`, `rim`, `hat`, `shaker`, `crash`, `tom`, `tick`, `crackle`; bass `sub`, `bass`, `synth_bass`; keys/mallets `epiano`, `piano`, `pluck` (Karplus–Strong), `pizz`, `marimba`, `bell`; sustained `pad`, `strings`, `supersaw`, `soft_lead`, `air` |
| `theory` | `note("F#3")`, `key("A minor")`, `chord("Imaj7", key)`, `progression("I vi IV,V", key)`, `voice(chord, prev)` (voice leading), `bass_note`, `nearest`, `Motif.make(...).realise(...)` |
| `sfx` | `make(name, seed, pitch, length)`, `variant(name, k)`, `anchor_offset(name, audio)`, `names(category, mood)`, `register(...)` to add your own |
| `score` | `load_spec`, `plan(spec)`, `describe(plan)`, `render(plan)`, `render_cues(spec)`, `fit_tempo` |
| `timing` | `Timing(voice=..., srt=..., fps=...)`: `resolve(ref)`, `speech()`, `word_time(seg, text)` |
| `mix` | `mix(...)`, `duck_curve`, `ride`, `voice_chain`, `detect_speech`, `silent_gaps` |
| `loudness` | `integrated`, `momentary`, `short_term`, `loudness_range`, `true_peak_db`, `section_loudness`, `measure`, `master`, `PRESETS` |
| `analyze` | `report`, `sync_check`, `onset_envelope`, `plot`, `format_report` |

Instrument results are cached and **read-only**. Copy them (`np.array(x)`) before editing in place.

## Adding an effect

```python
from vibesono.sfx import register
from vibesono import dsp

@register("ui", mood="light", anchor="start")
def droplet(seed=0, length=1.0):
    """Water droplet: fast upward sine chirp."""
    t = np.arange(vs.n_of(0.12)) / vs.SR
    return np.sin(2 * np.pi * np.cumsum(600 * 3 ** (t / 0.12)) / vs.SR) * dsp.env_exp(0.12, 0.03)
```
To ship it with the skill, add it to `vibesono/sfx.py` and to the table in `references/sfx.md`.

## Add-on packs

A pack adds styles and effects without touching the core: a folder `vibesono/<pack>/` (next to `sfx.py`) whose `__init__.py` sets `PACK = {"name": ..., "version": ...}` and registers on import:

```python
PACK = {"name": "mypack", "version": "1.0"}
from .. import sfx, styles

@sfx.register("ui", pack="mypack")
def droplet(seed=0, length=1.0):
    """Water droplet: fast upward sine chirp."""
    ...

styles.add(styles.Style("mystyle", "One-line description.", "light", 100, (90, 110), "C major", "I IV V I",
                        {"pad": 0.0}, pattern_fn, pack="mypack"))
```
Packs load when `vibesono` is imported; `vibesono doctor` lists them. Names must be new: redefining a core style or effect raises.
