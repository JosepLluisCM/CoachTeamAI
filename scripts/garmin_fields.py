#!/usr/bin/env python3
"""Qué métricas de Garmin usamos y cómo se demuestra que no se escapa ninguna.

- DAILY_FIELDS / ACTIVITY_FIELDS: mapa declarado columna -> (fichero bruto, ruta, transformación).
  Rutas con puntos; en listas, índice (0 primero, -1 último); "*" = primer valor de un dict
  cuyas claves son ids (p. ej. el id del reloj en training_status).
- coverage(): recorre TODO data/raw y lista cada campo con valor que no esté ni mapeado ni
  descartado con motivo (IGNORE_*). Lo que salga ahí es una métrica que nadie está leyendo.

Uso:
    python scripts/garmin_fields.py coverage [--check]   # escribe athlete/data/COVERAGE.md; --check: exit 1 si hay sin mapear
    python scripts/garmin_fields.py selftest
"""

import collections
import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import athlete  # noqa: E402
RAW = athlete.DATA / "raw"
COVERAGE = athlete.DATA / "COVERAGE.md"


# --- transformaciones -----------------------------------------------------------
def _local(ms):
    import garmin_data  # ponytail: import tardío para evitar el ciclo garmin_data <-> garmin_fields
    return garmin_data.local_from_gmt_ms(ms).strftime("%Y-%m-%d %H:%M") if ms else None


def h(s): return round(s / 3600, 2)          # segundos -> horas
def m(s): return round(s / 60, 1)            # segundos -> minutos
def km(x): return round(x / 1000, 2)         # metros -> km / gramos -> kg
def r1(x): return round(x, 1)
def r2(x): return round(x, 2)
def r0(x): return int(round(x))
def cm(x): return round(x / 100, 2)          # cm -> m
def f2c(x): return round((x - 32) * 5 / 9, 1)  # °F -> °C
def knots(x): return round(x * 1.852)          # nudos -> km/h
def tenth(x): return round(x / 10, 1)        # RPE de Garmin (10-100) -> 1-10
def phrase(x): return x.rsplit("_", 1)[0]    # "PRODUCTIVE_6" -> "PRODUCTIVE"


def hms(s):
    s = int(round(s))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"


def pace(sec):  # segundos -> m:ss.s
    return f"{int(sec // 60)}:{sec % 60:04.1f}"


def exercises(items):
    """summarizedExerciseSets -> "Goblet squat 3×36 18 kg · Plank 2×45 s" (series×reps totales, peso máx;
    sin reps, segundos por serie)."""
    out = []
    for e in items or []:
        if not e.get("sets") or e.get("category") in ("WARM_UP", "UNKNOWN", None):
            continue
        name = (e.get("subCategory") or e["category"]).replace("_", " ").capitalize()
        secs = round((e.get("duration") or 0) / 1000 / e["sets"])  # sin reps (planchas…): segundos por serie
        txt = f"{name} {e['sets']}×{e['reps']}" if e.get("reps") else f"{name} {e['sets']}×{secs} s"
        if e.get("maxWeight"):
            txt += f" {e['maxWeight'] / 1000:g} kg"
        if e.get("distance"):
            txt += f" {e['distance']:g} m"
        out.append(txt)
    return " · ".join(out) or None


def volume_kg(items):  # suma de peso×reps (Garmin en gramos)
    v = sum(e.get("volume") or 0 for e in items or [])
    return round(v / 1000) or None


def habits(logs, status):
    # hábitos de cantidad (Mood 1-10): el valor va en details[].amount -> "Mood 7"
    return "; ".join(x["name"] + "".join(f" {d['amount']}" for d in x.get("details") or [] if "amount" in d)
                     for x in logs if x.get("logStatus") == status) or None


def bb_events(events):
    """'SLEEP +53 · ACTIVITY -12 (Pool Swim)': qué cargó y qué gastó la body battery."""
    return " · ".join(f"{e.get('eventType')} {e.get('bodyBatteryImpact', 0):+d}"
                      + (f" ({e['activityName']})" if e.get("activityName") else "") for e in events) or None


def pick(obj, path: str):
    if not path:  # "" = el fichero entero (lo procesa la transformación)
        return obj
    for part in path.split("."):
        if obj is None:
            return None
        if isinstance(obj, list):
            try:
                obj = obj[int(part)]
            except (ValueError, IndexError):
                return None
        elif not isinstance(obj, dict):
            return None
        elif part == "*":
            obj = next(iter(obj.values()), None)
        else:
            obj = obj.get(part)
    return obj


TS = "mostRecentTrainingStatus.latestTrainingStatusData.*."
TLB = "mostRecentTrainingLoadBalance.metricsTrainingLoadBalanceDTOMap.*."
SL = "dailySleepDTO."

