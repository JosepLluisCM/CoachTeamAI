# Natación — estándar de construcción y presentación

> Reglas comunes del **entrenador de natación**. Leer SIEMPRE antes de crear o editar un entreno de natación, junto con:
> - `athlete/coaches/swim/PREFERENCES.md` — **lo pactado con este atleta** (manda sobre lo de aquí: metros de cada parte, descansos, formato de la nota…)
> - [`../../CONVENTIONS.md`](../../CONVENTIONS.md) — workflow (tabla → OK → subir → app), nombres, nunca borrar
> - `athlete/HEALTH.md` y `athlete/athlete.toml` — restricciones (estilos prohibidos), CSS, piscina
> - [`DRILL_LIBRARY.md`](DRILL_LIBRARY.md) — catálogo de drills y respiración
> - [`../../../mcp/docs/SWIM_MAPPINGS.md`](../../../mcp/docs/SWIM_MAPPINGS.md) — enums técnicos

**Regla de oro:** lo que se cierra en el chat **debe ser 100 % igual a lo que el atleta ve en la app Garmin**. Si algo no coincide, es un bug.

---

## Herramienta

- **Siempre `create_swim_workout`** (vía spec y `scripts/workouts.py`; nunca JSON a mano con `upload_workout`).
- **`pool_length_m` = `swim.pool_length_m`** de `athlete/athlete.toml`. Confirmar con el atleta si cambia la temporada.
- Después: `schedule_workout(workout_id, "AAAA-MM-DD")` (lo hace `workouts.py upload`).

## Formato de presentación (tabla por sesión)

Encabezado: **Nombre · Día previsto · Título · distancia total** + **Nota de sesión**.

Una fila por **cada paso tal como aparece en la app**, incluidos Rest y grupos Repeat:

| # | Step | Dist/Tiempo | Stroke | Drill | Equipment | Intensity | Rest | Nota |
|---|------|-------------|--------|-------|-----------|-----------|------|------|

- **Step** — etiqueta de la app: `Warm Up`, `Swim`, `Main`, `Rest`, `Cool Down`. Los grupos, como fila `Repeat N×` con los hijos indentados (`└`).
- **Dist/Tiempo** — `350m` o `2:00`.
- **Stroke** — `Free`, `Back`, `Breast`, `Fly`, `IM`, `Mixed`, `Choice` (nunca un estilo de `forbidden_strokes`: la tabla lo marcaría con ⛔). Rest → `-`.
- **Drill** — `Drill`, `Kick`, `Pull` o `-` (campo independiente del estilo).
- **Equipment** — `Snorkel`, `Pull Buoy`, `Kickboard`, `Fins`, `Paddles` o `-` (**uno por paso**).
- **Intensity** — ritmo `2:05 /100m`, o esfuerzo `Easy/Moderate/Hard/Very hard/Recovery/Ascending`, o `-`. **Solo una por paso.** (Con `css_offset`, mostrarlo tal como lo enseñe la app.)
- **Rest** — en pasos de descanso: `0:20`, `1:00`… En nado: `-`.
- **Nota** — lo que se ve en el reloj, o `-`.
- **Sin nomenclatura interna** (nada de IDs, m/s crudos…). **Campo vacío = `-`**, nunca se omite la columna.

Al final: **distancia total** y **resumen del material**. `scripts/workouts.py html` da la misma información en una ficha legible.

## Estructura de cada sesión — 4 partes

Los metros concretos de cada parte los fija `athlete/coaches/swim/PREFERENCES.md`. Por defecto:

1. **Calentamiento** — entrar y nadar suave. Ajustarlo **al día**: en un día de fondo el propio principal calienta; en uno de calidad no se recorta (la FC suele tardar 8–10 min en asentarse, y ese bache tiene que caer antes del principal).
2. **Preparación** — en función del principal: día de fondo → técnica + ritmo; día de velocidad → despertar el sistema nervioso con progresivos o sprints ligeros. Los drills van aquí (al principio), elegidos por un defecto del atleta.
3. **Principal — una sesión = UN objetivo:**
   - Velocidad pura → reps cortas, máximo esfuerzo, descanso amplio.
   - Resistencia a la velocidad → reps más largas, menos descanso, sostener el ritmo con fatiga.
   - Fondo → nado continuo, sentir el ritmo. **El nado largo = UN bloque continuo**, sin trocear (especificidad de aguas abiertas).
4. **Vuelta a la calma** — nado suave y corto.

**Sumar los metros de antes del principal** al enseñar un nado: el calentamiento crece sin que se note.

## Reglas de contenido

