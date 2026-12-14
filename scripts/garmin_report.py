#!/usr/bin/env python3
"""Informe holístico de un periodo (system/TEAM.md §8): TODO lo que hay en athlete/data/ para la revisión.

Lee data/normalized/{daily,activities,profile}.csv (columnas definidas en
garmin_fields.py), data/raw/scheduled/ y el detalle por largo/serie de cada actividad.
Las columnas sin ningún dato en el periodo no se imprimen.

Uso (desde la raíz):
    python scripts/garmin_data.py report AAAA-MM-DD AAAA-MM-DD [--out fichero.md]
    python scripts/garmin_report.py selftest
"""

import collections
import csv
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import garmin_data as gd  # noqa: E402
from analyze_swim import impossible_session  # noqa: E402

SPORT = {  # familia -> tipos de Garmin
    "natación": ("lap_swimming", "open_water_swimming", "swimming"),
    "carrera": ("running", "trail_running", "treadmill_running", "track_running"),
    "fuerza": ("strength_training", "indoor_cardio", "hiit"),
    "caminar/montaña": ("walking", "hiking"),
}


def family(typ: str) -> str:
    return next((k for k, v in SPORT.items() if typ in v), "otros")


# --- utilidades ------------------------------------------------------------------
def rows(name: str) -> list[dict]:
    p = gd.NORM / name
    return list(csv.DictReader(open(p, encoding="utf-8"))) if p.exists() else []


def within(rs, key, a, b):
    return [r for r in rs if a <= (r.get(key) or "")[:10] <= b]


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def mean(rs, col):
    v = [x for x in (num(r.get(col)) for r in rs) if x is not None]
    return round(sum(v) / len(v), 1) if v else None


def valid_sleep(rs):
    return [r for r in rs if (num(r.get("sleep_h_garmin")) or 0) >= 3]


def last(rs, col):
    return next((r[col] for r in reversed(rs) if r.get(col) not in (None, "")), None)


def fmt(v):
    if v is None or v == "":
        return "-"
    f = num(v)
    return (str(int(f)) if f == int(f) else str(f)) if f is not None and "." in str(v) else str(v)


def table(rs: list[dict], cols: list[str]) -> None:
    """Tabla markdown; se saltan las columnas vacías en todas las filas."""
    cols = [c for c in cols if any(r.get(c) not in (None, "") for r in rs)]
    if not rs or not cols:
        print("_Sin datos._\n")
        return
    print("| " + " | ".join(cols) + " |\n|" + "---|" * len(cols))
    for r in rs:
        print("| " + " | ".join(fmt(r.get(c)).replace("|", "/") for c in cols) + " |")
    print()


def listing(items, cap=8):
    """Lista corta; en periodos largos resume para que el aviso no tape el resto."""
    if len(items) <= cap:
        return ", ".join(items)
    return f"{len(items)} veces ({', '.join(items[:3])} … {', '.join(items[-3:])})"


def delta(a, b):
    return f"{a - b:+.1f}" if a is not None and b is not None else "-"


