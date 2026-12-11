# Styles

Every style is a bar pattern whose layers enter as `energy` rises past their thresholds. A ramp such as `"energy": [0.3, 0.9]` therefore builds an arrangement over the section on its own. Override thresholds with `"layers"`, or drop parts with `"mute"`.

| Style | Mood | BPM (range) | Default key / progression | Use for |
| --- | --- | --- | --- | --- |
| `warm` | light | 96 (84–108) | C major, `IVmaj7 V7 iii7 vi7` | calm explainer default; tutorials, "here's how it works" |
| `lofi` | light | 82 (70–92), swung | F major, `ii9 V7 Imaj9 vi9` | relaxed, personal, study/tools, late-night tone |
| `bounce` | light | 112 (100–124) | F major, `I vi IV V` | playful, comedic, "look at this", sales-pitch parody |
| `uplift` | light | 110 (96–124) | D major, `I V vi IV` | tech/product optimism, achievements, call to action |
| `hype` | neutral | 126 (118–132) | A minor, `i VI III VII` | showcase reel, hook montage, finished-product reveal |
| `ambient` | light | 70 (50–90) | D major, `Iadd9 IVmaj7 vi9 IVmaj7` | reflective beats, a secret, before a reveal, outro |
| `tension` | neutral | 100 (84–120) | D minor, `i VI i VII` | curiosity, a problem, "but here's the catch" (no alarms) |
| `rest` | — | — | — | a deliberate hole: only hits and tails sound |

## Layers by energy

| Style | Layers (enter at energy ≥) |
| --- | --- |
| warm | pad 0, keys 0.15, bass 0.35, comp 0.4, hats 0.45, kick 0.55, snare 0.55, busy 0.7, lead 0.75, shaker 0.85 |
| lofi | texture 0, keys 0.1, bass 0.3, comp 0.35, kick 0.4 (kit), hats 0.45, busy 0.7, lead 0.7 |
| bounce | pizz 0, pad 0, bass 0.25, snap 0.35, kick 0.45, shaker 0.5, lead 0.6, busy 0.75, glock 0.85 |
| uplift | pad 0, arp 0.2, bass 0.4, hats 0.5, kick 0.55, clap 0.55, strings 0.7, lead 0.75, drive 0.8, crash 0.8 |
| hype | pad 0, kick 0.2, bass 0.3, hats 0.4, clap 0.5, stabs 0.55, busy 0.7, lead 0.8 |
| ambient | pad 0, air 0.2, bells 0.3, drone 0.4, lead 0.55, strings 0.7 |
| tension | pad 0, pulse 0.1, tick 0.25, kick 0.5, hats 0.6, ostinato 0.7, riser 0.85 |

`lead` (and `glock`, `bells`, `ostinato`) are melody layers on the `lead` bus. Under speech they are ducked by `lead_duck_db` (−8 dB) or rest with `"melody": "gaps"`. `busy` and `drive` are density switches (extra kicks, 16th hats, four-on-the-floor), not separate instruments.

## Choosing energy under narration

| Situation | Energy |
| --- | --- |
| dense talking, important explanation | 0.25–0.45 (pad, keys, maybe bass) |
| normal narration | 0.45–0.65 (adds light drums) |
| transitions, montages, pauses | 0.7–0.9 |
| no voice (title, showcase) | 0.8–1.0 |

## Arranging around a video (typical)

```
hook (0–15 s)       bounce or hype, energy 0.6→0.85, end ["riser","cut"]
host transition     ambient 0.4, start "hit"            (a breath, the host appears)
chapter 1           warm 0.4→0.6                         (explanation)
chapter 2           warm or uplift 0.5→0.8, start "hit"
showcase            hype 0.9                              (finished product)
outro               ambient or warm 0.4, end "final" on the last line
```
Changing style between chapters is fine because every section boundary is a downbeat. Keep the key related: the same key, or a step up for a lift.
