"""Command line: `python3 <skill>/scripts/vibesono.py <command> ...` (run with -h for help)."""
from __future__ import annotations

import argparse
import json
import platform
import shutil
import sys
import time
from pathlib import Path

from . import __version__, packs

SKILL_ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = SKILL_ROOT / "examples"


def _dump(obj, path=None):
    text = json.dumps(obj, ensure_ascii=False, indent=2, default=float)
    if path:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(text + "\n", encoding="utf-8")
    return text


def _err(msg: str) -> int:
    print(f"vibesono: {msg}", file=sys.stderr)
    return 2


# ---------------------------------------------------------------- commands
def cmd_doctor(a) -> int:
    ok = True
    print(f"VibeSono {__version__}{packs.summary()}  ({SKILL_ROOT})")
    print(f"python {platform.python_version()} at {sys.executable}")
    for mod, need in (("numpy", "1.22"), ("scipy", "1.8")):
        try:
            m = __import__(mod)
            print(f"  OK  {mod} {m.__version__} (need >= {need})")
        except ImportError:
            print(f"  MISSING {mod} >= {need}")
            ok = False
    try:
        import matplotlib
        print(f"  OK  matplotlib {matplotlib.__version__} (optional: check --png)")
    except ImportError:
        print("  --  matplotlib not installed (optional: only for check --png)")
    ff = shutil.which("ffmpeg")
    print(f"  {'OK ' if ff else '-- '} ffmpeg {ff or 'not found (optional: only to read mp3/m4a/aac inputs)'}")
    if ok:
        from .score import plan
        from . import sfx, styles
        t = time.time()
        sfx.make("pop")
        plan({"duration": 4, "sections": [{"style": "warm"}]})
        print(f"  OK  synthesis self-test ({(time.time() - t) * 1000:.0f} ms); "
              f"{len(styles.STYLES)} styles, {len(sfx.REGISTRY)} sound effects")
        for k, info in packs.LOADED.items():
            ns = sum(s.pack == k for s in styles.STYLES.values())
            ne = sum(e.pack == k for e in sfx.REGISTRY.values())
            print(f"  OK  add-on pack {k} {info.get('version', '?')}: {ns} styles, {ne} sound effects"
                  + (f" ({info['license']})" if info.get("license") else ""))
    for k, err in packs.FAILED.items():
        print(f"  FAIL add-on pack {k}: {err}")
        ok = False
    return 0 if ok else 1


def cmd_styles(a) -> int:
    from .styles import STYLES
    rows = [{"style": s.name, "mood": s.mood, "bpm": s.bpm, "bpm_range": list(s.bpm_range), "key": s.key,
             "progression": s.progression, "layers": s.layers, "desc": s.desc, "pack": s.pack}
            for s in STYLES.values()]
    if a.json:
        print(_dump(rows))
        return 0
    for r in rows:
        layers = ", ".join(f"{k}>={v:g}" for k, v in r["layers"].items()) or "-"
        tag = f"  [{r['pack']}]" if r["pack"] != "core" else ""
        print(f"{r['style']:<9} {r['mood']:<7} {r['bpm']:>5g} BPM ({r['bpm_range'][0]:g}-{r['bpm_range'][1]:g})  "
              f"{r['key']}: {r['progression']}{tag}\n          {r['desc']}\n          layers: {layers}")
    return 0


def cmd_plan(a) -> int:
    from .score import describe, load_spec, plan, section_summary
    spec, base = load_spec(a.spec)
    p = plan(spec, base)
    if a.json:
        print(_dump({"duration": p.duration, "markers": p.markers, "sections": [section_summary(s) for s in p.sections],
                     "hits": [{k: v for k, v in h.items()} for h in p.hits], "warnings": p.warnings}))
    else:
        print(describe(p))
    return 0


def cmd_score(a) -> int:
    from .score import render_file
    t = time.time()
    rep = render_file(a.spec, a.out, a.stems, log=(lambda *x: None) if a.quiet else print)
    L = rep["loudness"]
    print(f"-> {rep['out']}  {L['duration']}s  {L['integrated_lufs']} LUFS  true peak {L['true_peak_dbtp']} dBTP  "
          f"({time.time() - t:.1f}s)")
    if a.report:
        _dump(rep, a.report)
    return 0


def cmd_cues(a) -> int:
    from .audio import write_wav
    from .score import load_spec, render_cues
    spec, base = load_spec(a.spec)
    out, placed = render_cues(spec, base)
    dst = Path(a.out) if a.out else (base / spec.get("out", Path(a.spec).with_suffix(".sfx.wav").name)).resolve()
    write_wav(dst, out)
    print(f"-> {dst}  {len(placed)} cues")
    if a.verbose:
        for c in placed:
            print(f"  {c['at']:8.3f}s  {c['sfx']:<14} (file starts {c['starts']:.3f}s)")
    return 0


