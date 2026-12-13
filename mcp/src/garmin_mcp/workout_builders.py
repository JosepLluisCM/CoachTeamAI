"""
High-level workout builders for Garmin Connect MCP Server.

These tools construct the internal Garmin Connect JSON internally and delegate
to the existing upload_workout / schedule_workout endpoints.
"""
import difflib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

# The garmin_client will be set by the main file
garmin_client = None


def configure(client):
    """Configure the module with the Garmin client instance"""
    global garmin_client
    garmin_client = client


# =============================================================================
# JSON BUILDERS
# =============================================================================

HR_ZONE_MAP = {
    "Z1": 1,
    "Z2": 2,
    "Z3": 3,
    "Z4": 4,
    "Z5": 5,
}


def _zone_number(zone: str) -> int:
    """Resolve a human-friendly zone string like 'Z3' to Garmin's zoneNumber."""
    zone_upper = zone.strip().upper()
    if zone_upper in HR_ZONE_MAP:
        return HR_ZONE_MAP[zone_upper]
    # Fallback: if user passed a digit directly
    try:
        z = int(zone_upper)
        if 1 <= z <= 5:
            return z
    except ValueError:
        pass
    raise ValueError(f"Invalid hr_zone '{zone}'. Use Z1-Z5 or 1-5.")


# =============================================================================
# SWIM MAPPINGS (reverse-engineered against a live Garmin account, 25m pool)
# The displayed value keys off the numeric ID; the string key is cosmetic.
# =============================================================================

SWIM_STROKE_TYPES = {
    "choice": 1,  # Garmin key: any_stroke
    "backstroke": 2,
    "breaststroke": 3,
    "drill": 4,
    "butterfly": 5,  # Garmin key: fly
    "freestyle": 6,  # Garmin key: free
    "im": 7,  # Garmin key: individual_medley
    "mixed": 8,
    "im_by_round": 9,  # Garmin key: individual_medley_by_round
    "reverse_im_by_round": 10,  # Garmin key: reverse_individual_medley_by_round
}

# All IDs confirmed live (Garmin keys the display off the numeric ID; the
# string key is cosmetic and gets normalized to fins/kickboard/snorkel on read).
SWIM_EQUIPMENT = {
    "none": 0,
    "swim_fins": 1,
    "swim_kickboard": 2,
    "swim_paddles": 3,
    "swim_pull_buoy": 4,
    "swim_snorkel": 5,
}

# Drill subtype (independent of stroke; 0/none = regular swim).
SWIM_DRILL_TYPES = {
    "none": 0,
    "kick": 1,
    "pull": 2,
    "drill": 3,
}

# Effort levels (secondaryTargetType swim.instruction, id 18). Codes 2 and 8
# are skipped by Garmin's own dropdown.
SWIM_EFFORT = {
    "recovery": 1,
    "easy": 3,
    "moderate": 4,
    "hard": 5,
    "very_hard": 6,
    "all_out": 7,
    "ascending": 9,
    "descending": 10,
}

SWIM_STEP_TYPES = {
    "warmup": (1, "warmup"),
    "cooldown": (2, "cooldown"),
    "interval": (3, "interval"),   # App label: "Swim" — complementary/drill steps
    # "recovery" (4) is NOT allowed for swimming: the watch records no distance
    # in it (counts it as rest). Swim with interval/main; rest with rest.
    "rest": (5, "rest"),
    "main": (8, "main"),           # App label: "Main" — core set intervals
}


def _mmss_to_seconds(value: Any) -> float:
    """Parse "mm:ss" / "m:ss" (e.g. "1:30") or a plain number of seconds."""
    if isinstance(value, str) and ":" in value:
        mins, _, secs = value.strip().partition(":")
        return int(mins) * 60 + float(secs)
    return float(value)


def _pace_to_mps(value: Any) -> float:
    """Convert a pace per 100m to meters/second.

    Accepts "mm:ss" / "m:ss" strings (e.g. "1:30"), or a number of seconds
    per 100m (e.g. 90). m/s = 100 / seconds_per_100m.
    """
    seconds = _mmss_to_seconds(value)
    if seconds <= 0:
        raise ValueError(f"Invalid pace '{value}': must be positive")
    return 100.0 / seconds


def _resolve_pace_mps(cfg: dict) -> float | None:
    """Resolve a step's exact target pace to m/s.

    pace_per_100m ("mm:ss"/seconds) or pace_mps (m/s). Garmin's swim editor only
    supports a single exact pace (no band), so only a single value is accepted.
    """
    if cfg.get("pace_per_100m") is not None:
        return _pace_to_mps(cfg["pace_per_100m"])
    if cfg.get("pace_mps") is not None:
        return float(cfg["pace_mps"])
    return None


