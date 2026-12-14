#!/usr/bin/env python3
"""Genera la web privada del atleta (visor de gráficos y estado) en _site/.

La lanza Cloudflare Pages en cada push a main (build command: `python3 scripts/build_site.py`,
output: `_site`). Solo biblioteca estándar: el build de Pages no instala nada.

Qué hace:
  - copia site/ (la página: HTML, CSS, JS y ECharts) a _site/;
  - escribe _site/data/*.json desde athlete/data/normalized/ (solo las columnas que usa la web);
  - escribe el plan de la semana en curso (los specs de la última revisión);
  - convierte el plan final de cada revisión (06_PLAN.md) a HTML para la pestaña Plan
    (data/plans.json = índice; data/plans/<revisión>.html = cada plan);
  - convierte la guía de ejercicios del gym (athlete/coaches/gym/ROUTINES.md, si existe) para la
    pestaña Gym (data/gym.html).

Nada de lo generado va a git (_site/ está en .gitignore). Uso, desde la raíz:
  python3 scripts/build_site.py            # → _site/
  python3 scripts/build_site.py --out DIR
"""

import csv
import datetime as dt
import json
import os
import re
import shutil
import sys
from pathlib import Path

from mdlite import inline, to_html

ROOT = Path(__file__).resolve().parent.parent
ATHLETE = ROOT / "athlete"
NORM = ATHLETE / "data" / "normalized"

DAILY_COLS = [
    "date", "hrv_night", "hrv_week", "hrv_base_low", "hrv_base_high", "hrv_status",
    "rhr", "rhr_7d", "sleep_score", "sleep_h_garmin", "sleep_deep_h", "sleep_light_h", "sleep_rem_h",
    "sleep_awake_h", "bed_local", "wake_local", "sleep_edit", "readiness", "readiness_level",
    "bb_high", "bb_low", "bb_wake", "stress_avg", "load_acute", "load_chronic", "load_chronic_min",
    "load_chronic_max", "acwr", "acwr_status", "ts_status", "steps", "im_week_total", "im_week_goal",
    "vo2max", "weight_kg",
]
ACTIVITY_COLS = [
    "activity_id", "start_local", "type", "name", "distance_m", "duration_min", "moving_min",
    "avg_speed_ms", "avg_hr", "max_hr", "training_load", "aerobic_te", "anaerobic_te", "feel", "rpe",
    "swolf", "strokes_per_length", "fastest_100m", "pool_length_m", "elev_gain",
    "sets", "volume_kg", "exercises", "notes",
]
PROFILE_COLS = ["date", "css_pace_100m", "css_ms", "vo2max_run", "weight_kg", "lthr"]
TEXT = {"date", "hrv_status", "bed_local", "wake_local", "sleep_edit", "readiness_level", "acwr_status",
        "ts_status", "start_local", "type", "name", "fastest_100m", "css_pace_100m", "activity_id",
        "exercises", "notes"}


def num(v: str):
    if v in ("", None):
        return None
    try:
        f = float(v)
    except ValueError:
        return v
    return int(f) if f.is_integer() else f


def read_csv(name: str, cols: list[str]) -> list[dict]:
    path = NORM / name
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as fh:
        return [{c: (r.get(c) or None) if c in TEXT else num(r.get(c)) for c in cols} for r in csv.DictReader(fh)]


def athlete_config() -> dict:
    try:
        import tomllib
        return tomllib.loads((ATHLETE / "athlete.toml").read_text(encoding="utf-8"))
    except Exception:  # sin athlete.toml o Python < 3.11
        return {}


def site_goals(cfg: dict) -> dict:
    """Las metas de [site] en athlete.toml (lo que no esté, no se pinta)."""
    s, out = cfg.get("site", {}), {}
    if isinstance(s.get("rhr_goal"), (int, float)):
        out["rhr"] = s["rhr_goal"]
    if isinstance(s.get("bedtime"), str) and len(s["bedtime"].split(":")) == 2:
        h, m = (int(x) for x in s["bedtime"].split(":"))
        out["bedtime"] = f"{h:02d}:{m:02d}"
        out["bed_h"] = (h + 24 if h < 12 else h) + m / 60  # después de medianoche, +24 (como la web)
    if isinstance(s.get("weekday_days"), int):
        out["weekday_days"] = s["weekday_days"]
    return out