# columna, fichero (sin .json), ruta, transformación
DAILY_FIELDS = [
    # actividad del día
    ("steps", "user_summary", "totalSteps", None),
    ("step_goal", "user_summary", "dailyStepGoal", None),
    ("distance_km", "user_summary", "totalDistanceMeters", km),
    ("kcal_total", "user_summary", "totalKilocalories", r0),
    ("active_kcal", "user_summary", "activeKilocalories", r0),
    ("kcal_bmr", "user_summary", "bmrKilocalories", r0),
    ("kcal_wellness_active", "user_summary", "wellnessActiveKilocalories", r0),
    ("floors_up", "user_summary", "floorsAscended", r0),
    ("floors_down", "user_summary", "floorsDescended", r0),
    ("im_moderate", "user_summary", "moderateIntensityMinutes", None),
    ("im_vigorous", "user_summary", "vigorousIntensityMinutes", None),
    ("im_goal_week", "user_summary", "intensityMinutesGoal", None),
    ("im_week_total", "intensity_minutes", "weeklyTotal", None),
    ("im_week_moderate", "intensity_minutes", "weeklyModerate", None),
    ("im_week_vigorous", "intensity_minutes", "weeklyVigorous", None),
    ("im_week_goal", "intensity_minutes", "weekGoal", None),
    ("sedentary_h", "user_summary", "sedentarySeconds", h),
    ("active_h", "user_summary", "activeSeconds", h),
    ("highly_active_h", "user_summary", "highlyActiveSeconds", h),
    ("sleeping_h_daywin", "user_summary", "sleepingSeconds", h),
    ("altitude_avg_m", "user_summary", "averageMonitoringEnvironmentAltitude", r0),
    # corazón
    ("rhr", "user_summary", "restingHeartRate", None),
    ("rhr_7d", "user_summary", "lastSevenDaysAvgRestingHeartRate", None),
    ("hr_min", "user_summary", "minHeartRate", None),
    ("hr_max", "user_summary", "maxHeartRate", None),
    ("hr_avg_min", "user_summary", "minAvgHeartRate", None),
    ("hr_avg_max", "user_summary", "maxAvgHeartRate", None),
    # estrés
    ("stress_avg", "user_summary", "averageStressLevel", None),
    ("stress_max", "user_summary", "maxStressLevel", None),
    ("stress_qualifier", "user_summary", "stressQualifier", None),
    ("stress_rest_min", "user_summary", "restStressDuration", m),
    ("stress_low_min", "user_summary", "lowStressDuration", m),
    ("stress_med_min", "user_summary", "mediumStressDuration", m),
    ("stress_high_min", "user_summary", "highStressDuration", m),
    ("stress_activity_min", "user_summary", "activityStressDuration", m),
    ("stress_uncat_min", "user_summary", "uncategorizedStressDuration", m),
    # body battery
    ("bb_high", "user_summary", "bodyBatteryHighestValue", None),
    ("bb_low", "user_summary", "bodyBatteryLowestValue", None),
    ("bb_latest", "user_summary", "bodyBatteryMostRecentValue", None),
    ("bb_wake", "user_summary", "bodyBatteryAtWakeTime", None),
    ("bb_sleep_gain", "user_summary", "bodyBatteryDuringSleep", None),
    ("bb_charged", "user_summary", "bodyBatteryChargedValue", None),
    ("bb_drained", "user_summary", "bodyBatteryDrainedValue", None),
    ("bb_feedback", "user_summary", "bodyBatteryDynamicFeedbackEvent.feedbackLongType", None),
    ("bb_feedback_eod", "user_summary", "endOfDayBodyBatteryDynamicFeedbackEvent.feedbackLongType", None),
    ("bb_events", "user_summary", "bodyBatteryActivityEventList", bb_events),
    # respiración / SpO2
    ("resp_waking", "user_summary", "avgWakingRespirationValue", None),
    ("resp_high", "user_summary", "highestRespirationValue", None),
    ("resp_low", "user_summary", "lowestRespirationValue", None),
    ("resp_sleep", "respiration", "avgSleepRespirationValue", None),
    ("spo2_avg", "spo2", "averageSpO2", None),
    ("spo2_latest", "spo2", "latestSpO2", None),
    ("spo2_low", "spo2", "lowestSpO2", None),
    ("spo2_sleep_avg", "spo2", "avgSleepSpO2", None),
    # sueño (⚠️ el reloj infla la duración 1-1,5 h: GARMIN_GOTCHAS)
    ("bed_local", "sleep", SL + "sleepStartTimestampGMT", _local),
    ("wake_local", "sleep", SL + "sleepEndTimestampGMT", _local),
    ("sleep_h_garmin", "sleep", SL + "sleepTimeSeconds", h),
    ("sleep_deep_h", "sleep", SL + "deepSleepSeconds", h),
    ("sleep_light_h", "sleep", SL + "lightSleepSeconds", h),
    ("sleep_rem_h", "sleep", SL + "remSleepSeconds", h),
    ("sleep_awake_h", "sleep", SL + "awakeSleepSeconds", h),
    ("sleep_unmeasurable_h", "sleep", SL + "unmeasurableSleepSeconds", h),
    ("sleep_awake_count", "sleep", SL + "awakeCount", None),
    ("sleep_score", "sleep", SL + "sleepScores.overall.value", None),
    ("sleep_quality", "sleep", SL + "sleepScores.overall.qualifierKey", None),
    ("sleep_deep_pct", "sleep", SL + "sleepScores.deepPercentage.value", None),
    ("sleep_light_pct", "sleep", SL + "sleepScores.lightPercentage.value", None),
    ("sleep_rem_pct", "sleep", SL + "sleepScores.remPercentage.value", None),
    ("sleep_q_duration", "sleep", SL + "sleepScores.totalDuration.qualifierKey", None),
    ("sleep_q_stress", "sleep", SL + "sleepScores.stress.qualifierKey", None),
    ("sleep_q_awake", "sleep", SL + "sleepScores.awakeCount.qualifierKey", None),
    ("sleep_q_restless", "sleep", SL + "sleepScores.restlessness.qualifierKey", None),
    ("sleep_q_deep", "sleep", SL + "sleepScores.deepPercentage.qualifierKey", None),
    ("sleep_q_light", "sleep", SL + "sleepScores.lightPercentage.qualifierKey", None),
    ("sleep_q_rem", "sleep", SL + "sleepScores.remPercentage.qualifierKey", None),
    ("sleep_stress_avg", "sleep", SL + "avgSleepStress", None),
    ("sleep_hr_avg", "sleep", SL + "avgHeartRate", None),
    ("sleep_resp_avg", "sleep", SL + "averageRespirationValue", None),
    ("sleep_resp_low", "sleep", SL + "lowestRespirationValue", None),
    ("sleep_resp_high", "sleep", SL + "highestRespirationValue", None),
    ("sleep_hrv_avg", "sleep", "avgOvernightHrv", None),
    ("sleep_bb_change", "sleep", "bodyBatteryChange", None),
    ("sleep_restless_moments", "sleep", "restlessMomentsCount", None),
    ("sleep_skin_temp_dev", "sleep", "avgSkinTempDeviationC", None),
    ("sleep_need_min", "sleep", SL + "sleepNeed.actual", None),
    ("sleep_need_baseline_min", "sleep", SL + "sleepNeed.baseline", None),
    ("sleep_need_feedback", "sleep", SL + "sleepNeed.feedback", None),
    ("sleep_need_training", "sleep", SL + "sleepNeed.trainingFeedback", None),
    ("sleep_need_hrv_adj", "sleep", SL + "sleepNeed.hrvAdjustment", None),
    ("sleep_need_history_adj", "sleep", SL + "sleepNeed.sleepHistoryAdjustment", None),
    ("sleep_need_nap_adj", "sleep", SL + "sleepNeed.napAdjustment", None),
    ("sleep_need_next_min", "sleep", SL + "nextSleepNeed.actual", None),
    ("nap_min", "sleep", SL + "napTimeSeconds", m),
    ("sleep_feedback", "sleep", SL + "sleepScoreFeedback", None),
    ("sleep_insight", "sleep", SL + "sleepScoreInsight", None),
    ("sleep_insight_personal", "sleep", SL + "sleepScorePersonalizedInsight", None),
    ("sleep_window_confirmed", "sleep", SL + "sleepWindowConfirmed", None),
    # enhanced_confirmed_final = lo detectó el reloj · manually_confirmed = el atleta editó la ventana en la app
    ("sleep_edit", "sleep", SL + "sleepWindowConfirmationType", None),
    # VFC (HRV)
    ("hrv_night", "hrv", "hrvSummary.lastNightAvg", None),
    ("hrv_night_high", "hrv", "hrvSummary.lastNight5MinHigh", None),
    ("hrv_week", "hrv", "hrvSummary.weeklyAvg", None),
    ("hrv_status", "hrv", "hrvSummary.status", None),
    ("hrv_feedback", "hrv", "hrvSummary.feedbackPhrase", None),
    ("hrv_base_low", "hrv", "hrvSummary.baseline.balancedLow", None),
    ("hrv_base_high", "hrv", "hrvSummary.baseline.balancedUpper", None),
    ("hrv_low_upper", "hrv", "hrvSummary.baseline.lowUpper", None),
    ("hrv_marker", "hrv", "hrvSummary.baseline.markerValue", r2),
    # training readiness (lectura de la mañana)
    ("readiness", "morning_training_readiness", "score", None),
    ("readiness_level", "morning_training_readiness", "level", None),
    ("readiness_feedback", "morning_training_readiness", "feedbackShort", None),
    ("readiness_feedback_long", "morning_training_readiness", "feedbackLong", None),
    ("readiness_sleep_score", "morning_training_readiness", "sleepScore", None),
    ("acute_load", "morning_training_readiness", "acuteLoad", None),
    ("recovery_h", "morning_training_readiness", "recoveryTime", lambda x: round(x / 60, 1)),
    ("recovery_change", "morning_training_readiness", "recoveryTimeChangePhrase", None),
    ("readiness_last", "training_readiness", "0.score", None),  # última lectura del día (baja tras entrenar)
    ("readiness_last_context", "training_readiness", "0.inputContext", None),
    ("rdy_hrv_week", "morning_training_readiness", "hrvWeeklyAverage", None),
    ("rdy_valid_sleep", "morning_training_readiness", "validSleep", None),
    ("rdy_sleep_pct", "morning_training_readiness", "sleepScoreFactorPercent", None),
    ("rdy_sleep", "morning_training_readiness", "sleepScoreFactorFeedback", None),
    ("rdy_sleep_hist_pct", "morning_training_readiness", "sleepHistoryFactorPercent", None),
    ("rdy_sleep_hist", "morning_training_readiness", "sleepHistoryFactorFeedback", None),
    ("rdy_recovery_pct", "morning_training_readiness", "recoveryTimeFactorPercent", None),
    ("rdy_recovery", "morning_training_readiness", "recoveryTimeFactorFeedback", None),
    ("rdy_hrv_pct", "morning_training_readiness", "hrvFactorPercent", None),
    ("rdy_hrv", "morning_training_readiness", "hrvFactorFeedback", None),
    ("rdy_acwr_pct", "morning_training_readiness", "acwrFactorPercent", None),
    ("rdy_acwr", "morning_training_readiness", "acwrFactorFeedback", None),
    ("rdy_stress_pct", "morning_training_readiness", "stressHistoryFactorPercent", None),
    ("rdy_stress", "morning_training_readiness", "stressHistoryFactorFeedback", None),
    # training status y carga
    ("ts_status", "training_status", TS + "trainingStatusFeedbackPhrase", phrase),
    ("ts_feedback", "training_status", TS + "trainingStatusFeedbackPhrase", None),
    ("ts_code", "training_status", TS + "trainingStatus", None),
    ("ts_since", "training_status", TS + "sinceDate", None),
    ("ts_paused", "training_status", TS + "trainingPaused", None),
    ("fitness_trend", "training_status", TS + "fitnessTrend", None),
    ("fitness_trend_sport", "training_status", TS + "fitnessTrendSport", None),
    ("load_acute", "training_status", TS + "acuteTrainingLoadDTO.dailyTrainingLoadAcute", None),
    ("load_chronic", "training_status", TS + "acuteTrainingLoadDTO.dailyTrainingLoadChronic", None),
    ("load_chronic_min", "training_status", TS + "acuteTrainingLoadDTO.minTrainingLoadChronic", r0),
    ("load_chronic_max", "training_status", TS + "acuteTrainingLoadDTO.maxTrainingLoadChronic", r0),
    ("acwr", "training_status", TS + "acuteTrainingLoadDTO.dailyAcuteChronicWorkloadRatio", None),
    ("acwr_pct", "training_status", TS + "acuteTrainingLoadDTO.acwrPercent", None),
    ("acwr_status", "training_status", TS + "acuteTrainingLoadDTO.acwrStatus", None),
    ("acwr_feedback", "training_status", TS + "acuteTrainingLoadDTO.acwrStatusFeedback", None),
    ("heat_accl_pct", "training_status", TS + "heatAltitudeAcclimationDTO.heatAcclimationPercentage", None),
    ("alt_accl_m", "training_status", TS + "heatAltitudeAcclimationDTO.altitudeAcclimation", None),
    ("load_aer_low", "training_status", TLB + "monthlyLoadAerobicLow", r0),
    ("load_aer_low_min", "training_status", TLB + "monthlyLoadAerobicLowTargetMin", r0),
    ("load_aer_low_max", "training_status", TLB + "monthlyLoadAerobicLowTargetMax", r0),
    ("load_aer_high", "training_status", TLB + "monthlyLoadAerobicHigh", r0),
    ("load_aer_high_min", "training_status", TLB + "monthlyLoadAerobicHighTargetMin", r0),
    ("load_aer_high_max", "training_status", TLB + "monthlyLoadAerobicHighTargetMax", r0),
    ("load_anaer", "training_status", TLB + "monthlyLoadAnaerobic", r0),
    ("load_anaer_min", "training_status", TLB + "monthlyLoadAnaerobicTargetMin", r0),
    ("load_anaer_max", "training_status", TLB + "monthlyLoadAnaerobicTargetMax", r0),
    ("load_balance", "training_status", TLB + "trainingBalanceFeedbackPhrase", None),
    ("vo2max", "training_status", "mostRecentVO2Max.generic.vo2MaxPreciseValue", None),
    ("vo2max_date", "training_status", "mostRecentVO2Max.generic.calendarDate", None),
    ("vo2max_category", "training_status", "mostRecentVO2Max.generic.maxMetCategory", None),
    ("vo2max_cycling", "training_status", "mostRecentVO2Max.cycling.vo2MaxPreciseValue", None),
    ("vo2max_today", "max_metrics", "0.generic.vo2MaxPreciseValue", None),
    ("endurance_score", "endurance_score", "enduranceScoreDTO.overallScore", None),
    ("hill_score", "hill_score", "hillScoreDTOList.0.overallScore", None),
    # cuerpo
    ("weight_kg", "weigh_ins", "dateWeightList.-1.weight", km),
    ("weight_source", "weigh_ins", "dateWeightList.-1.sourceType", None),
    ("weight_delta_kg", "weigh_ins", "dateWeightList.-1.weightDelta", km),
    ("bmi", "body_composition", "totalAverage.bmi", r1),
    ("body_fat_pct", "body_composition", "totalAverage.bodyFat", r1),
    ("body_water_pct", "body_composition", "totalAverage.bodyWater", r1),
    ("muscle_kg", "body_composition", "totalAverage.muscleMass", km),
    ("bone_kg", "body_composition", "totalAverage.boneMass", km),
    ("bp_systolic", "blood_pressure", "measurementSummaries.0.highSystolic", None),
    ("bp_diastolic", "blood_pressure", "measurementSummaries.0.highDiastolic", None),
    ("fitness_age", "fitness_age", "fitnessAge", r1),
    ("fitness_age_prev", "fitness_age", "previousFitnessAge", r1),
    ("fitness_age_achievable", "fitness_age", "achievableFitnessAge", r1),
    ("age", "fitness_age", "chronologicalAge", None),
    ("fa_bmi", "fitness_age", "components.bmi.value", r1),
    ("fa_bmi_target", "fitness_age", "components.bmi.targetValue", r1),
    ("fa_rhr", "fitness_age", "components.rhr.value", None),
    ("fa_vigorous_days", "fitness_age", "components.vigorousDaysAvg.value", r1),
    ("fa_vigorous_days_target", "fitness_age", "components.vigorousDaysAvg.targetValue", r1),
    ("fa_rhr_target", "fitness_age", "components.rhr.targetValue", None),
    ("fa_vigorous_min", "fitness_age", "components.vigorousMinutesAvg.value", r1),
    ("fa_vigorous_min_target", "fitness_age", "components.vigorousMinutesAvg.targetValue", r1),
    # hidratación y hábitos
    ("water_ml", "hydration", "valueInML", r0),
    ("water_goal_ml", "hydration", "goalInML", r0),
    ("sweat_loss_ml", "hydration", "sweatLossInML", r0),
    ("water_activity_ml", "hydration", "activityIntakeInML", r0),
    ("lifestyle_done", "lifestyle", "completionStats.-1.completedTracking", None),
    # hábitos marcados en Garmin (duchas frías, cafeína…): nombres con sí / con no
    ("lifestyle_yes", "lifestyle", "dailyLogsReport", lambda l: habits(l, "YES")),
    ("lifestyle_no", "lifestyle", "dailyLogsReport", lambda l: habits(l, "NO")),
    ("lifestyle_total", "lifestyle", "completionStats.-1.totalTracking", None),
]

