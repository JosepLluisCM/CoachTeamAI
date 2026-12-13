# Gym — estándar de construcción y presentación

> Reglas comunes del **entrenador de Gym** (ficha `system/roles/gym.md`). Leer SIEMPRE antes de crear o editar un entreno de fuerza, junto con:
> - `athlete/coaches/gym/PREFERENCES.md` — **lo pactado con este atleta** (manda sobre esto: descansos, número de ejercicios, cómo apunta pesos…)
> - `athlete/coaches/gym/EQUIPMENT.md` — qué material tiene (y qué no)
> - [`../../CONVENTIONS.md`](../../CONVENTIONS.md) — workflow (tabla → OK → subir → app), nombres
> - `athlete/HEALTH.md` — restricciones
> - [`EXERCISES.md`](EXERCISES.md) — catálogo oficial de ejercicios de Garmin

**Regla de oro:** lo que se cierra en el chat **debe ser 100 % igual a lo que el atleta ve en la app Garmin**.

---

## Herramienta

- Spec `{"sport": "strength", ...}` → `scripts/workouts.py table` (tabla) → OK → `upload --yes` (con la gorra de jefe).
- Builder: `build_strength_json` en `mcp/src/garmin_mcp/workout_builders.py` (con guards).
- La app muestra los ejercicios con su nombre de Garmin (en el idioma de la app); el nombre propio del atleta va en la nota.

## Nombres de los ejercicios — cómo los guarda Garmin

| Qué se envía | Qué guarda Garmin | Qué ve el atleta en la app |
|---|---|---|
| `exercise` = clave oficial (`PULL_UP`) + `category` | nombre y categoría | ✅ el ejercicio con su nombre |
| nombre libre + `category` = `PUSH_UP` | **solo la categoría** (el nombre se pierde) | 🟡 el nombre genérico de la categoría |
| nombre libre, **sin categoría** | nada | 🔴 **paso sin nombre** |
| descanso con tipo `recovery` (4) | se guarda | 🔴 sin la etiqueta de descanso → **los descansos van con tipo `rest` (5)** |
| calentamiento / vuelta a la calma **sin ejercicio** | se guarda | 🔴 nombre "-" → **llevan siempre un ejercicio** (categoría `WARM_UP` por defecto) |

**Por eso (blindado en código):**
- **`category` obligatoria** y válida según el catálogo. Sin ella, el build falla.
- **`exercise`**: clave exacta del catálogo **dentro de esa categoría**. Si no existe, el build falla (con sugerencias).
- **`name`**: el nombre en el idioma del atleta. Va a la **nota** del paso, que sí se ve en el reloj.
- Buscar ejercicios en [`EXERCISES.md`](EXERCISES.md) (por nombre en inglés o por músculo).

## Formato del spec

```json
{"sport": "strength", "name": "2026_Week40_gym1", "date": "AAAA-MM-DD",
 "description": "Nota de sesión",
 "exercises": [
   {"kind": "warmup", "seconds": 300, "exercise": "ARM_CIRCLES", "note": "Movilidad de hombros"},
   {"name": "Dominadas", "category": "PULL_UP", "exercise": "PULL_UP", "sets": 3, "reps": 3, "rest_seconds": 90},
   {"name": "Plancha", "category": "PLANK", "exercise": "PLANK", "seconds": 40, "rest_seconds": 45},
   {"name": "Remo con mancuerna", "category": "ROW", "exercise": "DUMBBELL_ROW", "sets": 3, "reps": 10, "weight_kg": 12, "rest_seconds": 60, "note": "espalda recta"},
   {"kind": "cooldown", "seconds": 240, "exercise": "STRETCH_SHOULDER", "note": "Estiramientos"}
 ]}
```

- **Reps o segundos** (uno de los dos, nunca ambos): `reps` para repeticiones, `seconds` para isométricos.
- `sets` > 1 → grupo de repetición con el descanso **dentro** (Garmin muestra las series reales).
- `weight_kg` opcional; Garmin lo guarda y lo muestra ("12 reps · 8 kg"). Cómo se apunta el peso de mancuernas (una o las dos): `PREFERENCES.md` del atleta.
- `warmup` / `cooldown` por tiempo, **con ejercicio obligatorio** (categoría `WARM_UP` por defecto; otra si se indica, p. ej. `CARDIO`) y nota opcional.
- **Nota de sesión obligatoria.**
- **Ejercicios "por lado"** (zancadas…): el reloj suma los dos lados → programar el total.
- Textos de las notas: si el reloj no muestra bien tildes o eñes, ir sin ellas (comprobarlo con el atleta).

## Formato de presentación

Tabla por sesión (la genera `scripts/workouts.py table`):

| # | Step | Ejercicio Garmin | Categoría | Reps/Tiempo | Peso | Rest | Nota |
|---|---|---|---|---|---|---|---|

- *Ejercicio Garmin* = la clave que verá el reloj; entre paréntesis si solo hay categoría.
- Campo vacío = `-`.

## Reglas de contenido (por defecto; se afinan con el objetivo y el atleta)

- **Sencillez:** pocos ejercicios (≤6) y **los mismos durante semanas**. Nada nuevo que tenga que buscar antes de entrenar.
- **Cada nota de paso explica el ejercicio en una frase** que se entiende en el reloj sin mirar nada más.
- **Todo ejercicio programado lleva un vídeo** que explique la técnica (en la guía de rutinas del atleta y en el plan HTML). Ejercicio nuevo sin vídeo = no se programa.
- **Volumen bajo al principio**; rampa de esfuerzo (RPE 6 → 7), sin fallo el primer mes. Después, **progresión doble** (primero repeticiones, luego peso).
- **Convivencia:** nunca cargar lo que el deporte principal necesita fresco el día antes de su sesión de calidad (la regla concreta la fija el objetivo).
- Descansos orientativos: 60–90 s en fuerza, 30–45 s en isométricos. **Descanso tras el calentamiento** (para preparar el material) si el atleta lo pide.
- La nota de sesión no lleva listas de prohibidos: dice lo que hay que hacer.
- **Con ejercicios nuevos, la guía y el método para elegir peso van con las tablas** (serie de prueba: ¿cuántas más podrías hacer bien? >6 sube · ~4 es tu peso · ≤2 baja).

## Lo que hace el reloj en fuerza

- Cuántas repeticiones cuenta bien y qué ajustes de la actividad de fuerza usa el atleta (autoevaluación, conteo, vídeos, auto set): `athlete/WATCH.md`. **Manda lo que diga el atleta** sobre lo que hizo.
- **Auto set** puede partir o cerrar series sin querer con descansos programados por tiempo.
- La **autoevaluación** (feel y RPE al acabar) solo llega a los datos si está activada en la actividad de fuerza del reloj.
