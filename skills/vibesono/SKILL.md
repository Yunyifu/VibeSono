---
name: vibesono
description: Score background music to picture, synthesize sound effects, and mix/master narrated videos made with code (Remotion, motion graphics, explainers, short-form vertical video). Use for BGM/配乐/背景音乐, music that hits a punchline or chapter card on the beat, 音效/SFX cue sheets, ducking music under voiceover, 混音, loudness/LUFS/响度 targets and audio QA. Offline and deterministic (Python + numpy/scipy, no plugins, samples or API keys). Not for voice/TTS generation or for downloading existing sound files.
license: MIT
metadata:
  version: "0.2.0"
---

# VibeSono — score-to-picture audio

You cannot listen, so VibeSono turns every musical decision into something you can plan, render and **measure**: a JSON score with sync points, a fitted tempo so those points land on downbeats, an effect library with known sync anchors, a voice-aware mix, and a QA report.

`$VS` below means this skill's folder (the one containing this file), e.g. `.claude/skills/vibesono`, `.agents/skills/vibesono`, `~/.workbuddy/skills/vibesono`. Run from the project root:

```
python3 "$VS/scripts/vibesono.py" doctor        # first use: checks numpy/scipy (bootstraps a private venv if missing)
```
If the project has its own venv with numpy and scipy, run the launcher with that Python instead.

## Workflow (video with narration)

1. **Sync points.** From the voice timing (`voice.json` with word times, or an `.srt`) pick the moments the music must respect: hook end, chapter cards, the punchline word, the last line. Name them in `markers` (`"panic": "s23:慌"`, `"ch2": "s25"`, `"drop": "f:240"`, `"x": 12.5`).
2. **Write the score** (`references/score-format.md`): split the timeline into sections at those markers; give each a `style`, `key`, `energy` (number or `[start, end]` ramp) and how it ends (`ring`, `cut`, `riser`, `tape-stop`, `fade`, `final`) or starts (`hit`, `swell`, `soft`). Choose styles from `references/styles.md` (`vibesono styles` lists them).
3. **Plan before rendering:** `vibesono plan score.json` prints every fitted tempo, bar count and where each section, gap and hit lands (seconds and frames). Fix warnings (tempo still outside the style's range → merge a very short section into its neighbour, or change `bpm`).
4. **Render:** `vibesono score score.json -o public/audio/music/bgm.wav --stems out/stems`.
5. **Effects:** either place them in your video code with the files from `vibesono sfx render <names> --out public/audio/sfx`, or write a cue sheet and render one stem: `vibesono cues cues.json -o public/audio/sfx-stem.wav` (`references/sfx.md`). A cue's `at` is the sync moment: a whoosh *peaks* there, a riser *tops out* there.
6. **Mix:** `vibesono mix --voice voice.wav --music bgm.wav --sfx sfx-stem.wav --voice-json voice.json -o mix.wav --report mix.json` (`references/mixing.md`). Default preset `video`: −15 LUFS, −1.5 dBTP, LRA ≤ 3.5 LU; bed −6 LU under the voice and 7 dB more under speech, dipping *before* each phrase.
7. **Verify, then report numbers:** `vibesono check bgm.wav --score score.json --all-markers --png qa.png` (sync on the **music** file: each accent should read `OK`, within one frame) and `vibesono check mix.wav` (loudness, true peak, LRA, silent gaps). Read the PNG. Tell the user the measured values and where the key hits land (e.g. "final chord on 有的是 at 95.600 s / frame 2868").

Without narration skip the voice parts; markers can be plain seconds or frames.

## Rules of thumb
- Sound at frame 0, no true silence anywhere: start the first section at 0 and keep at least a pad under every scene.
- Music under speech stays out of the way: low `energy` (0.3–0.6) under dense talking; raise it in pauses, transitions and the ending. Melody (`lead` layer) is ducked under speech automatically (`"melody": "gaps"` rests instead).
- Big moments: end the previous section with `["riser", "cut"]` (a half-beat gap) and start the next with `"hit"`; land the last line on `"end": "final"`.
- Keep it light unless asked: avoid `boom`, sirens, harsh strobes of sound; `sfx list --mood light` shows the safe set.
- Every visual event can get a sound, but vary repeats (`cues` does this automatically; `sfx render --variants 3`).
- Everything is deterministic: change `seed` (score) or `seed`/`pitch` (cue) for a different take.
- Deliver 48 kHz / 24-bit WAV, plus the score and cue JSON so the user can re-render.

## Commands
```
vibesono doctor | styles | where
vibesono plan  score.json [--json]
vibesono score score.json [-o bgm.wav] [--stems DIR] [--report r.json]
vibesono cues  cues.json  [-o sfx.wav] [-v]
vibesono sfx list [--category ui|transition|impact|musical|foley] [--mood light|neutral|heavy]
vibesono sfx render NAME... [--out DIR] [--variants N]
vibesono mix --voice V --music M --sfx S [--voice-json J | --srt S] [--preset video|streaming|podcast|broadcast]
             [--lufs X --tp Y --lra-max Z --bed -6 --duck 7] -o mix.wav [--report r.json]
vibesono check FILE [--score score.json [--all-markers]] [--markers a=1.5,b=3] [--png qa.png] [--json]
vibesono demo [--out DIR] [--png]      # renders a one-minute tour of every style and checks it
```
(`vibesono` = `python3 "$VS/scripts/vibesono.py"`.) Python API for custom sounds: `references/python-api.md`.

## References
- `references/score-format.md` — every score and cue-sheet field, time-reference syntax, examples.
- `references/styles.md` — the eight styles, their layers by energy, when to use which.
- `references/sfx.md` — all 58 effects with category, mood and sync anchor.
- `references/mixing.md` — presets, ducking, the voice chain, LRA rider, QA thresholds.
- `references/remotion.md` — wiring into Remotion (staticFile, frame-locked cues, audio-only stems).
- `references/python-api.md` — instruments, DSP and theory helpers for bespoke work.