def _swim_target(cfg: dict) -> dict:
    """Build the target-related keys for a swim step.

    Swim intensity targets all live in the SECONDARY slot:
    - effort -> swim.instruction (id 18)
    - css_offset -> swim.css.offset (id 17), seconds relative to CSS
    - pace (single or band) -> pace.zone (id 6), m/s
    The primary targetType is OMITTED (an explicit None crashes the HR-zone fixer).
    hr_zone still sets a primary heart.rate.zone target, but Garmin IGNORES HR for
    swimming — kept only for compatibility.
    """
    # GUARD: at most one intensity target per step. Setting several silently
    # dropped all but one (effort would shadow a pace), so reject it loudly.
    _intensity_keys = [
        k
        for k in ("hr_zone", "effort", "css_offset", "pace_per_100m", "pace_mps")
        if cfg.get(k) is not None
    ]
    if len(_intensity_keys) > 1:
        raise ValueError(
            f"Set at most one intensity target per step; got {_intensity_keys}. "
            "If you want a pace shown, put the effort word in the note instead."
        )

    keys: dict = {}
    hr_zone = cfg.get("hr_zone")
    if hr_zone is not None:
        keys["targetType"] = {
            "workoutTargetTypeId": 4,
            "workoutTargetTypeKey": "heart.rate.zone",
        }
        keys["zoneNumber"] = _zone_number(str(hr_zone))
        return keys

    effort = cfg.get("effort")
    css_offset = cfg.get("css_offset")
    pace = _resolve_pace_mps(cfg)

    if effort is not None:
        if effort not in SWIM_EFFORT:
            raise ValueError(
                f"Invalid effort '{effort}'. Use one of: {', '.join(SWIM_EFFORT)}"
            )
        keys["secondaryTargetType"] = {
            "workoutTargetTypeId": 18,
            "workoutTargetTypeKey": "swim.instruction",
        }
        keys["secondaryTargetValueOne"] = float(SWIM_EFFORT[effort])
    elif css_offset is not None:
        keys["secondaryTargetType"] = {
            "workoutTargetTypeId": 17,
            "workoutTargetTypeKey": "swim.css.offset",
        }
        keys["secondaryTargetValueOne"] = float(css_offset)
    elif pace is not None:
        keys["secondaryTargetType"] = {
            "workoutTargetTypeId": 6,
            "workoutTargetTypeKey": "pace.zone",
        }
        keys["secondaryTargetValueOne"] = pace
        keys["secondaryTargetValueUnit"] = {
            "unitId": 1,
            "unitKey": "meter",
            "factor": 100.0,
        }
    return keys


def _swim_end_condition(cfg: dict, kind: str, distance_multiple: int = 25) -> tuple[dict, float]:
    """Resolve a step's end condition to (endCondition dict, endConditionValue)."""
    if cfg.get("lap_button"):
        # GUARD: rests must be time-based. Lap-button rests are never allowed
        # (the athlete uses fixed countdown / send-off, not a button press).
        if kind == "rest":
            raise ValueError(
                "rest steps must be time-based (rest_seconds or send_off_seconds); "
                "lap-button rests are not allowed."
            )
        return {"conditionTypeId": 1, "conditionTypeKey": "lap.button"}, 0.0
    if kind == "rest":
        if cfg.get("send_off_seconds") is not None:
            return (
                {"conditionTypeId": 9, "conditionTypeKey": "fixed.repetition"},
                float(cfg["send_off_seconds"]),
            )
        if cfg.get("rest_seconds") is not None:
            return (
                {"conditionTypeId": 8, "conditionTypeKey": "fixed.rest"},
                float(cfg["rest_seconds"]),
            )
        raise ValueError(
            "rest step needs one of: rest_seconds, send_off_seconds, lap_button"
        )
    # swim block: distance, time, or lap button.
    if cfg.get("distance_m") is not None:
        dist = float(cfg["distance_m"])
        # GUARD: distances must be positive multiples of the athlete's multiple
        # (athlete.toml -> swim.distance_multiple; default 25 = whole lengths. 50 if the
        # swimmer can only stop at ONE wall, so every rep ends back at the start).
        if dist <= 0 or dist % distance_multiple != 0:
            raise ValueError(
                f"distance_m must be a positive multiple of {distance_multiple} (got {dist}). "
                "See athlete.toml -> swim.distance_multiple."
            )
        return (
            {"conditionTypeId": 3, "conditionTypeKey": "distance"},
            dist,
        )
    if cfg.get("duration") is not None:
        return (
            {"conditionTypeId": 2, "conditionTypeKey": "time"},
            _mmss_to_seconds(cfg["duration"]),
        )
    raise ValueError(
        f"swim '{kind}' step needs one of: distance_m, duration, lap_button"
    )


def _auto_swim_description(cfg: dict, kind: str) -> str | None:
    """Generate a watch-facing description when the caller omitted one."""
    if kind == "rest":
        if cfg.get("send_off_seconds") is not None:
            s = int(cfg["send_off_seconds"])
            return f"On {s // 60}:{s % 60:02d}"
        if cfg.get("rest_seconds") is not None:
            return f"Rest {int(cfg['rest_seconds'])}s"
        return None
    stroke = cfg.get("stroke", "freestyle")
    parts = []
    if cfg.get("distance_m") is not None:
        parts.append(f"{int(cfg['distance_m'])}m")
    elif cfg.get("duration") is not None:
        secs = int(_mmss_to_seconds(cfg["duration"]))
        parts.append(f"{secs // 60}:{secs % 60:02d}")
    parts.append(stroke)
    equip = cfg.get("equipment", "none")
    if equip and equip != "none":
        parts.append(f"w/ {equip.replace('swim_', '').replace('_', ' ')}")
    return " ".join(parts) if parts else None


