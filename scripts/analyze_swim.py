#!/usr/bin/env python3
"""Agrega los `lengths` de un nado de piscina en bloques: pace, HR, brazadas y DPS.

La metrica que importa es la DPS (distancia por brazada) y como deriva a lo largo
del nado. Si cae mientras la cadencia se mantiene, el atleta esta acelerando con
frecuencia de brazos en vez de con agarre.

Uso:
    python analyze_swim.py <fichero_splits.json> [--lap N] [--block 500]
    python analyze_swim.py --selftest

El fichero puede ser la salida cruda del MCP ({"result": "<json>"}) o el JSON de
splits directamente. Por defecto analiza el lap con mas lengths (el main set).
"""

import argparse
import json
import statistics
import sys


STROKES = {"freestyle", "backstroke", "breaststroke", "butterfly"}


def stroke_plan(folder):
    """Estilo planificado de cada vuelta (el paso del entreno, leído del FIT), o None si no hay entreno.

    El reloj adivina el estilo de cada largo y a veces falla: con palas o en drills apunta braza
    o mariposa (2-oct: 11 largos de crol con palas como braza). La app enseña el estilo del paso
    del entreno, que es lo que nadó el atleta: ese manda (3-oct). Sin entreno, manda el reloj.
    """
    import io
    import zipfile
    from pathlib import Path
    z = Path(folder) / "original.zip"
    if not z.exists():
        return None
    try:
        from fitparse import FitFile
        with zipfile.ZipFile(z) as zf:
            fit = FitFile(io.BytesIO(zf.read(next(n for n in zf.namelist() if n.lower().endswith(".fit")))))
            steps = {m.get_value("message_index"): m.get_value("target_stroke_type")
                     for m in fit.get_messages("workout_step")}
            laps = [steps.get(m.get_value("wkt_step_index")) for m in fit.get_messages("lap")]
    except Exception:  # FIT ilegible o sin fitparse: se queda lo del reloj
        return None
    return laps if steps else None


def effective_stroke(watch, planned):
    """Estilo que cuenta: el del paso del entreno si lo hay (y el reloj vio nado); si no, el del reloj."""
    return planned.upper() if watch and planned in STROKES else watch


def _from_raw(data, plan=None):
    """Formato bruto de Garmin (data/raw/.../splits.json) -> formato del MCP.

    `plan` = estilo planificado por vuelta (`stroke_plan`); solo se usa si cuadra vuelta a vuelta.
    """
    raw = data.get("lapDTOs", [])
    plan = plan if plan and len(plan) == len(raw) else [None] * len(raw)
    laps = []
    for lap, planned in zip(raw, plan):
        item = {"lap_number": lap.get("lapIndex"), "distance_meters": lap.get("distance"),
                "duration_seconds": lap.get("duration"), "max_speed_mps": lap.get("maxSpeed"),
                "stroke": effective_stroke(lap.get("swimStroke"), planned)}
        if lap.get("lengthDTOs"):
            item["lengths"] = [{"distance_meters": x.get("distance") or 0, "duration_seconds": x.get("duration") or 0,
                                "total_strokes": x.get("totalNumberOfStrokes") or 0, "avg_hr_bpm": x.get("averageHR"),
                                "avg_swolf": x.get("averageSWOLF"),
                                "stroke": effective_stroke(x.get("swimStroke"), planned),
                                "stroke_watch": x.get("swimStroke")}
                               for x in lap["lengthDTOs"]]
        laps.append(item)
    return laps


def load_laps(path):
    from pathlib import Path
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    # El MCP envuelve la respuesta en {"result": "<json como string>"}
    if isinstance(data, dict) and isinstance(data.get("result"), str):
        data = json.loads(data["result"])
    if isinstance(data, dict) and "lapDTOs" in data:
        return _from_raw(data, stroke_plan(Path(path).parent))
    return data["laps"] if isinstance(data, dict) else data


def pick_lap(laps, lap_number=None):
    if lap_number is not None:
        for lap in laps:
            if lap.get("lap_number") == lap_number:
                return lap
        sys.exit(f"No existe el lap {lap_number}")
    with_lengths = [l for l in laps if l.get("lengths")]
    if not with_lengths:
        sys.exit("Ningun lap tiene lengths (¿nado en aguas abiertas? usa los laps directamente)")
    return max(with_lengths, key=lambda l: len(l["lengths"]))


def flag_split_lengths(lengths):
    """El reloj parte un largo en dos de vez en cuando, inflando la distancia."""
    durations = [x["duration_seconds"] for x in lengths]
    if len(durations) < 3:
        return []
    median = statistics.median(durations)
    return [i for i, d in enumerate(durations) if d < median * 0.5]


MAX_DPS = 3.2      # m/brazada: el techo real del atleta ronda 2,6 (piscina, largo / brazadas por largo)
MIN_PACE_S = 60    # s/100 m: más rápido que 1:00/100 no es nado real


def impossible_session(distance_m, moving_min, dps, pool):
    """Sesión entera falsa (p. ej. modo piscina iniciado sin querer, 9-ago: 200 m a 0:48 con DPS 8,3)."""
    pace = moving_min * 60 / distance_m * 100 if distance_m and moving_min else None
    return bool((pool and dps and dps > MAX_DPS) or (pace and pace < MIN_PACE_S))


def blocks(lengths, block_m):
    """Agrupa lengths consecutivos hasta completar block_m metros."""
    out, current, acc = [], [], 0.0
    for length in lengths:
        current.append(length)
        acc += length["distance_meters"]
        if acc >= block_m:
            out.append(current)
            current, acc = [], 0.0
    if current:
        out.append(current)
    return out