SUM = "summary"
DTO = "activity"
ACTIVITY_FIELDS = [
    ("activity_id", SUM, "activityId", None),
    ("start_local", SUM, "startTimeLocal", None),
    ("type", SUM, "activityType.typeKey", None),
    ("name", SUM, "activityName", None),
    ("notes", DTO, "description", None),  # nota que el atleta escribe en la actividad (app o web)
    ("event_type", SUM, "eventType.typeKey", None),
    ("location", SUM, "locationName", None),
    ("workout_id", SUM, "workoutId", None),
    ("manual", SUM, "manualActivity", None),
    ("is_pr", SUM, "pr", None),
    ("distance_m", SUM, "distance", r1),
    ("duration_min", SUM, "duration", m),
    ("moving_min", SUM, "movingDuration", m),
    ("elapsed_min", SUM, "elapsedDuration", m),
    ("laps", SUM, "lapCount", None),
    ("avg_hr", SUM, "averageHR", None),
    ("max_hr", SUM, "maxHR", None),
    ("min_hr", DTO, "summaryDTO.minHR", None),
    ("recovery_hr", DTO, "summaryDTO.recoveryHeartRate", None),
    ("hrz1_min", SUM, "hrTimeInZone_1", m),
    ("hrz2_min", SUM, "hrTimeInZone_2", m),
    ("hrz3_min", SUM, "hrTimeInZone_3", m),
    ("hrz4_min", SUM, "hrTimeInZone_4", m),
    ("hrz5_min", SUM, "hrTimeInZone_5", m),
    ("training_load", SUM, "activityTrainingLoad", r0),
    ("aerobic_te", SUM, "aerobicTrainingEffect", r1),
    ("anaerobic_te", SUM, "anaerobicTrainingEffect", r1),
    ("te_label", SUM, "trainingEffectLabel", None),
    ("aerobic_te_msg", SUM, "aerobicTrainingEffectMessage", None),
    ("anaerobic_te_msg", SUM, "anaerobicTrainingEffectMessage", None),
    # lo que el atleta anota en el reloj al terminar
    ("feel", DTO, "summaryDTO.directWorkoutFeel", None),   # 0 muy débil · 25 débil · 50 normal · 75 fuerte · 100 muy fuerte
    ("rpe", DTO, "summaryDTO.directWorkoutRpe", tenth),    # esfuerzo percibido 1-10
    ("calories", SUM, "calories", r0),
    ("bmr_calories", SUM, "bmrCalories", r0),
    ("water_est_ml", SUM, "waterEstimated", r0),
    ("bb_change", SUM, "differenceBodyBattery", None),
    ("im_moderate", SUM, "moderateIntensityMinutes", None),
    ("im_vigorous", SUM, "vigorousIntensityMinutes", None),
    ("avg_speed_ms", SUM, "averageSpeed", r2),
    ("moving_speed_ms", DTO, "summaryDTO.averageMovingSpeed", r2),
    ("max_speed_ms", SUM, "maxSpeed", r2),
    # natación
    ("pool_length_m", SUM, "poolLength", cm),
    ("active_lengths", SUM, "activeLengths", None),
    ("strokes", SUM, "strokes", r0),
    ("strokes_per_length", SUM, "avgStrokes", r1),
    ("stroke_dist_m", SUM, "avgStrokeDistance", lambda v: cm(v) or None),  # DPS según Garmin (cm; 0 en piscina)
    ("swolf", SUM, "averageSwolf", r0),
    ("swim_cadence", SUM, "averageSwimCadenceInStrokesPerMinute", r0),
    ("swim_cadence_max", SUM, "maxSwimCadenceInStrokesPerMinute", r0),
    ("fastest_100m", SUM, "fastestSplit_100", pace),  # tiempo del mejor tramo (m:ss)
    ("fastest_400m", SUM, "fastestSplit_400", pace),  # tiempo del mejor tramo (m:ss)
    ("fastest_750m", SUM, "fastestSplit_750", pace),  # tiempo del mejor tramo (m:ss)
    ("fastest_1000m", SUM, "fastestSplit_1000", pace),  # tiempo del mejor tramo (m:ss)
    ("fastest_1500m", SUM, "fastestSplit_1500", pace),  # tiempo del mejor tramo (m:ss)
    ("fastest_1609m", SUM, "fastestSplit_1609", pace),  # tiempo del mejor tramo (m:ss)
    ("fastest_5000m", SUM, "fastestSplit_5000", pace),  # tiempo del mejor tramo (m:ss)
    # carrera / potencia / terreno
    ("run_cadence", SUM, "averageRunningCadenceInStepsPerMinute", r0),
    ("run_cadence_max", SUM, "maxRunningCadenceInStepsPerMinute", r0),
    ("stride_m", SUM, "avgStrideLength", cm),
    ("steps", SUM, "steps", None),
    ("gct_ms", SUM, "avgGroundContactTime", r0),
    ("vert_osc_cm", SUM, "avgVerticalOscillation", r1),
    ("vert_ratio", SUM, "avgVerticalRatio", r1),
    ("gap_speed_ms", SUM, "avgGradeAdjustedSpeed", r2),
    ("avg_power", SUM, "avgPower", r0),
    ("max_power", SUM, "maxPower", r0),
    ("norm_power", SUM, "normPower", r0),
    ("work_kj", DTO, "summaryDTO.totalWork", r0),
    ("pwz1_min", SUM, "powerTimeInZone_1", m),
    ("pwz2_min", SUM, "powerTimeInZone_2", m),
    ("pwz3_min", SUM, "powerTimeInZone_3", m),
    ("pwz4_min", SUM, "powerTimeInZone_4", m),
    ("pwz5_min", SUM, "powerTimeInZone_5", m),
    ("elev_gain", SUM, "elevationGain", r0),
    ("elev_loss", SUM, "elevationLoss", r0),
    ("elev_min", SUM, "minElevation", r0),
    ("elev_max", SUM, "maxElevation", r0),
    ("elev_avg", SUM, "avgElevation", r0),
    ("vert_speed_avg", SUM, "avgVerticalSpeed", r2),
    ("vert_speed_max", SUM, "maxVerticalSpeed", r2),
    ("vo2max", SUM, "vO2MaxValue", None),
    # respiración / estrés / temperatura durante la actividad
    ("resp_avg", SUM, "avgRespirationRate", r1),
    ("resp_min", SUM, "minRespirationRate", r1),
    ("resp_max", SUM, "maxRespirationRate", r1),
    ("stress_avg", SUM, "avgStress", r0),
    ("stress_start", SUM, "startStress", r0),
    ("stress_end", SUM, "endStress", r0),
    ("stress_diff", SUM, "differenceStress", r0),
    ("stress_max", SUM, "maxStress", r0),
    ("temp_avg", DTO, "summaryDTO.averageTemperature", r1),
    ("temp_min", SUM, "minTemperature", r1),
    ("temp_max", SUM, "maxTemperature", r1),
    ("start_lat", SUM, "startLatitude", None),
    ("start_lon", SUM, "startLongitude", None),
    # fuerza
    ("sets", SUM, "activeSets", None),
    ("sets_total", SUM, "totalSets", None),
    ("reps", SUM, "totalReps", None),
    ("exercises", SUM, "summarizedExerciseSets", exercises),  # ejercicio series×reps peso máx
    ("volume_kg", SUM, "summarizedExerciseSets", volume_kg),
    # tiempo meteorológico
    ("w_temp_c", "weather", "temp", f2c),  # Garmin la da en °F
    ("w_feels_c", "weather", "apparentTemp", f2c),
    ("w_dew_c", "weather", "dewPoint", f2c),
    ("w_humidity", "weather", "relativeHumidity", None),
    ("w_wind_kmh", "weather", "windSpeed", knots),  # Garmin la da en nudos (estación METAR); comprobado con la app
    ("w_gust_kmh", "weather", "windGust", knots),
    ("w_wind_dir", "weather", "windDirectionCompassPoint", None),
    ("w_desc", "weather", "weatherTypeDTO.desc", None),
    ("w_station", "weather", "weatherStationDTO.name", None),
    # material
    ("gear", "gear", "0.displayName", None),
    ("gear_model", "gear", "0.customMakeModel", None),
]


