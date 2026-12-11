# Changelog

## 0.2.0 (2026-12-09, local preview, not published)

- Add-on packs: `vibesono/packs.py` discovers optional subpackages that register extra styles and effects (`styles.add`, `sfx.register(..., pack=...)`). The core ships none and behaves the same without them; a pack can only add, never redefine, a name. `doctor`, `styles --json` and the new `sfx list --json` show which pack each item comes from.
- A style's `keys` (start hits and the final chord) may now be a function `fn(hz, dur, vel)` as well as `epiano`, `piano` or `marimba`.
- `sfx.register` validates category, mood and anchor and refuses duplicate names.
- The release zip now includes the MIT `LICENSE`; `tools/package.py --dist DIR` writes it elsewhere.
- README: link to [vibesono.com](https://vibesono.com) and a short section on VibeSono Pro (13 styles, 78 effects), sold separately.
- Tests: 26 (pack discovery and no-override rule, documented counts of the core).

## 0.1.0 (2026-12-07, local preview, not published)

- Score engine: JSON score with markers (seconds, frames, voice segments, words, subtitle cues), tempo fitting so section ends land on bar lines, section starts (`hit`, `swell`, `soft`) and ends (`ring`, `cut`, `riser`, `tape-stop`, `fade`, `final`), hits, stems.
- Eight styles: warm, lofi, bounce, uplift, hype, ambient, tension, rest; layers enter by energy; melody ducks or rests under speech.
- 58 procedural sound effects in five categories with mood tags, sync anchors, matched loudness and deterministic variations; cue-sheet rendering.
- Mixer: voice chain, speech-band pocket, look-ahead ducking from word timings, iterative loudness + true-peak master, LRA gain rider, report with pass/fail checks.
- QA: BS.1770-4 integrated/momentary/short-term loudness, LRA, true peak, silence, stereo/mono, per-section loudness, onset-based sync check, PNG plot.
- Installers for Claude Code, Codex, WorkBuddy, CodeBuddy and custom skill folders (macOS/Linux/Windows); Claude plugin + marketplace manifests; Codex `agents/openai.yaml`; release zip builder.