def summarize(chunk):
    dist = sum(x["distance_meters"] for x in chunk)
    dur = sum(x["duration_seconds"] for x in chunk)
    strokes = sum(x["total_strokes"] for x in chunk)
    hrs = [x["avg_hr_bpm"] for x in chunk if x.get("avg_hr_bpm")]
    swolfs = [x["avg_swolf"] for x in chunk if x.get("avg_swolf")]
    return {
        "dist": dist,
        "pace_s": dur / dist * 100 if dist else 0,
        "hr": sum(hrs) / len(hrs) if hrs else 0,
        "strokes_per_length": strokes / len(chunk),
        "dps": dist / strokes if strokes else 0,
        "swolf": sum(swolfs) / len(swolfs) if swolfs else 0,
        "cadence": strokes / (dur / 60) if dur else 0,
    }


def fmt_pace(seconds):
    return f"{int(seconds // 60)}:{seconds % 60:04.1f}"


def report(lap, block_m):
    lengths = lap["lengths"]
    suspects = flag_split_lengths(lengths)
    rows = [summarize(c) for c in blocks(lengths, block_m)]

    print(f"Lap {lap.get('lap_number')} — {lap.get('distance_meters')}m "
          f"en {lap.get('duration_seconds', 0) / 60:.1f} min — {len(lengths)} lengths\n")
    print(f"{'Bloque':>7} | {'dist':>5} | {'pace/100':>8} | {'HR':>5} | "
          f"{'brz/largo':>9} | {'DPS':>5} | {'SWOLF':>5}")
    print("-" * 62)
    for i, r in enumerate(rows, 1):
        print(f"{i:>7} | {r['dist']:5.0f} | {fmt_pace(r['pace_s']):>8} | {r['hr']:5.1f} | "
              f"{r['strokes_per_length']:9.1f} | {r['dps']:5.2f} | {r['swolf']:5.1f}")

    if len(rows) >= 2:
        first, last = rows[0], rows[-1]
        drop = (last["dps"] - first["dps"]) / first["dps"] * 100
        print(f"\nDPS {first['dps']:.2f} -> {last['dps']:.2f} m ({drop:+.1f}%)  |  "
              f"cadencia {first['cadence']:.1f} -> {last['cadence']:.1f} brz/min  |  "
              f"HR {first['hr']:.0f} -> {last['hr']:.0f}")
        if drop < -5 and abs(last["cadence"] - first["cadence"]) < 2:
            print(">> Cadencia plana con DPS cayendo: acelera metiendo brazos, no agarrando agua.")

    if suspects:
        # Cada trozo corto es la mitad de un largo que el reloj conto como dos:
        # sobra un length entero de distancia por cada uno.
        inflado = len(suspects) * lengths[0]["distance_meters"]
        print(f"\n!! Lengths sospechosos de estar partidos por el reloj (indices {suspects}). "
              f"Inflan la distancia: el total real es ~{lap['distance_meters'] - inflado:.0f}m.")


def selftest():
    # 10 largos: los 5 primeros con brazada larga, los 5 ultimos acortada.
    def length(strokes, dur):
        return {"distance_meters": 50.0, "duration_seconds": dur, "total_strokes": strokes,
                "avg_hr_bpm": 150.0, "avg_swolf": 80.0}

    lengths = [length(20, 60.0)] * 5 + [length(25, 60.0)] * 5
    chunks = blocks(lengths, 250)
    assert len(chunks) == 2, chunks
    a, b = summarize(chunks[0]), summarize(chunks[1])
    assert a["dps"] == 2.5, a["dps"]                    # 50m / 20 brazadas
    assert b["dps"] == 2.0, b["dps"]                    # 50m / 25 brazadas
    assert a["pace_s"] == 120.0, a["pace_s"]            # 60s por 50m -> 2:00/100m
    assert a["strokes_per_length"] == 20.0

    # Un largo partido por el reloj se detecta como sospechoso.
    partido = lengths + [length(6, 15.0)]
    assert flag_split_lengths(partido) == [10], flag_split_lengths(partido)
    assert flag_split_lengths(lengths) == []

    # Sesiones imposibles: la del 9-ago (200 m, 1,6 min, DPS 8,33) sí; un nado normal no.
    assert impossible_session(200, 1.6, 8.33, True)
    assert not impossible_session(2600, 55, 2.33, True)
    assert not impossible_session(4375, 81, None, False)

    # Estilo: manda el paso del entreno (2-oct: crol con palas que el reloj vio como braza).
    raw = {"lapDTOs": [
        {"swimStroke": "BREASTSTROKE", "lengthDTOs": [{"swimStroke": "BREASTSTROKE"}, {"swimStroke": None}]},
        {"swimStroke": "BREASTSTROKE"},  # sin entreno en esa vuelta (o aguas abiertas): manda el reloj
    ]}
    laps = _from_raw(raw, ["freestyle", None])
    assert [x["stroke"] for x in laps[0]["lengths"]] == ["FREESTYLE", None], laps
    assert laps[0]["lengths"][0]["stroke_watch"] == "BREASTSTROKE"
    assert laps[1]["stroke"] == "BREASTSTROKE"
    assert _from_raw(raw, ["freestyle"])[0]["stroke"] == "BREASTSTROKE"  # el plan no cuadra: no se usa

    print("selftest OK")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("path", nargs="?", help="fichero JSON de splits")
    parser.add_argument("--lap", type=int, help="numero de lap (por defecto: el del main set)")
    parser.add_argument("--block", type=float, default=500, help="metros por bloque (def. 500)")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()

    if args.selftest:
        selftest()
        return
    if not args.path:
        parser.error("hace falta un fichero (o --selftest)")

    report(pick_lap(load_laps(args.path), args.lap), args.block)


if __name__ == "__main__":
    main()
