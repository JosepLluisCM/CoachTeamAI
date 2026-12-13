# Swim Workout Mappings — Canonical Reference

**This is the source of truth for creating Garmin swim workouts.** All values were
reverse-engineered and **verified against a live Garmin account (25 m pool)** and
confirmed in the Garmin Connect app. Read this file before creating or editing any
swim workout, or before changing the swim builder.

---

## 🟢 Golden rules (do not skip)

1. **Always create swims with the `create_swim_workout` tool / `build_swim_json()`.**
   It maps friendly names → the exact Garmin numeric IDs deterministically, so the
   workout reaches the watch exactly as planned. Never lose a detail this way.
2. **Never hand-roll swim JSON via `upload_workout`.** That bypasses the verified
   mappings and risks wrong IDs (e.g. a rest that becomes a heart-rate target).
3. **The Garmin app is ground truth.** API read-backs can show fields the app
   ignores (e.g. HR targets on swims). Verify behavior in the app, not by re-reading.
4. **Consult THIS file** for any swim work; keep it in sync with `workout_builders.py`.

---

## `create_swim_workout` interface

```
create_swim_workout(name, steps, pool_length_m=25.0, description=None)
```

`steps` is an ordered list of dicts. Each has a `kind`:

### Swim blocks — `kind`: `warmup` | `interval` | `cooldown` | `recovery`
Provide exactly ONE end condition:
- `distance_m` (float) — meters, **must be a positive multiple of 50**
- `duration` (str/int) — `"mm:ss"` or seconds
- `lap_button` (bool) — end on lap-button press

Optional:
- `stroke` (str) — default `freestyle` (see table)
- `drill_type` (str) — `kick` | `pull` | `drill` | `none` (independent of stroke)
- `equipment` (str) — see table
- `description` (str) — free text shown on the watch (**required if drill_type is set**)
- Intensity (set **at most one**): `pace_per_100m` ("mm:ss"/sec) · `pace_mps` (m/s) ·
  `effort` (str) · `css_offset` (int sec) · `hr_zone` ("Z1".."Z5" — **ignored by Garmin for swim**)

### Rest steps — `kind`: `rest`
Provide exactly one (**never lap_button**):
- `rest_seconds` (float) — fixed countdown rest ("rest 0:30")
- `send_off_seconds` (float) — send-off / interval clock ("on 1:30")

### Repeat groups — `kind`: `repeat`
- `iterations` (int)
- `skip_last_rest` (bool) — drop the trailing rest on the final repeat. **Guard (2026-09-28): forced ON whenever the repeat ends in a rest**; the rest after the set goes outside the repeat
- `steps` (list) — nested step dicts (same format)

---

## Mapping tables (verified)

### Sport
`sportTypeId = 4`, `sportTypeKey = "swimming"`.
⚠️ Using `3` gets normalized to `"other"` — always 4.

### Stroke (`strokeTypeId`) — 10 valid; 11+ normalize to 0
| builder key | id | Garmin key |
|---|---|---|
| `choice` | 1 | any_stroke |
| `backstroke` | 2 | backstroke |
| `breaststroke` | 3 | breaststroke |
| `drill` | 4 | drill |
| `butterfly` | 5 | fly |
| `freestyle` | 6 | free |
| `im` | 7 | individual_medley |
| `mixed` | 8 | mixed |
| `im_by_round` | 9 | individual_medley_by_round |
| `reverse_im_by_round` | 10 | reverse_individual_medley_by_round |

> The displayed value keys off the numeric **id**; the string key is cosmetic.

### Drill subtype (`drillType` — OBJECT `{"drillTypeId": N}`)
Independent of stroke: the app keeps the real stroke (e.g. free) and marks the
variant via `drillType`. ⚠️ Sending `drillType` as an **int** returns API 500 — must
be an object. `none`/omitted = a regular swim (no `drillType`).
| builder key | id |
|---|---|
| `none` | 0 (omit) |
| `kick` | 1 |
| `pull` | 2 |
| `drill` | 3 |
(4+ normalize to 0.)

### Equipment (`equipmentTypeId`)
| builder key | id | Garmin key on read |
|---|---|---|
| `none` | 0 | — |
| `swim_fins` | 1 | fins |
| `swim_kickboard` | 2 | kickboard |
| `swim_paddles` | 3 | paddles |
| `swim_pull_buoy` | 4 | pull_buoy |
| `swim_snorkel` | 5 | snorkel |

### Step type (`stepTypeId`)
warmup=1 · cooldown=2 · interval=3 · recovery=4 · rest=5 · repeat=6 · **main=8**

**App label per type (swim context — verified live 2026-05-29):**
| `kind` | `stepTypeId` | Label in Garmin app | When to use |
|---|---|---|---|
| `warmup` | 1 | Warm Up | standalone warmup block |
| `cooldown` | 2 | Cool Down | standalone cooldown block |
| `interval` | 3 | **Swim** | drills, kick sets, supplementary swim blocks |
| `recovery` | 4 | Recovery | active recovery swim |
| `rest` | 5 | Rest | timed rest / send-off |
| `repeat` | 6 | — | repeat group (internal) |
| `main` | **8** | **Main** | core set intervals, continuous main swims |

⚠️ Using `kind: "interval"` (id 3) for main work shows as "Swim" — use `kind: "main"` for the core of the session.