def zones(items, sport, floors=5):
    z = next((x for x in items if x.get("sport") == sport), None)
    if not z:
        return None
    return " · ".join(f"Z{i} {r0(z[f'zone{i}Floor'])}" for i in range(1, floors + 1) if z.get(f"zone{i}Floor"))


def zone_meta(items, sport):
    z = next((x for x in items if x.get("sport") == sport), None)
    if not z:
        return None
    return (f"método {z.get('trainingMethod')} · FCmáx {z.get('maxHeartRateUsed')} · FC reposo {z.get('restingHeartRateUsed')}"
            f" · umbral {z.get('lactateThresholdHeartRateUsed')}")


def sod(s):  # segundos desde medianoche -> HH:MM
    return f"{int(s) // 3600:02d}:{int(s) % 3600 // 60:02d}"


WEEK = ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"]
DAY_ES = dict(zip(WEEK, ["lu", "ma", "mi", "ju", "vi", "sá", "do"]))


def sleep_windows(items, key):
    """Horario de sueño por días (userSleepWindows) -> "do–ju 22:30 · vi–sá 23:55".
    Garmin etiqueta cada ventana con el día en que te DESPIERTAS: la hora de acostarse
    (start) se muestra con el día en que te acuestas (el anterior), la de despertar con el suyo."""
    by = {w["sleepWindowFrequency"]: sod(w[key]) for w in items}
    if not any(d in by for d in WEEK):
        return by.get("DAILY")
    bed = key.startswith("start")
    order = WEEK[-1:] + WEEK[:-1] if bed else WEEK  # acostarse: semana de domingo a sábado
    groups = []  # [[día inicial, día final, hora]]
    for d in order:
        v = by.get(WEEK[(WEEK.index(d) + 1) % 7] if bed else d)  # ventana del día en que despiertas
        if groups and groups[-1][2] == v:
            groups[-1][1] = d
        else:
            groups.append([d, d, v])
    return " · ".join(f"{DAY_ES[a]}{'' if a == b else '–' + DAY_ES[b]} {v}" for a, b, v in groups)