def cmd_sfx(a) -> int:
    from . import sfx
    from .audio import write_wav
    if a.action == "list":
        names = sfx.names(a.category, a.mood)
        if a.json:
            print(_dump([{"name": n, "category": sfx.REGISTRY[n].category, "mood": sfx.REGISTRY[n].mood,
                          "sync": sfx.REGISTRY[n].anchor, "desc": sfx.REGISTRY[n].desc, "pack": sfx.REGISTRY[n].pack}
                         for n in names]))
            return 0
        if a.md:
            print("| name | category | mood | sync | what |\n| --- | --- | --- | --- | --- |")
        for n in names:
            e = sfx.REGISTRY[n]
            if a.md:
                print(f"| `{n}` | {e.category} | {e.mood} | {e.anchor} | {e.desc} |")
            else:
                tag = f"  [{e.pack}]" if e.pack != "core" else ""
                print(f"{n:<14} {e.category:<10} {e.mood:<7} sync={e.anchor:<5} {e.desc}{tag}")
        return 0
    names = a.names or sfx.names(a.category, a.mood or "neutral")
    out = Path(a.out)
    for n in names:
        if n not in sfx.REGISTRY:
            return _err(f"unknown sfx {n!r}")
        for k in range(a.variants):
            audio = sfx.variant(n, k) if a.seed is None else sfx.make(n, a.seed + k, a.pitch)
            name = n if a.variants == 1 else f"{n}_{k + 1}"
            write_wav(out / f"{name}.wav", audio)
            off = sfx.anchor_offset(n, audio)
            print(f"{name}.wav  {audio.shape[1] / 48000:.2f}s" + (f"  sync at {off:.3f}s" if off else ""))
    return 0


def cmd_mix(a) -> int:
    from .audio import write_wav
    from .mix import mix
    if not (a.voice or a.music or a.sfx):
        return _err("give at least one of --voice, --music, --sfx")
    out, rep = mix(a.voice, a.music, a.sfx, a.extra or (), a.voice_json, a.srt, a.preset, a.lufs, a.tp,
                   a.bed, a.duck, a.sfx_db, not a.no_chain, not a.no_pocket, a.duration, a.lra_max, a.bridge)
    write_wav(a.out, out)
    o = rep["output"]
    print(f"-> {a.out}  {o['duration']}s  {o['integrated_lufs']} LUFS  LRA {o['lra_lu']} LU  "
          f"true peak {o['true_peak_dbtp']} dBTP")
    if "bed_under_voice_lu" in rep:
        print(f"   bed under speech {rep['bed_under_voice_lu']} LU vs voice, in pauses {rep['bed_in_gaps_lu']} LU")
    if rep.get("ride"):
        print(f"   LRA was over {rep['target']['lra_max']} LU: gain rider applied (amount {rep['ride']})")
    print("   checks: " + ", ".join(f"{k} {'OK' if v else 'FAIL'}" for k, v in rep["checks"].items()))
    if rep["silent_gaps"]:
        print(f"   silent gaps: {rep['silent_gaps']}")
    if a.report:
        _dump(rep, a.report)
    return 0 if all(rep["checks"].values()) else 1


def _markers_arg(text):
    out = {}
    for part in text.split(","):
        if part.strip():
            k, v = part.split("=")
            out[k.strip()] = float(v)
    return out


def cmd_check(a) -> int:
    from .analyze import format_report, report
    markers, sections, fps = {}, None, a.fps
    if a.score:
        from .score import load_spec, plan
        spec, base = load_spec(a.score)
        p = plan(spec, base)
        fps = fps or p.fps
        if a.all_markers:
            markers.update(p.markers)
        sections = [(f"{s.index}:{s.style.name}", s.t0, s.t1) for s in p.sections]
        for s in p.sections:
            if "hit" in s.start and s.t0 > 0:
                markers.setdefault(f"§{s.index}.hit", s.t0)
            if "final" in s.end:
                markers.setdefault(f"§{s.index}.final", s.t1)
        for i, h in enumerate(p.hits):
            markers.setdefault(f"hit{i + 1}", h["t"])
    if a.markers:
        markers.update(_markers_arg(a.markers))
    rep = report(a.file, markers or None, sections, a.png, fps)
    if a.json:
        print(_dump(rep))
    else:
        print(format_report(rep))
    if a.report:
        _dump(rep, a.report)
    return 0


def cmd_demo(a) -> int:
    from .analyze import format_report, report
    from .audio import write_wav
    from .mix import mix
    from .score import load_spec, plan, render, render_cues
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    t = time.time()
    spec, base = load_spec(EXAMPLES / "tour.score.json")
    p = plan(spec, base)
    music, _, _ = render(p, log=print)
    write_wav(out / "music.wav", music)
    cue_spec, cbase = load_spec(EXAMPLES / "tour.cues.json")
    fx, placed = render_cues(cue_spec, cbase)
    write_wav(out / "sfx.wav", fx)
    final, rep = mix(music=music, sfx=fx, preset="video")
    write_wav(out / "demo-mix.wav", final)
    markers = {f"§{s.index}": s.t0 for s in p.sections if "hit" in s.start}
    markers.update({f"hit{i + 1}": h["t"] for i, h in enumerate(p.hits)})
    qa = report(final, markers, [(f"{s.index}:{s.style.name}", s.t0, s.t1) for s in p.sections],
                str(out / "demo-mix.png") if a.png else None, p.fps)
    print(format_report(qa))
    print(f"demo rendered in {time.time() - t:.1f}s -> {out}/ (music.wav, sfx.wav, demo-mix.wav)")
    return 0