def _build_swim_step(cfg: dict, step_order: int, distance_multiple: int = 25) -> dict:
    """Build a single executable swim step (or rest step) DTO."""
    kind = cfg.get("kind", "interval")
    # GUARD: a swim "recovery" step records no distance (the watch treats it as rest).
    if kind == "recovery":
        raise ValueError(
            "'recovery' steps are not allowed in swim workouts: the watch records no "
            "distance in them. Use 'interval' or 'main' to swim, 'rest' to rest."
        )
    if kind not in SWIM_STEP_TYPES:
        raise ValueError(
            f"Invalid swim step kind '{kind}'. "
            f"Use one of: {', '.join(SWIM_STEP_TYPES)}"
        )
    step_type_id, step_type_key = SWIM_STEP_TYPES[kind]
    end_condition, end_value = _swim_end_condition(cfg, kind, distance_multiple)

    step: dict = {
        "type": "ExecutableStepDTO",
        "stepOrder": step_order,
        "stepType": {"stepTypeId": step_type_id, "stepTypeKey": step_type_key},
        "endCondition": end_condition,
        "endConditionValue": end_value,
    }

    description = cfg.get("description") or _auto_swim_description(cfg, kind)
    if description:
        step["description"] = description

    # Targets (HR zone or secondary pace); omitted entirely when not set.
    step.update(_swim_target(cfg))

    # Stroke + equipment apply to swim blocks, not rest steps.
    if kind != "rest":
        stroke_key = cfg.get("stroke", "freestyle")
        if stroke_key not in SWIM_STROKE_TYPES:
            raise ValueError(
                f"Invalid stroke '{stroke_key}'. "
                f"Use one of: {', '.join(SWIM_STROKE_TYPES)}"
            )
        step["strokeType"] = {
            "strokeTypeId": SWIM_STROKE_TYPES[stroke_key],
            "strokeTypeKey": stroke_key,
            "displayOrder": 0,
        }
        # Drill subtype is orthogonal to stroke: the app keeps the real stroke
        # (e.g. freestyle) and marks kick/pull/drill via drillType only.
        # "none" (or omitted) = a regular swim, no drillType set.
        drill_key = cfg.get("drill_type")
        if drill_key is not None and drill_key != "none":
            if drill_key not in SWIM_DRILL_TYPES:
                raise ValueError(
                    f"Invalid drill_type '{drill_key}'. "
                    f"Use one of: {', '.join(SWIM_DRILL_TYPES)}"
                )
            # GUARD: a drill/kick/pull step must carry an explicit note with the
            # objective + what to focus on (auto descriptions don't count).
            if not (cfg.get("description") and str(cfg["description"]).strip()):
                raise ValueError(
                    f"A '{drill_key}' step needs an explicit description "
                    "(name + objetivo + en qué fijarse)."
                )
            drill_id = SWIM_DRILL_TYPES[drill_key]
            step["drillType"] = {
                "drillTypeId": drill_id,
                "drillTypeKey": drill_key,
                "displayOrder": drill_id,
            }
        equip_key = cfg.get("equipment", "none")
        if equip_key not in SWIM_EQUIPMENT:
            raise ValueError(
                f"Invalid equipment '{equip_key}'. "
                f"Use one of: {', '.join(SWIM_EQUIPMENT)}"
            )
        step["equipmentType"] = {
            "equipmentTypeId": SWIM_EQUIPMENT[equip_key],
            "equipmentTypeKey": equip_key,
            "displayOrder": 0,
        }

    return step


def _build_swim_steps(steps: List[Dict[str, Any]], distance_multiple: int = 25) -> List[dict]:
    """Recursively build a list of swim step / repeat-group DTOs.

    stepOrder restarts at 1 within each level (nested steps included), matching
    the known-good walk/run builder which Garmin accepts.
    """
    built: List[dict] = []
    for i, cfg in enumerate(steps, start=1):
        if cfg.get("kind") == "repeat":
            iterations = int(cfg.get("iterations", 1))
            group = {
                "type": "RepeatGroupDTO",
                "stepOrder": i,
                "stepType": {"stepTypeId": 6, "stepTypeKey": "repeat"},
                "numberOfIterations": iterations,
                "smartRepeat": False,
                "endCondition": {
                    "conditionTypeId": 7,
                    "conditionTypeKey": "iterations",
                },
                "endConditionValue": float(iterations),
                "workoutSteps": _build_swim_steps(cfg.get("steps", []), distance_multiple),
            }
            # GUARD (athlete, 2026-09-28): a repeat ending in a rest ALWAYS skips
            # its last rest — the rest after the set goes outside it. Without this,
            # the watch shows two rests in a row (happened on 2026_Week39_Day1_swim).
            inner = cfg.get("steps", [])
            if cfg.get("skip_last_rest") or (inner and inner[-1].get("kind") == "rest"):
                group["skipLastRestStep"] = True
            built.append(group)
        else:
            built.append(_build_swim_step(cfg, i, distance_multiple))
    return built


def build_swim_json(
    name: str,
    steps: List[Dict[str, Any]],
    pool_length_m: float = 25.0,
    description: Optional[str] = None,
    distance_multiple: int = 25,
) -> dict:
    """Build the Garmin Connect JSON for a swimming workout.

    See create_swim_workout for the structure of `steps`.
    """
    # GUARD: every session must carry a general note (the session-level objective).
    if not (description and str(description).strip()):
        raise ValueError(
            "A workout-level description (session note) is required — "
            "one line summarizing the objective of the session."
        )
    workout: dict = {
        "workoutName": name,
        "sportType": {"sportTypeId": 4, "sportTypeKey": "swimming"},
        "poolLength": float(pool_length_m),
        "poolLengthUnit": {"unitId": 1, "unitKey": "meter", "factor": 100.0},
        "workoutSegments": [
            {
                "segmentOrder": 1,
                "sportType": {"sportTypeId": 4, "sportTypeKey": "swimming"},
                "workoutSteps": _build_swim_steps(steps, distance_multiple),
            }
        ],
    }
    if description:
        workout["description"] = description
    return workout

def _hr_target(
    hr_zone: str,
    hr_min: Optional[int],
    hr_max: Optional[int],
) -> tuple:
    """Resolve HR target fields and a short description suffix.

    Returns (target_extra_fields, description_suffix). If hr_min/hr_max are
    both given, builds a custom bpm-range target (targetValueOne/targetValueTwo)
    instead of a named Garmin zone. A custom range and a named zone are mutually
    exclusive -- if a range is given, hr_zone is ignored.
    """
    if hr_min is not None or hr_max is not None:
        if hr_min is None or hr_max is None:
            raise ValueError("hr_min and hr_max must both be provided together.")
        if hr_min >= hr_max:
            raise ValueError(f"hr_min ({hr_min}) must be less than hr_max ({hr_max}).")
        return (
            {"targetValueOne": float(hr_min), "targetValueTwo": float(hr_max)},
            f"{hr_min}-{hr_max}bpm",
        )
    zone = _zone_number(hr_zone)
    return ({"zoneNumber": zone}, f"Z{zone}")


