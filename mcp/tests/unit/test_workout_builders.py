import json
import os

import pytest

from garmin_mcp.workout_builders import (
    build_walk_run_json,
    build_z2_walk_json,
    build_strength_json,
    build_run_json,
)

SNAPSHOT_DIR = os.path.join(os.path.dirname(__file__), "..", "fixtures", "captured")


def test_build_walk_run_json_matches_poc_snapshot():
    """The walk/run builder must produce the exact JSON that Garmin accepted in the POC."""
    result = build_walk_run_json(
        name="POC Walk/Run 7x1m/3m Z3",
        run_seconds=60,
        walk_seconds=180,
        repeats=7,
        warmup_min=10,
        cooldown_min=8,
        hr_zone="Z3",
    )

    # Compare against the validated POC snapshot
    snapshot_path = os.path.join(SNAPSHOT_DIR, "poc_walk_run.json")
    with open(snapshot_path, "r", encoding="utf-8") as f:
        expected = json.load(f)

    assert result == expected


def test_build_z2_walk_json_structure():
    result = build_z2_walk_json(
        name="Z2 Walk 30m",
        duration_min=30,
        hr_min=110,
        hr_max=130,
    )
    assert result["workoutName"] == "Z2 Walk 30m"
    assert result["sportType"]["sportTypeKey"] == "walking"
    assert result["sportType"]["sportTypeId"] == 12
    steps = result["workoutSegments"][0]["workoutSteps"]
    assert len(steps) == 3
    assert steps[1]["zoneNumber"] == 2
    assert steps[1]["endConditionValue"] == 1800.0


def test_build_run_json_structure():
    result = build_run_json(
        name="Step 8 - 30min continuous",
        run_seconds=1800,
        warmup_min=5,
        cooldown_min=5,
        hr_zone="Z3",
    )
    assert result["workoutName"] == "Step 8 - 30min continuous"
    assert result["sportType"]["sportTypeKey"] == "running"
    assert result["sportType"]["sportTypeId"] == 1
    steps = result["workoutSegments"][0]["workoutSteps"]
    assert len(steps) == 3
    assert steps[0]["stepType"]["stepTypeKey"] == "warmup"
    assert steps[0]["endConditionValue"] == 300.0
    assert steps[1]["stepType"]["stepTypeKey"] == "interval"
    assert steps[1]["endConditionValue"] == 1800.0
    assert steps[1]["zoneNumber"] == 3
    assert steps[2]["stepType"]["stepTypeKey"] == "cooldown"
    assert steps[2]["endConditionValue"] == 300.0


def test_build_run_json_custom_hr_range():
    """hr_min/hr_max should produce a custom bpm-range target, not a zoneNumber."""
    result = build_run_json(
        name="Base run - custom range",
        run_seconds=1440,
        warmup_min=5,
        cooldown_min=5,
        hr_min=136,
        hr_max=148,
    )
    steps = result["workoutSegments"][0]["workoutSteps"]
    interval_step = steps[1]
    assert interval_step["targetType"]["workoutTargetTypeKey"] == "heart.rate.zone"
    assert interval_step["targetValueOne"] == 136.0
    assert interval_step["targetValueTwo"] == 148.0
    assert "zoneNumber" not in interval_step
    assert "136-148bpm" in result["description"]


def test_build_run_json_custom_hr_range_requires_both_bounds():
    with pytest.raises(ValueError, match="hr_min and hr_max must both be provided together"):
        build_run_json(
            name="Bad range",
            run_seconds=1440,
            warmup_min=5,
            cooldown_min=5,
            hr_min=136,
        )


def test_build_run_json_custom_hr_range_rejects_inverted_bounds():
    with pytest.raises(ValueError, match="must be less than"):
        build_run_json(
            name="Bad range",
            run_seconds=1440,
            warmup_min=5,
            cooldown_min=5,
            hr_min=148,
            hr_max=136,
        )


def _work_steps(result):
    """Only the exercise steps (inside repeat groups too)."""
    flat = []
    for s in result["workoutSegments"][0]["workoutSteps"]:
        for child in s.get("workoutSteps", [s]):
            if child["stepType"]["stepTypeKey"] == "interval":
                flat.append(child)
    return flat


def test_build_strength_json_structure():
    result = build_strength_json(
        name="Full Body A",
        exercises=[
            {"name": "Sentadillas", "category": "SQUAT", "exercise": "GOBLET_SQUAT", "sets": 3, "reps": 12, "rest_seconds": 90},
            {"name": "Flexiones", "category": "PUSH_UP", "sets": 3, "reps": 15, "rest_seconds": 60},
        ],
    )
    assert result["workoutName"] == "Full Body A"
    assert result["sportType"] == {"sportTypeId": 5, "sportTypeKey": "strength_training"}
    steps = result["workoutSegments"][0]["workoutSteps"]
    # Multi-set exercises each become one repeat group with the rest inside.
    assert [s["type"] for s in steps] == ["RepeatGroupDTO", "RepeatGroupDTO"]
    assert steps[0]["numberOfIterations"] == 3
    first, second = _work_steps(result)
    assert first["exerciseName"] == "GOBLET_SQUAT" and first["category"] == "SQUAT"
    assert first["description"].startswith("Sentadillas: 3 x 12 reps")
    # Not a Garmin key -> no exerciseName (Garmin would drop it); label in description.
    assert "exerciseName" not in second and second["category"] == "PUSH_UP"
    assert second["description"].startswith("Flexiones:")


def test_strength_name_that_is_a_garmin_key_is_kept():
    result = build_strength_json("K", [{"name": "PULL_UP", "category": "PULL_UP", "reps": 3}])
    assert _work_steps(result)[0]["exerciseName"] == "PULL_UP"


