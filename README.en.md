<div align="center">

<img src="docs/assets/hero.svg" alt="VibeSono: score-to-picture music, sound effects and mixing for videos made with code" width="100%">

<h3>An Agent Skill that scores, sound-designs and mixes videos made with code</h3>

Write a JSON score and name the words and frames that matter.<br>
VibeSono fits the tempo so those moments land on downbeats, synthesizes the effects, ducks the music under the voice,<br>
and hands back a loudness and sync report you can check line by line.

<p>
<img alt="version" src="https://img.shields.io/badge/version-0.2.0_preview-7C5CFF?style=flat-square">
<img alt="license" src="https://img.shields.io/badge/license-MIT-2DD4BF?style=flat-square">
<img alt="python" src="https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white">
<img alt="deps" src="https://img.shields.io/badge/deps-numpy_%2B_scipy-013243?style=flat-square&logo=numpy&logoColor=white">
<img alt="offline" src="https://img.shields.io/badge/offline-deterministic-FFD84D?style=flat-square">
</p>
<p>
<img alt="agents" src="https://img.shields.io/badge/Agent_Skills-Claude_Code_%C2%B7_Codex_%C2%B7_WorkBuddy_%C2%B7_CodeBuddy-B9A6FF?style=flat-square">
</p>

[简体中文](README.md) · **English** · [Official website](https://vibesono.com)

</div>

---

> **Your agent cannot listen.** So VibeSono turns every musical decision into something it can **plan, render and measure**:
> sync points live in the score, tempo is computed, loudness is metered, and the report says how many milliseconds each accent missed by.

## ✨ Highlights

<table>
<tr>
<td width="33%" valign="top">

**🎯 Sync to a word**<br>
A sync point can be seconds, a frame (`f:375`), a voice segment (`s03`), a single word (`s23:慌`) or a subtitle cue (`cue:5`). Times snap to your video's frame grid.

</td>
<td width="33%" valign="top">

**🥁 Tempo fitting**<br>
Each section picks a whole number of bars inside its style's tempo range, so the next sync point lands on a downbeat. New voice take? Re-run; the score does not change.

</td>
<td width="33%" valign="top">

**🎹 Eight styles**<br>
warm, lofi, bounce, uplift, hype, ambient, tension, rest. Layers enter as `energy` rises, and the melody steps back under speech.

</td>
</tr>
<tr>
<td valign="top">

**🔊 58 procedural effects**<br>
UI, transitions, impacts, musical and foley. Each knows its sync anchor (a whoosh's pass-by, a riser's peak), and all share one loudness.

</td>
<td valign="top">

**🎚️ Voice-aware mixing**<br>
The bed sits relative to the voice and dips 0.2 s **before** each phrase, so the first syllable is never buried. The master meets loudness, true peak and LRA together.

</td>
<td valign="top">

**📏 Built-in QA**<br>
BS.1770 loudness, LRA, true peak, silence and mono checks. The sync check finds the real onset at every marker and passes only within one frame.

</td>
</tr>
</table>

**Offline, deterministic, no plugins.** Only numpy and scipy: no DAW, VSTs, sample libraries or API keys. The same score renders bit-identical every time.

## 🎯 The core idea: land the moment on the beat

<img src="docs/assets/tempo-fit.svg" alt="Tempo fitting moves the word 慌 from mid-bar at 112 BPM to the first beat of bar 29 at 110.53 BPM" width="100%">

The score says `"punch": "s23:慌"`: this word (慌, "panic") must hit the beat.

- At bounce's default 112 BPM, the word falls at bar 28.37, 0.8 s after a downbeat. It sounds off.
- VibeSono searches bounce's 100–124 BPM range for a whole number of bars and gets **28 bars at 110.53 BPM**. The word now lands on beat 1 of bar 29, frame 1824.
- The first section builds with a `riser` and `cut`s half a beat early to leave a breath; the next one starts on that frame with a `hit`.

The voice timings in the figure come from a real narrated video. The bottom line is `vibesono plan` output, verbatim.

## 🎧 A one-minute style tour

<!-- Demo video: edit this file on GitHub and drag vibesono-demo.mp4 onto this line; GitHub turns it into a playable video. -->

<img src="docs/assets/qa-demo.png" alt="QA plot from vibesono demo: waveform, spectrogram, loudness and sync markers" width="100%">

`vibesono demo --png` writes eight seconds in each of seven styles, fits each to whole bars, adds effects, mixes and checks the result. Measured on this render:

| Integrated | Loudness range | True peak | Silent gaps | Onset error of both `hit`s | Render + mix + QA |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **−15.01 LUFS** | **2.69 LU** | **−1.55 dBTP** | none | **−4.3 ms** (a frame is 33 ms) | 16 s (M1 Pro) |

## 🧭 Workflow

<img src="docs/assets/workflow.svg" alt="Workflow: sync points, score, sound effects, mix, verify" width="100%">

```bash
vibesono plan  script/score.json                     # fitted tempos and where every point lands, no audio
vibesono score script/score.json -o public/audio/music/bgm.wav --stems out/stems
vibesono cues  script/cues.json  -o public/audio/sfx-stem.wav
vibesono mix   --voice public/audio/voice/voice.wav --music public/audio/music/bgm.wav \
               --sfx public/audio/sfx-stem.wav --voice-json public/audio/voice/voice.json \
               -o public/audio/mix.wav --report out/mix.json
vibesono check public/audio/music/bgm.wav --score script/score.json --all-markers --png out/qa.png
```

`vibesono` is short for `python3 <skill folder>/scripts/vibesono.py`. Usually you don't type any of this; you ask your agent (see [Quick start](#-quick-start)).

## 📦 Install

```bash
git clone https://github.com/Yunyifu/VibeSono.git
cd VibeSono
./install.sh          # detects the agents on this machine and installs for each (user scope)
```

| Agent | Command | Installs to |
| --- | --- | --- |
| Claude Code | `./install.sh --agent claude` | `~/.claude/skills/vibesono` |
| Codex | `./install.sh --agent codex` | `~/.agents/skills/vibesono` |
| WorkBuddy | `./install.sh --agent workbuddy` | `~/.workbuddy/skills/vibesono` |
| CodeBuddy | `./install.sh --agent codebuddy` | `~/.codebuddy/skills/vibesono` |
| Any other `SKILL.md` host | `./install.sh --dest <skills dir>` | wherever you point it |

<details>
<summary><b>More options: per-project, Windows, Claude Code plugin, zip</b></summary>

```bash
./install.sh --agent all --project /path/to/repo   # into a project (.claude/skills, .agents/skills, ...)
./install.sh --link --agent claude                 # symlink instead of copy, for developing VibeSono
./install.sh --deps ...                            # also prepare Python deps (runs doctor)
./install.sh --dry-run ...                         # print what would happen
./install.sh --uninstall ...                       # remove
```

- **Windows** (PowerShell): `.\install.ps1 -Agent claude,codex`, with the same options: `-Project`, `-Dest`, `-Link`, `-Uninstall`, `-Deps`. WorkBuddy on Windows defaults to `%APPDATA%\WorkBuddy\skills`.
- **Claude Code plugin**: the repo ships `.claude-plugin/marketplace.json`. Add it with `/plugin marketplace add <owner>/VibeSono`, then `/plugin install vibesono@vibesono`.
- **Zip**: `python3 tools/package.py` writes `dist/vibesono-<version>.zip` with a single `vibesono/` folder. Unzip it into any skills folder, or import it in WorkBuddy or Claude.ai skill settings.
- **Manual**: copy `skills/vibesono/` into your agent's skills folder.

</details>

**Python dependencies**: on first run, if the current Python lacks numpy and scipy, the launcher creates a private venv (`~/.cache/vibesono/venv`) and installs them there, leaving your system alone. Or run `pip install -r skills/vibesono/requirements.txt` yourself. matplotlib (QA plots) and ffmpeg (mp3/m4a input) are optional.

```bash
python3 skills/vibesono/scripts/vibesono.py doctor         # check the environment and run a synthesis self-test
python3 skills/vibesono/scripts/vibesono.py demo --png     # render the one-minute style tour above
```

## 🚀 Quick start

**Ask your agent.** In your video project:

> Score this video with vibesono: music, sound effects and the mix. Tell me the loudness and the frame each key moment lands on.

It follows `SKILL.md`: pick sync points from the voice, write the score, `plan` before rendering, write the cue sheet, mix, verify, and report the measured values, for example "final chord on 有的是 at 95.600 s / frame 2868".

**Or write the score yourself.** A minimal one:

```json
{
  "voice": "../public/audio/voice/voice.json",
  "fps": 30,
  "markers": {"punch": "s23:慌", "ch2": "s25", "last": "s37:有的是"},
  "sections": [
    {"style": "bounce",  "to": "punch", "energy": [0.45, 0.85], "end": ["riser", "cut"]},
    {"style": "ambient", "to": "ch2",   "energy": 0.45, "start": "hit"},
    {"style": "warm",    "to": "last",  "energy": [0.35, 0.8], "end": "final"}
  ]
}
```

```console
$ vibesono plan script/score.json
§1 bounce     0.000 (f0) ->  60.800 (f1824)  110.53 BPM (hint 112), 28 bars, fitted 112 beats, lands on a bar line
```

<details>
<summary><b>Time references and section options</b></summary>

Anywhere a time is expected (`from`, `to`, `markers`, `hits[].at`, `cues[].at`):

| Form | Meaning |
| --- | --- |
| `12.5`, `"12.5s"` | seconds |
| `"f:375"`, `"375f"` | video frame (needs `fps`) |
| `"s03"`, `"s03.end"`, `"s03.speech"` | voice segment start / end / first word |
| `"s23:慌"`, `"s23:慌.end"` | first word in s23 containing 慌 (start / end) |
| `"cue:5"` | subtitle cue 5 from the SRT |
| `"punch"` | a name from `markers` (markers may refer to each other) |
| `{"marker": "punch", "offset": 0.5}` | object form with an offset |

How sections start and end:

| `start` | Effect | `end` | Effect |
| --- | --- | --- | --- |
| `hit` | kick + crash + chord on the first downbeat | `ring` | tails overlap the next section (default) |
| `swell` | reverse cymbal into it | `cut` | stop half a beat early, room for the punchline |
| `soft` | one-beat fade-in | `riser` | rising sweep over the last 4 beats |
| | | `tape-stop` | tape stop |
| | | `fade` | fade over the last bar |
| | | `final` | tonic chord on the end point |

Every field: [`references/score-format.md`](skills/vibesono/references/score-format.md).

</details>

## 🎹 Eight styles

| Style | Sounds like | BPM | Use for |
| --- | --- | :---: | --- |
| ![warm](https://img.shields.io/badge/-warm-FFA94D?style=flat-square) | warm electric-piano groove | 96 (84–108) | the calm explainer default |
| ![lofi](https://img.shields.io/badge/-lofi-A3E635?style=flat-square) | dusty swung beat, jazzy 7th/9th chords, vinyl crackle | 82 (70–92) | relaxed, personal, tools and study |
| ![bounce](https://img.shields.io/badge/-bounce-F472B6?style=flat-square) | pizzicato and marimba with snaps | 112 (100–124) | playful, comedic, "look at this" |
| ![uplift](https://img.shields.io/badge/-uplift-2DD4BF?style=flat-square) | bright piano arpeggios, claps and pads | 110 (96–124) | tech optimism, achievements, call to action |
| ![hype](https://img.shields.io/badge/-hype-FB7185?style=flat-square) | four-on-the-floor, offbeat bass, supersaw stabs | 126 (118–132) | showcase reels, hook montages |
| ![ambient](https://img.shields.io/badge/-ambient-60A5FA?style=flat-square) | slow pads, bells and air, no drums | 70 (50–90) | reflection, before a reveal, outros |
| ![tension](https://img.shields.io/badge/-tension-A78BFA?style=flat-square) | pulsing bass, clock ticks, dark pad | 100 (84–120) | curiosity, "here's the catch", no alarms |
| ![rest](https://img.shields.io/badge/-rest-64748B?style=flat-square) | a deliberate hole: only hits and tails | — | let one line stand alone |

`energy` sets how many layers play: around 0.3 is pad and keys for dense explanation, 0.5–0.65 adds light drums, 0.7+ is for transitions and montages, and 0.8–1.0 for moments with no voice. A ramp such as `[0.3, 0.9]` grows the arrangement across a section on its own. Every boundary is a downbeat, so switching styles between chapters is safe. See [`references/styles.md`](skills/vibesono/references/styles.md).

## 🔊 58 sound effects

| Category | Effects |
| --- | --- |
| **UI** (21) | `click` `tap` `tick` `toggle` `pop` `pop_hi` `bubble` `blip` `type` `typing` `counter` `ding` `success` `error` `notify` `send` `coin` `cash` `shutter` `scan` `swap` |
| **Transition** (14) | `whoosh` `whoosh_up` `whoosh_big` `whip` `swipe` `slide` `riser` `downer` `reverse_swell` `rewind` `glitch` `flash` `card` `page` |
| **Impact** (9) | `thud` `impact_soft` `impact` `boom` `stamp` `slam` `sub_drop` `shatter` `clank` |
| **Musical** (6) | `chime` `shimmer` `sparkle` `reveal` `tada` `fail` |
| **Foley** (8) | `scribble` `pencil` `paper` `clock` `power_up` `power_down` `plug` `rattle` |

Every effect is rendered to the same loudness (loudest 400 ms at −18 LUFS, peak ≤ −1 dBFS), so `gain_db` means the same for a click and a whoosh. A cue's `at` is the **sync moment**: a `whoosh` passes by there, a `riser` tops out there, and VibeSono shifts the file for you. Repeated effects rotate through deterministic variations so they don't sound mechanical.

```json
{
  "voice": "../public/audio/voice/voice.json",
  "fps": 30,
  "defaults": {"gain_db": -10},
  "cues": [
    {"at": "f:0",     "sfx": "whoosh_up", "gain_db": -14},
    {"at": "s03",     "sfx": "pop"},
    {"at": "s07:人话", "sfx": "whoosh", "pan": -0.3},
    {"at": 20.0,      "sfx": "ding"}
  ]
}
```

Matching effects to visual events, and the mood of each effect: [`references/sfx.md`](skills/vibesono/references/sfx.md). The default leans friendly: `vibesono sfx list --mood light` shows only that set.

## 🎚️ Mixing and QA

| Preset | Integrated | True peak | LRA ceiling | For |
| --- | :---: | :---: | :---: | --- |
| `video` (default) | −15 LUFS | −1.5 dBTP | 3.5 LU | short-form vertical video, phone speakers |
| `streaming` | −14 LUFS | −1.0 dBTP | — | YouTube-style platforms |
| `podcast` | −16 LUFS | −1.5 dBTP | — | spoken word |
| `broadcast` | −23 LUFS | −1.0 dBTP | — | EBU R128 |

What `vibesono mix` does:

1. **Voice chain**: high-pass, de-mud, presence and air, then a 3:1 compressor. Skip it with `--no-chain` if the voice is already processed.
2. **Speech pocket**: the bed is carved a little at 450 Hz and 2.6 kHz.
3. **Look-ahead ducking**: from word timings, the bed starts dipping 0.2 s before each phrase and is fully down 50 ms before the first syllable. Pauses under 0.6 s stay ducked, so the bed does not pump.
4. **Master**: gain plus a look-ahead true-peak limiter, iterated until loudness is within 0.1 LU of target. If LRA is over the ceiling, a slow rider on 3-second short-term loudness evens it out instead of a fast compressor.
5. **Report**: if any check fails, the command exits non-zero, so an agent cannot pretend it passed.

`vibesono check` reports loudness, LRA, true and sample peak, clipping, DC offset, L/R correlation and mono fold-down loss, silent gaps, loudness per section, and the sync result at every marker. `--png` draws the waveform, spectrogram and loudness plot shown above.

**Measured on a real video.** A 98-second explainer with 37 narration segments, re-scored with VibeSono:

| Loudness | True peak | LRA | Bed under speech | Bed in pauses | Onset error on key hits |
| :---: | :---: | :---: | :---: | :---: | :---: |
| −15.06 LUFS | −1.55 dBTP | 3.22 LU | 13.1 LU below voice | 10.2 LU below voice | ±1 ms |

## 🎞️ Remotion

Put your composition's `fps` in the score and cue sheet. Every time snaps to the frame grid, the same frame your visual code gets from `Math.round(t * fps)`. Play only the mastered mix in the main composition:

```tsx
import {Audio, staticFile} from 'remotion';

<Audio src={staticFile('audio/mix.wav')} />
```

After a new voice take or a speed change, re-run `score`, `cues` and `mix`; nothing is hard-coded in seconds. To place effects from Remotion instead, see [`references/remotion.md`](skills/vibesono/references/remotion.md).

## 🐍 Python API

For a sound the JSON score cannot express, use the same functions the CLI is built on:

```python
import sys; sys.path.insert(0, "skills/vibesono")   # the folder that contains SKILL.md
import numpy as np
import vibesono as vs
from vibesono import dsp, instruments as ins, sfx, theory, loudness

buf = np.zeros((2, vs.n_of(4.0)), np.float32)        # 4 s of stereo at 48 kHz
vs.place(buf, ins.kick(), 0.0, gain_db=-4)
for i, m in enumerate(theory.voice(theory.chord("vi7", theory.key("D major")))):
    vs.place(buf, ins.epiano(vs.audio.midi_hz(m), 2.0, 0.6), 0.5, gain_db=-12, pan=(i - 1.5) * 0.25)
w = sfx.make("whoosh")
vs.place(buf, w, 1.8 - sfx.anchor_offset("whoosh", w), gain_db=-10)   # whoosh peaks at 1.8 s

out, meas = loudness.master(dsp.reverb(buf, decay=1.6, mix=0.2, tail=False), lufs=-16, true_peak=-1)
vs.write_wav("sketch.wav", out)
```

The instruments include PolyBLEP oscillators, Karplus–Strong plucks, FM electric piano, additive piano, modal marimba and bells. Register your own effects with `@sfx.register`. See [`references/python-api.md`](skills/vibesono/references/python-api.md).

## 🗂️ Layout

```
skills/vibesono/            ← the skill itself; this is the folder that gets installed
├── SKILL.md                  agent entry point: workflow and rules of thumb
├── scripts/vibesono.py       CLI launcher (prepares dependencies)
├── vibesono/                 Python package: DSP, instruments, SFX, styles, timing, mix, loudness, QA
├── references/               detailed docs, loaded on demand
├── examples/                 style-tour score and cue sheet
└── agents/openai.yaml        Codex UI metadata
.claude-plugin/             Claude Code plugin and marketplace manifests
install.sh · install.ps1    multi-agent installers
tools/package.py            validates the skill and builds the zip
tests/                      unit tests
docs/assets/                README figures (generated from real renders)
```

## 🛠️ Development

```bash
python3 -m unittest discover -s tests       # 26 tests; compares loudness with ffmpeg ebur128 when ffmpeg is installed
python3 tools/package.py --check            # validates SKILL.md and that the four version strings agree
./install.sh --link --agent claude --project <your video repo>   # edits take effect immediately
```

A few rules that matter (see [`AGENTS.md`](AGENTS.md)):

- Runtime depends on numpy and scipy only. matplotlib and ffmpeg are optional and must fail soft. No GPL or other copyleft dependencies.
- Determinism: no clock, no unseeded randomness; every generator takes a `seed`.
- After changing sound, run `vibesono demo --png` and read the spectrogram: holes in the bed, missing low end, and `cut`s or `hit`s off their marker lines.

## 💎 Pro

This repository is the free edition (MIT): 8 styles and 58 sound effects, complete and fine for commercial work.

**VibeSono Pro** is a paid single-user edition that adds 5 styles and 20 sound effects, for **13 styles and 78 effects** in total:

- New styles: `chiptune` (8-bit), `funk` (disco-funk), `acoustic` (strummed folk guitar), `synthwave` (80s retro), `kawaii` (kawaii future bass).
- New effects: unlock, AI thinking, check mark, 3-2-1 countdown, 8-bit jump and level-up, record scratch, teleport, harp glissando, cartoon boing, bouncing ball, door knock, ba-dum-tss rimshot, drum roll, fanfare, slide whistle, zipper, dot-matrix printer, chalk on a blackboard, applause.
- Same `vibesono/` skill folder, so it replaces the free edition when installed; scores, cue sheets and commands stay the same. Audio you render with it is yours to use commercially.

Listen and buy at **[vibesono.com](https://vibesono.com)**.

## 🧭 Limitations

- Synthesized timbres don't match real samples. VibeSono is built for the bed under an explainer, not for music that carries the video on its own.
- Styles are 4/4 only, with no key changes inside a section, and `energy` ramps are linear.
- No TTS and no downloading of existing sounds; use a voice skill and a sound-search skill for those.
- It cannot listen for you. The numbers prove loudness and timing; whether it sounds good is still your call, so give it one listen.

## 📄 License

[MIT](LICENSE). All code was written for this project; no third-party code, samples or presets are included. Release notes: [CHANGELOG](CHANGELOG.md).

The VibeSono Pro additions are not in this repository and are not MIT-licensed; see [vibesono.com](https://vibesono.com).