# --- secciones -------------------------------------------------------------------
def section_summary(days, prev_days, acts, prev_acts):
    print("## 1. Resumen (media del periodo · periodo anterior · diferencia)\n")
    print("| métrica | actual | anterior | Δ |\n|---|---|---|---|")
    for col in ["sleep_h_garmin", "sleep_score", "sleep_deep_h", "sleep_rem_h", "sleep_stress_avg", "hrv_night",
                "rhr", "rhr_7d", "stress_avg", "stress_high_min", "bb_wake", "bb_high", "bb_low", "bb_charged",
                "bb_drained", "readiness", "recovery_h", "steps", "active_kcal", "intensity_min", "resp_sleep",
                "sedentary_h"]:
        if col.startswith("sleep_"):  # noches de < 3 h = detección fallida (GARMIN_GOTCHAS): fuera de la media
            a, b = mean(valid_sleep(days), col), mean(valid_sleep(prev_days), col)
        else:
            a, b = mean(days, col), mean(prev_days, col)
        if a is not None or b is not None:
            print(f"| {col} | {fmt(a)} | {fmt(b)} | {delta(a, b)} |")
    print("\n**Última lectura** (actual · al final del periodo anterior)\n")
    print("| métrica | actual | anterior |\n|---|---|---|")
    for col in ["weight_kg", "ts_status", "load_acute", "load_chronic", "acwr", "acwr_status", "load_balance",
                "vo2max", "fitness_age", "hrv_week", "hrv_status", "im_week_total", "endurance_score", "hill_score"]:
        a, b = last(days, col), last(prev_days, col)
        if a or b:
            print(f"| {col} | {fmt(a)} | {fmt(b)} |")
    print("\n**Distribuciones del periodo**\n")
    for col in ["hrv_status", "sleep_quality", "readiness_level", "ts_status", "stress_qualifier"]:
        c = collections.Counter(r[col] for r in days if r.get(col))
        if c:
            print(f"- {col}: " + ", ".join(f"{k} ×{v}" for k, v in c.most_common()))
    print("\n**Volumen por deporte** (actual · anterior)\n")
    print("| tipo | sesiones | km | horas | carga |\n|---|---|---|---|---|")
    cur, prev = totals(acts), totals(prev_acts)
    for k in sorted(set(cur) | set(prev)):
        c, p = cur.get(k, [0, 0, 0, 0]), prev.get(k, [0, 0, 0, 0])
        print(f"| {k} | {c[0]} · {p[0]} | {c[1]:.1f} · {p[1]:.1f} | {c[2]:.1f} · {p[2]:.1f} | {c[3]:.0f} · {p[3]:.0f} |")
    t, p = [sum(x[i] for x in cur.values()) for i in range(4)], [sum(x[i] for x in prev.values()) for i in range(4)]
    print(f"| **total** | {t[0]:.0f} · {p[0]:.0f} | {t[1]:.1f} · {p[1]:.1f} | {t[2]:.1f} · {p[2]:.1f} | {t[3]:.0f} · {p[3]:.0f} |\n")


def totals(acts):
    t = {}
    for r in acts:
        x = t.setdefault(r["type"], [0, 0.0, 0.0, 0.0])
        x[0] += 1
        x[1] += (num(r["distance_m"]) or 0) / 1000
        x[2] += (num(r["duration_min"]) or 0) / 60
        x[3] += num(r["training_load"]) or 0
    return t


def section_load(days):
    print("## 2. Carga y estado de entrenamiento (por día)\n")
    print("_Carga aguda/crónica y ACWR de Garmin; balance mensual = baja aeróbica / alta aeróbica / anaeróbica con su rango objetivo._\n")
    table(days, ["date", "ts_status", "load_acute", "load_chronic", "load_chronic_min", "load_chronic_max", "acwr",
                 "acwr_status", "load_aer_low", "load_aer_low_min", "load_aer_low_max", "load_aer_high",
                 "load_aer_high_min", "load_aer_high_max", "load_anaer", "load_anaer_min", "load_anaer_max",
                 "load_balance", "fitness_trend", "vo2max", "heat_accl_pct", "alt_accl_m"])


def scheduled(start, end):
    # La vista mensual de Garmin trae también días de los meses vecinos: una semana a caballo
    # entre dos meses sale en los dos ficheros. Se deduplica por id del calendario.
    items = {}
    for f in sorted((gd.RAW / "scheduled").glob("*.json")):
        for i in (json.loads(f.read_text(encoding="utf-8")) or {}).get("calendarItems") or []:
            items[i.get("id")] = i
    return [i for i in items.values() if i.get("itemType") == "workout" and start <= i.get("date", "") <= end]


def section_plan(start, end, acts):
    print("## 3. Planificado vs hecho\n")
    plan = scheduled(start, end)
    if not plan:
        print("_Nada programado en Garmin en el periodo._\n")
    used = set()
    out = []
    for p in sorted(plan, key=lambda i: i["date"]):
        match = next((a for a in acts if a["activity_id"] not in used and (
            (a.get("workout_id") and str(p.get("workoutId")) == a["workout_id"].split(".")[0])
            or (a["start_local"][:10] == p["date"] and a["name"] == p.get("title")))), None)
        if match:
            used.add(match["activity_id"])
        out.append({"date": p["date"], "planificado": p.get("title"), "deporte": p.get("sportTypeKey"),
                    "hecho": f"{match['name']} · {fmt(match['distance_m'])} m · {fmt(match['duration_min'])} min" if match else "✗ no hecho",
                    "fecha_real": match["start_local"][:10] if match else None})
    table(out, ["date", "planificado", "deporte", "hecho", "fecha_real"])
    extra = [a for a in acts if a["activity_id"] not in used]
    if extra:
        print("**Fuera de plan:** " + " · ".join(f"{a['start_local'][:10]} {a['name']} ({a['type']})" for a in extra) + "\n")