### End condition (`conditionTypeId`) — the 3 swim duration types + rest types
| use | id | key | value |
|---|---|---|---|
| lap button | 1 | lap.button | (none) |
| **time** | 2 | time | seconds (app shows mm:ss) |
| **distance** | 3 | distance | meters |
| **fixed rest** (countdown) | 8 | fixed.rest | seconds |
| **send-off** (interval clock) | 9 | fixed.repetition | seconds |

⚠️ **Do NOT use 4/5/6** as a swim rest: Garmin maps them to `calories` / `power` /
`heart.rate` (generic), which is why those were the "failed cases". Repeat groups
use `conditionTypeId 7` (`iterations`).

### Intensity targets — ALL go in the SECONDARY slot
Primary `targetType` is **omitted** (an explicit `null` crashes the HR-zone fixer).
Set at most one per step.
| target | id | key | value |
|---|---|---|---|
| none | 1 | no.target | — |
| **pace** | 6 | pace.zone | `secondaryTargetValueOne` = m/s + unit `{unitId:1,"meter",factor:100.0}`. **Single value only — no band** (the swim editor has no pace band). |
| **CSS offset** | 17 | swim.css.offset | seconds vs your CSS (negatives allowed: -5, 0, 5) |
| **effort** | 18 | swim.instruction | code: recovery=1, easy=3, moderate=4, hard=5, very_hard=6, all_out=7, ascending=9, descending=10 (2 & 8 skipped by Garmin's dropdown) |

⚠️ **Heart rate** (`heart.rate.zone`, id 4, + `zoneNumber`) is **accepted on write but
ignored by the Garmin app/watch for swimming**. Don't rely on it; use pace / effort / CSS.

### Pace conversion
`m/s = 100 / seconds_per_100m`. Examples: `1:40 → 1.0`, `1:30 → 1.111`, `1:20 → 1.25`.

### Reading Critical Swim Speed (CSS)
The `css_offset` target (id 17) is relative to the athlete's CSS, so you need the
actual CSS value. **CSS is NOT in the lactate-threshold endpoint** (that one is
RUNNING-only and returns empty here). It lives in the **personal-information**
payload, and Garmin shows it under *Performance Stats → Critical Swim Speed*.

```
GET /userprofile-service/userprofile/personal-information
  -> biometricProfile.criticalSwimSpeed   # integer, in mm/s

m/s            = criticalSwimSpeed / 1000          # 858 -> 0.858 m/s
pace /100m sec = 100 / m_per_s                     # 0.858 -> ~116.6 s -> 1:57/100m
```

The same `biometricProfile` object also carries `vo2Max` (running), `vo2MaxCycling`,
`vo2MaxRowing`, `functionalThresholdPower` (FTP), `lactateThresholdHeartRate`,
`activityClass`, `height` (cm), `weight` (**grams** → /1000 for kg). MCP tools:
**`get_critical_swim_speed`** (CSS only) and **`get_performance_profile`** (the whole
biometric profile, curated, PII omitted).

⚠️ `biometric-service/biometric/(latest)CriticalSwimSpeed` exists but is **DELETE-only**
(OPTIONS → `Allow: DELETE,OPTIONS`); GET returns 405. It is NOT the read path — do not use it.

### Pool length
`poolLength` (float, meters) + `poolLengthUnit = {"unitId":1,"unitKey":"meter","factor":100.0}` at workout level.

### Skip last rest
`skipLastRestStep: true` on the `RepeatGroupDTO`.

---

## Example (covers most features)

```python
steps = [
    {"kind": "warmup", "distance_m": 300, "stroke": "freestyle", "effort": "easy"},
    {"kind": "repeat", "iterations": 8, "skip_last_rest": True, "steps": [
        {"kind": "main", "distance_m": 100, "stroke": "freestyle",
         "equipment": "swim_paddles", "pace_per_100m": "1:30",
         "description": "Pull con palas: foco en el catch y extensión completa. Palas para amplificar el agarre."},
        {"kind": "rest", "send_off_seconds": 100},
    ]},
    {"kind": "interval", "distance_m": 200, "stroke": "freestyle",
     "drill_type": "kick", "equipment": "swim_kickboard",
     "description": "Kick con tabla: patada desde la cadera, rodilla semirígida, tobillo suelto."},
    {"kind": "rest", "rest_seconds": 30},
    {"kind": "cooldown", "distance_m": 200, "stroke": "freestyle"},
]
# create_swim_workout(name="Threshold 8x100", steps=steps, pool_length_m=25.0,
#                    description="Sesión umbral con pull + kick de cierre.")
```

---

## Known gotchas (history)

- Swim sport must be `4`, not `3`.
- `drillType` must be an **object**, not an int (int → API 500).
- conditionTypeId 4/5/6 are NOT rests (calories/power/HR) — use 8 (rest) / 9 (send-off).
- HR targets are stored but **ignored** by the app for swimming.
- A swim step's `targetType: null` crashes the upstream HR-zone fixer — the builder
  OMITS `targetType` instead (pace/effort/css go to the secondary slot).
- `get_max_metrics` (VO2max) returns empty for this account; read VO2max from
  `get_training_status` → `mostRecentVO2Max` instead (or `get_performance_profile`).
- CSS read path = `personal-information` → `biometricProfile.criticalSwimSpeed` (mm/s).
  The `biometric-service` CSS route is DELETE-only — see "Reading Critical Swim Speed".
- **4×75 → must be 4×100 or 6×50**: distances must be multiples of 50.
- **Lap-button rests**: NOT allowed — always use rest_seconds or send_off_seconds.
- **Drill without description**: builder rejects it — description with name+objetivo+foco is required.