def test_strength_single_set_stays_flat_with_rest_between():
    result = build_strength_json(
        name="Singles",
        exercises=[
            {"name": "Plancha", "category": "PLANK", "exercise": "PLANK", "seconds": 45, "rest_seconds": 60},
            {"name": "Plancha", "category": "PLANK", "exercise": "PLANK", "seconds": 45, "rest_seconds": 60},
        ],
    )
    steps = result["workoutSegments"][0]["workoutSteps"]
    # identical exercises are told apart by position: rest between, none after the last
    assert [s["stepType"]["stepTypeKey"] for s in steps] == ["interval", "rest", "interval"]
    assert steps[0]["endCondition"]["conditionTypeKey"] == "time"
    assert steps[0]["endConditionValue"] == 45.0
    assert [s["stepOrder"] for s in steps] == [1, 2, 3]


def test_strength_multi_set_repeat_group_shape():
    result = build_strength_json(
        name="Sets",
        exercises=[{"category": "SQUAT", "exercise": "GOBLET_SQUAT", "sets": 4, "reps": 8, "rest_seconds": 90}],
    )
    (group,) = result["workoutSegments"][0]["workoutSteps"]
    # The shape _sanitize_repeat_group enforces on upload.
    assert group["type"] == "RepeatGroupDTO"
    assert group["stepType"] == {"stepTypeId": 6, "stepTypeKey": "repeat"}
    assert group["numberOfIterations"] == 4
    assert group["endCondition"]["conditionTypeKey"] == "iterations"
    work, rest = group["workoutSteps"]
    assert work["endCondition"]["conditionTypeKey"] == "reps" and work["endConditionValue"] == 8.0
    assert "4 x 8 reps" in work["description"]
    assert rest["stepType"] == {"stepTypeId": 5, "stepTypeKey": "rest"} and rest["endConditionValue"] == 90.0
    assert [work["stepOrder"], rest["stepOrder"]] == [1, 2]


def test_strength_multi_set_without_rest_has_no_recovery_step():
    result = build_strength_json("No rest", [{"category": "PUSH_UP", "sets": 3, "reps": 12, "rest_seconds": 0}])
    (group,) = result["workoutSegments"][0]["workoutSteps"]
    assert len(group["workoutSteps"]) == 1


def test_strength_weight_and_timed_blocks():
    result = build_strength_json("W", [
        {"kind": "warmup", "seconds": 300, "exercise": "ARM_CIRCLES", "note": "Movilidad"},
        {"name": "Remo", "category": "ROW", "exercise": "DUMBBELL_ROW", "reps": 10, "weight_kg": 12.5, "rest_seconds": 0},
        {"kind": "cooldown", "seconds": 240, "category": "WARM_UP", "exercise": "STRETCH_SHOULDER"},
    ])
    steps = result["workoutSegments"][0]["workoutSteps"]
    assert [s["stepType"]["stepTypeKey"] for s in steps] == ["warmup", "interval", "cooldown"]
    assert steps[0]["endConditionValue"] == 300.0 and steps[0]["description"] == "Movilidad"
    assert steps[0]["category"] == "WARM_UP" and steps[0]["exerciseName"] == "ARM_CIRCLES"
    assert steps[2]["exerciseName"] == "STRETCH_SHOULDER"
    assert steps[1]["weightValue"] == 12.5 and steps[1]["weightUnit"]["unitKey"] == "kilogram"
    assert "@ 12.5 kg" in steps[1]["description"]
    assert result["description"] == "Strength: 1 exercises"


def test_strength_rest_after_warmup():
    result = build_strength_json("W", [
        {"kind": "warmup", "seconds": 300, "exercise": "ARM_CIRCLES", "rest_seconds": 120},
        {"name": "Remo", "category": "ROW", "exercise": "DUMBBELL_ROW", "reps": 10},
    ])
    steps = result["workoutSegments"][0]["workoutSteps"]
    assert [s["stepType"]["stepTypeKey"] for s in steps] == ["warmup", "rest", "interval"]
    assert steps[1]["endConditionValue"] == 120.0


def test_strength_requires_valid_category():
    for bad in (None, "", "   ", 5, "UNASSIGNED", "OTHER", "PULLUP"):
        ex = {"name": "X", "reps": 1}
        if bad is not None:
            ex["category"] = bad
        with pytest.raises(ValueError):
            build_strength_json(name="Bad", exercises=[ex])


def test_strength_rejects_exercise_outside_category():
    with pytest.raises(ValueError, match="not in Garmin category"):
        build_strength_json("Bad", [{"category": "PUSH_UP", "exercise": "PULL_UP", "reps": 1}])


def test_strength_requires_exactly_one_of_reps_or_seconds():
    for ex in ({"category": "PLANK"}, {"category": "PLANK", "reps": 1, "seconds": 30}):
        with pytest.raises(ValueError):
            build_strength_json("Bad", [ex])


def test_strength_category_is_case_insensitive():
    result = build_strength_json("C", [{"category": "carry", "exercise": "farmers_carry", "reps": 1}])
    step = _work_steps(result)[0]
    assert step["category"] == "CARRY" and step["exerciseName"] == "FARMERS_CARRY"


def test_strength_timed_blocks_require_exercise():
    with pytest.raises(ValueError, match="needs an 'exercise'"):
        build_strength_json("B", [{"kind": "warmup", "seconds": 300}])
    with pytest.raises(ValueError, match="not in Garmin category"):
        build_strength_json("B", [{"kind": "cooldown", "seconds": 300, "exercise": "PULL_UP"}])