def section_activities(acts):
    print("## 4. Actividades\n")
    print("_feel: 0 muy débil · 25 débil · 50 normal · 75 fuerte · 100 muy fuerte (lo anota el atleta en el reloj). rpe: 1-10._\n")
    table(acts, ["start_local", "type", "name", "distance_m", "duration_min", "moving_min", "pace_100m", "pace_km",
                 "avg_hr", "max_hr", "recovery_hr", "training_load", "aerobic_te", "anaerobic_te", "te_label",
                 "feel", "rpe", "bb_change", "calories", "water_est_ml", "location"])
    print("**Tiempo en zonas de FC (min)**\n")
    table(acts, ["start_local", "name", "hrz1_min", "hrz2_min", "hrz3_min", "hrz4_min", "hrz5_min",
                 "pwz1_min", "pwz2_min", "pwz3_min", "pwz4_min", "pwz5_min"])
    groups = collections.defaultdict(list)
    for a in acts:
        groups[family(a["type"])].append(a)
    if groups.get("natación"):
        swims = groups["natación"]
        print("### Natación\n")
        table(swims, ["start_local", "type", "pool_length_m", "distance_m", "pace_100m", "active_lengths", "strokes",
                      "strokes_per_length", "dps_len_m", "dps_m", "stroke_dist_m", "swolf", "swim_cadence", "swim_cadence_max",
                      "fastest_100m", "fastest_400m", "fastest_750m", "fastest_1000m", "fastest_1500m",
                      "fastest_5000m", "temp_avg", "temp_min", "w_temp_c", "w_wind_kmh", "w_wind_dir", "w_desc", "gear"])
        print("_dps_len_m = largo / brazadas por largo (piscina, la fiable) · dps_m = distancia/brazadas de toda la sesión (la patada la infla) · stroke_dist_m = la de Garmin (aguas abiertas)._\n")
        lines = [ln for a in swims if (ln := swim_line(a))]
        if lines:
            print("**Brazada dentro de cada nado** (serie principal en piscina / vueltas en aguas abiertas: primer → último bloque)\n")
            print("\n".join(lines) + "\n")
    if groups.get("carrera") or groups.get("caminar/montaña"):
        print("### Carrera, caminar y montaña\n")
        table(groups.get("carrera", []) + groups.get("caminar/montaña", []),
              ["start_local", "type", "distance_m", "pace_km", "gap_speed_ms", "run_cadence", "stride_m", "gct_ms",
               "vert_osc_cm", "vert_ratio", "avg_power", "norm_power", "elev_gain", "elev_loss", "elev_max", "vo2max",
               "w_temp_c", "w_feels_c", "w_humidity", "w_wind_kmh", "w_wind_dir", "gear"])
    if groups.get("fuerza"):
        print("### Fuerza\n")
        table(groups["fuerza"], ["start_local", "name", "duration_min", "sets", "sets_total", "reps", "volume_kg", "avg_hr"])
        for a in groups["fuerza"]:
            strength_detail(a)
    if groups.get("otros"):
        print("### Otras actividades\n")
        table(groups["otros"], ["start_local", "type", "name", "duration_min", "avg_hr", "training_load",
                                "stress_avg", "resp_avg", "location"])
    noted = [a for a in acts if a.get("notes")]
    if noted:  # lo que el atleta escribe en la actividad (app o web): literal
        print("### Notas del atleta en las actividades\n")
        print("\n".join(f"- {a['start_local'][:10]} {a['name']}: «{a['notes']}»" for a in noted) + "\n")


