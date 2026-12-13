---
name: goal-review
description: Revisión y planificación periódica (la frecuencia la fija el atleta). Úsala cuando el atleta pida "revisión", "revisión semanal", "goal-review", "revisar la semana", "planificar la semana/el periodo" o quiera reabrir el objetivo en una revisión. Un solo entrenador recorre las áreas una a una con sus fichas de rol, conversando con el atleta.
---

# `goal-review` — revisión y planificación

**Un solo entrenador, fase por fase y conversando.** No se lanzan subagentes: la sesión lleva la **gorra de jefe** o la de **un área**, y cada gorra es una ficha de `system/roles/`.

Marco completo: `system/TEAM.md` (§3 reglas del cambio de rol, §4 la revisión, §6 subidas, §8 datos). **Manda sobre esta skill** si discrepan. Lo pactado con el atleta (`athlete/PREFERENCES.md`) ajusta los valores por defecto.

## ⛔ Reglas de la skill

- **Para al final de cada fase** y espera al atleta. Nunca supongas por él. Pregunta ≠ orden.
- **Conversación, no formularios:** menús (`AskUserQuestion`) **solo** para aprobar la semana (fase 2) y la subida (fase 4). El OK de los entrenos de cada área (fase 3) se da conversando.
- **Ritual de cambio de rol** (`TEAM.md` §3), siempre: anunciar el área → **releer su ficha entera** (nunca de memoria) → trabajarla y escribir su fichero → marcarla en el brief → parar.
- **Entre áreas, solo lo escrito:** lo que tomas de otra área es lo que está en su fichero de esta revisión.
- **Se escribe en cuanto se acuerda.** Respuestas del atleta **literales**.
- **Guardar sobre la marcha:** commit + push al acabar cada fase (y cada área en la fase 1).
- **Retomar:** si ya existe `athlete/reviews/<hoy>/00_BRIEF.md`, lee su tabla de progreso y la ficha del área en curso, y **continúa desde la primera fase pendiente**.

## Fase 0 — Preparar y conversación general (gorra de jefe)

1. **Lee `system/roles/head.md` entera** y todo lo que manda leer, la revisión anterior y **todos** los `athlete/coaches/*/LOG.md` (consultas desde la última revisión).
2. **Áreas de esta revisión:** las fichas de `system/roles/` (salvo `head.md` y `_generic.md`) **que estén activas en `athlete/athlete.toml` → `areas`**. **Lístalas, no las escribas de memoria.** Orden: el del objetivo (`athlete/goals/GOALS.md`, "Orden de las áreas") o, si no lo fija, el `order` de cada ficha. Un área activa sin ficha propia → avisa y propón crearla desde `_generic.md`.
3. **Recordatorio** al atleta: lista corta de **consultas pendientes** (`extra-session` que tiene que abrir) y **temas pendientes** (hilos de `GOALS.md` que esperan algo de él). **Solo como recordatorio**: él decide.
4. **Periodo:** desde el día siguiente a la revisión anterior hasta hoy (confírmalo si hay duda).
5. **Datos** (desde la raíz):
   ```
   uv run --project mcp python scripts/garmin_data.py sync
   uv run --project mcp python scripts/garmin_data.py report <inicio> <fin> --out athlete/reviews/<hoy>/DATA.md
   ```
   Si el sync da errores, dilo. **Nunca repitas un login fallido** (`system/GARMIN_GOTCHAS.md`, *Login*).
6. **Mensajes y diario:** lee lo nuevo de `athlete/INBOX.md` (si lo hay) y cruza `athlete/JOURNAL.md` con las actividades del periodo → sesiones sin nota y días sin registro. Lo ya contado no se pregunta.
7. Crea `00_BRIEF.md` con la **tabla de progreso** (plantilla abajo; una fila por área, en el orden de esta revisión).
8. **Apertura sin resumen:** directamente la **conversación general** ("Qué pregunta" de `head.md`): sensaciones, molestias, fuera de plan, **disponibilidad** del siguiente periodo, sesiones sin nota, si seguimos el estándar del objetivo o cambia algo, y las **dudas** que dejen los datos. El feedback va área por área (fase 1) y el resumen general, en el plan (fase 4).
9. Guarda las respuestas **literales** en el brief. Añade al diario las sesiones que cuente, marcadas *(contado en la revisión)*.
10. **Peso** (si el atleta lo registra; `athlete/PREFERENCES.md`): confirma el valor y súbelo (`add_weigh_in_with_timestamps` con la fecha que diga su regla, o `add_weigh_in` si es de hoy).

