#!/usr/bin/env python3
"""Validate the skill and build a release zip (stdlib only).

  python3 tools/package.py            validate, then write dist/vibesono-<version>.zip
  python3 tools/package.py --check    validate only
  python3 tools/package.py --dist DIR write the zip to DIR instead of dist/

The zip holds one top-level `vibesono/` folder, the layout Claude.ai skill upload, WorkBuddy
import and manual installs (unzip into any skills folder) all expect, plus the MIT LICENSE.
"""
from __future__ import annotations

import json
import re
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "vibesono"
SKIP_DIRS = {"__pycache__", ".pytest_cache", ".out"}
SKIP_FILES = {".DS_Store"}


def frontmatter(text: str) -> dict:
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        raise SystemExit("SKILL.md: missing YAML frontmatter")
    out, parent = {}, None
    for line in m.group(1).splitlines():
        if not line.strip():
            continue
        if line.startswith("  ") and parent:
            k, _, v = line.strip().partition(":")
            out[f"{parent}.{k.strip()}"] = v.strip().strip('"')
            continue
        k, _, v = line.partition(":")
        parent = k.strip() if not v.strip() else None
        out[k.strip()] = v.strip().strip('"')
    return out


def validate() -> str:
    errors = []
    fm = frontmatter((SKILL / "SKILL.md").read_text(encoding="utf-8"))
    name, desc = fm.get("name", ""), fm.get("description", "")
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) or len(name) > 64:
        errors.append(f"name {name!r}: lowercase letters, digits and single hyphens, at most 64 characters")
    if name != SKILL.name:
        errors.append(f"name {name!r} must match the folder name {SKILL.name!r}")
    if not desc or len(desc) > 1024:
        errors.append(f"description must be 1..1024 characters (is {len(desc)})")
    if "<" in desc or ">" in desc:
        errors.append("description must not contain angle brackets")
    versions = {
        "SKILL.md metadata.version": fm.get("metadata.version"),
        "vibesono/__init__.py": re.search(r'__version__ = "([^"]+)"', (SKILL / "vibesono/__init__.py").read_text()).group(1),
        ".claude-plugin/plugin.json": json.loads((REPO / ".claude-plugin/plugin.json").read_text())["version"],
        ".claude-plugin/marketplace.json": json.loads((REPO / ".claude-plugin/marketplace.json").read_text())["plugins"][0]["version"],
    }
    if len(set(versions.values())) != 1:
        errors.append("version mismatch: " + ", ".join(f"{k}={v}" for k, v in versions.items()))
    lines = len((SKILL / "SKILL.md").read_text(encoding="utf-8").splitlines())
    if lines > 500:
        errors.append(f"SKILL.md is {lines} lines; keep it under 500 and move detail to references/")
    for ref in re.findall(r"`(references/[\w.-]+)`", (SKILL / "SKILL.md").read_text(encoding="utf-8")):
        if not (SKILL / ref).exists():
            errors.append(f"SKILL.md mentions missing {ref}")
    for f in ("scripts/vibesono.py", "requirements.txt", "agents/openai.yaml"):
        if not (SKILL / f).exists():
            errors.append(f"missing {f}")
    if errors:
        raise SystemExit("invalid skill:\n  " + "\n  ".join(errors))
    version = versions["vibesono/__init__.py"]
    print(f"OK  {name} {version}: description {len(desc)} chars, SKILL.md {lines} lines")
    return version


def build(version: str, dist: Path | None = None) -> Path:
    dist = Path(dist) if dist else REPO / "dist"
    dist.mkdir(parents=True, exist_ok=True)
    out = dist / f"vibesono-{version}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(SKILL.rglob("*")):
            rel = p.relative_to(SKILL)
            if p.is_dir() or SKIP_DIRS & set(rel.parts) or p.name in SKIP_FILES or p.suffix == ".pyc":
                continue
            info = zipfile.ZipInfo(str(Path("vibesono") / rel), date_time=(2026, 1, 1, 0, 0, 0))
            info.external_attr = (0o755 if p.suffix == ".py" and "scripts" in rel.parts else 0o644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, p.read_bytes())
        info = zipfile.ZipInfo("vibesono/LICENSE", date_time=(2026, 1, 1, 0, 0, 0))
        info.external_attr = 0o644 << 16
        info.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(info, (REPO / "LICENSE").read_bytes())
    print(f"->  {out} ({out.stat().st_size // 1024} KB)")
    return out


if __name__ == "__main__":
    v = validate()
    if "--check" not in sys.argv:
        build(v, sys.argv[sys.argv.index("--dist") + 1] if "--dist" in sys.argv else None)
