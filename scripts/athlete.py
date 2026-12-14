"""Lo del atleta para los scripts: rutas de athlete/ y su configuración (athlete/athlete.toml).

Nada personal vive en el código: lo que depende del atleta se lee de aquí (system/CONVENTIONS.md §5).
"""

import tomllib
from functools import cache
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
ATHLETE = ROOT / "athlete"
DATA = ATHLETE / "data"
TOML = ATHLETE / "athlete.toml"


@cache
def config(optional: bool = False) -> dict:
    """athlete.toml como dict. Sin él: {} si optional, si no, para con el aviso de cómo crearlo."""
    if not TOML.exists():
        if optional:
            return {}
        raise SystemExit("Falta athlete/athlete.toml: copia templates/athlete/ a athlete/ (lo hace la skill ctai-setup).")
    return tomllib.loads(TOML.read_text(encoding="utf-8"))


def tz() -> ZoneInfo:
    return ZoneInfo(config().get("timezone", "UTC"))


def first_day() -> str:
    return config()["data_start"]


def swim() -> dict:
    """Piscina, múltiplo de distancia y estilos prohibidos (valores por defecto si no hay athlete/)."""
    c = config(optional=True)
    s = c.get("swim", {})
    return {"pool_length_m": float(s.get("pool_length_m", 25)),
            "distance_multiple": int(s.get("distance_multiple", 25)),
            "forbidden_strokes": set(c.get("restrictions", {}).get("forbidden_strokes", []))}


def can_upload() -> bool:
    return bool(config(optional=True).get("garmin", {}).get("upload", True))
