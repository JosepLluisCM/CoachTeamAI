#!/usr/bin/env python3
"""Capa de datos de Garmin (system/TEAM.md §8).

Descarga TODO de Garmin a data/ (bruto, JSON legible), lo normaliza a CSV y genera el
resumen de un periodo para las revisiones. Solo este script escribe en data/.

Uso (desde la raíz del repo, con el entorno del MCP):
    uv run --project mcp python scripts/garmin_data.py sync [--since AAAA-MM-DD] [--until AAAA-MM-DD]
    uv run --project mcp python scripts/garmin_data.py normalize
    uv run --project mcp python scripts/garmin_data.py report AAAA-MM-DD AAAA-MM-DD
    python scripts/garmin_data.py selftest

sync es incremental: sin --since, vuelve a bajar los últimos REFETCH_DAYS días
(Garmin completa sueño/HRV tarde) desde la última sincronización, y el peso de los
últimos WEIGHT_REFETCH_DAYS (las pesadas se suben días después con fecha atrasada).
Las actividades ya descargadas completas no se vuelven a pedir.
"""

import argparse
import csv
import datetime as dt
import json
import os
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import athlete  # noqa: E402
from garmin_fields import ACTIVITY_FIELDS, DAILY_FIELDS, PROFILE_FIELDS, coverage, extract, write_coverage  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = athlete.DATA
RAW = DATA / "raw"
NORM = DATA / "normalized"
STATE = DATA / "state.json"
REFETCH_DAYS = 3          # ponytail: re-descarga fija de 3 días; subirla si Garmin tarda más en consolidar
WEIGHT_REFETCH_DAYS = 14  # pesadas subidas con fecha atrasada (2 llamadas/día extra, solo peso)
WEIGHT_FILES = ("weigh_ins", "body_composition")
PAUSE = 0.3               # pausa entre llamadas para no provocar 429
MAX_PRUNE = 3            # como mucho se quitan 3 actividades por sync; más de golpe = fallo de Garmin, no se toca nada
TZ = None                 # zona horaria forzada (solo selftest); si no, la de athlete.toml

# --- endpoints diarios: nombre de fichero -> llamada ---------------------------
DAILY = {
    "user_summary": lambda g, d: g.get_user_summary(d),
    "stats_and_body": lambda g, d: g.get_stats_and_body(d),
    "sleep": lambda g, d: g.get_sleep_data(d),
    "hrv": lambda g, d: g.get_hrv_data(d),
    "stress": lambda g, d: g.get_stress_data(d),
    "all_day_stress": lambda g, d: g.get_all_day_stress(d),
    "body_battery": lambda g, d: g.get_body_battery(d, d),
    "body_battery_events": lambda g, d: g.get_body_battery_events(d),
    "heart_rates": lambda g, d: g.get_heart_rates(d),
    "rhr": lambda g, d: g.get_rhr_day(d),
    "training_readiness": lambda g, d: g.get_training_readiness(d),
    "morning_training_readiness": lambda g, d: g.get_morning_training_readiness(d),
    "training_status": lambda g, d: g.get_training_status(d),
    "max_metrics": lambda g, d: g.get_max_metrics(d),
    "respiration": lambda g, d: g.get_respiration_data(d),
    "spo2": lambda g, d: g.get_spo2_data(d),
    "steps": lambda g, d: g.get_steps_data(d),
    "floors": lambda g, d: g.get_floors(d),
    "intensity_minutes": lambda g, d: g.get_intensity_minutes_data(d),
    "hydration": lambda g, d: g.get_hydration_data(d),
    "weigh_ins": lambda g, d: g.get_daily_weigh_ins(d),
    "body_composition": lambda g, d: g.get_body_composition(d, d),
    "blood_pressure": lambda g, d: g.get_blood_pressure(d, d),
    "all_day_events": lambda g, d: g.get_all_day_events(d),
    "fitness_age": lambda g, d: g.get_fitnessage_data(d),
    "lifestyle": lambda g, d: g.get_lifestyle_logging_data(d),
    "endurance_score": lambda g, d: g.get_endurance_score(d, d),  # el FR265S no la calcula hoy; queda por si cambia
    "hill_score": lambda g, d: g.get_hill_score(d, d),
}