def current_plan() -> dict:
    """Los entrenos de la última revisión (specs aprobados, sin variantes descartadas)."""
    reviews = sorted(p for p in (ATHLETE / "reviews").glob("????-??-??") if (p / "specs").is_dir())
    if not reviews:
        return {"review": None, "workouts": []}
    last = reviews[-1]
    out = []
    for f in sorted((last / "specs").glob("*.json")):
        if f.name.endswith(".uploaded.json") or "UNUSED" in f.name:
            continue
        try:
            spec = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        out.append({"name": spec.get("name", f.stem), "date": spec.get("date"), "sport": spec.get("sport"),
                    "description": spec.get("description", "")})
    out.sort(key=lambda w: (w["date"] or "9999", w["name"]))
    return {"review": last.name, "workouts": out}


# Línea de estado del plan final: "> Estado: ⏳ pendiente de tu OK" / "> Estado: ✅ aprobado y subido el …"
STATUS = re.compile(r"^>\s*\**Estado(?::\**|\**:)\s*(.+?)\s*$", re.I)


def plan_status(text: str) -> tuple[str, str]:
    """(texto, tipo) de la línea de estado; tipo: pending · ok · '' (planes viejos sin estado)."""
    for line in text.splitlines():
        m = STATUS.match(line)
        if m:
            s = m.group(1)
            low = s.lower()
            kind = "pending" if ("⏳" in s or "pendiente" in low) else "ok" if ("✅" in s or "aprobado" in low) else ""
            return s, kind
    return "", ""


def plans(out: Path) -> list[dict]:
    """El 06_PLAN.md de cada revisión → data/plans/<revisión>.html. Devuelve el índice (más nuevo primero)."""
    index = []
    for f in sorted((ATHLETE / "reviews").glob("????-??-??/06_PLAN.md"), reverse=True):
        text = f.read_text(encoding="utf-8")
        status, kind = plan_status(text)
        body = "\n".join(l for l in text.splitlines() if not STATUS.match(l))  # el estado va arriba, aparte
        title = next((l.lstrip("# ").strip() for l in text.splitlines() if l.startswith("# ")), "Plan")
        review = f.parent.name
        dest = out / "data" / "plans" / f"{review}.html"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(to_html(body), encoding="utf-8")
        index.append({"review": review, "title": re.sub(r"<[^>]+>", "", inline(title)), "status": status, "kind": kind})
    return index


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def build(out: Path) -> None:
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(ROOT / "site", out, ignore=shutil.ignore_patterns("README.md"))
    daily = read_csv("daily.csv", DAILY_COLS)
    activities = read_csv("activities.csv", ACTIVITY_COLS)
    profile = read_csv("profile.csv", PROFILE_COLS)
    write_json(out / "data" / "daily.json", daily)
    write_json(out / "data" / "activities.json", activities)
    write_json(out / "data" / "profile.json", profile)
    write_json(out / "data" / "plan.json", current_plan())
    plan_index = plans(out)
    write_json(out / "data" / "plans.json", plan_index)
    guide = ATHLETE / "coaches" / "gym" / "ROUTINES.md"
    if guide.exists():
        (out / "data" / "gym.html").write_text(to_html(guide.read_text(encoding="utf-8")), encoding="utf-8")
    cfg = athlete_config()
    meta = {
        "athlete": cfg.get("name", ""),
        "goals": site_goals(cfg),
        "built": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "commit": (os.environ.get("CF_PAGES_COMMIT_SHA") or "")[:7],
        "last_day": daily[-1]["date"] if daily else None,
        "gym_guide": guide.exists(),
    }
    write_json(out / "data" / "meta.json", meta)
    print(f"web en {out}: {len(daily)} días · {len(activities)} actividades · {len(plan_index)} planes · "
          f"datos hasta {meta['last_day']}")


def main() -> int:
    out = ROOT / "_site"
    if "--out" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--out") + 1]).resolve()
    build(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