def build_run_json(
    name: str,
    run_seconds: int,
    warmup_min: int,
    cooldown_min: int,
    hr_zone: str = "Z3",
    hr_min: Optional[int] = None,
    hr_max: Optional[int] = None,
) -> dict:
    """Build the Garmin Connect JSON for a continuous run workout.

    Targets a named heart-rate zone (hr_zone) by default. Pass hr_min and
    hr_max together to target an exact custom bpm range instead (e.g. a
    136-148 bpm range that doesn't line up with any single Garmin zone).
    """
    hr_target_fields, hr_desc = _hr_target(hr_zone, hr_min, hr_max)
    run_display = (
        f"{run_seconds // 60}m" if run_seconds % 60 == 0 else f"{run_seconds}s"
    )
    return {
        "workoutName": name,
        "description": (
            f"{warmup_min}m warmup + {run_display} run {hr_desc} + {cooldown_min}m cooldown"
        ),
        "sportType": {"sportTypeId": 1, "sportTypeKey": "running"},
        "workoutSegments": [{
            "segmentOrder": 1,
            "sportType": {"sportTypeId": 1, "sportTypeKey": "running"},
            "workoutSteps": [
                {
                    "type": "ExecutableStepDTO",
                    "stepOrder": 1,
                    "stepType": {"stepTypeId": 1, "stepTypeKey": "warmup"},
                    "description": f"Warmup {warmup_min} min",
                    "endCondition": {"conditionTypeId": 2, "conditionTypeKey": "time"},
                    "endConditionValue": float(warmup_min * 60),
                    "targetType": {"workoutTargetTypeId": 1, "workoutTargetTypeKey": "no.target"},
                },
                {
                    "type": "ExecutableStepDTO",
                    "stepOrder": 2,
                    "stepType": {"stepTypeId": 3, "stepTypeKey": "interval"},
                    "description": f"Run {run_seconds}s {hr_desc}",
                    "endCondition": {"conditionTypeId": 2, "conditionTypeKey": "time"},
                    "endConditionValue": float(run_seconds),
                    "targetType": {"workoutTargetTypeId": 4, "workoutTargetTypeKey": "heart.rate.zone"},
                    **hr_target_fields,
                },
                {
                    "type": "ExecutableStepDTO",
                    "stepOrder": 3,
                    "stepType": {"stepTypeId": 2, "stepTypeKey": "cooldown"},
                    "description": f"Cooldown {cooldown_min} min",
                    "endCondition": {"conditionTypeId": 2, "conditionTypeKey": "time"},
                    "endConditionValue": float(cooldown_min * 60),
                    "targetType": {"workoutTargetTypeId": 1, "workoutTargetTypeKey": "no.target"},
                },
            ],
        }],
    }


def build_walk_run_json(
    name: str,
    run_seconds: int,
    walk_seconds: int,
    repeats: int,
    warmup_min: int,
    cooldown_min: int,
    hr_zone: str = "Z3",
) -> dict:
    """Build the Garmin Connect JSON for a walk/run interval workout.

    Parameters match create_walk_run_workout exactly.
    """
    zone = _zone_number(hr_zone)
    return {
        "workoutName": name,
        "description": (
            f"{warmup_min}m warmup + {repeats}x({run_seconds}s run / {walk_seconds}s walk) Z{zone} + "
            f"{cooldown_min}m cooldown"
        ),
        "sportType": {"sportTypeId": 1, "sportTypeKey": "running"},
        "workoutSegments": [{
            "segmentOrder": 1,
            "sportType": {"sportTypeId": 1, "sportTypeKey": "running"},
            "workoutSteps": [
                {
                    "type": "ExecutableStepDTO",
                    "stepOrder": 1,
                    "stepType": {"stepTypeId": 1, "stepTypeKey": "warmup"},
                    "description": f"Warmup {warmup_min} min",
                    "endCondition": {"conditionTypeId": 2, "conditionTypeKey": "time"},
                    "endConditionValue": float(warmup_min * 60),
                    "targetType": {"workoutTargetTypeId": 1, "workoutTargetTypeKey": "no.target"},
                },
                {
                    "type": "RepeatGroupDTO",
                    "stepOrder": 2,
                    "numberOfIterations": repeats,
                    "workoutSteps": [
                        {
                            "type": "ExecutableStepDTO",
                            "stepOrder": 1,
                            "stepType": {"stepTypeId": 3, "stepTypeKey": "interval"},
                            "description": f"Run {run_seconds}s Z{zone}",
                            "endCondition": {"conditionTypeId": 2, "conditionTypeKey": "time"},
                            "endConditionValue": float(run_seconds),
                            "targetType": {"workoutTargetTypeId": 4, "workoutTargetTypeKey": "heart.rate.zone"},
                            "zoneNumber": zone,
                        },
                        {
                            "type": "ExecutableStepDTO",
                            "stepOrder": 2,
                            "stepType": {"stepTypeId": 4, "stepTypeKey": "recovery"},
                            "description": f"Walk {walk_seconds}s Z{zone}",
                            "endCondition": {"conditionTypeId": 2, "conditionTypeKey": "time"},
                            "endConditionValue": float(walk_seconds),
                            "targetType": {"workoutTargetTypeId": 4, "workoutTargetTypeKey": "heart.rate.zone"},
                            "zoneNumber": zone,
                        },
                    ],
                },
                {
                    "type": "ExecutableStepDTO",
                    "stepOrder": 3,
                    "stepType": {"stepTypeId": 2, "stepTypeKey": "cooldown"},
                    "description": f"Cooldown {cooldown_min} min",
                    "endCondition": {"conditionTypeId": 2, "conditionTypeKey": "time"},
                    "endConditionValue": float(cooldown_min * 60),
                    "targetType": {"workoutTargetTypeId": 1, "workoutTargetTypeKey": "no.target"},
                },
            ],
        }],
    }


