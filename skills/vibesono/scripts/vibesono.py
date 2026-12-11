#!/usr/bin/env python3
"""VibeSono launcher: python3 <skill>/scripts/vibesono.py <command> ...

Runs with the current Python when numpy and scipy are importable. Otherwise it builds a private
virtual environment once (VIBESONO_HOME, default ~/.cache/vibesono/venv), installs
requirements.txt there and re-runs itself with it. Set VIBESONO_NO_BOOTSTRAP=1 to disable that,
or VIBESONO_PYTHON=/path/to/python to force an interpreter.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[0] = str(ROOT)  # import the package from the skill root, not this scripts/ folder


def _deps_ok() -> bool:
    try:
        import numpy  # noqa: F401
        import scipy  # noqa: F401
        return True
    except ImportError:
        return False


def _venv_python(venv: Path) -> Path:
    return venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def _reexec(py: Path) -> None:
    args = [str(py), str(Path(__file__).resolve()), *sys.argv[1:]]
    env = {**os.environ, "VIBESONO_BOOTSTRAPPED": "1"}
    if os.name == "nt":
        sys.exit(subprocess.call(args, env=env))
    os.execve(str(py), args, env)


def _bootstrap() -> None:
    forced = os.environ.get("VIBESONO_PYTHON")
    if forced and not os.environ.get("VIBESONO_BOOTSTRAPPED") \
            and os.path.abspath(forced) != os.path.abspath(sys.executable):
        _reexec(Path(forced))
    if _deps_ok() or os.environ.get("VIBESONO_NO_BOOTSTRAP") or os.environ.get("VIBESONO_BOOTSTRAPPED"):
        return
    home = Path(os.environ.get("VIBESONO_HOME", Path.home() / ".cache" / "vibesono"))
    venv = home / "venv"
    py = _venv_python(venv)
    if not py.exists():
        print(f"vibesono: numpy/scipy not found; creating {venv} (one time)...", file=sys.stderr)
        subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
        subprocess.run([str(py), "-m", "pip", "install", "-q", "--disable-pip-version-check",
                        "-r", str(ROOT / "requirements.txt")], check=True)
    _reexec(py)


if __name__ == "__main__":
    _bootstrap()
    if not _deps_ok():
        sys.exit("vibesono: numpy and scipy are required: pip install -r " + str(ROOT / "requirements.txt"))
    from vibesono.cli import main
    sys.exit(main())