def swim_line(a: dict) -> str | None:
    import analyze_swim as sw
    p = gd.ROOT / a["folder"] / "splits.json"
    if not p.exists():
        return None
    laps = sw._from_raw(gd.read_json(p), sw.stroke_plan(p.parent))
    pool = [l for l in laps if l.get("lengths")]
    if pool:  # piscina: solo largos de crol de la serie con más crol, en bloques de ~1/4
        free = lambda l: [x for x in l["lengths"] if x.get("stroke") == "FREESTYLE"]  # noqa: E731
        lap = max(pool, key=lambda l: len(free(l)))
        lengths = free(lap)
        if not lengths:
            return None
        dist = sum(x["distance_meters"] for x in lengths)
        size = max(100, round(dist / 4 / 50) * 50)
        blocks = [b for c in sw.blocks(lengths, size)  # sin brazadas o resto corto = no comparable
                  if (b := sw.summarize(c))["dps"] and b["dist"] >= size / 2]
        head = f"crol de la serie principal {dist:.0f} m en bloques de {size} m"
        suspects = sw.flag_split_lengths(lengths)
    else:  # aguas abiertas: cada vuelta con brazadas es un bloque
        raw = gd.read_json(p).get("lapDTOs") or []
        blocks = []
        for l in raw:
            d, t, s = l.get("distance") or 0, l.get("duration") or 0, l.get("totalNumberOfStrokes") or 0
            if d > 0 and s:
                blocks.append({"dps": d / s, "cadence": s / (t / 60) if t else 0, "hr": l.get("averageHR") or 0,
                               "pace_s": t / d * 100})
        head = f"{len(blocks)} vueltas"
        suspects = []
    line = f"- {a['start_local'][:16]} {a['type']} · {head}"
    if len(blocks) >= 2:
        f, l = blocks[0], blocks[-1]
        line += (f" · DPS {f['dps']:.2f}→{l['dps']:.2f} ({(l['dps'] - f['dps']) / f['dps'] * 100:+.0f}%)"
                 f" · ritmo {sw.fmt_pace(f['pace_s'])}→{sw.fmt_pace(l['pace_s'])}"
                 f" · cadencia {f['cadence']:.0f}→{l['cadence']:.0f} · FC {f['hr']:.0f}→{l['hr']:.0f}")
        if (l["dps"] - f["dps"]) / f["dps"] < -0.05 and abs(l["cadence"] - f["cadence"]) < 2:
            line += " · ⚠️ DPS cae con cadencia plana (brazos sin agarre)"
    if suspects:
        line += f" · ⚠️ {len(suspects)} largos partidos por el reloj (distancia inflada)"
    return line


def breaststroke(acts) -> list[str]:
    """Largos de braza según el estilo que cuenta (el del paso del entreno; sin entreno, el del reloj)."""
    import analyze_swim as sw
    out = []
    for a in acts:
        p = gd.ROOT / a["folder"] / "splits.json"
        if "swim" not in a["type"] or not p.exists():
            continue
        laps = sw._from_raw(gd.read_json(p), sw.stroke_plan(p.parent))
        n = sum(1 for lap in laps for x in lap.get("lengths") or [] if x["stroke"] == "BREASTSTROKE")
        n += sum(1 for lap in laps if lap["stroke"] == "BREASTSTROKE" and not lap.get("lengths"))
        if n:
            out.append(f"{a['start_local'][:10]} {a['name']} ({n})")
    return out


def strength_detail(a: dict) -> None:
    p = gd.ROOT / a["folder"] / "exercise_sets.json"
    sets = (gd.read_json(p) or {}).get("exerciseSets") if p.exists() else None
    if not sets:
        print(f"- {a['start_local'][:16]} {a['name']}: el reloj no guardó series.\n")
        return
    out = []
    for s in sets:
        ex = (s.get("exercises") or [{}])[0]
        out.append({"tipo": s.get("setType"), "categoría": ex.get("category"), "ejercicio": ex.get("name"),
                    "reps": s.get("repetitionCount"), "peso_bruto": s.get("weight"),
                    "seg": round(s["duration"]) if s.get("duration") else None})
    print(f"**{a['start_local'][:16]} {a['name']}** (peso tal cual lo da Garmin: verificar unidad en el primer entreno real)\n")
    table(out, ["tipo", "categoría", "ejercicio", "reps", "peso_bruto", "seg"])


def section_sleep(days):
    print("## 5. Sueño (⚠️ la duración del reloj está inflada 1–1,5 h: GARMIN_GOTCHAS)\n")
    table(days, ["date", "bed_local", "wake_local", "sleep_edit", "sleep_h_garmin", "sleep_deep_h", "sleep_light_h", "sleep_rem_h",
                 "sleep_awake_h", "sleep_awake_count", "sleep_score", "sleep_quality", "sleep_q_duration",
                 "sleep_q_stress", "sleep_q_deep", "sleep_q_rem", "sleep_q_restless", "sleep_stress_avg",
                 "sleep_hr_avg", "sleep_resp_avg", "sleep_hrv_avg", "sleep_restless_moments", "sleep_bb_change",
                 "sleep_need_min", "sleep_need_feedback", "nap_min", "spo2_sleep_avg", "sleep_skin_temp_dev"])
    print("**Mensajes de Garmin sobre el sueño**\n")
    table(days, ["date", "sleep_feedback", "sleep_insight", "sleep_insight_personal", "sleep_need_training",
                 "sleep_need_hrv_adj", "sleep_need_history_adj"])