BIO = "biometricProfile."
UD = "userData."
# Foto del perfil (data/raw/profile/<fecha>/): umbrales, zonas y predicciones actuales
PROFILE_FIELDS = [
    ("css_pace_100m", "personal_information", BIO + "criticalSwimSpeed", lambda v: pace(100 / (v / 1000))),  # mm/s
    ("css_ms", "personal_information", BIO + "criticalSwimSpeed", lambda v: round(v / 1000, 3)),
    ("lthr", "personal_information", BIO + "lactateThresholdHeartRate", r0),
    ("vo2max_run", "personal_information", BIO + "vo2Max", None),
    ("vo2max_cycling", "personal_information", BIO + "vo2MaxCycling", None),
    ("vo2max_rowing", "personal_information", BIO + "vo2MaxRowing", None),
    ("ftp_cycling", "personal_information", BIO + "functionalThresholdPower", None),
    ("weight_kg", "personal_information", BIO + "weight", km),
    ("height_cm", "personal_information", BIO + "height", r0),
    ("activity_class", "personal_information", BIO + "activityClass", None),
    ("age", "personal_information", "userInfo.age", None),
    ("lt_pace_km", "lactate_threshold", "speed_and_heart_rate.speed", lambda v: pace(1000 / (v * 10))),  # 0,1 m/s
    ("lt_hr", "lactate_threshold", "speed_and_heart_rate.heartRate", None),
    ("lt_date", "lactate_threshold", "speed_and_heart_rate.calendarDate", lambda v: v[:10]),
    ("run_ftp_w", "lactate_threshold", "power.functionalThresholdPower", None),
    ("run_ftp_w_kg", "lactate_threshold", "power.powerToWeight", r2),
    ("run_ftp_stale", "lactate_threshold", "power.isStale", None),
    ("race_5k", "race_predictions", "time5K", hms),
    ("race_10k", "race_predictions", "time10K", hms),
    ("race_half", "race_predictions", "timeHalfMarathon", hms),
    ("race_marathon", "race_predictions", "timeMarathon", hms),
    ("hr_zones_default", "heart_rate_zones", "", lambda l: zones(l, "DEFAULT")),
    ("hr_zones_default_meta", "heart_rate_zones", "", lambda l: zone_meta(l, "DEFAULT")),
    ("hr_zones_swim", "heart_rate_zones", "", lambda l: zones(l, "SWIMMING")),
    ("hr_zones_swim_meta", "heart_rate_zones", "", lambda l: zone_meta(l, "SWIMMING")),
    ("hr_zones_run", "heart_rate_zones", "", lambda l: zones(l, "RUNNING")),
    ("hr_zones_cycling", "heart_rate_zones", "", lambda l: zones(l, "CYCLING")),
    ("power_zones_run", "power_zones", "", lambda l: zones(l, "RUNNING", 7)),
    ("threshold_hr_autodetect", "user_profile", UD + "thresholdHeartRateAutoDetected", None),
    ("im_calc_method", "user_profile", UD + "intensityMinutesCalcMethod", None),
    ("im_zone_moderate", "user_profile", UD + "moderateIntensityMinutesHrZone", None),
    ("im_zone_vigorous", "user_profile", UD + "vigorousIntensityMinutesHrZone", None),
    # userSleep.sleepTime/wakeTime es el horario antiguo único: no cambia al editar el horario por días de la app
    ("sleep_window", "user_profile", "userSleepWindows", lambda l: sleep_windows(l, "startSleepTimeSecondsFromMidnight")),
    ("wake_window", "user_profile", "userSleepWindows", lambda l: sleep_windows(l, "endSleepTimeSecondsFromMidnight")),
    ("hand", "user_profile", UD + "handedness", None),
]