# --- endpoints por actividad ----------------------------------------------------
ACTIVITY = {
    "activity": lambda g, a: g.get_activity(a),
    "splits": lambda g, a: g.get_activity_splits(a),
    "typed_splits": lambda g, a: g.get_activity_typed_splits(a),
    "split_summaries": lambda g, a: g.get_activity_split_summaries(a),
    "details": lambda g, a: g.get_activity_details(a),
    "exercise_sets": lambda g, a: g.get_activity_exercise_sets(a),
    "hr_zones": lambda g, a: g.get_activity_hr_in_timezones(a),
    "power_zones": lambda g, a: g.get_activity_power_in_timezones(a),
    "weather": lambda g, a: g.get_activity_weather(a),
    "gear": lambda g, a: g.get_activity_gear(a),
}

# --- foto del perfil (una por día de sincronización) --------------------------
PROFILE = {
    "user_profile": lambda g: g.get_user_profile(),
    "userprofile_settings": lambda g: g.get_userprofile_settings(),
    "personal_information": lambda g: g.connectapi("/userprofile-service/userprofile/personal-information"),
    "heart_rate_zones": lambda g: g.get_heart_rate_zones(),
    "power_zones": lambda g: g.get_power_zones(),
    "lactate_threshold": lambda g: g.get_lactate_threshold(),
    "cycling_ftp": lambda g: g.get_cycling_ftp(),
    "personal_records": lambda g: g.get_personal_record(),
    "race_predictions": lambda g: g.get_race_predictions(),
    "workouts": lambda g: g.get_workouts(0, 200),
    "devices": lambda g: g.get_devices(),
    "goals": lambda g: g.get_goals(),
    "earned_badges": lambda g: g.get_earned_badges(),
    "gear": lambda g: g.get_gear(g.get_user_profile()["id"]),
    "training_plans": lambda g: g.get_training_plans(),
}


# ------------------------------------------------------------------------------
def write_json(path: Path, obj) -> None:
    # Sin comprimir a propósito: git ya comprime por dentro y así los agentes pueden
    # leer/buscar los ficheros directamente. Claves ordenadas -> diffs limpios.
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=1) + "\n")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_state() -> dict:
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}


STATE_KEYS = ("last_day", "last_run", "last_errors")  # lo demás son restos de versiones viejas: fuera


