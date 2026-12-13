import pytest

from garmin_mcp.workout_builders import build_swim_json

SWIM = {"kind": "interval", "distance_m": 100, "stroke": "freestyle", "effort": "easy"}


def test_swim_rejects_recovery_step():
    with pytest.raises(ValueError, match="recovery"):
        build_swim_json("x", [{**SWIM, "kind": "recovery"}], description="nota")


def test_swim_rejects_recovery_inside_repeat():
    steps = [{"kind": "repeat", "iterations": 2, "steps": [{**SWIM, "kind": "recovery"}]}]
    with pytest.raises(ValueError, match="recovery"):
        build_swim_json("x", steps, description="nota")


def test_swim_distance_multiple_default_25():
    build_swim_json("x", [{**SWIM, "distance_m": 75}], description="nota")
    with pytest.raises(ValueError, match="multiple of 25"):
        build_swim_json("x", [{**SWIM, "distance_m": 60}], description="nota")


def test_swim_distance_multiple_configurable():
    wo = build_swim_json("x", [{**SWIM, "distance_m": 100}], description="nota", distance_multiple=50)
    assert wo["workoutSegments"][0]["workoutSteps"][0]["endConditionValue"] == 100.0
    with pytest.raises(ValueError, match="multiple of 50"):
        build_swim_json("x", [{**SWIM, "distance_m": 75}], description="nota", distance_multiple=50)
