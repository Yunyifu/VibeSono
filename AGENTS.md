# Working on VibeSono

This file is for agents developing VibeSono itself. Agents *using* the skill read `skills/vibesono/SKILL.md`.

- `skills/vibesono/` is the installable skill and must stay self-contained. Use paths relative to that folder only: no repo-level imports, no absolute paths.
- Runtime dependencies are numpy and scipy only. matplotlib and ffmpeg are optional and must fail soft. Do not add GPL or other copyleft dependencies, and do not copy code from third-party or paid skill packs.
- Determinism matters: never use the clock or unseeded randomness. Every generator takes a `seed`.
- After changing sound:
  1. `python3 -m unittest discover -s tests`
  2. `python3 skills/vibesono/scripts/vibesono.py demo --out .out/demo --png`, then look at `.out/demo/demo-mix.png`. Look for dark vertical gaps (holes in the bed), a final chord or hit towering over the rest, missing low end, and cuts or hits that are off their marker lines.
- After changing docs or versions: `python3 tools/package.py --check`. The version lives in four places: SKILL.md `metadata.version`, `vibesono/__init__.py`, `.claude-plugin/plugin.json` and `marketplace.json`.
- Add-on packs (for example VibeSono Pro) live outside this repository. The core holds only the generic hook in `vibesono/packs.py`: never put pack code, sound recipes or pack reference docs under `skills/vibesono/` (the README may say what Pro adds), and keep the core counts (8 styles, 58 effects) that the README and references state; a test checks them.
- Keep SKILL.md short, under 500 lines, with the workflow first. Detail goes in `references/`. When you add an effect, add it to `references/sfx.md`. When you add a style, add it to `references/styles.md` and `examples/tour.score.json`.