def extract(folder: Path, fields: list) -> dict:
    cache, row = {}, {}
    for col, fname, path, fn in fields:
        if fname not in cache:
            p = folder / f"{fname}.json"
            try:
                cache[fname] = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
            except ValueError:
                cache[fname] = None
        v = pick(cache[fname], path)
        if v is not None and fn:
            try:
                v = fn(v)
            except (TypeError, ValueError):
                v = None
        row[col] = v
    return row


# --- cobertura -------------------------------------------------------------------
# Campos que no son métricas (ids, fechas, formato, capacidades del reloj…).
IGNORE_FIELD = re.compile(
    r"(^|[.\]])(\w*(Id|PK|Pk|UUID|Uuid|uuid|GMT|Gmt|Local|Timestamp|TimeStamp|Date|Version|version|Index|index"
    r"|Url|URL|Capable|Offset|timestamp|Origin|Descriptors?|DescriptorDTOList|DTOList)|id|key|from|until|userId|deviceId"
    r"|source|privacy|timezoneOffset|calendarDate|lastUpdated|stale|priority|potentialAge|improvementValue"
    r"|numOfWeeksForIm|optimalStart|optimalEnd|idealStartInSeconds|idealEndInSeconds|ageGroup|retro"
    r"|displayedForTheDay|preferredActivityTracker|deviceRemCapable|sleepFromDevice|sleepWindowConfirmationType"
    r"|respirationVersion|respirationAlgorithmVersion|bodyBatteryVersion|inputContext|primaryActivityTracker"
    r"|primaryTrainingDevice|showSelector|recordedDevices.*|typeId|parentTypeId|isHidden|restricted|trimmable"
    r"|sortOrder|factor|unitId|unitKey|includes\w+|privacyProtected|rule\.typeKey|remSleepData|skinTempDataExists"
    r"|hasPolyline|hasSplits|hasVideo|hasHeatMap|hasIntensityIntervals|favorite|isFavorite|parent|isParent"
    r"|purposeful|isPurposeful|atpActivity|isAtpActivity|autoCalcCalories|isAutoCalcCalories|decoDive|isDecoDive"
    r"|elevationCorrected|isElevationCorrected|qualifyingDive|manufacturer|userPro|userRoles|beginTimestamp"
    r"|sportTypeId|timeZoneId|isManualActivity|isPR|feedbackType|shortFeedback|napSource|napFeedback"
    r"|endLatitude|endLongitude|latitude|longitude|issueDate|windDirection|weatherStationDTO\.id|maxDoubleCadence"
    r"|maxDistanceWithPrecision|trainingEffect|duration|durationInMilliseconds|wellnessDistanceMeters"
    r"|wellnessKilocalories|netRemainingKilocalories|restingCaloriesFromActivity|userFloorsAscendedGoal"
    r"|floorsAscendedInMeters|floorsDescendedInMeters|measurableAsleepDuration|measurableAwakeDuration"
    r"|latestRespirationValue|stressDuration|stressPercentage|totalStressDuration|\w+StressPercentage"
    r"|\w+Kilocalories|gearMakeName|gearModelName|gearTypeName|gearStatusName|maximumMeters|notified"
    r"|dateBegin|createDate|updateDate)$")

