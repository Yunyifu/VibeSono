"""Optional add-on packs: extra styles and sound effects that plug into the core.

A pack is a subpackage of `vibesono`, i.e. a folder `vibesono/<name>/` with an `__init__.py`
that defines a `PACK` dict (at least "name" and "version") and, when imported, registers its
styles with `styles.add(Style(..., pack=<name>))` and its effects with
`@sfx.register(..., pack=<name>)`. Packs are discovered once, when `vibesono` is imported.

The core ships no packs and works the same without them. A pack can only add: registering a
style or effect name that already exists raises, so a pack never changes what the core defines.
A pack that fails to import is reported (`vibesono doctor`) and skipped instead of breaking the core.
"""
from __future__ import annotations

import importlib
import pkgutil
import sys
import traceback

LOADED: dict[str, dict] = {}   # subpackage name -> its PACK dict
FAILED: dict[str, str] = {}    # subpackage name -> error message


def load() -> dict[str, dict]:
    """Import every pack found next to the core modules (idempotent); returns LOADED."""
    pkg = sys.modules[__package__]
    for m in sorted(pkgutil.iter_modules(pkg.__path__), key=lambda m: m.name):
        if not m.ispkg or m.name.startswith(("_", ".")) or m.name in LOADED or m.name in FAILED:
            continue
        try:
            mod = importlib.import_module(f"{__package__}.{m.name}")
        except Exception as e:  # noqa: BLE001 - a broken pack must not take the core down
            FAILED[m.name] = f"{type(e).__name__}: {e}"
            print(f"vibesono: add-on pack {m.name!r} failed to load and was skipped: {FAILED[m.name]}",
                  file=sys.stderr)
            if "VIBESONO_DEBUG" in __import__("os").environ:
                traceback.print_exc()
            continue
        info = getattr(mod, "PACK", None)
        if isinstance(info, dict):
            LOADED[m.name] = {"name": m.name, **info}
    return LOADED


def summary() -> str:
    """'' for the core alone, else e.g. ' + pro 0.2.0'."""
    return "".join(f" + {p.get('name', k)} {p.get('version', '?')}" for k, p in LOADED.items())