## Fase 1 — Área por área (gorra de cada área, en orden)

Para **cada área**:

1. **Ritual:** anuncia el área ("🏊 Natación") y **relee entera su ficha** (`system/roles/<area>.md`) y lo que manda leer.
2. **Lee lo escrito por las áreas anteriores** en esta revisión (sobre todo los **límites de Salud**).
3. **Analiza el periodo** de esa área desde `DATA.md` y `athlete/data/`, con sus herramientas (p. ej. `scripts/analyze_swim.py`), y dale el **feedback de la semana** con el formato fijo de `TEAM.md` §4: **cómo fue** (tabla *ahora · antes · 🔥/🟰/❄️/💯/❌*) · **puntos fuertes** · **a mejorar**, siempre con números.
4. **Conversa:** las preguntas de su ficha, **sin repetir lo que ya contestó**, más lo que surja. Si pide opinión, opinión razonada.
5. **Escribe `NN_<area>.md`** (el `review_file` de la ficha) con la **plantilla fija** de `TEAM.md` §4: cabecera de rol + `## 1. Análisis` · `## 2. Conversación` (literal) · `## 3. Límites o necesidades` · `## 4. Entrenos` (*se rellena en la fase 3*) · `## 5. Resumen ejecutivo`.
6. Lo que esa área guarda en su carpeta (hilos técnicos, anclas, sueño, progresión…), **guárdalo en su carpeta** ahora. Si cambia algo común (`athlete/HEALTH.md`, anclas…), anótalo para el cierre o, si es urgente, pide el OK y hazlo con la gorra de jefe.
7. Si la conversación cambia algo de un área anterior, **corrige su fichero** y díselo.
8. Marca el área ✅ en el brief, commit + push, y **para**: "¿Algo más de <área> o seguimos con <siguiente>?".

Un área sin actividad se despacha en una línea, pero **se planifica igual**.

## Fase 2 — Resumen de la semana (gorra de jefe)

1. Relee `head.md` y los ficheros de **todas** las áreas de esta revisión (secciones 3 y 5).
2. Diseña `05_WEEK.md` (formato en `TEAM.md` §4, columnas obligatorias `Día` · `Área` · `Nombre en Garmin`): un hueco por fila, descansos, **presupuesto de carga**, reglas de convivencia, huecos fijos de ocio. **Nunca** una semana sobrecargada por suma de áreas. Si un área no cabe, dilo y justifícalo.
3. Genera el HTML (`uv run --project mcp python scripts/md_to_html.py athlete/reviews/<hoy>/05_WEEK.md`) y **preséntale el resumen**: qué va cada día, de qué tipo, cuánto y por qué. **Fechas, no números de semana.**
4. **Menú: aprobar / cambiar.** Si cambia algo, ajusta y vuelve a enseñarlo. **Sin su OK no se planifica nada.**

## Fase 3 — Planificar (gorra de cada área con huecos)

Para **cada área con huecos** (y las que planifican otra cosa, como Nutrición), en orden:

1. **Ritual:** anuncia el área, **relee su ficha, su `STANDARD.md` y su `PREFERENCES.md`** (segunda lectura obligatoria).
2. Rellena **solo sus huecos**, entrenos completos, y un **spec** por entreno en `athlete/reviews/<hoy>/specs/<nombre>.json` (formato en `scripts/workouts.py`; `sport` dentro de los `spec_sports` de su ficha).
3. Tablas desde los specs, pegadas en la sección *Entrenos* de su fichero:
   ```
   uv run --project mcp python scripts/workouts.py table athlete/reviews/<hoy>/specs/<nombre>.json
   ```
   Si un spec falla (guards), corrígelo con la gorra de esa área.