def build_z2_walk_json(
    name: str,
    duration_min: int,
    hr_min: int,
    hr_max: int,
) -> dict:
    """Build the Garmin Connect JSON for a steady Z2 walking workout with absolute HR range."""
    return {
        "workoutName": name,
        "description": f"Walk {duration_min} min at Z2 ({hr_min}-{hr_max} bpm)",
        "sportType": {"sportTypeId": 12, "sportTypeKey": "walking"},
        "workoutSegments": [{
            "segmentOrder": 1,
            "sportType": {"sportTypeId": 12, "sportTypeKey": "walking"},
            "workoutSteps": [
                {
                    "type": "ExecutableStepDTO",
                    "stepOrder": 1,
                    "stepType": {"stepTypeId": 1, "stepTypeKey": "warmup"},
                    "description": "Warmup 5 min",
                    "endCondition": {"conditionTypeId": 2, "conditionTypeKey": "time"},
                    "endConditionValue": 300.0,
                    "targetType": {"workoutTargetTypeId": 1, "workoutTargetTypeKey": "no.target"},
                },
                {
                    "type": "ExecutableStepDTO",
                    "stepOrder": 2,
                    "stepType": {"stepTypeId": 3, "stepTypeKey": "interval"},
                    "description": f"Walk {duration_min} min Z2",
                    "endCondition": {"conditionTypeId": 2, "conditionTypeKey": "time"},
                    "endConditionValue": float(duration_min * 60),
                    "targetType": {"workoutTargetTypeId": 4, "workoutTargetTypeKey": "heart.rate.zone"},
                    "zoneNumber": 2,
                },
                {
                    "type": "ExecutableStepDTO",
                    "stepOrder": 3,
                    "stepType": {"stepTypeId": 2, "stepTypeKey": "cooldown"},
                    "description": "Cooldown 5 min",
                    "endCondition": {"conditionTypeId": 2, "conditionTypeKey": "time"},
                    "endConditionValue": 300.0,
                    "targetType": {"workoutTargetTypeId": 1, "workoutTargetTypeKey": "no.target"},
                },
            ],
        }],
    }


# =============================================================================
# STRENGTH (reverse-engineered 2026-09-17 against the live app)
# Garmin only keeps exerciseName when it is a key of its own catalog, and the app
# only shows a name when the step has a valid category. So both are validated
# against the official catalog (data/garmin_exercises.json, downloaded from
# https://connect.garmin.com/web-data/exercises/Exercises.json); the athlete's own
# name for the exercise goes into the step description (shown on the watch).
# =============================================================================

_EXERCISE_CATALOG: Optional[Dict[str, set]] = None


def _exercise_catalog() -> Dict[str, set]:
    global _EXERCISE_CATALOG
    if _EXERCISE_CATALOG is None:
        path = Path(__file__).resolve().parent / "data" / "garmin_exercises.json"
        cats = json.loads(path.read_text(encoding="utf-8"))["categories"]
        _EXERCISE_CATALOG = {c: set(v.get("exercises", {})) for c, v in cats.items()}
    return _EXERCISE_CATALOG


def _suggest(value: str, options) -> str:
    close = difflib.get_close_matches(value, list(options), n=5, cutoff=0.5)
    return f" ¿Quizá: {', '.join(close)}?" if close else ""


def _strength_ids(ex: Dict[str, Any]) -> tuple:
    """Validate and return (category, exercise_key or None) for one exercise."""
    catalog = _exercise_catalog()
    label = ex.get("name") or ex.get("exercise") or "?"
    category = ex.get("category")
    # GUARD: every exercise needs a valid Garmin category, or the app shows no name.
    if not isinstance(category, str) or not category.strip():
        raise ValueError(
            f"Exercise {label!r} needs a Garmin 'category' (see system/coaches/gym/EXERCISES.md); "
            "without it the watch shows no exercise name."
        )
    category = category.strip().upper()
    if category not in catalog:
        raise ValueError(f"Unknown Garmin category {category!r} for {label!r}.{_suggest(category, catalog)}")
    exercise = ex.get("exercise")
    if exercise is None and isinstance(ex.get("name"), str) and ex["name"].strip().upper() in catalog[category]:
        exercise = ex["name"]  # backward compatible: name already is a Garmin key
    if exercise is not None:
        exercise = str(exercise).strip().upper()
        # GUARD: an exercise key outside the category is silently dropped by Garmin.
        if exercise not in catalog[category]:
            raise ValueError(
                f"Exercise {exercise!r} is not in Garmin category {category}."
                f"{_suggest(exercise, catalog[category])}"
            )
    return category, exercise


def _time_step(kind: str, seconds: int, description: Optional[str]) -> dict:
    # Rests are stepType 5 "rest": with 4 "recovery" the app shows them without the
    # "Rest" label (found in the 2026-09-17 live test).
    type_id = {"warmup": 1, "cooldown": 2, "rest": 5}[kind]
    step = {
        "type": "ExecutableStepDTO",
        "stepType": {"stepTypeId": type_id, "stepTypeKey": kind},
        "endCondition": {"conditionTypeId": 2, "conditionTypeKey": "time"},
        "endConditionValue": float(seconds),
        "targetType": {"workoutTargetTypeId": 1, "workoutTargetTypeKey": "no.target"},
    }
    if description:
        step["description"] = description
    return step