def section_recovery(days):
    print("## 6. Recuperación: VFC (HRV), FC en reposo, body battery y readiness\n")
    table(days, ["date", "hrv_night", "hrv_night_high", "hrv_week", "hrv_status", "hrv_base_low", "hrv_base_high",
                 "rhr", "rhr_7d", "bb_wake", "bb_high", "bb_low", "bb_charged", "bb_drained", "readiness",
                 "readiness_level", "readiness_last", "recovery_h", "acute_load"])
    print("**Factores del readiness (% de contribución y valoración de Garmin)**\n")
    table(days, ["date", "rdy_sleep_pct", "rdy_sleep", "rdy_sleep_hist_pct", "rdy_sleep_hist", "rdy_recovery_pct",
                 "rdy_recovery", "rdy_hrv_pct", "rdy_hrv", "rdy_acwr_pct", "rdy_acwr", "rdy_stress_pct", "rdy_stress",
                 "readiness_feedback", "readiness_feedback_long"])
    print("**Body battery: qué cargó y qué gastó**\n")
    table(days, ["date", "bb_events", "bb_feedback", "bb_feedback_eod"])


def section_day(days):
    print("## 7. Día a día: movimiento y estrés\n")
    table(days, ["date", "steps", "step_goal", "distance_km", "kcal_total", "active_kcal", "im_moderate",
                 "im_vigorous", "im_week_total", "im_week_goal", "active_h", "highly_active_h", "sedentary_h",
                 "floors_up", "hr_min", "hr_max", "stress_avg", "stress_max", "stress_qualifier", "stress_rest_min",
                 "stress_low_min", "stress_med_min", "stress_high_min", "resp_waking", "spo2_latest", "spo2_low"])


def section_body(days):
    print("## 8. Cuerpo y hábitos\n")
    body = [r for r in days if any(r.get(c) for c in ("weight_kg", "bmi", "body_fat_pct", "bp_systolic"))]
    table(body, ["date", "weight_kg", "weight_delta_kg", "weight_source", "bmi", "body_fat_pct", "body_water_pct",
                 "muscle_kg", "bone_kg", "bp_systolic", "bp_diastolic"])
    if days:
        r = days[-1]
        print(f"- Edad fitness: {fmt(r.get('fitness_age'))} (antes {fmt(r.get('fitness_age_prev'))}, alcanzable "
              f"{fmt(r.get('fitness_age_achievable'))}, real {fmt(r.get('age'))}) · IMC {fmt(r.get('fa_bmi'))} "
              f"(objetivo {fmt(r.get('fa_bmi_target'))}) · días vigorosos/sem {fmt(r.get('fa_vigorous_days'))} "
              f"(objetivo {fmt(r.get('fa_vigorous_days_target'))}) · min vigorosos/sem {fmt(r.get('fa_vigorous_min'))}\n")
    habits = [r for r in days if r.get("lifestyle_yes") or r.get("lifestyle_no") or (num(r.get("water_ml")) or 0) > 0]
    if habits:
        print("**Hábitos e hidratación registrados en Garmin**\n")
        table(habits, ["date", "lifestyle_yes", "lifestyle_no", "water_ml", "water_goal_ml", "sweat_loss_ml"])


def section_profile(days):
    print("## 9. Perfil actual en Garmin (umbrales, zonas, predicciones)\n")
    prof = rows("profile.csv")
    if not prof:
        print("_Sin foto del perfil._\n")
        return
    p = prof[-1]
    print(f"_Foto del {p['date']}._\n")
    for k, v in p.items():
        if k != "date" and v not in (None, ""):
            print(f"- {k}: {v}")
    rhr = num(last(days, "rhr_7d"))
    used = [num(x.split("FC reposo ")[1].split(" ")[0]) for x in (p.get("hr_zones_default_meta"), p.get("hr_zones_swim_meta"))
            if x and "FC reposo " in x]
    if rhr and used and any(u and abs(u - rhr) >= 5 for u in used):
        print(f"- ⚠️ Las zonas usan FC en reposo {used[0]:.0f} y la real (7 días) es {rhr:.0f}: revisar zonas.")
    print()