4. **Enséñale los entrenos de esa área** (tablas completas) con el porqué de cada uno. Él los cambia, los rebate o pide opinión: se discute con esa gorra, se cambia el spec, `table` otra vez y **vuelves a enseñar la tabla completa**. Con el **OK de los entrenos de esa área**, apúntalo literal en su fichero y márcalo en el brief.

## Fase 4 — Validar, plan final y OK de subida (gorra de jefe)

1. **Comprobación automática** (tiene que salir `check OK`):
   ```
   uv run --project mcp python scripts/workouts.py check athlete/reviews/<hoy>/
   ```
   Si falla: gorra del área → releer su ficha → corregir → `check` otra vez.
2. **Checklist del jefe** (`TEAM.md` §4).
3. Escribe `06_PLAN.md` (+ HTML): **resumen general** (cómo fue la semana y **cómo va el objetivo**, con números e iconos), semana día a día, **todas las tablas completas**, carga total, respuesta a lo que pidió cada área (✅ / ❌ motivo / ⏸️ hasta cuándo) y los **eventos de calendario** a crear (`CONVENTIONS.md` §6).
4. Preséntaselo y lanza en el mismo turno el **menú de OK de subida**. Sin OK, no se sube nada. Si pide cambios: gorra del área → spec → `table` → `check` → **vuelve a enseñar el plan completo**.

## Fase 5 — Subir y cerrar (gorra de jefe)

1. Solo con el OK de subida de la fase 4 **y si este repo tiene permiso de subida** (`athlete/athlete.toml` → `[garmin] upload`; si es `false`, se queda en el plan y se dice).
2. Sube con el script (repite el `check`, valida todo antes de subir nada, no duplica):
   ```
   uv run --project mcp python scripts/workouts.py upload athlete/reviews/<hoy>/specs/*.json --yes
   ```
3. **Calendario** (solo si `athlete.toml` → `[calendar] write = true`): crea los eventos de `06_PLAN` en el calendario del atleta (`CONVENTIONS.md` §6; sin duplicados). Si el conector no está, díselo y deja la lista en el brief.
4. Pídele que **lo revise en la app** (la app es la verdad) → ok / ko. Si ko: corregir → nueva tabla → nuevo OK. Borrar algo de Garmin **solo si él lo pide explícitamente** para esa cosa concreta; desprogramar sí, dentro del cambio acordado.
5. **Cierre** (marca cada punto en la tabla de progreso):
   - `athlete/goals/GOALS.md` → semana en curso: IDs subidos, decisiones y por qué, hilos abiertos, qué mirar la próxima vez.
   - `athlete/LEARNINGS.md` → lo aprendido sobre el atleta (con evidencia y fecha).
   - `athlete/LESSONS.md` → errores o correcciones del proceso (y `system/LESSONS.md` si sirve a cualquiera → proponerlo con `proponer-mejora`).
   - `athlete/*` → lo que haya cambiado (anclas, restricciones, disponibilidad).
6. **Lista de ficheros tocados** y commit + push final.

## Plantilla de `00_BRIEF.md`

```markdown
# Revisión AAAA-MM-DD — periodo AAAA-MM-DD → AAAA-MM-DD

## Progreso
| Fase | Estado |
|---|---|
| 0 · Datos + conversación general | ⏳ |
| 1 · <label área 1> | ⏳ |
| 1 · … (una fila por área activa, en el orden de esta revisión) | ⏳ |
| 2 · Resumen de la semana (05_WEEK) · OK | ⏳ |
| 3 · Planificación + OK de los entrenos: <área 1> / <área 2> / … | ⏳ |
| 4 · check + plan final (06_PLAN, con el resumen general) · OK de subida | ⏳ |
| 5 · Subida · app · cierre | ⏳ |

## Orden de las áreas y cambios de esta semana (respuesta literal)

## Recordatorio al empezar (solo recordatorio)

## Conversación general — respuestas literales

## Consultas desde la última revisión (LOG de las áreas)

## Datos del periodo
Ver `DATA.md` (generado por `scripts/garmin_data.py report`).
```