- **Nota de sesión siempre** (guard en código), corta y útil: lo que el atleta necesita ver en el reloj. Los **metros que diga la nota = el total del entreno** (guard en `workouts.py`). Formato concreto: `PREFERENCES.md`. El *cómo* de cada paso va en la nota del paso.
- **Ritmo como intensidad del paso cuando ayude** (tests, contrarreloj, series a un ritmo objetivo, un continuo con ritmo objetivo): el reloj pita cuando toca estar en la pared (`GARMIN_GOTCHAS.md`). Sin referencia, el ritmo sale peor. Calentamientos, drills, técnica y vueltas a la calma, por esfuerzo.
- **Distancias múltiplo de `swim.distance_multiple`** (`athlete/athlete.toml`; p. ej. 50 si solo se puede parar en un lado de la piscina). Si un spec trae otro número, avisar y corregir (guard en código).
- **Series principales = paso `Main`**; drills y complementarios = paso `Swim` (`interval`). **Nunca `Recovery`** para nado (no graba distancia; `GARMIN_GOTCHAS.md`).
- **Material ≠ drill:**
  - Nadar con material → paso normal + material + nota de *cómo* nadarlo.
  - Drill real → `drill_type` + **nota rica: nombre + objetivo + en qué fijarse** (guard en código).
  - Drill con material → las dos cosas.
  - **Material con propósito → nota corta del porqué, y nombrarlo al principio.**
  - **Ponerse o quitarse material pide tiempo:** ≥1:00 de descanso antes del paso; el drill con material va donde ese material ya está puesto, o con 2×50 como mínimo (nunca 1×50 suelto con material).
- **Sin comentarios redundantes**: la nota explica el *cómo*, no repite lo que ya muestra la estructura.
- **Un solo objetivo de intensidad por paso**; si hay ritmo, el esfuerzo va en la nota (guard en código).
- **Intensidad anclada al CSS** con `css_offset` (CSS en `athlete/HEALTH.md`). En calentamiento, drills y vuelta a la calma, mejor esfuerzo (`easy`) que ritmo.
- **Progresivos / descendentes → esfuerzo `ascending`**, no `moderate`.

### Descansos (por defecto; los pactados con el atleta, en `PREFERENCES.md`)

- **Siempre** un descanso tras el calentamiento y entre todos los sets.
- **20–30 s** entre reps de un set.
- **~60 s** tras un nado largo, tras el principal y tras un set duro (y antes del set clave).
- **2:00** tras sets de velocidad.
- **Un repeat nunca termina con su descanso** (forzado en código: el builder pone `skipLastRestStep` siempre que el último paso del repeat sea un descanso). El descanso tras el set va **fuera** del repeat, como paso propio. En el spec, `skip_last_rest: true` explícito.
- **Solo por tiempo, nunca lap-button** (guard en código). Descanso fijo (`rest_seconds`) por defecto; *send-off* (`send_off_seconds`) solo tras un paso de distancia y bien calculado (tiempo total del paso + descanso).

### Estilos

- **Crol** = base.
- **Espalda y mariposa**: en dosis moderada (equilibrio de hombro, variar).
- **Estilos de `forbidden_strokes`: nunca** (por lesión u otro motivo del atleta).

### Material

| Material | Propósito |
|---|---|
| **Snorkel** | Técnica: cabeza, agarre, sin romper la respiración |
| **Pull buoy** | Aislar la brazada, aeróbico sostenido |
| **Palas** | Fuerza, agarre |
| **Aletas** | Posición alta en drills, velocidad, tobillo |
| **Tabla** | Patada, recuperación |

Principio: **cada juguete con un propósito** y su dosis. Qué tiene el atleta: `athlete/coaches/swim/EQUIPMENT.md`. Si Salud marca un límite, manda el límite.

## Mapa rápido de material (IDs en SWIM_MAPPINGS.md)

| Mostrar como | clave del builder |
|---|---|
| Fins | `swim_fins` |
| Kickboard | `swim_kickboard` |
| Paddles | `swim_paddles` |
| Pull Buoy | `swim_pull_buoy` |
| Snorkel | `swim_snorkel` |
| (ninguno) | `none` / omitir |

## Guards activos en el builder (`mcp/src/garmin_mcp/workout_builders.py`)

Son **código**: si se violan, el build falla y no sube nada.

| Regla | Error |
|---|---|
| `distance_m` no múltiplo de `swim.distance_multiple` (`athlete.toml`) | `distance_m must be a positive multiple of N` |
| Paso `recovery` (no graba distancia) | `'recovery' steps are not allowed in swim workouts` |
| Estilo de `forbidden_strokes` (`athlete.toml`) | `estilo prohibido para este atleta` (en `scripts/workouts.py`) |
| Rest con lap_button | `rest steps must be time-based` |
| Drill/kick/pull sin description | `A 'drill' step needs an explicit description` |
| Más de un objetivo de intensidad | `Set at most one intensity target per step` |
| Workout sin description | `A workout-level description (session note) is required` |

## Análisis de natación

- Script: `python scripts/analyze_swim.py athlete/data/raw/activities/<año>/<fecha>_<id>/splits.json [--block 500]` → ritmo, FC, brazadas y **DPS** por bloques.
- **DPS que cae** = la brazada se acorta. **Cadencia plana + brazadas subiendo** = acelera metiendo brazos.
- **¿Escalón temprano + meseta (techo técnico) o caída progresiva (fatiga)?** La receta cambia.
- Si la DPS cae **con la FC bajando**, no es falta de fuelle.
- **Si un drill ha servido se mira en las métricas** (SWOLF, brazadas por largo, deriva de DPS), no en el entreno.
- Gotchas de datos: [`../../GARMIN_GOTCHAS.md`](../../GARMIN_GOTCHAS.md) y `athlete/WATCH.md`.
