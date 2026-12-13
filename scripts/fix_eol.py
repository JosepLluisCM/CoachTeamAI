#!/usr/bin/env python3
"""Finales de línea: todo LF en este repo (system/CONVENTIONS.md §1).

Uso:
    python scripts/fix_eol.py            # como hook de Claude Code: lee el JSON por stdin y normaliza ese fichero
    python scripts/fix_eol.py --all      # normaliza todo el repo
    python scripts/fix_eol.py --check    # lista los ficheros con CRLF (exit 1 si hay alguno)
    python scripts/fix_eol.py selftest
"""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", ".venv", "__pycache__", ".pytest_cache", "node_modules"}
BINARY_EXT = {".zip", ".dxt", ".fit", ".png", ".jpg", ".jpeg", ".gif", ".pdf", ".gz", ".pyc", ".ico", ".exe"}


def is_text(path: Path, data: bytes) -> bool:
    return path.suffix.lower() not in BINARY_EXT and b"\0" not in data


def fix(path: Path, check_only=False) -> bool:
    """True si el fichero tenía CRLF (y, salvo check_only, lo deja en LF)."""
    try:
        data = path.read_bytes()
    except OSError:
        return False
    if not is_text(path, data) or b"\r\n" not in data:
        return False
    if not check_only:
        path.write_bytes(data.replace(b"\r\n", b"\n"))
    return True


def walk():
    for root, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            yield Path(root) / f


def from_hook() -> None:
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        return
    p = (payload.get("tool_input") or {}).get("file_path") or (payload.get("tool_response") or {}).get("filePath")
    if not p:
        return
    path = Path(p).resolve()
    if ROOT in path.parents:  # solo ficheros de este repo
        fix(path)


def selftest() -> None:
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        t, b = Path(tmp) / "a.md", Path(tmp) / "a.zip"
        t.write_bytes(b"uno\r\ndos\r\n")
        b.write_bytes(b"PK\r\n\0")
        assert fix(t) and t.read_bytes() == b"uno\ndos\n"
        assert not fix(t)                         # idempotente
        assert not fix(b) and b.read_bytes() == b"PK\r\n\0"  # binarios intactos
    print("selftest OK")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    arg =sys.argv[1] if len(sys.argv) > 1 else ""
    if arg == "selftest":
        selftest()
    elif arg in ("--all", "--check"):
        bad = [p for p in walk() if fix(p, check_only=arg == "--check")]
        for p in bad:
            print(("CRLF: " if arg == "--check" else "LF ← ") + p.relative_to(ROOT).as_posix())
        sys.exit(1 if bad and arg == "--check" else 0)
    else:
        from_hook()