def save_state(state: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    state = {k: state[k] for k in STATE_KEYS if k in state}
    STATE.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def days(start: dt.date, end: dt.date):
    while start <= end:
        yield start
        start += dt.timedelta(days=1)


def call(fn, errors: list, label: str):
    """Llama con reintento; un fallo no para la sincronización, se registra."""
    for attempt in range(3):
        try:
            result = fn()
            time.sleep(PAUSE)
            return True, result
        except Exception as exc:  # la librería lanza varios tipos
            msg = str(exc)
            if "404" in msg or "No data" in msg:
                return True, None
            if attempt == 2 or "429" not in msg:
                errors.append({"what": label, "error": msg[:300]})
                return False, None
            time.sleep(30 * (attempt + 1))
    return False, None


def login():
    from garminconnect import Garmin
    g = Garmin()
    g.login(os.path.expanduser(os.environ.get("GARMINTOKENS") or "~/.garminconnect"))
    return g


def activity_dir(summary: dict) -> Path:
    local = summary["startTimeLocal"]  # "AAAA-MM-DD HH:MM:SS", hora local del reloj
    return RAW / "activities" / local[:4] / f"{local[:10]}_{summary['activityId']}"


def to_prune(local_ids: set, garmin_ids: set) -> list | None:
    """Actividades locales que ya no están en Garmin. None = sospechoso (lista vacía o demasiadas): no tocar."""
    gone = sorted(local_ids - garmin_ids)
    if gone and (not garmin_ids or len(gone) > MAX_PRUNE):
        return None
    return gone


def sync(since: str | None, until: str | None) -> int:
    from garminconnect import Garmin
    state = load_state()
    today = dt.date.today()
    end = dt.date.fromisoformat(until) if until else today
    if since:
        start = dt.date.fromisoformat(since)
    elif state.get("last_day"):
        start = dt.date.fromisoformat(state["last_day"]) - dt.timedelta(days=REFETCH_DAYS)
    else:
        start = dt.date.fromisoformat(athlete.first_day())
    g = login()
    errors: list = []
    print(f"sync {start} -> {end}")

    # 1) días
    for day in days(start, end):
        d = day.isoformat()
        out = RAW / "daily" / d[:4] / d
        for name, fn in DAILY.items():
            ok, res = call(lambda: fn(g, d), errors, f"daily {d} {name}")
            if ok:
                write_json(out / f"{name}.json", res)
        print(f"  día {d}")

    # 1b) peso con fecha atrasada: el atleta sube a veces la pesada días después (GARMIN_GOTCHAS)
    for day in days(max(end - dt.timedelta(days=WEIGHT_REFETCH_DAYS), dt.date.fromisoformat(athlete.first_day())), start - dt.timedelta(days=1)):
        d = day.isoformat()
        for name in WEIGHT_FILES:
            ok, res = call(lambda: DAILY[name](g, d), errors, f"daily {d} {name}")
            if ok:
                write_json(RAW / "daily" / d[:4] / d / f"{name}.json", res)

    # 2) actividades (lista del rango + detalle de cada una)
    ok, acts = call(lambda: g.get_activities_by_date(start.isoformat(), end.isoformat()), errors, "activities list")
    for summary in acts or []:
        folder = activity_dir(summary)
        write_json(folder / "summary.json", summary)
        done = folder / ".complete"
        if done.exists() and folder.name[:10] < (end - dt.timedelta(days=REFETCH_DAYS)).isoformat():
            continue
        aid = summary["activityId"]
        all_ok = True
        for name, fn in ACTIVITY.items():
            ok, res = call(lambda: fn(g, aid), errors, f"activity {aid} {name}")
            all_ok &= ok
            if ok:
                write_json(folder / f"{name}.json", res)
        fit_path = folder / "original.zip"
        if not fit_path.exists():  # el FIT original no cambia; re-empaquetarlo solo ensucia git
            ok, fit = call(lambda: g.download_activity(aid, dl_fmt=Garmin.ActivityDownloadFormat.ORIGINAL),
                           errors, f"activity {aid} fit")
            all_ok &= ok
            if ok and fit:
                fit_path.write_bytes(fit)
        if all_ok:
            done.write_text("", encoding="utf-8")
        print(f"  actividad {folder.name} {summary.get('activityType', {}).get('typeKey')}")

    # 2b) actividades borradas en Garmin -> fuera de data/ (la app es la fuente de verdad)
    ok, all_acts = call(lambda: g.get_activities_by_date(athlete.first_day(), end.isoformat()), errors, "activities list (all)")
    if ok:
        local = {p.name.split("_", 1)[1]: p for p in (RAW / "activities").glob("*/*_*") if p.name[:10] <= end.isoformat()}
        gone = to_prune(set(local), {str(a["activityId"]) for a in all_acts or []})
        if gone is None:
            errors.append({"what": "prune", "error": f"Garmin no lista {len(set(local) - {str(a['activityId']) for a in all_acts or []})} "
                                                     f"actividades locales (> {MAX_PRUNE} o lista vacía): no se borra nada"})
        for aid in gone or []:
            shutil.rmtree(local[aid])
            print(f"  borrada en Garmin -> fuera de data/: {local[aid].name}")

    # 3) calendario planificado del/los mes(es) del rango + foto del perfil
    months = sorted({(day.year, day.month) for day in days(start, end)})
    for y, m in months:
        ok, res = call(lambda: g.get_scheduled_workouts(y, m), errors, f"scheduled {y}-{m:02d}")
        if ok:
            write_json(RAW / "scheduled" / f"{y}-{m:02d}.json", res)
    snap = RAW / "profile" / today.isoformat()
    for name, fn in PROFILE.items():
        ok, res = call(lambda: fn(g), errors, f"profile {name}")
        if ok:
            write_json(snap / f"{name}.json", res)

    state.update(last_day=end.isoformat(), last_run=to_local(dt.datetime.now(dt.timezone.utc)).isoformat(timespec="seconds"),
                 last_errors=errors)
    save_state(state)
    normalize()
    print(f"OK · {len(errors)} errores (detalle en athlete/data/state.json)")
    return 0 if not errors else 1


# ------------------------------------------------------------------------------
def to_local(t: dt.datetime) -> dt.datetime:
    """UTC -> zona horaria del atleta (athlete.toml → timezone; en Windows la da el paquete tzdata)."""
    return t.astimezone(TZ or athlete.tz())


def local_from_gmt_ms(ms):
    if not ms:
        return None
    return to_local(dt.datetime.fromtimestamp(ms / 1000, tz=dt.timezone.utc))


def daily_row(folder: Path) -> dict:
    """Todas las métricas del día según garmin_fields.DAILY_FIELDS (+ calculadas)."""
    row = {"date": folder.name, **extract(folder, DAILY_FIELDS)}
    row["intensity_min"] = (row["im_moderate"] or 0) + 2 * (row["im_vigorous"] or 0)  # como las cuenta Garmin
    return row


def activity_row(folder: Path) -> dict:
    """Todas las métricas de la actividad según garmin_fields.ACTIVITY_FIELDS (+ calculadas)."""
    row = extract(folder, ACTIVITY_FIELDS)
    typ = row["type"] or ""
    dist, dur = row["distance_m"] or 0, (row["duration_min"] or 0) * 60
    s = read_json(folder / "summary.json")
    dur = s.get("duration") or dur  # segundos exactos para el ritmo
    pace100 = dur / (dist / 100) if dist and "swim" in typ else None
    pace_km = dur / (dist / 1000) if dist and ("run" in typ or "trail" in typ) else None
    row["pace_100m"] = f"{int(pace100 // 60)}:{pace100 % 60:04.1f}" if pace100 else None
    row["pace_km"] = f"{int(pace_km // 60)}:{int(pace_km % 60):02d}" if pace_km else None
    # DPS de la sesión = distancia / brazadas (incluye drills; en 25 m sale inflada vs 50 m)
    row["dps_m"] = round(dist / row["strokes"], 2) if dist and row["strokes"] and "swim" in typ else None
    # DPS de los largos nadados (piscina): largo / brazadas por largo — la fiable para comparar sesiones
    row["dps_len_m"] = (round(row["pool_length_m"] / row["strokes_per_length"], 2)
                        if row["pool_length_m"] and row["strokes_per_length"] else None)
    row["folder"] = folder.relative_to(ROOT).as_posix()
    return row


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cols = list(rows[0].keys()) if rows else []
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def normalize() -> None:
    dailies = sorted((RAW / "daily").glob("*/*")) if (RAW / "daily").exists() else []
    acts = sorted((RAW / "activities").glob("*/*")) if (RAW / "activities").exists() else []
    write_csv(NORM / "daily.csv", [daily_row(f) for f in dailies])
    write_csv(NORM / "activities.csv", [activity_row(f) for f in acts if (f / "summary.json").exists()])
    snaps = sorted((RAW / "profile").glob("*")) if (RAW / "profile").exists() else []
    write_csv(NORM / "profile.csv", [{"date": f.name, **extract(f, PROFILE_FIELDS)} for f in snaps])
    missing = write_coverage(coverage())  # ¿alguna métrica con datos que nadie lee?
    if missing:
        print(f"⚠️ {missing} campos de Garmin con datos sin leer → athlete/data/COVERAGE.md (mapearlos en garmin_fields.py)")
    print(f"normalize: {len(dailies)} días · {len(acts)} actividades")


def report(start: str, end: str) -> None:
    import garmin_report  # informe holístico: scripts/garmin_report.py
    garmin_report.report(start, end)


# ------------------------------------------------------------------------------
def selftest() -> None:
    import tempfile
    global RAW, NORM, STATE, TZ
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo("Europe/Madrid")  # el selftest usa una zona fija, no la del atleta
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        RAW, NORM, STATE = base / "raw", base / "normalized", base / "state.json"
        day = RAW / "daily" / "2026" / "2026-09-15"
        write_json(day / "sleep.json", {"dailySleepDTO": {"sleepStartTimestampGMT": 1789428687000,
                                                           "sleepEndTimestampGMT": 1789450647000,
                                                           "sleepTimeSeconds": 21960}})
        write_json(day / "morning_training_readiness.json", {"score": 1, "acuteLoad": 682, "recoveryTime": 5160})
        write_json(day / "training_status.json", {"mostRecentTrainingStatus": {"latestTrainingStatusData": {
            "3624936338": {"trainingStatusFeedbackPhrase": "PRODUCTIVE_6"}}}})
        write_json(day / "weigh_ins.json", {"dateWeightList": [{"weight": 69200}]})
        r = daily_row(day)
        assert r["bed_local"] == "2026-09-15 01:31", r["bed_local"]  # GMT 23:31 -> Madrid +2
        assert r["sleep_h_garmin"] == 6.1 and r["readiness"] == 1 and r["recovery_h"] == 86.0, r
        assert r["weight_kg"] == 69.2 and r["ts_status"] == "PRODUCTIVE", r
        # cambio de hora: 2026-03-29 y 2026-10-25 (último domingo) a la 01:00 UTC
        u = dt.timezone.utc
        assert to_local(dt.datetime(2026, 3, 29, 0, 59, tzinfo=u)).hour == 1
        assert to_local(dt.datetime(2026, 3, 29, 1, 0, tzinfo=u)).hour == 3
        assert to_local(dt.datetime(2026, 10, 25, 0, 59, tzinfo=u)).hour == 2
        assert to_local(dt.datetime(2026, 10, 25, 1, 0, tzinfo=u)).hour == 2
        assert to_local(dt.datetime(2026, 12, 31, 23, 0, tzinfo=u)).isoformat().endswith("+01:00")
        # determinista: mismo contenido -> mismos bytes (git no ve cambios falsos)
        a = day / "a.json"; b = day / "b.json"
        write_json(a, {"y": 2, "x": 1}); write_json(b, {"x": 1, "y": 2})
        assert a.read_bytes() == b.read_bytes()
        act = RAW / "activities" / "2026" / "2026-09-13_1"
        write_json(act / "summary.json", {"activityId": 1, "startTimeLocal": "2026-09-13 09:20:10",
                                           "activityType": {"typeKey": "open_water_swimming"},
                                           "distance": 4374.7, "duration": 4856.0})
        ROOT_BAK = globals()["ROOT"]
        globals()["ROOT"] = base
        row = activity_row(act)
        globals()["ROOT"] = ROOT_BAK
        assert row["pace_100m"] == "1:51.0", row["pace_100m"]
        save_state({"last_day": "2026-09-15", "intervals_last": "2026-09-01"})
        assert load_state() == {"last_day": "2026-09-15"}  # restos viejos fuera
    assert to_prune({"1", "2"}, {"1", "2", "3"}) == []
    assert to_prune({"1", "2"}, {"1"}) == ["2"]           # borrada en Garmin
    assert to_prune({"1", "2"}, set()) is None            # Garmin devuelve vacío: no borrar
    assert to_prune({str(i) for i in range(10)}, {"0"}) is None  # faltan 9 de golpe: no borrar
    print("selftest OK")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sync"); s.add_argument("--since"); s.add_argument("--until")
    sub.add_parser("normalize")
    r = sub.add_parser("report"); r.add_argument("start"); r.add_argument("end"); r.add_argument("--out", help="fichero .md de salida")
    sub.add_parser("selftest")
    a = p.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.cmd == "sync":
        return sync(a.since, a.until)
    if a.cmd == "normalize":
        normalize(); return 0
    if a.cmd == "report":
        if a.out:
            Path(a.out).parent.mkdir(parents=True, exist_ok=True)
            with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
                sys.stdout = fh
                report(a.start, a.end)
            sys.stdout = sys.__stdout__
        else:
            report(a.start, a.end)
        return 0
    selftest(); return 0


if __name__ == "__main__":
    sys.exit(main())
