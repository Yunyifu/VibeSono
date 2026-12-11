# Sound effects

58 procedural effects. Every one is rendered to the same loudness (loudest 400 ms at −18 LUFS, peak ≤ −1 dBFS), so a cue's `gain_db` means the same thing for a click and a whoosh. Start around −8 to −12 dB under narration.

**Sync column:** `start` effects line up their first sample with the cue time. `peak` and `end` effects line up their loudest moment, which is the pass-by of a whoosh or the top of a riser. `vibesono cues` does this alignment for you. When you place files yourself, `sfx render` prints the offset ("sync at 0.31 s"), so start the file that much earlier.

**Mood:** `light` effects fit friendly explainers. `neutral` ones are heavier. `heavy` (`boom`) is for rare dramatic moments. `sfx list --mood light` filters.

| name | category | mood | sync | what |
| --- | --- | --- | --- | --- |
| `click` | ui | light | start | Mouse click: two tiny plastic ticks. |
| `tap` | ui | light | start | Soft finger tap on glass. |
| `tick` | ui | light | start | Clock or step tick (bright woodblock). |
| `toggle` | ui | light | start | Switch flipped: click, tiny tone, release click. |
| `pop` | ui | light | start | Card or bubble pops in (round, mid pitch). |
| `pop_hi` | ui | light | start | Higher, brighter pop for small elements. |
| `bubble` | ui | light | start | Tiny rising bubble (likes, hearts, sparkles). |
| `blip` | ui | light | start | Short soft square blip (cursor, selection). |
| `type` | ui | light | start | One key press: press and release clicks with a little body. |
| `typing` | ui | light | start | A burst of six key presses (about 0.5 s). |
| `counter` | ui | light | start | Number counting up: rising run of blips. |
| `ding` | ui | light | start | Single clear bell (correct answer, highlight). |
| `success` | ui | light | start | Two-note rise (task done, check mark). |
| `error` | ui | light | start | Gentle 'nope': two soft falling notes, no buzzer. |
| `notify` | ui | light | start | Phone notification: two bright bell blips. |
| `send` | ui | light | start | Message sent: short up-swoosh into a blip. |
| `coin` | ui | light | start | Coin collected: two quick metallic rings. |
| `cash` | ui | light | start | Cash register: drawer clunk and two bells. |
| `shutter` | ui | light | start | Camera shutter: mirror up, mirror down. |
| `scan` | ui | light | start | Scanner beam: soft upward glide with flutter. |
| `swap` | ui | light | start | Swap / replace: quick flip and two rising blips. |
| `whoosh` | transition | light | peak | Medium whoosh passing left to right (scene change, card fly-by). |
| `whoosh_up` | transition | light | end | Short rising whoosh into an entrance. |
| `whoosh_big` | transition | light | peak | Large sweep with low rumble (camera push, big reveal). |
| `whip` | transition | light | peak | Fast whip pan. |
| `swipe` | transition | light | peak | Light upward swipe (UI panel slides). |
| `slide` | transition | light | start | Soft panel slide: muted friction sweep. |
| `riser` | transition | light | end | Two-second noise and tone riser that peaks at its end. |
| `downer` | transition | light | start | Falling sweep after a hit (release tension). |
| `reverse_swell` | transition | light | end | Reversed cymbal swelling into the hit. |
| `rewind` | transition | light | start | Tape rewind chatter that speeds up. |
| `glitch` | transition | light | start | Digital stutter: short square tones and crushed noise. |
| `flash` | transition | light | start | Bright burst for a white flash or reveal. |
| `card` | transition | light | start | Paper card flicked into place. |
| `page` | transition | light | start | Page turn rustle. |
| `thud` | impact | light | start | Soft low thud (object lands). |
| `impact_soft` | impact | light | start | Friendly hit for chapter cards: round low end, no rumble. |
| `impact` | impact | neutral | start | Solid cinematic hit with body and click. |
| `boom` | impact | heavy | start | Deep heavy hit with long tail (use sparingly). |
| `stamp` | impact | light | start | Rubber stamp lands. |
| `slam` | impact | neutral | start | Heavier stamp / door slam with room. |
| `sub_drop` | impact | neutral | start | Falling sine boom under a cut. |
| `shatter` | impact | neutral | start | Glass or tiles breaking into shards. |
| `clank` | impact | light | start | Metal parts knock together. |
| `chime` | musical | light | start | Ding-dong door chime (arrival, next stop). |
| `shimmer` | musical | light | start | Bright rising sparkle (lights on, magic moment). |
| `sparkle` | musical | light | start | Random high twinkles (about 0.8 s). |
| `reveal` | musical | light | end | Rising arpeggio that lands on a shimmer (show the result). |
| `tada` | musical | light | start | Bright major chord stab with bells (ta-da). |
| `fail` | musical | light | start | Comedic 'wah-wah' of three falling notes (light, funny). |
| `scribble` | foley | light | start | Marker scribble or circle drawn on paper. |
| `pencil` | foley | light | start | Pencil line: grainier and lower than the marker. |
| `paper` | foley | light | start | Paper rustle / document shuffle. |
| `clock` | foley | light | start | Tick-tock, four ticks over two seconds (countdowns). |
| `power_up` | foley | light | start | Machine powers up: rising hum and a small chime. |
| `power_down` | foley | light | start | Machine powers down: falling hum. |
| `plug` | foley | light | start | Cable plugged in: plastic click and a low thump. |
| `rattle` | foley | light | start | Small objects rattling (pills, dice, beads). |

## Matching sounds to visuals

| Visual event | Effect |
| --- | --- |
| card / sticker / bubble enters | `pop`, `pop_hi`, `card` |
| camera push, scene change | `whoosh`, `whoosh_big`, `whip` |
| element slides or swipes | `swipe`, `slide` |
| chapter card lands | `impact_soft` (+ music section `start: "hit"`) |
| text typed, code appears | `type`, `typing` |
| number counts up | `counter`, then `ding` |
| check mark / correct | `success`, `ding` |
| wrong / rejected | `error`, `fail` (comic) |
| circle or underline drawn | `scribble`, `pencil` |
| stamp / verdict | `stamp`, `slam` |
| reveal of the result | `reveal`, `shimmer`, `flash` |
| rewind, glitch transition | `rewind`, `glitch` |
| into a big moment | `riser` or `reverse_swell` timed to end on it |

If you need a sound that is not here, write it with the Python API (`references/python-api.md`) or use a sample library.
