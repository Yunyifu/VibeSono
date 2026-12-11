"""VibeSono: score-to-picture music, sound effects and mixing for videos made with code.

Pure numpy + scipy, offline and deterministic. Typical use from Python:

    import sys; sys.path.insert(0, "<skill folder>")
    import vibesono as vs
    p = vs.score.plan({"duration": 30, "sections": [{"style": "warm", "energy": [0.3, 0.9]}]})
    music, stems, report = vs.score.render(p)
    vs.write_wav("bgm.wav", music)

See SKILL.md for the agent workflow and references/ for formats. Optional add-on packs
(subpackages that register more styles and effects) are loaded at import; see packs.py.
"""
__version__ = "0.2.0"

from .audio import SR, db, fade, load, n_of, place, read_wav, silence, stereo, write_wav  # noqa: F401
from . import analyze, dsp, instruments, loudness, mix, score, sfx, styles, theory, timing  # noqa: F401,E402
from . import packs  # noqa: E402

packs.load()