def build_strength_json(
    name: str,
    exercises: List[Dict[str, Any]],
) -> dict:
    """Build the Garmin Connect JSON for a strength workout.

    Each item of `exercises` is either:
    - an exercise: {"category": "PULL_UP" (required), "exercise": "CHIN_UP" (optional
      Garmin key within the category), "name": "Dominadas supinas" (athlete label,
      goes to the description), "sets": 3, "reps": 8 | "seconds": 30,
      "rest_seconds": 60, "weight_kg": 12.5 (optional), "note": "..." (optional)}
    - a timed block: {"kind": "warmup" | "cooldown", "seconds": 300, "exercise": "ARM_CIRCLES"
      (required; category defaults to "WARM_UP"), "note": "...", "rest_seconds": 120 (optional
      rest step after the block)}

    When "sets" > 1 the exercise is a RepeatGroupDTO iterated that many times
    (work + rest per set), so Garmin shows the real set count.
    """
    steps: List[dict] = []
    work_indexes = [i for i, ex in enumerate(exercises) if ex.get("kind") not in ("warmup", "cooldown")]

    for index, ex in enumerate(exercises):
        kind = ex.get("kind")
        if kind in ("warmup", "cooldown"):
            seconds = int(ex.get("seconds") or 0)
            if seconds <= 0:
                raise ValueError(f"A {kind} block needs 'seconds' > 0")
            # GUARD: without an exercise the app shows "-" as the step name
            # (2026-09-17 live test). Category defaults to WARM_UP (mobility/stretches).
            if not ex.get("exercise"):
                raise ValueError(
                    f"A {kind} block needs an 'exercise' from the catalog "
                    "(e.g. WARM_UP/ARM_CIRCLES, WARM_UP/STRETCH_SHOULDER); otherwise the app shows '-'."
                )
            category, exercise = _strength_ids({**ex, "category": ex.get("category") or "WARM_UP"})
            block = _time_step(kind, seconds, ex.get("note"))
            block["category"], block["exerciseName"] = category, exercise
            steps.append(block)
            # Optional rest after a timed block (e.g. time to fetch the gear for the first exercise).
            if int(ex.get("rest_seconds") or 0) > 0:
                rest = int(ex["rest_seconds"])
                steps.append(_time_step("rest", rest, f"Rest {rest}s"))
            continue

        category, exercise = _strength_ids(ex)
        label = ex.get("name") or (exercise or category).replace("_", " ").title()
        sets = int(ex.get("sets", 1))
        rest_seconds = int(ex.get("rest_seconds", 60))
        reps, seconds = ex.get("reps"), ex.get("seconds")
        # GUARD: exactly one way to end the work step.
        if (reps is None) == (seconds is None):
            raise ValueError(f"Exercise {label!r} needs exactly one of 'reps' or 'seconds'")
        amount = f"{int(reps)} reps" if reps is not None else f"{int(seconds)}s"
        desc = f"{label}: {sets} x {amount}"
        if ex.get("weight_kg") is not None:
            desc += f" @ {ex['weight_kg']} kg"
        if ex.get("note"):
            desc += f" · {ex['note']}"

        step = {
            "type": "ExecutableStepDTO",
            "stepType": {"stepTypeId": 3, "stepTypeKey": "interval"},
            "description": desc,
            "targetType": {"workoutTargetTypeId": 1, "workoutTargetTypeKey": "no.target"},
            "category": category,
        }
        if reps is not None:
            step["endCondition"] = {"conditionTypeId": 10, "conditionTypeKey": "reps"}
            step["endConditionValue"] = float(reps)
        else:
            step["endCondition"] = {"conditionTypeId": 2, "conditionTypeKey": "time"}
            step["endConditionValue"] = float(seconds)
        if exercise:
            step["exerciseName"] = exercise
        if ex.get("weight_kg") is not None:
            step["weightValue"] = float(ex["weight_kg"])
            step["weightUnit"] = {"unitId": 8, "unitKey": "kilogram", "factor": 1000.0}

        if sets > 1:
            # N sets = a repeat group iterated N times (work + rest per iteration).
            # The explicit stepTypeId 6 / endCondition "iterations" shape matches
            # what _sanitize_repeat_group enforces on the upload path.
            group_steps = [step]
            if rest_seconds > 0:
                group_steps.append(_time_step("rest", rest_seconds, f"Rest {rest_seconds}s"))
            steps.append({
                "type": "RepeatGroupDTO",
                "stepType": {"stepTypeId": 6, "stepTypeKey": "repeat"},
                "numberOfIterations": sets,
                "smartRepeat": False,
                "endCondition": {"conditionTypeId": 7, "conditionTypeKey": "iterations"},
                "workoutSteps": group_steps,
            })
            # The in-group rest after the final set already separates this exercise
            # from the next one — no extra inter-exercise rest step.
            continue

        steps.append(step)
        # Rest after a single-set exercise, except after the last exercise.
        # Compared by index, not by value (identical dicts must keep their rest).
        if rest_seconds > 0 and index != work_indexes[-1]:
            steps.append(_time_step("rest", rest_seconds, f"Rest {rest_seconds}s"))

    def number(items):
        for order, st in enumerate(items, start=1):
            st["stepOrder"] = order
            if st.get("type") == "RepeatGroupDTO":
                number(st["workoutSteps"])

    number(steps)
    return {
        "workoutName": name,
        "description": f"Strength: {len(work_indexes)} exercises",
        "sportType": {"sportTypeId": 5, "sportTypeKey": "strength_training"},
        "workoutSegments": [{
            "segmentOrder": 1,
            "sportType": {"sportTypeId": 5, "sportTypeKey": "strength_training"},
            "workoutSteps": steps,
        }],
    }


# =============================================================================
# MCP TOOLS
# =============================================================================