# Ficheros enteros que no alimentan columnas (con el motivo). Se leen en bruto o en el informe.
IGNORE_FILE = {
    "stats_and_body": "= user_summary + peso (duplicado)",
    "heart_rates": "serie intradía; resumen ya en user_summary",
    "rhr": "duplicado de user_summary",
    "stress": "serie intradía; resumen ya en user_summary",
    "all_day_stress": "serie intradía; resumen ya en user_summary",
    "body_battery": "serie intradía + eventos; resumen ya en user_summary",
    "body_battery_events": "eventos (sueño, siestas, actividades): leer en bruto si hace falta",
    "floors": "serie intradía; totales en user_summary",
    "steps": "serie cada 15 min; total en user_summary",
    "all_day_events": "actividades autodetectadas (Move IQ): leer en bruto si hace falta",
    "splits": "por vuelta y largo: sección de brazada del informe + bruto",
    "typed_splits": "por tramo (trabajo/descanso): bruto",
    "split_summaries": "resumen por tipo de tramo: bruto",
    "details": "series por segundo (FC, ritmo…): bruto",
    "hr_zones": "límites de zona de la actividad; minutos por zona ya en summary",
    "power_zones": "límites de zona de potencia; minutos ya en summary",
    "exercise_sets": "series de fuerza: sección de fuerza del informe + bruto",
    "original": "FIT original",
    # perfil
    "devices": "capacidades del reloj (cientos de flags), no métricas",
    "userprofile_settings": "formatos de fecha/hora/unidades",
    "earned_badges": "insignias",
    "workouts": "biblioteca de entrenos: la usa workouts.py",
    "goals": "objetivos de la app Garmin (vacío)",
    "personal_records": "récords sin etiqueta de tipo en la API: leer en bruto",
    "cycling_ftp": "sin bici con potencia",
    "gear": "material: se lee en bruto (el de cada actividad sí va en la columna gear)",
    "training_plans": "planes de Garmin Coach: leer en bruto",
}
# Campos de activity.json (summaryDTO) que repiten lo que ya sale de summary.json
DUP_ACTIVITY_DTO = re.compile(
    r"^summaryDTO\.(activityTrainingLoad|aerobicTrainingEffectMessage|anaerobicTrainingEffect\w*|averageHR"
    r"|averageRunCadence|averageSWOLF|averageSpeed|averageStrokeDistance|averageStrokes|averageSwimCadence"
    r"|avgElevation|avgGradeAdjustedSpeed|avgRespirationRate|avgStress|avgVerticalSpeed|bmrCalories|calories"
    r"|differenceBodyBattery|differenceStress|distance|elapsedDuration|elevationGain|elevationLoss|endStress"
    r"|groundContactTime|maxElevation|maxHR|maxPower|maxRespirationRate|maxRunCadence|maxSpeed|maxStress"
    r"|maxSwimCadence|maxTemperature|maxVerticalSpeed|minElevation|minPower|minRespirationRate|minTemperature"
    r"|moderateIntensityMinutes|movingDuration|normalizedPower|numberOfActiveLengths|poolLength|startStress"
    r"|startTimeLocal|steps|strideLength|totalNumberOfStrokes|trainingEffectLabel|verticalOscillation"
    r"|verticalRatio|vigorousIntensityMinutes|waterEstimated|averagePower|startLatitude|startLongitude)$"
    r"|^(activityName|activityTypeDTO\.typeKey|eventTypeDTO\.typeKey|locationName|splitSummaries\[\].*"
    r"|isMultiSportParent|accessControlRuleDTO.*|timeZoneUnitDTO.*|userProfileId|connectIQMeasurements.*"
    r"|metadataDTO\..*|summaryDTO\.(minActivityLapDuration|activeSets|totalExerciseReps))$")

# Descartes por fichero: duplicados de otra fuente ya leída o datos sin valor (con el motivo).
IGNORE_PATH = {
    "activity": DUP_ACTIVITY_DTO,  # repite summary.json; metadatos de la app
    "summary": re.compile(r"^(owner\w*|privacy\..*|splitSummaries\[\]\..*|minActivityLapDuration)$"),  # dueño, privacidad; tramos = split_summaries
    "body_composition": re.compile(r"^(dateWeightList\[\]\..*|totalAverage\.weight)$"),  # peso = weigh_ins
    "intensity_minutes": re.compile(r"^(endDayMinutes|startDayMinutes|moderateMinutes|vigorousMinutes)$"),  # = user_summary
    "max_metrics": re.compile(r"^\[\]\.generic\.(vo2MaxValue|maxMetCategory|sport|subSport)$"),  # redondeo del valor preciso; etiqueta del deporte
    "morning_training_readiness": re.compile(r"^timestamp$"),
    "respiration": re.compile(r"^(avgTomorrowSleepRespirationValue|avgWakingRespirationValue|highestRespirationValue"
                              r"|lowestRespirationValue|respirationAveragesValueDescriptorDTOList.*)$"),  # = user_summary / sueño
    "sleep": re.compile(r"^(dailySleepDTO\.dailyNapDTOS\[\]\..*|dailySleepDTO\.nextSleepNeed\.(?!actual).*|hrvStatus"
                        r"|restingHeartRate|hrvData.*|sleepLevels.*|sleepRestlessMoments.*|breathingDisruptionData.*"
                        r"|wellnessEpochRespiration.*)$"),  # series, duplicados de hrv/user_summary, necesidad de mañana
    "spo2": re.compile(r"^spO2ValueDescriptorsDTOList.*$"),
    "user_summary": re.compile(r"^(displayName|latestSpo2|lowestSpo2|\w*DynamicFeedbackEvent\.(bodyBatteryLevel|feedbackShortType))$"),  # = spo2 / feedbackLongType
    "training_status": re.compile(r"^(mostRecentVO2Max\.\w+\.(vo2MaxValue|sport|subSport)"
                                  r"|mostRecentTrainingStatus\.latestTrainingStatusData\.\*\.(sport|subSport))$"),  # redondeo; etiqueta del deporte
    "weigh_ins": re.compile(r"^(dateWeightList\[\]\.(date|bmi)|totalAverage\.(weight|bmi))$"),  # IMC = body_composition
    "hrv": re.compile(r"^hrvReadings.*$"),  # serie nocturna
    "training_readiness": re.compile(r"^\[\]\.(?!score$|inputContext$).*$"),  # el detalle = morning_training_readiness
    # perfil: datos personales/formato duplicados en personal_information
    "user_profile": re.compile(r"^(userData\.(activityLevel|birthDate|firstDayOfWeek\..*|gender|golfDistanceUnit"
                               r"|heartRateFormat\..*|powerFormat\..*|height|weight|hydration\w*|hydrationContainers.*"
                               r"|lactateThresholdHeartRate|lactateThresholdSpeed|measurementSystem|timeFormat"
                               r"|vo2MaxRunning|firstbeat\w*)|userSleep\.\w+|userSleepWindows.*)$"),  # userSleep = horario único antiguo (ver sleep_window)
    "personal_information": re.compile(r"^(birthDate|gender|locale|timeZone|userInfo\.(?!age$).*)$"),
    "lactate_threshold": re.compile(r"^(power\.(origin|sport|weight|ftpCreateTime|weightCreateTime)"
                                    r"|speed_and_heart_rate\.(sequence|userProfilePK))$"),
    "race_predictions": re.compile(r"^(from|to)CalendarDate$"),
    "lifestyle": re.compile(r"^dailyLogsReport\[\]\.(category|measurementType|sleepRelated)$"),
}


