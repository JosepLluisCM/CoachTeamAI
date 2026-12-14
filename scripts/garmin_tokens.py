#!/usr/bin/env python3
"""Token de Garmin cifrado en el repo privado (athlete/garmin_tokens.enc), para la nube.

La nube arranca cada sesión en una máquina nueva y Garmin rota el token en cada renovación:
el token vivo tiene que viajar con el repo. Va cifrado (Fernet) con la clave de la variable
de entorno GARMIN_TOKENS_KEY, que vive fuera del repo (entorno de la nube + gestor de
contraseñas del atleta). Sin clave, no hace nada: no hay token en la nube.

Gana siempre el token más nuevo (la caducidad `exp` de su di_token), en los dos sentidos:
una copia vieja nunca pisa a una nueva. Así nunca hace falta un login con contraseña, que es
lo que hace que Garmin bloquee la IP (system/GARMIN_GOTCHAS.md).

Uso (lo lanzan los hooks de .claude/settings.json; desde la raíz):
  uv run --project mcp python scripts/garmin_tokens.py unpack   # repo → ~/.garminconnect (si el del repo es más nuevo)
  uv run --project mcp python scripts/garmin_tokens.py pack     # ~/.garminconnect → repo (si el local es más nuevo)
  uv run --project mcp python scripts/garmin_tokens.py pack --push   # además, commit + push a main de solo el .enc si cambió
  uv run --project mcp python scripts/garmin_tokens.py newkey   # clave nueva → fichero (nunca por pantalla)
  uv run --project mcp python scripts/garmin_tokens.py selftest
"""

import base64
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import athlete  # noqa: E402

ENC = athlete.ATHLETE / "garmin_tokens.enc"


def token_file() -> Path:
    return Path(os.path.expanduser(os.environ.get("GARMINTOKENS") or "~/.garminconnect")) / "garmin_tokens.json"


def fernet():
    key = os.environ.get("GARMIN_TOKENS_KEY")
    if not key:
        return None
    from cryptography.fernet import Fernet
    return Fernet(key.strip().encode())


def expiry(raw: bytes | None) -> float:
    """Caducidad del di_token (JWT, sin verificar: solo para saber cuál es más nuevo)."""
    try:
        payload = json.loads(raw)["di_token"].split(".")[1]
        return float(json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))["exp"])
    except Exception:
        return 0.0


def write_private(p: Path, data: bytes) -> None:
    p.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    p.write_bytes(data)
    os.chmod(p, 0o600)


def sync(direction: str, enc: Path = ENC, local: Path | None = None) -> str:
    f = fernet()
    if not f:
        return "sin GARMIN_TOKENS_KEY: no se toca nada"
    local = local or token_file()
    repo_raw = f.decrypt(enc.read_bytes()) if enc.exists() else None
    local_raw = local.read_bytes() if local.exists() else None
    if direction == "unpack":
        if repo_raw and expiry(repo_raw) > expiry(local_raw):
            write_private(local, repo_raw)
            return "token del repo → local"
        return "el token local ya es el más nuevo"
    if local_raw and expiry(local_raw) > expiry(repo_raw):
        enc.write_bytes(f.encrypt(local_raw))  # ponytail: Fernet no es determinista; solo se reescribe si cambia
        return "token local → repo (hay que hacer commit y push)"
    return "el token del repo ya es el más nuevo"


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=athlete.ROOT, capture_output=True, text=True)


def push(enc: Path = ENC) -> str:
    """Commit + push a main de solo el token cifrado, si tiene cambios sin subir.

    Un token renovado que no llega a main está perdido: la siguiente sesión arranca de main con
    la llave vieja, que Garmin ya ha anulado (rota en cada renovación) → login con contraseña.
    Solo en main (la regla del repo: se trabaja siempre en main, una sesión a la vez).
    """
    rel = str(enc.relative_to(athlete.ROOT))
    if not git("status", "--porcelain", "--", rel).stdout.strip():
        return "sin cambios que subir"
    branch = git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if branch != "main":
        return f"AVISO: estás en la rama '{branch}', no en main: el token renovado NO se ha subido"
    # Solo este fichero (pathspec): lo demás que haya a medias no entra en el commit.
    c = git("commit", "-m", "Token de Garmin renovado (automático)", "--", rel)
    if c.returncode != 0:
        return f"AVISO: no se pudo hacer commit del token: {c.stderr.strip() or c.stdout.strip()}"
    for _ in range(2):
        if git("push", "origin", "main").returncode == 0:
            return "token commit + push a main"
        git("fetch", "origin", "main")  # main avanzó (otra sesión, el público): se mezcla y se reintenta
        git("merge", "--no-edit", "FETCH_HEAD")
    return "AVISO: commit hecho pero el push a main ha fallado: hacer push a mano antes de cerrar"


def selftest() -> None:
    import tempfile
    from cryptography.fernet import Fernet

    def tok(exp: int) -> bytes:
        body = base64.urlsafe_b64encode(json.dumps({"exp": exp}).encode()).decode().rstrip("=")
        return json.dumps({"di_token": f"h.{body}.s", "di_refresh_token": "r", "di_client_id": "c"}).encode()

    os.environ["GARMIN_TOKENS_KEY"] = Fernet.generate_key().decode()
    with tempfile.TemporaryDirectory() as tmp:
        enc, local = Path(tmp) / "t.enc", Path(tmp) / "home" / "garmin_tokens.json"
        assert "no se toca" not in sync("unpack", enc, local) and not local.exists()  # nada en ningún lado
        write_private(local, tok(100))
        assert "→ repo" in sync("pack", enc, local) and enc.exists()
        before = enc.read_bytes()
        assert "ya es" in sync("pack", enc, local) and enc.read_bytes() == before      # sin cambios, no reescribe
        write_private(local, tok(50))                                                  # local viejo
        assert "ya es" in sync("pack", enc, local)                                     # no pisa al repo
        assert "→ local" in sync("unpack", enc, local) and expiry(local.read_bytes()) == 100
        assert expiry(b"basura") == 0.0
        del os.environ["GARMIN_TOKENS_KEY"]
        assert "no se toca" in sync("unpack", enc, local)
    print("selftest OK")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd in ("pack", "unpack"):
        print(f"garmin_tokens {cmd}: {sync(cmd)}")
        if cmd == "pack" and "--push" in sys.argv[2:] and fernet():
            print(f"garmin_tokens push: {push()}")
        return 0
    if cmd == "newkey":
        from cryptography.fernet import Fernet
        out = Path.home() / "garmin_tokens_key.txt"
        if out.exists():
            sys.exit(f"{out} ya existe: no se pisa una clave")
        write_private(out, Fernet.generate_key() + b"\n")
        print(f"clave nueva en {out}: cópiala a GARMIN_TOKENS_KEY (entorno de la nube) y a tu gestor de contraseñas; luego borra el fichero")
        return 0
    if cmd == "selftest":
        selftest()
        return 0
    sys.exit(__doc__)


if __name__ == "__main__":
    sys.exit(main())
