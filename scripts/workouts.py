#!/usr/bin/env python3
"""Specs de entreno → tabla de revisión → subida (system/TEAM.md §6).

Lo que el atleta aprueba es exactamente lo que se sube: la tabla se genera desde el
JSON que construye el builder (con sus guards), el mismo que luego se sube.

Spec (JSON), un entreno por fichero:
  {"sport": "swim", "name": "2026_Week39_swim1", "date": "2026-09-22",
   "description": "Nota de sesión", "pool_length_m": 25, "steps": [...]}          # steps: formato de create_swim_workout
  {"sport": "strength", "name": ..., "date": ..., "description": ..., "exercises": [...]}
  {"sport": "run", "name": ..., "date": ..., "args": {...build_run_json...}}
  {"sport": "walk_run", "name": ..., "date": ..., "args": {...build_walk_run_json...}}

Uso (desde la raíz del repo; --project usa el entorno del MCP sin cambiar de carpeta):
  uv run --project mcp python scripts/workouts.py table   <spec.json> [...]   # valida + tabla markdown
  uv run --project mcp python scripts/workouts.py html    <spec.json> [...] --out <f.html> [--title T]  # vista legible para el atleta
  uv run --project mcp python scripts/workouts.py check   athlete/reviews/<fecha>/  # revisión entera (TEAM.md §4)
  uv run --project mcp python scripts/workouts.py upload  <spec.json> [...] --yes
  uv run --project mcp python scripts/workouts.py selftest

check vigila lo que un solo entrenador puede mezclar al cambiar de rol: ficheros de todas
las áreas activas (fichas de system/roles/ ∩ athlete.toml → areas) con su cabecera de rol y la plantilla, cada hueco de
05_WEEK.md con su spec (y ningún spec sin hueco), deporte del spec = área del hueco, fecha =
día del hueco, y los guards de todos los specs.

upload exige --yes (el OK explícito del atleta) y que el check de la revisión pase; deja
<spec>.uploaded.json con el workout_id; si ya existe, no vuelve a subir (evita duplicados).
Tras subir, lee lo guardado en Garmin y avisa de cualquier diferencia con la tabla aprobada.
"""