def register_tools(app):
    """Register all high-level workout builder tools with the MCP server app"""

    @app.tool()
    async def create_walk_run_workout(
        name: str,
        run_seconds: int,
        walk_seconds: int,
        repeats: int,
        warmup_min: int,
        cooldown_min: int,
        hr_zone: str = "Z3",
    ) -> str:
        """Create a walk/run interval workout and upload it to Garmin Connect.

        Builds the internal Garmin JSON automatically and returns the new workout ID.

        Args:
            name: Workout name (e.g. "W3 Mié 2:2")
            run_seconds: Duration of each run interval in seconds
            walk_seconds: Duration of each walk/recovery interval in seconds
            repeats: Number of run/walk repetitions
            warmup_min: Warmup duration in minutes
            cooldown_min: Cooldown duration in minutes
            hr_zone: Target heart-rate zone (Z1-Z5, default Z3)
        """
        try:
            workout_json = build_walk_run_json(
                name=name,
                run_seconds=run_seconds,
                walk_seconds=walk_seconds,
                repeats=repeats,
                warmup_min=warmup_min,
                cooldown_min=cooldown_min,
                hr_zone=hr_zone,
            )
            result = garmin_client.upload_workout(workout_json)

            if isinstance(result, dict):
                curated = {
                    "status": "success",
                    "workout_id": result.get("workoutId"),
                    "name": result.get("workoutName"),
                    "message": "Workout uploaded successfully",
                }
                curated = {k: v for k, v in curated.items() if v is not None}
                return json.dumps(curated, indent=2)
            return json.dumps(result, indent=2)
        except Exception as e:
            return f"Error creating walk/run workout: {str(e)}"

    @app.tool()
    async def create_run_workout(
        name: str,
        run_seconds: int,
        warmup_min: int,
        cooldown_min: int,
        hr_zone: str = "Z3",
        hr_min: Optional[int] = None,
        hr_max: Optional[int] = None,
    ) -> str:
        """Create a continuous run workout and upload it to Garmin Connect.

        Builds a single uninterrupted run interval with warmup and cooldown walks.

        Targets a named Garmin heart-rate zone by default. Named zones (Z1-Z5)
        don't line up with every real training target -- e.g. a 136-148 bpm
        Zone 2 goal straddles Garmin's Z2 (118-137) and Z3 (138-157). Pass
        hr_min and hr_max together to target that exact bpm range instead;
        the watch will then show "in range" only for the range you actually
        want, not a whole zone that over- or under-shoots it.

        Args:
            name: Workout name (e.g. "Step 8 - 30min continuous")
            run_seconds: Duration of the run in seconds
            warmup_min: Warmup walk duration in minutes
            cooldown_min: Cooldown walk duration in minutes
            hr_zone: Target heart-rate zone (Z1-Z5, default Z3). Ignored if hr_min/hr_max are given.
            hr_min: Optional custom target heart rate range, minimum bpm (must be given with hr_max)
            hr_max: Optional custom target heart rate range, maximum bpm (must be given with hr_min)
        """
        try:
            workout_json = build_run_json(
                name=name,
                run_seconds=run_seconds,
                warmup_min=warmup_min,
                cooldown_min=cooldown_min,
                hr_zone=hr_zone,
                hr_min=hr_min,
                hr_max=hr_max,
            )
            result = garmin_client.upload_workout(workout_json)

            if isinstance(result, dict):
                curated = {
                    "status": "success",
                    "workout_id": result.get("workoutId"),
                    "name": result.get("workoutName"),
                    "message": "Workout uploaded successfully",
                }
                curated = {k: v for k, v in curated.items() if v is not None}
                return json.dumps(curated, indent=2)
            return json.dumps(result, indent=2)
        except Exception as e:
            return f"Error creating run workout: {str(e)}"

    @app.tool()
    async def create_z2_walk_workout(
        name: str,
        duration_min: int,
        hr_min: int,
        hr_max: int,
    ) -> str:
        """Create a steady Z2 walking workout and upload it to Garmin Connect.

        Args:
            name: Workout name
            duration_min: Main walking block duration in minutes
            hr_min: Minimum heart rate in bpm (used for description; target is Z2)
            hr_max: Maximum heart rate in bpm (used for description; target is Z2)
        """
        try:
            workout_json = build_z2_walk_json(
                name=name,
                duration_min=duration_min,
                hr_min=hr_min,
                hr_max=hr_max,
            )
            result = garmin_client.upload_workout(workout_json)

            if isinstance(result, dict):
                curated = {
                    "status": "success",
                    "workout_id": result.get("workoutId"),
                    "name": result.get("workoutName"),
                    "message": "Workout uploaded successfully",
                }
                curated = {k: v for k, v in curated.items() if v is not None}
                return json.dumps(curated, indent=2)
            return json.dumps(result, indent=2)
        except Exception as e:
            return f"Error creating Z2 walk workout: {str(e)}"

    @app.tool()
    async def create_strength_workout(
        name: str,
        exercises: List[Dict[str, Any]],
    ) -> str:
        """Create a strength workout and upload it to Garmin Connect.

        Every exercise MUST carry a Garmin `category`, and optionally a Garmin
        `exercise` key from that category; both are validated against Garmin's
        official catalog (system/coaches/gym/EXERCISES.md). Garmin drops any other
        exercise name and the app then shows no name. Put the athlete's own label
        in `name` (it goes to the step description shown on the watch).

        Args:
            name: Workout name
            exercises: List of dicts. Exercise: {"category": "PULL_UP",
                "exercise": "CHIN_UP" (optional), "name": "Dominadas supinas",
                "sets": 3, "reps": 8 | "seconds": 30, "rest_seconds": 60,
                "weight_kg": 12.5 (optional), "note": "..." (optional)}.
                Timed block: {"kind": "warmup" | "cooldown", "seconds": 300,
                "exercise": "ARM_CIRCLES" (required; category defaults to WARM_UP),
                "note": "..."}.
        """
        try:
            workout_json = build_strength_json(name=name, exercises=exercises)
            result = garmin_client.upload_workout(workout_json)

            if isinstance(result, dict):
                curated = {
                    "status": "success",
                    "workout_id": result.get("workoutId"),
                    "name": result.get("workoutName"),
                    "message": "Workout uploaded successfully",
                }
                curated = {k: v for k, v in curated.items() if v is not None}
                return json.dumps(curated, indent=2)
            return json.dumps(result, indent=2)
        except Exception as e:
            return f"Error creating strength workout: {str(e)}"

    @app.tool()
    async def create_swim_workout(
        name: str,
        steps: List[Dict[str, Any]],
        pool_length_m: float = 25.0,
        description: Optional[str] = None,
    ) -> str:
        """Create a detailed swimming workout and upload it to Garmin Connect.

        Builds the correct Garmin swim DTO (stroke types, equipment, distance
        blocks, timed rest, send-off intervals, pool length, skip-last-rest)
        and uploads it. You provide a structured `steps` list; this tool maps
        the human-friendly keys to Garmin's numeric IDs so the workout syncs to
        the watch correctly.

        Args:
            name: Workout name (e.g. "Threshold 8x100").
            steps: Ordered list of step dicts. Each step has a "kind":
                Swim blocks — kind = "warmup" | "interval" | "main" | "cooldown" ("recovery" is rejected: it records no distance):
                    Provide exactly one end condition:
                    - distance_m (float): block distance in meters
                    - duration (str/int): block time as "mm:ss" or seconds
                    - lap_button (bool): end on lap-button press
                    - stroke (str): freestyle (default), backstroke, breaststroke,
                      butterfly, im, mixed, im_by_round, reverse_im_by_round,
                      drill, choice
                    - drill_type (str): marks the step as kick, pull, or drill
                      (kept independent of stroke, e.g. freestyle + kick). "none"
                      or omitted = a regular swim.
                    - equipment (str): none (default), swim_paddles, swim_pull_buoy,
                      swim_kickboard, swim_fins, swim_snorkel
                    - description (str): free text shown on the watch (auto-generated if omitted)
                    Intensity target (set at most one; all map to swim's secondary slot):
                    - pace_per_100m (str/int): exact target pace "mm:ss" per 100m
                      (e.g. "1:30") or seconds per 100m. (Garmin swim has no pace band.)
                    - pace_mps (float): same exact pace in raw m/s (1.0 = 1:40/100m).
                    - effort (str): perceived effort — recovery, easy, moderate, hard,
                      very_hard, all_out, ascending, descending.
                    - css_offset (int): seconds relative to your Critical Swim Speed
                      (e.g. 0, -5, 5).
                    - hr_zone (str/int): "Z1".."Z5". NOTE: Garmin IGNORES HR targets for
                      swimming (kept for compatibility) — use pace/effort/css_offset.
                Rest steps — kind = "rest":
                    - rest_seconds (float): fixed countdown rest (e.g. 30 -> "rest 0:30")
                    - send_off_seconds (float): send-off / interval clock (e.g. 90 -> "on 1:30")
                    - lap_button (bool): rest until lap-button press
                    (provide exactly one)
                Repeat groups — kind = "repeat":
                    - iterations (int): number of repeats
                    - skip_last_rest (bool): drop the trailing rest on the final repeat
                      (forced ON whenever the repeat ends in a rest — guard)
                    - steps (list): nested step dicts (same format)
            pool_length_m: Pool length in meters (default 25).
            description: Optional workout-level description.

        Example (warmup, 8x100 free on 1:30 with pull buoy skipping last rest, cooldown):
            steps = [
                {"kind": "warmup", "distance_m": 300, "stroke": "freestyle"},
                {"kind": "repeat", "iterations": 8, "skip_last_rest": True, "steps": [
                    {"kind": "interval", "distance_m": 100, "stroke": "freestyle",
                     "equipment": "swim_pull_buoy"},
                    {"kind": "rest", "send_off_seconds": 90},
                ]},
                {"kind": "cooldown", "distance_m": 200, "stroke": "freestyle"},
            ]
        """
        try:
            workout_json = build_swim_json(
                name=name,
                steps=steps,
                pool_length_m=pool_length_m,
                description=description,
            )
            result = garmin_client.upload_workout(workout_json)

            if isinstance(result, dict):
                curated = {
                    "status": "success",
                    "workout_id": result.get("workoutId"),
                    "name": result.get("workoutName"),
                    "message": "Swim workout uploaded successfully",
                }
                curated = {k: v for k, v in curated.items() if v is not None}
                return json.dumps(curated, indent=2)
            return json.dumps(result, indent=2)
        except Exception as e:
            return f"Error creating swim workout: {str(e)}"

    @app.tool()
    async def schedule_week(week: List[Dict[str, Any]]) -> str:
        """Schedule a list of workouts for the week in a single call.

        Idempotent: if a workout is already scheduled for that date, it is
        reported as already scheduled and the POST is skipped (avoids
        duplicating calendar entries).

        Args:
            week: List of dicts with keys: date (YYYY-MM-DD), workout_id (int)
        """
        # Imported here (not at module top) to avoid any import-time ordering
        # surprises between sibling modules. Both modules share the same
        # garmin_client instance via configure() in __main__.
        from garmin_mcp.workouts import _is_already_scheduled

        try:
            results = []
            for item in week:
                calendar_date = item["date"]
                workout_id = int(item["workout_id"])

                if _is_already_scheduled(workout_id, calendar_date):
                    results.append({
                        "date": calendar_date,
                        "workout_id": workout_id,
                        "status": "already_scheduled",
                        "idempotent": True,
                    })
                    continue

                # garminconnect 0.3.2 dropped the .garth attribute; use .client.
                url = f"workout-service/schedule/{workout_id}"
                response = garmin_client.client.post(
                    "connectapi", url, json={"date": calendar_date}
                )
                if response.status_code == 200:
                    results.append({
                        "date": calendar_date,
                        "workout_id": workout_id,
                        "status": "scheduled",
                    })
                else:
                    results.append({
                        "date": calendar_date,
                        "workout_id": workout_id,
                        "status": "failed",
                        "http_status": response.status_code,
                    })
            return json.dumps({
                "status": "complete",
                "scheduled": results,
            }, indent=2)
        except Exception as e:
            return f"Error scheduling week: {str(e)}"

    return app
