# Mixing, loudness and QA

## Presets

| Preset | Integrated | True peak | LRA ceiling | For |
| --- | --- | --- | --- | --- |
| `video` (default) | −15 LUFS | −1.5 dBTP | 3.5 LU | narrated short-form / vertical video, phone speakers |
| `streaming` | −14 LUFS | −1.0 dBTP | — | YouTube / music-platform style normalisation |
| `podcast` | −16 LUFS | −1.5 dBTP | — | spoken word |
| `broadcast` | −23 LUFS | −1.0 dBTP | — | EBU R128 |
| `bed` | −18 LUFS | −1.0 dBTP | — | a music bed delivered on its own |

Override any of them with `--lufs`, `--tp`, `--lra-max` (0 turns the LRA check off). A delivery spec from the user always wins.

## What `vibesono mix` does

1. **Loads** every stem (WAV natively; mp3/m4a/aac through ffmpeg if it is installed), converts to 48 kHz stereo and pads to the longest stem (or `--duration`).
2. **Speech map**: word timings from `--voice-json` (or `--srt`). Without them, speech is detected from the voice audio.
3. **Voice chain** (skip with `--no-chain` when the voice is already processed): 75 Hz high-pass, −2 dB at 280 Hz (mud), +2 dB at 3.8 kHz (presence), +1 dB air shelf, then a 3:1 RMS compressor.
4. **Music bed**:
   - The speech-band pocket cuts −3 dB at 2.6 kHz and −2 dB at 450 Hz (skip with `--no-pocket`).
   - The level is set `--bed` LU relative to the voice (default −6).
   - Then it is ducked `--duck` dB more under speech (default 7).
   - The dip starts 0.2 s *before* each phrase and is fully down 50 ms before the first syllable. It releases over 0.45 s. Pauses shorter than `--bridge` (0.6 s) stay ducked so the bed does not pump.
5. **SFX stem** is added with `--sfx-db` (0 by default; set cue gains in the cue sheet instead).
6. **Master**: gain plus a look-ahead true-peak limiter, iterated until integrated loudness is within 0.1 LU of target and true peak is under the ceiling.
7. **LRA rider**: if the loudness range is over the ceiling, a slow gain rider on 3-second short-term loudness pulls loud stretches down and quiet ones up. It tries amounts 0.35 to 0.8 and stops at the first that passes. It does not squash transients the way a fast compressor would.

## Report fields

`--report mix.json` writes all of these; the console prints the key ones.

- `output`: integrated LUFS, LRA, true peak, sample peak, max momentary, max short-term.
- `bed_under_voice_lu`: bed level during speech relative to the voice. −11 to −15 LU is a comfortable range.
- `bed_in_gaps_lu`: bed level in pauses, which should be clearly higher than the level under speech.
- `ride`: the rider amount used (0 = not needed).
- `silent_gaps`: stretches of ≥ 0.5 s under −50 LUFS momentary. Narrated videos should have none.
- `checks`: pass/fail for loudness (±0.5 LU), true peak, silence and LRA. The command exits with 1 if any check fails.

## `vibesono check`

```
vibesono check bgm.wav --score score.json --all-markers --png qa.png
vibesono check mix.wav --png mix.png
```
Reports:
- loudness, LRA, true and sample peak, clipped samples and DC offset
- L/R correlation and loudness change when folded to mono (more than −3 LU means phase trouble)
- silent gaps, and whether there is sound in the first 0.1 s
- loudness per section (with `--score`) or per second

**Sync check:** at every marker it finds the strongest onset (spectral flux) within ±60 ms and the level jump across the marker. `OK` means it is strong enough (more than 3× the median flux) and within one frame (or 35 ms).
- Run it on the **music file**. In a full mix a nearby syllable can be stronger than the musical accent, so the result there is ambiguous.
- By default `--score` checks only musical accents: section `hit`s, `final` chords and `hits`. `--all-markers` also checks every named marker. That suits a music-only file where you expect something on each marker.

**PNG plot:** waveform, log spectrogram and momentary loudness, with markers and sections drawn on. Look for the following:
- vertical dark gaps across all frequencies, which are holes in the bed
- a final chord or hit that towers over everything, which means it is too loud
- the low end disappearing for whole sections
- each `cut` and `hit` lining up with the red marker lines

## Judgement calls the meters cannot make
- Meters cannot judge taste. Report numbers, and say plainly that you could not listen.
- When the user says something is "too scary" or "too loud" at a moment, lower `energy` and remove `hit`/`riser` there, and pick `light` effects.
- If the voice sounds buried, lower `--bed` (−8) before raising `--duck`, because a deeper duck pumps more.