def norm(path: str) -> str:
    """Ruta del mapa -> forma de la cobertura: índices y '*' pasan a '[]' / '*'."""
    return re.sub(r"(^|\.)-?\d+(?=\.|$)", "[]", path)


def walk(o, p: str, out: set) -> None:
    if isinstance(o, dict):
        for k, v in o.items():
            k = "*" if str(k).isdigit() else k
            walk(v, f"{p}.{k}" if p else k, out)
    elif isinstance(o, list):
        if o and all(isinstance(x, dict) for x in o) and len(o) <= 12:
            for x in o:
                walk(x, p + "[]", out)
        # listas de números o listas largas = series: se quedan en bruto
    elif o is not None and o != "" and o is not False:
        out.add(p)


def coverage() -> dict:
    """{fichero: {"files": n, "mapped": set, "unmapped": Counter}} sobre todo data/raw."""
    mapped = collections.defaultdict(set)
    for fields in (DAILY_FIELDS, ACTIVITY_FIELDS, PROFILE_FIELDS):
        for _, fname, path, _ in fields:
            mapped[fname].add(norm(path))
    res = {}
    snaps = sorted(RAW.glob("profile/*"))
    groups = [("daily", RAW.glob("daily/*/*/*.json")), ("activities", RAW.glob("activities/*/*/*.json")),
              ("profile", snaps[-1].glob("*.json") if snaps else [])]
    for kind, files in groups:
        for f in files:
            name = f.stem
            if name in IGNORE_FILE:
                continue
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except ValueError:
                continue
            found = set()
            walk(data, "", found)
            r = res.setdefault(name, {"kind": kind, "files": 0, "mapped": set(), "unmapped": collections.Counter()})
            r["files"] += 1
            for p in found:
                hit = next((mp for mp in mapped[name]
                            if p == mp or p.startswith((mp + ".", mp + "[]")) or (mp == "" and p)), None)
                if hit is not None:  # "" (fichero entero) también cuenta
                    r["mapped"].add(hit or "(fichero entero)")
                elif IGNORE_FIELD.search(p) or (name in IGNORE_PATH and IGNORE_PATH[name].search(p)):
                    continue
                else:
                    r["unmapped"][p] += 1
    return res


def write_coverage(res: dict) -> int:
    total = sum(len(r["unmapped"]) for r in res.values())
    lines = ["# Cobertura de métricas de Garmin",
             "",
             f"_Generado por `scripts/garmin_fields.py coverage` el {dt.date.today()} sobre todo `data/raw/`._",
             "",
             f"**Campos con datos sin leer: {total}**" + (" ✅" if not total else " ⚠️ → mapearlos o descartarlos con motivo en `garmin_fields.py`"),
             "",
             "| fichero | ficheros | campos leídos | sin leer |",
             "|---|---|---|---|"]
    for name in sorted(res):
        r = res[name]
        lines.append(f"| {name} | {r['files']} | {len(r['mapped'])} | {len(r['unmapped'])} |")
    for name in sorted(res):
        if res[name]["unmapped"]:
            lines += ["", f"## {name} — sin leer", ""]
            lines += [f"- `{p}` ({n} ficheros)" for p, n in sorted(res[name]["unmapped"].items())]
    lines += ["", "## Ficheros que no alimentan columnas (a propósito)", ""]
    lines += [f"- `{k}`: {v}" for k, v in IGNORE_FILE.items()]
    COVERAGE.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return total


def selftest() -> None:
    d = {"a": [{"b": 1}, {"b": 2}], "m": {"123": {"x": 5}}, "l": [3, 4]}
    assert pick(d, "a.0.b") == 1 and pick(d, "a.-1.b") == 2 and pick(d, "a.5.b") is None
    assert pick(d, "m.*.x") == 5 and pick(d, "nope.x") is None and pick([{"q": 1}], "0.q") == 1
    assert norm("a.-1.b") == "a[].b" and norm("0.generic.v") == "[].generic.v" and norm("m.*.x") == "m.*.x"
    found = set()
    walk(d, "", found)
    assert found == {"a[].b", "m.*.x"}, found  # la lista de números es una serie: no cuenta
    walk([{"c": 1}], "", found)
    assert "[].c" in found
    assert IGNORE_FIELD.search("dailySleepDTO.sleepStartTimestampGMT") and not IGNORE_FIELD.search("hrvSummary.lastNightAvg")
    assert phrase("PRODUCTIVE_6") == "PRODUCTIVE" and tenth(70) == 7.0
    sets = [{"category": "SQUAT", "subCategory": "GOBLET_SQUAT", "sets": 3, "reps": 36, "maxWeight": 18000, "volume": 648000},
            {"category": "WARM_UP", "sets": 1, "reps": 0, "volume": 0},
            {"category": "PLANK", "subCategory": "SIDE_PLANK", "sets": 4, "reps": 0, "duration": 120000.0}]
    assert exercises(sets) == "Goblet squat 3×36 18 kg · Side plank 4×30 s" and volume_kg(sets) == 648 and exercises([]) is None
    cols = [f[0] for f in DAILY_FIELDS]
    assert len(cols) == len(set(cols)), "columna diaria repetida"
    cols = [f[0] for f in ACTIVITY_FIELDS]
    assert len(cols) == len(set(cols)), "columna de actividad repetida"
    print("selftest OK")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg == "selftest":
        selftest()
    elif arg == "coverage":
        n = write_coverage(coverage())
        print(f"cobertura: {n} campos con datos sin leer → athlete/data/COVERAGE.md")
        sys.exit(1 if n and "--check" in sys.argv else 0)
    else:
        sys.exit(__doc__)
