# Using VibeSono with Remotion (or any frame-based video code)

## File layout

Remotion can only read files under the composition's public folder through `staticFile()`:

```
<video>/public/audio/voice/voice.wav, voice.json     (from your TTS)
<video>/public/audio/music/bgm.wav                    vibesono score
<video>/public/audio/sfx/*.wav                         vibesono sfx render   (if Remotion places effects)
<video>/public/audio/sfx-stem.wav                      vibesono cues          (if VibeSono places effects)
<video>/public/audio/mix.wav                           vibesono mix
<video>/script/score.json, cues.json                   keep next to the script; re-render any time
```

## Keep audio and picture on the same frames

- Put `"fps": 30` (your composition fps) in the score and cue sheet. Every resolved time is rounded to a frame, so a hit on `"s23:慌"` lands on the frame your visual code computes for that word, if it rounds the same way (`Math.round(t * fps)`).
- Use the same references in both places. When visuals are keyed to voice words (for example `w("s23", "慌")` in a beats file), name the same word in the score's `markers`.
- After changing the voice (new take, new speed), just re-run `score`, `cues` and `mix`. Nothing is hard-coded in seconds.

## Two ways to do sound effects

**A. VibeSono renders one SFX stem from a cue sheet.** This is simplest: no audio-only render, and repeats vary automatically.
```
vibesono cues <video>/script/cues.json -o <video>/public/audio/sfx-stem.wav
```

**B. Remotion places the effects.** This is best when cues are computed in TypeScript from the same beat frames as the animations.
1. `vibesono sfx render pop whoosh card ding --out <video>/public/audio/sfx --variants 3`
2. Place `<Audio src={staticFile('audio/sfx/pop_1.wav')} />` inside `<Sequence from={frame}>`. For `peak`/`end` effects, start the sequence earlier by the "sync at" offset that `sfx render` printed.
3. Render an audio-only stem for the mix, for example a composition that contains only the SFX sequences rendered with `--codec=wav`, then pass it to `vibesono mix --sfx`.

## Final render

Play only the mastered mix in the main composition:
```tsx
<Audio src={staticFile('audio/mix.wav')} />
```
so the encoded video carries exactly the loudness you measured. Then check the delivered file:
```
ffmpeg -i out/video.mp4 -vn -c:a pcm_s24le /tmp/delivered.wav && vibesono check /tmp/delivered.wav
```
The AAC encode can add up to about 0.5 dB of true peak, which is why the video preset ceiling is −1.5 dBTP.