def section_alerts(start, end, days, acts):
    print("## 10. Avisos automáticos\n")
    alerts = []
    n = (dt.date.fromisoformat(end) - dt.date.fromisoformat(start)).days + 1
    if len(days) < n:
        alerts.append(f"Faltan {n - len(days)} días de datos en el periodo (¿sync incompleto?).")
    checks = [
        ("Sin sueño registrado (detección fallida del reloj)", [r["date"] for r in days if not r.get("sleep_h_garmin")]),
        ("Sueño < 3 h: probable detección fallida, no usar en medias ni conclusiones",
         [f"{r['date']} ({r['sleep_h_garmin']} h)" for r in days if 0 < (num(r.get("sleep_h_garmin")) or 0) < 3]),
        ("VFC fuera de rango", [f"{r['date']} ({r['hrv_status']})" for r in days
                                if r.get("hrv_status") in ("LOW", "UNBALANCED", "POOR")]),
        ("ACWR alto (carga aguda muy por encima de la crónica)",
         [r["date"] for r in days if r.get("acwr_status") in ("HIGH", "VERY_HIGH")]),
        ("Readiness bajo al despertar", [r["date"] for r in days if r.get("readiness_level") in ("LOW", "POOR")]),
        ("≥60 min de estrés alto", [r["date"] for r in days if (num(r.get("stress_high_min")) or 0) >= 60]),
        ("Entrenos con carga sin sensación/RPE en el reloj (preguntar)",
         [f"{a['start_local'][:10]} {a['name']}" for a in acts
          if (num(a.get("training_load")) or 0) > 0 and not a.get("feel") and not a.get("rpe")]),
    ]
    checks.append(("Sesión de natación imposible (DPS > 3,2 o ritmo < 1:00/100 m): ¿la borra el atleta en Garmin?",
                   [f"{a['start_local'][:16]} {a['name']}" for a in acts if "swim" in a.get("type", "")
                    and impossible_session(num(a.get("distance_m")), num(a.get("moving_min")),
                                           num(a.get("dps_len_m")), "open_water" not in a["type"])]))
    checks.append(("🚫 Largos detectados como BRAZA (regla: nunca braza; ¿real o error del reloj?)", breaststroke(acts)))
    for label, items in checks:
        if items:
            alerts.append(f"{label}: {listing(items)}.")
    errs = gd.load_state().get("last_errors") or []
    if errs:
        alerts.append(f"La última sincronización tuvo {len(errs)} errores (ver athlete/data/state.json).")
    cov = gd.DATA / "COVERAGE.md"
    if cov.exists() and "✅" not in cov.read_text(encoding="utf-8"):
        alerts.append("Hay métricas de Garmin con datos que nadie lee: ver athlete/data/COVERAGE.md.")
    print("\n".join(f"- ⚠️ {a}" for a in alerts) if alerts else "- ✅ Nada que señalar.")
    print()


def report(start: str, end: str) -> None:
    s, e = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
    pe = s - dt.timedelta(days=1)
    ps, pe = (pe - (e - s)).isoformat(), pe.isoformat()  # periodo anterior de la misma longitud
    all_days, all_acts = rows("daily.csv"), rows("activities.csv")
    days, prev_days = within(all_days, "date", start, end), within(all_days, "date", ps, pe)
    acts, prev_acts = within(all_acts, "start_local", start, end), within(all_acts, "start_local", ps, pe)
    print(f"# Datos del periodo {start} → {end}\n")
    print(f"_Generado por `scripts/garmin_data.py report` · sincronización: {gd.load_state().get('last_run')} · "
          f"comparado con {ps} → {pe} · {len(days)} días · {len(acts)} actividades · columnas = `data/normalized/*.csv` "
          f"(definidas en `scripts/garmin_fields.py`)._\n")
    section_summary(days, prev_days, acts, prev_acts)
    section_load(days)
    section_plan(start, end, acts)
    section_activities(acts)
    section_sleep(days)
    section_recovery(days)
    section_day(days)
    section_body(days)
    section_profile(days)
    section_alerts(start, end, days, acts)


def selftest() -> None:
    assert family("open_water_swimming") == "natación" and family("paddelball") == "otros"
    assert fmt("12.0") == "12" and fmt("0.85") == "0.85" and fmt(None) == "-" and fmt("BALANCED") == "BALANCED"
    assert len(valid_sleep([{"sleep_h_garmin": "1.03"}, {"sleep_h_garmin": "7"}, {"sleep_h_garmin": ""}])) == 1
    assert mean([{"x": "1"}, {"x": ""}, {"x": "2"}], "x") == 1.5 and last([{"x": "a"}, {"x": ""}], "x") == "a"
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        table([{"a": "1", "b": ""}], ["a", "b"])
    assert "b" not in buf.getvalue().splitlines()[0], "las columnas vacías no se imprimen"
    print("selftest OK")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["selftest"]:
        selftest()
    else:
        sys.exit(__doc__)