import argparse
import datetime as dt
import difflib
import json
import os
import re
import sys
import time
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROLES = ROOT / "system" / "roles"
sys.path.insert(0, str(ROOT / "mcp" / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import athlete  # noqa: E402
from garmin_mcp.workout_builders import (  # noqa: E402
    build_run_json, build_strength_json, build_swim_json, build_walk_run_json,
)

STEP_LABEL = {"warmup": "Warm Up", "cooldown": "Cool Down", "interval": "Swim", "main": "Main",
              "recovery": "Recovery", "rest": "Rest", "repeat": "Repeat"}
STROKE = {"free": "Free", "freestyle": "Free", "backstroke": "Back", "breaststroke": "Breast",
          "butterfly": "Fly", "fly": "Fly", "im": "IM", "individual_medley": "IM", "mixed": "Mixed",
          "choice": "Choice", "any_stroke": "Choice", "drill": "Drill",
          "im_by_round": "IM by round", "reverse_im_by_round": "Reverse IM by round"}
DRILL = {"kick": "Kick", "pull": "Pull", "drill": "Drill"}
EQUIP = {"swim_fins": "Fins", "fins": "Fins", "swim_kickboard": "Kickboard", "kickboard": "Kickboard",
         "swim_paddles": "Paddles", "paddles": "Paddles", "swim_pull_buoy": "Pull Buoy", "pull_buoy": "Pull Buoy",
         "swim_snorkel": "Snorkel", "snorkel": "Snorkel"}  # Garmin devuelve las claves sin "swim_"
EFFORT = {1: "Recovery", 3: "Easy", 4: "Moderate", 5: "Hard", 6: "Very hard", 7: "All out",
          9: "Ascending", 10: "Descending"}


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


# Convención de nombres (system/CONVENTIONS.md): AAAA_WeekXX_sportN con semana y año ISO
NAME_RE = re.compile(r"^(\d{4})_Week(\d{2})_([a-z]+)([1-9])$")
NAME_SPORT = {"swim": {"swim"}, "strength": {"gym"}, "run": {"run", "trail"}, "walk_run": {"run", "trail"}}


def check_name(spec: dict) -> None:
    """El nombre tiene que cumplir la convención y cuadrar con la fecha programada."""
    name = spec["name"]
    if name.startswith("TEST_"):  # solo pruebas del pipeline (se borran a mano tras revisarlas)
        return
    mm = re.fullmatch(r"MIN_([a-z]+)", name)  # día mínimo del objetivo "Rutina": fijo, guardado sin fecha
    if mm:
        if mm[1] not in NAME_SPORT.get(spec["sport"], set()):
            raise ValueError(f"'{name}': el deporte '{mm[1]}' no vale para un entreno {spec['sport']}")
        if spec.get("date"):
            raise ValueError(f"'{name}': un día mínimo va sin fecha (no se programa)")
        return
    m = NAME_RE.match(name)
    if not m:
        raise ValueError(f"Nombre '{name}' fuera de convención: AAAA_WeekXX_sportN (p. ej. 2026_Week39_swim1)")
    year, week, sport = int(m[1]), int(m[2]), m[3]
    allowed = NAME_SPORT.get(spec["sport"], set())
    if sport not in allowed:
        raise ValueError(f"'{name}': el deporte '{sport}' no vale para un entreno {spec['sport']} (usar {sorted(allowed)})")
    if not spec.get("date"):
        raise ValueError(f"'{name}': falta la fecha; el nombre lleva la semana y hay que comprobarla")
    iso = dt.date.fromisoformat(spec["date"]).isocalendar()
    if (year, week) != (iso.year, iso.week):
        raise ValueError(f"'{name}': el {spec['date']} es la semana {iso.week:02d} de {iso.year} (ISO, lunes a domingo)"
                         f" → {iso.year}_Week{iso.week:02d}_…")


def check_batch(specs: list[dict]) -> None:
    names = [s["name"] for s in specs]
    dup = {n for n in names if names.count(n) > 1}
    if dup:
        raise ValueError(f"Nombres repetidos en el lote: {sorted(dup)}")


def build(spec: dict) -> dict:
    check_name(spec)
    sport = spec["sport"]
    if sport == "swim":
        cfg = athlete.swim()
        banned = sorted(swim_strokes(spec["steps"]) & cfg["forbidden_strokes"])
        if banned:  # restricción de salud del atleta (athlete.toml → restrictions.forbidden_strokes)
            raise ValueError(f"estilo prohibido para este atleta: {banned} (athlete.toml → forbidden_strokes)")
        wo = build_swim_json(spec["name"], spec["steps"], float(spec.get("pool_length_m", cfg["pool_length_m"])),
                             spec.get("description"), distance_multiple=cfg["distance_multiple"])
        # la nota empieza por los metros totales (STANDARD.md); el 18-oct dos notas no cuadraban con el total
        m = re.match(r"\s*([\d.]+)\s*m\b", spec.get("description") or "")
        total = swim_distance(wo["workoutSegments"][0]["workoutSteps"])
        if m and int(m[1].replace(".", "")) != total:
            raise ValueError(f"la nota de sesión dice {m[1]} m y el entreno suma {total} m")
        return wo
    if sport == "strength":
        wo = build_strength_json(spec["name"], spec["exercises"])
    elif sport == "run":
        wo = build_run_json(spec["name"], **spec["args"])
    elif sport == "walk_run":
        wo = build_walk_run_json(spec["name"], **spec["args"])
    else:
        raise ValueError(f"sport desconocido: {sport}")
    if not (spec.get("description") or "").strip():
        raise ValueError("Falta la nota de sesión (description)")
    wo["description"] = spec["description"]
    return wo


def stroke_label(key) -> str:
    """Etiqueta de la app; ⛔ si es un estilo prohibido para este atleta (athlete.toml)."""
    label = STROKE.get(key, "-")
    return f"{label.upper()} ⛔" if key in athlete.swim()["forbidden_strokes"] else label


def swim_strokes(steps: list[dict]) -> set[str]:
    """Estilos de todos los pasos de nado (repeats incluidos)."""
    out = set()
    for s in steps:
        if s.get("kind") == "repeat":
            out |= swim_strokes(s.get("steps", []))
        elif s.get("kind") != "rest":
            out.add(s.get("stroke", "freestyle"))
    return out


def mmss(seconds: float) -> str:
    s = int(round(seconds))
    return f"{s // 60}:{s % 60:02d}"


def duration(step: dict) -> str:
    cond = (step.get("endCondition") or {}).get("conditionTypeKey")
    val = step.get("endConditionValue") or 0
    return {"distance": f"{int(val)}m", "time": mmss(val), "reps": f"{int(val)} reps",
            "lap.button": "Lap", "fixed.rest": mmss(val), "fixed.repetition": f"On {mmss(val)}"}.get(cond, "-")


def intensity(step: dict) -> str:
    sec = (step.get("secondaryTargetType") or {}).get("workoutTargetTypeKey")
    v = step.get("secondaryTargetValueOne")
    if sec == "pace.zone" and v:
        return f"{mmss(100 / v)} /100m"
    if sec == "swim.css.offset":
        return f"CSS {'+' if v >= 0 else ''}{int(v)} s"
    if sec == "swim.instruction":
        return EFFORT.get(int(v), f"esfuerzo {v}")
    prim = (step.get("targetType") or {}).get("workoutTargetTypeKey")
    if prim == "heart.rate.zone":
        if step.get("zoneNumber"):
            return f"FC Z{step['zoneNumber']}"
        if step.get("targetValueOne"):
            return f"FC {int(step['targetValueOne'])}-{int(step['targetValueTwo'])}"
    return "-"


def rows(steps, depth=0, out=None, labels=STEP_LABEL):
    out = [] if out is None else out
    for st in steps:
        pre = "  " * depth + ("└ " if depth else "")
        if st.get("type") == "RepeatGroupDTO":
            n = st.get("numberOfIterations")
            extra = " (sin último descanso)" if st.get("skipLastRestStep") else ""
            out.append({"step": f"{pre}Repeat {n}×{extra}", "_group": True})
            rows(st.get("workoutSteps", []), depth + 1, out, labels)
            continue
        key = (st.get("stepType") or {}).get("stepTypeKey")
        timed = (st.get("endCondition") or {}).get("conditionTypeKey") == "time"
        is_rest = key == "rest" or (key == "recovery" and timed and not (st.get("strokeType") or {}).get("strokeTypeId"))
        dur = duration(st)
        out.append({
            "step": pre + labels.get(key, key),
            "dur": "-" if is_rest else dur,
            "stroke": stroke_label((st.get("strokeType") or {}).get("strokeTypeKey")),
            "drill": DRILL.get((st.get("drillType") or {}).get("drillTypeKey"), "-"),
            "equip": EQUIP.get((st.get("equipmentType") or {}).get("equipmentTypeKey"), "-"),
            "int": intensity(st),
            "rest": dur if is_rest else "-",
            "note": st.get("description") or "-",
            "exercise": st.get("exerciseName") or (f"({st['category']})" if st.get("category") else "-"),
            "weight": f"{st['weightValue']:g} kg" if st.get("weightValue") else "-",
            "category": st.get("category") or "-",
        })
    return out


def swim_distance(steps) -> int:
    total = 0
    for st in steps:
        if st.get("type") == "RepeatGroupDTO":
            total += st.get("numberOfIterations", 1) * swim_distance(st.get("workoutSteps", []))
        elif (st.get("endCondition") or {}).get("conditionTypeKey") == "distance":
            total += st.get("endConditionValue") or 0
    return int(total)


def equipment_used(steps, acc=None) -> set:
    acc = set() if acc is None else acc
    for st in steps:
        if st.get("type") == "RepeatGroupDTO":
            equipment_used(st.get("workoutSteps", []), acc)
        else:
            e = EQUIP.get((st.get("equipmentType") or {}).get("equipmentTypeKey"))
            if e:
                acc.add(e)
    return acc


def table(spec: dict, wo: dict) -> str:
    steps = wo["workoutSegments"][0]["workoutSteps"]
    lines = [f"### {wo['workoutName']} · {spec.get('date', 'sin fecha')} · {spec['sport']}", ""]
    if spec["sport"] == "swim":
        lines[0] += f" · {swim_distance(steps)} m · piscina {int(wo.get('poolLength', 25))} m"
    lines += [f"**Nota de sesión:** {wo.get('description', '-')}", ""]
    if spec["sport"] == "swim":
        cols = [("#", None), ("Step", "step"), ("Dist/Tiempo", "dur"), ("Stroke", "stroke"), ("Drill", "drill"),
                ("Equipment", "equip"), ("Intensity", "int"), ("Rest", "rest"), ("Nota", "note")]
    elif spec["sport"] == "strength":
        cols = [("#", None), ("Step", "step"), ("Ejercicio Garmin", "exercise"), ("Categoría", "category"),
                ("Reps/Tiempo", "dur"), ("Peso", "weight"), ("Rest", "rest"), ("Nota", "note")]
    else:
        cols = [("#", None), ("Step", "step"), ("Duración", "dur"), ("Objetivo", "int"), ("Nota", "note")]
    lines.append("| " + " | ".join(c for c, _ in cols) + " |")
    lines.append("|" + "---|" * len(cols))
    labels = STEP_LABEL if spec["sport"] == "swim" else {**STEP_LABEL, "interval": "Work"}
    for i, r in enumerate(rows(steps, labels=labels), 1):
        cells = [str(i)] + [r["step"] if k == "step" else ("" if r.get("_group") else r.get(k, "-")) for _, k in cols[1:]]
        lines.append("| " + " | ".join(str(c).replace("|", "/") for c in cells) + " |")
    if spec["sport"] == "swim":
        eq = ", ".join(sorted(equipment_used(steps))) or "ninguno"
        lines += ["", f"**Total:** {swim_distance(steps)} m · **Material:** {eq}"]
    return "\n".join(lines) + "\n"


# Vista legible (atleta, 18-oct: las tablas de natación "me es dificil verlas así"): mismos datos que table()
ES = {"Free": "crol", "Back": "espalda", "Fly": "mariposa", "IM": "estilos", "Mixed": "mixto", "Choice": "libre",
      "Drill": "drill", "Kick": "patada", "Pull": "pull", "Fins": "aletas", "Paddles": "palas", "Snorkel": "snorkel",
      "Pull Buoy": "pull buoy", "Kickboard": "tabla", "Easy": "suave", "Moderate": "moderado", "Hard": "fuerte",
      "Very hard": "muy fuerte", "All out": "a tope", "Ascending": "progresivo", "Descending": "descendente",
      "Recovery": "recuperación"}
KIND = {"warmup": "Calentamiento", "main": "Principal", "cooldown": "Vuelta a la calma"}
DAYS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
HTML_CSS = """
.wo { border:1px solid var(--line); border-radius:12px; padding:16px; margin:24px 0; }
.wo h2 { margin:0; border:0; font-size:1.25em; } .meta { color:var(--muted); margin:.2em 0 .6em; }
.goal { font-size:1.1em; font-weight:600; margin:.4em 0 1em; }
.st { padding:6px 0 6px 10px; border-left:4px solid var(--line); margin:4px 0; }
.st.warmup { border-color:#3b82c4; } .st.main { border-color:#e07a1f; } .st.cooldown { border-color:#2e9d5b; }
.st b { font-size:1.05em; } .tag { display:inline-block; font-size:.8em; padding:0 6px; border-radius:6px;
  background:var(--head); margin-left:4px; } .tag.k { font-weight:600; } .note { color:var(--muted); font-size:.92em; }
.rest { color:var(--muted); font-size:.85em; padding:2px 0 2px 14px; }
.rep { border:1px dashed var(--line); border-radius:8px; padding:6px 10px; margin:8px 0; }
.rep > .n { font-weight:700; color:var(--accent); }
"""


def html_steps(steps, sport: str) -> str:
    out = []
    for st in steps:
        if st.get("type") == "RepeatGroupDTO":
            out.append(f'<div class="rep"><div class="n">{st.get("numberOfIterations")} ×</div>'
                       f'{html_steps(st.get("workoutSteps", []), sport)}</div>')
            continue
        r = rows([st])[0]
        if r["rest"] != "-":
            out.append(f'<div class="rest">⏸ descanso {r["rest"]}</div>')
            continue
        key = (st.get("stepType") or {}).get("stepTypeKey")
        what = ES.get(r["stroke"], "") if sport == "swim" else escape(r["exercise"])
        tags = [f'<span class="tag k">{KIND[key]}</span>'] if key in KIND else []
        tags += [f'<span class="tag">{ES.get(v, v)}</span>' for v in (r["drill"], r["equip"], r["int"]) if v != "-"]
        note = "" if r["note"] == "-" else f'<div class="note">{escape(r["note"])}</div>'
        out.append(f'<div class="st {key}"><b>{r["dur"]}</b> {what}{"".join(tags)}{note}</div>')
    return "".join(out)


def html_page(specs: list[dict], title: str) -> str:
    from md_to_html import CSS  # mismo estilo que los planes
    cards = []
    for spec in specs:
        wo = build(spec)
        steps = wo["workoutSegments"][0]["workoutSteps"]
        d = dt.date.fromisoformat(spec["date"]) if spec.get("date") else None
        meta = [f"{DAYS[d.weekday()]} {d.day}" if d else "sin fecha"]
        if spec["sport"] == "swim":
            meta += [f"{swim_distance(steps)} m", "material: " + (", ".join(ES.get(e, e) for e in sorted(equipment_used(steps))) or "ninguno")]
        cards.append(f'<div class="wo"><h2>{escape(wo["workoutName"])}</h2><div class="meta">{" · ".join(meta)}</div>'
                     f'<div class="goal">{escape(wo.get("description", ""))}</div>{html_steps(steps, spec["sport"])}</div>')
    return (f'<!doctype html>\n<html lang="es">\n<head>\n<meta charset="utf-8">\n'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>{escape(title)}</title>\n'
            f'<style>{CSS}{HTML_CSS}</style>\n</head>\n<body>\n<h1>{escape(title)}</h1>\n{"".join(cards)}\n</body>\n</html>\n')


# Revisión entera (system/TEAM.md §3-§4)
SECTIONS = ["Análisis", "Conversación", "Límites o necesidades", "Entrenos", "Resumen ejecutivo"]


def roles(folder: Path = ROLES) -> list[dict]:
    """Fichas de área (las que tienen review_file) con su cabecera `clave: valor`."""
    out = []
    for p in sorted(folder.glob("*.md")):
        if p.name.startswith("_"):  # _generic.md: plantilla de ficha, no un área
            continue
        m = re.match(r"---\n(.*?)\n---\n", p.read_text(encoding="utf-8"), re.S)
        if not m:
            raise ValueError(f"{p.name}: la ficha no empieza con la cabecera --- … ---")
        meta = {k.strip(): v.strip() for k, _, v in (line.partition(":") for line in m[1].splitlines()) if k.strip()}
        meta["file"] = p.name
        meta["sports"] = {s.strip() for s in meta.get("spec_sports", "").split(",") if s.strip()}
        if meta.get("review_file"):
            out.append(meta)
    return out


def week_rows(text: str) -> list[dict]:
    """Filas de la tabla de 05_WEEK.md que tiene las columnas Día · Área · Nombre en Garmin."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        cols = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.lstrip().startswith("|") and {"Día", "Área", "Nombre en Garmin"} <= set(cols):
            rows_ = []
            for row in lines[i + 2:]:
                if not row.lstrip().startswith("|"):
                    break
                cells = [c.strip() for c in row.strip().strip("|").split("|")]
                rows_.append(dict(zip(cols, cells)))
            return rows_
    raise ValueError("05_WEEK.md: falta la tabla con las columnas Día · Área · Nombre en Garmin")


def check_review(folder, role_dir: Path = ROLES) -> list[str]:
    folder = Path(folder)
    errs = []
    areas = roles(role_dir)
    if role_dir == ROLES:  # solo las áreas activas del atleta
        active = set(athlete.config()["areas"])
        areas = [r for r in areas if r["area"] in active]
    for r in areas:
        f = folder / r["review_file"]
        if not f.exists():
            errs.append(f"falta {f.name} (área {r['label']})")
            continue
        text = f.read_text(encoding="utf-8")
        head = f"> Rol: {r['label']} · ficha: `system/roles/{r['file']}`"
        if head not in text:
            errs.append(f"{f.name}: falta la cabecera de rol «{head} · …»")
        found = re.findall(r"^## \d+\. (.+?)\s*$", text, re.M)
        if found != SECTIONS:
            errs.append(f"{f.name}: secciones {found} ≠ plantilla {SECTIONS}")
    week = folder / "05_WEEK.md"
    if not week.exists():
        return errs + ["falta 05_WEEK.md"]
    try:
        rows_ = week_rows(week.read_text(encoding="utf-8"))
    except ValueError as e:
        return errs + [str(e)]
    by_label = {r["label"]: r for r in areas}
    specs = {p.name[:-5]: p for p in (folder / "specs").glob("*.json") if not p.name.endswith(".uploaded.json")}
    planned = set()
    for row in rows_:
        m = re.search(r"`([^`]+)`", row.get("Nombre en Garmin", ""))
        if not m:
            continue
        name = m[1]
        planned.add(name)
        area = re.sub(r"[*_]", "", row.get("Área", "")).strip()
        r = by_label.get(area)
        if not r:
            errs.append(f"05_WEEK · {name}: el área «{area}» no es ninguna ficha ({sorted(by_label)})")
        if name not in specs:
            errs.append(f"05_WEEK · {name}: falta specs/{name}.json")
            continue
        spec = load(specs[name])
        if spec.get("name") != name:
            errs.append(f"specs/{name}.json: el nombre de dentro es «{spec.get('name')}»")
        if r and spec.get("sport") not in r["sports"]:
            errs.append(f"{name}: un spec «{spec.get('sport')}» no es del área {r['label']} "
                        f"(puede: {sorted(r['sports']) or 'ninguno'})")
        day = re.search(r"\d+", row.get("Día", ""))
        if day and spec.get("date") and dt.date.fromisoformat(spec["date"]).day != int(day[0]):
            errs.append(f"{name}: fecha {spec['date']} ≠ día del hueco «{row['Día']}»")
    for name in sorted(set(specs) - planned):
        errs.append(f"specs/{name}.json no tiene hueco en 05_WEEK.md")
    loaded = [load(p) for p in specs.values()]
    try:
        check_batch(loaded)
    except ValueError as e:
        errs.append(str(e))
    for spec in loaded:
        try:
            build(spec)
        except (ValueError, KeyError) as e:
            errs.append(f"{spec.get('name')}: {e}")
    return errs


def login():
    from garminconnect import Garmin
    g = Garmin()
    g.login(os.path.expanduser(os.environ.get("GARMINTOKENS") or "~/.garminconnect"))
    return g


def upload(paths, yes: bool) -> int:
    if not yes:
        print("Falta --yes: solo se sube con el OK explícito del atleta.")
        return 2
    if not athlete.can_upload():
        print("athlete.toml → [garmin] upload = false: este repo no sube nada a Garmin.")
        return 2
    specs = [(p, load(p)) for p in paths]
    if not all(s["name"].startswith("TEST_") for _, s in specs):  # las pruebas del pipeline no son una revisión
        folders = {Path(p).resolve().parent.parent for p, _ in specs}
        if len(folders) != 1:
            print(f"Los specs tienen que ser de una sola revisión (reviews/<fecha>/specs/): {sorted(map(str, folders))}")
            return 2
        errs = check_review(folders.pop())
        if errs:
            print("✗ check de la revisión: no se sube nada")
            print("\n".join(f"  - {e}" for e in errs))
            return 2
    check_batch([s for _, s in specs])
    built = [(p, s, build(s)) for p, s in specs]  # valida TODO antes de subir nada
    # Garmin lista los entrenos por hora de creación (al segundo, el más nuevo arriba): se suben del
    # último día al primero, con >1 s entre uno y otro, para que en la app salgan en orden de día.
    built.sort(key=lambda b: (b[1].get("date") or "", b[1]["name"]), reverse=True)
    g = login()
    bad = False
    first = True
    for p, spec, wo in built:
        marker = Path(p).with_suffix(".uploaded.json")
        if marker.exists():
            print(f"= {spec['name']}: ya subido ({marker.name}), se omite")
            continue
        if not first:
            time.sleep(1.2)
        first = False
        res = g.upload_workout(wo)
        wid = res.get("workoutId")
        sched = g.schedule_workout(wid, spec["date"]) if spec.get("date") else None
        marker.write_text(json.dumps({"workout_id": wid, "name": spec["name"], "date": spec.get("date"),
                                      "scheduled": sched}, indent=2, ensure_ascii=False, default=str),
                          encoding="utf-8", newline="\n")
        print(f"+ {spec['name']} → workout_id {wid} · programado {spec.get('date') or '-'}")
        # Comprobación automática: lo que Garmin guardó vs lo aprobado (la app sigue siendo la verdad)
        sent, saved = table(spec, wo), table(spec, g.get_workout_by_id(wid))
        if sent == saved:
            print("  ✓ Garmin guardó exactamente lo aprobado")
        else:
            bad = True
            print("  ⚠️ Garmin guardó algo distinto de lo aprobado:")
            for line in difflib.unified_diff(sent.splitlines(), saved.splitlines(), "aprobado", "guardado", lineterm=""):
                if line[:1] in "+-" and line[:3] not in ("+++", "---"):
                    print("    " + line)
    return 1 if bad else 0


def selftest() -> None:
    swim = {"sport": "swim", "name": "2026_Week39_swim1", "date": "2026-09-22", "description": "Prueba",
            "pool_length_m": 25, "steps": [
                {"kind": "warmup", "distance_m": 300, "stroke": "freestyle", "effort": "easy"},
                {"kind": "rest", "rest_seconds": 30},
                {"kind": "repeat", "iterations": 4, "skip_last_rest": False, "steps": [  # guard lo fuerza (28-sep)
                    {"kind": "main", "distance_m": 100, "stroke": "freestyle", "equipment": "swim_paddles",
                     "css_offset": 5, "description": "PADDLES: agarre largo"},
                    {"kind": "rest", "rest_seconds": 20}]},
                {"kind": "interval", "distance_m": 100, "stroke": "freestyle", "drill_type": "drill",
                 "equipment": "swim_snorkel", "description": "Fist drill: sentir el antebrazo"},
                {"kind": "cooldown", "distance_m": 200, "stroke": "backstroke", "pace_per_100m": "2:30"}]}
    wo = build(swim)
    t = table(swim, wo)
    assert "1000 m" in t, t                                   # 300 + 4×100 + 100 + 200
    assert "Repeat 4× (sin último descanso)" in t
    assert "CSS +5 s" in t and "Easy" in t and "2:30 /100m" in t
    assert "Paddles, Snorkel" in t and "| 0:30 |" in t
    try:
        build({**swim, "description": "900 m. Prueba"})
        raise AssertionError("debería fallar: la nota dice 900 m y el entreno suma 1000")
    except ValueError:
        pass
    build({**swim, "description": "1.000 m. Prueba"})
    hp = html_page([swim], "x")
    assert '<div class="n">4 ×</div>' in hp and "descanso 0:30" in hp and "1000 m" in hp and "palas" in hp, hp
    try:
        build({**swim, "steps": [{"kind": "main", "distance_m": 60, "stroke": "freestyle"}]})
        raise AssertionError("debería fallar por distancia no múltiplo")
    except ValueError:
        pass
    for kind in ("recovery",):  # el builder rechaza recovery en natación (no graba distancia)
        try:
            build({**swim, "description": "100 m. x", "steps": [{"kind": kind, "distance_m": 100}]})
            raise AssertionError("debería rechazar un paso recovery")
        except ValueError:
            pass
    assert swim_strokes([{"kind": "repeat", "steps": [{"stroke": "breaststroke"}, {"kind": "rest"}]},
                         {"kind": "warmup"}]) == {"breaststroke", "freestyle"}
    gym = {"sport": "strength", "name": "2026_Week39_gym1", "date": "2026-09-27", "description": "Tracción",
           "exercises": [{"kind": "warmup", "seconds": 300, "exercise": "ARM_CIRCLES"},
                         {"name": "Dominadas", "sets": 3, "reps": 3, "rest_seconds": 90, "category": "PULL_UP", "exercise": "PULL_UP"},
                         {"name": "Plancha", "seconds": 40, "category": "PLANK", "weight_kg": 5}]}
    tg = table(gym, build(gym))
    assert "└ Work" in tg and "Swim" not in tg, tg
    assert "| PULL_UP | PULL_UP | 3 reps |" in tg and "| 1:30 |" in tg, tg
    assert "| (PLANK) | PLANK | 0:40 | 5 kg |" in tg and "Warm Up | ARM_CIRCLES | WARM_UP | 5:00" in tg, tg
    try:
        build({**gym, "description": ""})
        raise AssertionError("debería exigir nota de sesión")
    except ValueError:
        pass
    # convención de nombres
    bad_names = [
        {**swim, "name": "September_Week4_Day1_swim"},          # formato antiguo (por mes)
        {**swim, "name": "2026_Week39_Day1_swim"},              # formato antiguo (DayZ, hasta 29-sep)
        {**swim, "name": "2026_Week9_swim1"},                   # semana sin dos cifras
        {**swim, "name": "2026_Week40_swim1"},                  # el 22-sep es la semana 39
        {**swim, "name": "2026_Week39_gym1"},                   # deporte que no es el del spec
        {**swim, "name": "2026_Week39_swim"},                   # sin número de entreno
        {**swim, "date": None},                                 # sin fecha no se puede comprobar
        {**swim, "name": "2027_Week53_swim1", "date": "2027-01-01"},  # año ISO: 1-ene-2027 es 2026_Week53
    ]
    for s in bad_names:
        try:
            check_name(s)
            raise AssertionError(f"debería rechazar {s['name']} / {s.get('date')}")
        except ValueError:
            pass
    check_name({**swim, "name": "2026_Week53_swim1", "date": "2027-01-01"})
    check_name({**swim, "name": "TEST_pipeline"})
    check_name({**swim, "name": "MIN_swim", "date": None})  # día mínimo: sin fecha
    for s in ({**swim, "name": "MIN_swim"}, {**swim, "name": "MIN_gym", "date": None}):  # con fecha · deporte cruzado
        try:
            check_name(s)
            raise AssertionError(f"debería rechazar {s['name']} / {s.get('date')}")
        except ValueError:
            pass
    try:
        check_batch([swim, swim])
        raise AssertionError("debería rechazar nombres repetidos")
    except ValueError:
        pass
    selftest_check(swim, gym)
    print("selftest OK")


def selftest_check(swim: dict, gym: dict) -> None:
    """check_review sobre una revisión de mentira con dos fichas de mentira."""
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        rdir, rev = tmp / "roles", tmp / "rev"
        (rev / "specs").mkdir(parents=True)
        rdir.mkdir()
        (rdir / "head.md").write_text("---\narea: head\nlabel: Jefe\n---\n", encoding="utf-8")
        for area, label, n, sports in [("swim", "Natación", 1, "swim"), ("gym", "Gym", 2, "strength")]:
            (rdir / f"{area}.md").write_text(f"---\narea: {area}\nlabel: {label}\nreview_file: 0{n}_{area}.md\n"
                                             f"spec_sports: {sports}\n---\n", encoding="utf-8")
            (rev / f"0{n}_{area}.md").write_text(
                f"# x\n\n> Rol: {label} · ficha: `system/roles/{area}.md` · escribe en: …\n\n"
                + "".join(f"## {i}. {s}\n\n### sub\n\n" for i, s in enumerate(SECTIONS, 1)), encoding="utf-8")
        (rev / "05_WEEK.md").write_text(
            "# Esqueleto\n\n| Día | Área | Nombre en Garmin | Tipo |\n|---|---|---|---|\n"
            "| **Mar 22** | Natación | `2026_Week39_swim1` | umbral |\n"
            "| Dom 27 | **Gym** | `2026_Week39_gym1` | tracción |\n"
            "| Jue 24 | — | — | Descanso |\n| Vie 25 | Ocio (fijo) | — (sin entreno) | pádel |\n\nfin\n",
            encoding="utf-8")
        for s in (swim, gym):
            (rev / "specs" / f"{s['name']}.json").write_text(json.dumps(s), encoding="utf-8")
        assert check_review(rev, rdir) == [], check_review(rev, rdir)

        def fails(expect: str) -> None:
            errs = check_review(rev, rdir)
            assert any(expect in e for e in errs), (expect, errs)

        swim_md = rev / "01_swim.md"
        good = swim_md.read_text(encoding="utf-8")
        swim_md.write_text(good.replace("Rol: Natación", "Rol: Gym"), encoding="utf-8")
        fails("falta la cabecera de rol")                                     # fichero con la gorra equivocada
        swim_md.write_text(good.replace("## 2. Conversación", "## 2. Preguntas"), encoding="utf-8")
        fails("≠ plantilla")                                                  # plantilla rota
        swim_md.unlink()
        fails("falta 01_swim.md")                                             # área sin revisar
        swim_md.write_text(good, encoding="utf-8")
        extra = {**swim, "name": "2026_Week39_swim2", "date": "2026-09-24"}
        (rev / "specs" / "2026_Week39_swim2.json").write_text(json.dumps(extra), encoding="utf-8")
        fails("no tiene hueco")                                               # entreno fuera del esqueleto
        (rev / "specs" / "2026_Week39_swim2.json").unlink()
        (rev / "specs" / f"{gym['name']}.uploaded.json").write_text("{}", encoding="utf-8")
        assert check_review(rev, rdir) == []                                  # los .uploaded.json no cuentan
        week = rev / "05_WEEK.md"
        wtext = week.read_text(encoding="utf-8")
        week.write_text(wtext.replace("| **Gym** |", "| Natación |"), encoding="utf-8")
        fails("no es del área Natación")                                      # spec de fuerza en hueco de natación
        week.write_text(wtext.replace("Dom 27", "Sáb 26"), encoding="utf-8")
        fails("≠ día del hueco")                                              # entreno movido sin mover el hueco
        week.write_text(wtext.replace("| **Gym** |", "| Fuerza |"), encoding="utf-8")
        fails("no es ninguna ficha")
        week.write_text(wtext.replace("| **Mar 22** | Natación | `2026_Week39_swim1` | umbral |\n", ""),
                        encoding="utf-8")
        fails("no tiene hueco")
        week.write_text(wtext, encoding="utf-8")
        (rev / "specs" / f"{swim['name']}.json").write_text(
            json.dumps({**swim, "steps": [{"kind": "main", "distance_m": 60, "stroke": "freestyle"}]}), encoding="utf-8")
        fails(swim["name"])                                                   # guards del builder
    assert {r["area"] for r in roles()} >= {"health", "swim", "gym", "sports"}, "fichas reales de system/roles/"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("table"); t.add_argument("specs", nargs="+")
    h = sub.add_parser("html"); h.add_argument("specs", nargs="+"); h.add_argument("--out", required=True)
    h.add_argument("--title", default="Entrenos")
    u = sub.add_parser("upload"); u.add_argument("specs", nargs="+"); u.add_argument("--yes", action="store_true")
    c = sub.add_parser("check"); c.add_argument("review")
    sub.add_parser("selftest")
    a = p.parse_args()
    if a.cmd == "check":
        errs = check_review(a.review)
        print("\n".join(f"✗ {e}" for e in errs) if errs else "check OK")
        return 1 if errs else 0
    if a.cmd == "table":
        specs = [load(path) for path in a.specs]
        check_batch(specs)
        for spec in specs:
            print(table(spec, build(spec)))
        return 0
    if a.cmd == "html":
        specs = [load(path) for path in a.specs]
        check_batch(specs)
        Path(a.out).write_text(html_page(specs, a.title), encoding="utf-8", newline="\n")
        print(a.out)
        return 0
    if a.cmd == "upload":
        return upload(a.specs, a.yes)
    selftest()
    return 0


if __name__ == "__main__":
    sys.exit(main())