def cmd_where(a) -> int:
    print(SKILL_ROOT)
    return 0


# ---------------------------------------------------------------- parser
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="vibesono", description="Score-to-picture music, SFX and mixing for videos made with code.")
    ap.add_argument("--version", action="version", version=f"VibeSono {__version__}{packs.summary()}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("doctor", help="check Python, dependencies and optional tools").set_defaults(fn=cmd_doctor)
    s = sub.add_parser("styles", help="list music styles and their energy layers")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_styles)

    s = sub.add_parser("plan", help="resolve a score: markers, fitted tempos, where things land (no audio)")
    s.add_argument("spec")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_plan)

    s = sub.add_parser("score", help="render a score JSON to a music bed WAV")
    s.add_argument("spec")
    s.add_argument("-o", "--out")
    s.add_argument("--stems", help="folder for per-bus stems (drums, bass, keys, pad, lead, fx)")
    s.add_argument("--report", help="write a JSON report here")
    s.add_argument("-q", "--quiet", action="store_true")
    s.set_defaults(fn=cmd_score)

    s = sub.add_parser("cues", help="render an SFX cue sheet JSON to one stem")
    s.add_argument("spec")
    s.add_argument("-o", "--out")
    s.add_argument("-v", "--verbose", action="store_true")
    s.set_defaults(fn=cmd_cues)

    s = sub.add_parser("sfx", help="list or render sound effects")
    s.add_argument("action", choices=["list", "render"])
    s.add_argument("names", nargs="*")
    s.add_argument("--category", choices=["ui", "transition", "impact", "musical", "foley"])
    s.add_argument("--mood", choices=["light", "neutral", "heavy"], help="maximum intensity to include")
    s.add_argument("--out", default="sfx")
    s.add_argument("--variants", type=int, default=1)
    s.add_argument("--seed", type=int)
    s.add_argument("--pitch", type=float, default=1.0)
    s.add_argument("--md", action="store_true", help="list as a Markdown table")
    s.add_argument("--json", action="store_true", help="list as JSON")
    s.set_defaults(fn=cmd_sfx)

    s = sub.add_parser("mix", help="mix voice + music + sfx, duck the bed, master to a loudness target")
    s.add_argument("--voice")
    s.add_argument("--music")
    s.add_argument("--sfx")
    s.add_argument("--extra", nargs="*", help="more stems added as-is")
    s.add_argument("--voice-json", help="word timings (voice.json) for look-ahead ducking")
    s.add_argument("--srt", help="subtitle timings, if there is no voice.json")
    s.add_argument("--preset", default="video", choices=["video", "streaming", "podcast", "broadcast", "bed"])
    s.add_argument("--lufs", type=float)
    s.add_argument("--tp", type=float, help="true-peak ceiling, dBTP")
    s.add_argument("--bed", type=float, default=-6.0, help="music level vs voice before ducking, LU (default -6)")
    s.add_argument("--duck", type=float, default=7.0, help="extra dip under speech, dB (default 7)")
    s.add_argument("--sfx-db", type=float, default=0.0)
    s.add_argument("--no-chain", action="store_true", help="skip the voice EQ/compressor")
    s.add_argument("--no-pocket", action="store_true", help="skip carving the speech band out of the music")
    s.add_argument("--duration", type=float)
    s.add_argument("--lra-max", type=float, help="loudness range ceiling, LU (preset default; 0 = off)")
    s.add_argument("--bridge", type=float, default=0.6, help="pauses shorter than this stay ducked, s (default 0.6)")
    s.add_argument("-o", "--out", required=True)
    s.add_argument("--report")
    s.set_defaults(fn=cmd_mix)

    s = sub.add_parser("check", help="QA report: loudness, peaks, silence, stereo, sync at markers")
    s.add_argument("file")
    s.add_argument("--score", help="score JSON: check that its start hits, final chords and hits land")
    s.add_argument("--all-markers", action="store_true",
                   help="with --score, also check every named marker (useful on a music-only file)")
    s.add_argument("--markers", help="extra markers as name=seconds,name=seconds")
    s.add_argument("--fps", type=float)
    s.add_argument("--png", help="write waveform/spectrogram/loudness plot (needs matplotlib)")
    s.add_argument("--json", action="store_true")
    s.add_argument("--report")
    s.set_defaults(fn=cmd_check)

    s = sub.add_parser("demo", help="render the bundled style tour, cues and mix, then check them")
    s.add_argument("--out", default="vibesono-demo")
    s.add_argument("--png", action="store_true")
    s.set_defaults(fn=cmd_demo)

    sub.add_parser("where", help="print the skill folder").set_defaults(fn=cmd_where)
    return ap


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    try:
        return int(a.fn(a) or 0)
    except (KeyError, ValueError, FileNotFoundError) as e:
        return _err(str(e).strip("'\""))
