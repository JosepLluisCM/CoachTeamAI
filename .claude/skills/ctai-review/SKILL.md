---
name: ctai-review
description: Revisión y planificación periódica (la frecuencia la fija el atleta), en tres modos — rápida, normal y completa — que elige el atleta al empezar. Úsala cuando el atleta pida "revisión", "revisión semanal", "revisión rápida", "revisión normal", "revisión completa", "ctai-review", "revisar la semana", "planificar la semana/el periodo" o quiera reabrir el objetivo en una revisión. Un solo entrenador recorre las áreas una a una con sus fichas de rol.
---

# `ctai-review` — revisión y planificación

**Un solo entrenador.** No se lanzan subagentes: la sesión lleva la **gorra de jefe** o la de **un área**, y cada gorra es una ficha de `system/roles/`.

Marco completo: `system/TEAM.md` (§3 reglas del cambio de rol, §4 la revisión, §6 subidas, §8 datos). **Manda sobre esta skill** si discrepan. Lo pactado con el atleta (`athlete/PREFERENCES.md`) ajusta los valores por defecto.

## Los tres modos

Lo que cambia entre modos es **cuántas veces se para a conversar**, no lo que se hace: en los tres se recorren las mismas fases, con las mismas gorras, y se escriben los mismos ficheros.

| | ⚡ **Rápida** | 🗣️ **Normal** | 🔍 **Completa** |
|---|---|---|---|
| **Para qué** | Semana normal: ha ido bien y se sigue el plan | Hay cosas que comentar, pero sin ir área por área | Cambios de fondo, algo ha ido mal, fase nueva del objetivo |
| **Paradas** | **1**: el OK final (2 si salta una parada obligatoria) | **2–3**: preguntas al principio · plan · cambios y OK | Una por fase y por área (el flujo de siempre) |
| **Conversación general** | No hay: se trabaja con los **datos y las notas** del buzón | **Una ronda**, todas las preguntas en un mensaje | Abierta, y otra con cada área |
| **Planificación** | Con el **estándar y la progresión del objetivo**, sin inventar | Igual, más lo que diga en la ronda | Área por área, conversada |
| **No sirve para** | Cambiar el estándar, los rangos, las prioridades o el objetivo | Rehacer el objetivo | — |

**Cómo se elige:** si el atleta lo dice al pedirla ("revisión rápida"), ese. Si no, **menú al empezar** (`AskUserQuestion`) con los tres modos. Apúntalo en el brief.
**Cambiar de modo a mitad:** cuando él quiera ("pasamos a completa"). Lo escrito vale: se sigue desde la fase en curso con las paradas del modo nuevo.

### ⚡ Paradas obligatorias de la rápida

La rápida **solo** para antes del OK final si:

1. **Salud fuera de límites:** molestia o lesión nueva, enfermedad, o un dato fuera de los límites de `athlete/HEALTH.md` o de la ficha de Salud. → Lo cuenta y pregunta si sigue en rápida o pasa a normal.
2. **Una nota pide una decisión** (o choca con el plan) que el estándar no resuelve.
3. **Falta algo sin lo que no se puede planificar** y que ni las notas ni los datos dicen: un hito o un test que exige decidir, una disponibilidad nueva que no cabe, el primer plan de una fase sin estándar.

Todo lo demás se resuelve **con lo ya escrito** y se dice en el plan. Lo que la rápida no pregunta:
- **Lo que no se planifica por defecto** (p. ej. el finde, según `athlete/PREFERENCES.md`): si hay nota, se usa; si no, queda **libre** sin preguntar.
- **Sesiones sin nota:** se listan en el plan (sin preguntar); si quiere, las cuenta con una nota.

## ⛔ Reglas de la skill (todos los modos)

- **Nunca supongas por el atleta.** Lo que no esté escrito (notas, diario, `GOALS.md`, estándar) y haga falta para decidir, se pregunta (en la rápida, solo si es una parada obligatoria). Pregunta ≠ orden.
- **OK explícito sobre las tablas completas** antes de subir nada, en los tres modos.
- **Ritual de cambio de rol** (`TEAM.md` §3), siempre: anunciar el área → **releer su ficha entera** (nunca de memoria) → trabajarla y escribir su fichero → marcarla en el brief. En la completa, además, **parar**; en la rápida y la normal se sigue sin parar.
- **Entre áreas, solo lo escrito:** lo que tomas de otra área es lo que está en su fichero de esta revisión.
- **Se escribe en cuanto se acuerda.** Respuestas del atleta **literales**.
- **Menús** (`AskUserQuestion`) solo para elegir el modo y para aprobar (la semana en la completa, la subida en todos). El resto, conversación.
- **Guardar sobre la marcha:** commit + push al acabar cada fase (y cada área en la fase 1).
- **Retomar:** si ya existe `athlete/reviews/<hoy>/00_BRIEF.md`, lee su modo, su tabla de progreso y la ficha del área en curso, y **continúa desde la primera fase pendiente**.

## Fase 0 — Preparar (gorra de jefe) · todos los modos

1. **Modo:** el que diga el atleta o el del menú.
2. **Lee `system/roles/head.md` entera** y todo lo que manda leer, la revisión anterior y **todos** los `athlete/coaches/*/LOG.md` (consultas desde la última revisión).
3. **Áreas de esta revisión:** las fichas de `system/roles/` (salvo `head.md` y `_generic.md`) **que estén activas en `athlete/athlete.toml` → `areas`**. **Lístalas, no las escribas de memoria.** Orden: el del objetivo (`athlete/goals/GOALS.md`, "Orden de las áreas") o, si no lo fija, el `order` de cada ficha. Un área activa sin ficha propia → avisa y propón crearla desde `_generic.md`.
4. **Recordatorio** al atleta: lista corta de **consultas pendientes** (`ctai-consult` que tiene que abrir) y **temas pendientes** (hilos de `GOALS.md` que esperan algo de él). **Solo como recordatorio**: él decide. En la rápida, va en el mensaje final.
5. **Periodo:** desde el día siguiente a la revisión anterior hasta hoy.
6. **Datos** (desde la raíz):
   ```
   uv run --project mcp python scripts/garmin_data.py sync
   uv run --project mcp python scripts/garmin_data.py report <inicio> <fin> --out athlete/reviews/<hoy>/DATA.md
   ```
   Si el sync da errores, dilo. **Nunca repitas un login fallido** (`system/GARMIN_GOTCHAS.md`, *Login*).
7. **Notas y diario:** lee lo nuevo de `athlete/INBOX.md` y cruza `athlete/JOURNAL.md` con las actividades del periodo → sesiones sin nota y días sin registro. Lo ya contado no se pregunta. Cada nota, a su área (y lo que cuente un entreno, al diario, marcado *(nota de la web)*).
8. **Peso** (si el atleta lo registra; `athlete/PREFERENCES.md`): si en el buzón hay una nota nueva de tipo `peso` (cuerpo `68,5 kg`), **súbela sin preguntar** con la fecha que diga su regla (`add_weigh_in_with_timestamps`, o `add_weigh_in` si es de hoy) y díselo. Si no hay: en la normal y la completa, pregúntale el valor; en la rápida, dilo en el plan.
9. Crea `00_BRIEF.md` con el **modo** y la **tabla de progreso** (plantilla abajo).
10. **Conversación general** ("Qué pregunta" de `head.md`, sin repetir lo que ya digan las notas):
    - 🔍 **Completa:** abierta, **sin resumen** (el feedback va por área y el resumen general, en el plan). **Para.**
    - 🗣️ **Normal:** **un solo mensaje** con las preguntas de `head.md` que hagan falta **y** las de las fichas de las áreas que los datos y las notas no contesten, agrupadas por área. **Para.**
    - ⚡ **Rápida:** no hay. Si salta una parada obligatoria, se pregunta solo eso.
11. Guarda las respuestas **literales** en el brief (y en la normal, cada una también en el fichero de su área en la fase 1). Añade al diario las sesiones que cuente, marcadas *(contado en la revisión)*.

## Fase 1 — Área por área (gorra de cada área, en orden)

Para **cada área**:

1. **Ritual:** anuncia el área ("🏊 Natación") y **relee entera su ficha** (`system/roles/<area>.md`) y lo que manda leer.
2. **Lee lo escrito por las áreas anteriores** en esta revisión (sobre todo los **límites de Salud**).
3. **Analiza el periodo** de esa área desde `DATA.md` y `athlete/data/`, con sus herramientas (p. ej. `scripts/analyze_swim.py`): **feedback de la semana** con el formato fijo de `TEAM.md` §4: **cómo fue** (tabla *ahora · antes · 🔥/🟰/❄️/💯/❌*) · **puntos fuertes** · **a mejorar**, siempre con números.
4. **Conversa** (solo en la completa): las preguntas de su ficha, **sin repetir lo que ya contestó**, más lo que surja. En la normal, las respuestas de la ronda de la fase 0; en la rápida, las notas.
5. **Escribe `NN_<area>.md`** (el `review_file` de la ficha) con la **plantilla fija** de `TEAM.md` §4: cabecera de rol + `## 1. Análisis` · `## 2. Conversación` (literal; en la rápida, *"Modo rápido: sin conversación"* y las notas que haya) · `## 3. Límites o necesidades` · `## 4. Entrenos` (*se rellena en la fase 3*) · `## 5. Resumen ejecutivo`.
6. Lo que esa área guarda en su carpeta (hilos técnicos, anclas, sueño, progresión…), **guárdalo en su carpeta** ahora. Si cambia algo común (`athlete/HEALTH.md`, anclas…), anótalo para el cierre o, si es urgente, pide el OK y hazlo con la gorra de jefe.
7. Si algo cambia lo de un área anterior, **corrige su fichero** y dilo.
8. Marca el área ✅ en el brief y commit + push. 🔍 **Completa:** **para** ("¿Algo más de <área> o seguimos con <siguiente>?"). ⚡🗣️ Sigue con la siguiente.

Un área sin actividad se despacha en una línea, pero **se planifica igual**. **Salud va primero** si sus límites pueden parar la rápida.

## Fase 2 — La semana (gorra de jefe)

1. Relee `head.md` y los ficheros de **todas** las áreas de esta revisión (secciones 3 y 5).
2. Diseña `05_WEEK.md` (formato en `TEAM.md` §4, columnas obligatorias `Día` · `Área` · `Nombre en Garmin`): un hueco por fila, descansos, **presupuesto de carga**, reglas de convivencia, huecos fijos de ocio. **Nunca** una semana sobrecargada por suma de áreas. Si un área no cabe, dilo y justifícalo. En la rápida y la normal, con el **estándar del objetivo** (orden, prioridades y %) tal cual.
3. 🔍 **Completa:** preséntale la semana (qué va cada día, de qué tipo, cuánto y por qué; **fechas, no números de semana**) y **menú: aprobar / cambiar**. Sin su OK no se planifica nada.
   ⚡🗣️ Sigue sin parar: la semana se aprueba junto con el plan (fase 4).

## Fase 3 — Planificar (gorra de cada área con huecos)

Para **cada área con huecos** (y las que planifican otra cosa, como Nutrición), en orden:

1. **Ritual:** anuncia el área, **relee su ficha, su `STANDARD.md` y su `PREFERENCES.md`** (segunda lectura obligatoria).
2. Rellena **solo sus huecos**, entrenos completos, y un **spec** por entreno en `athlete/reviews/<hoy>/specs/<nombre>.json` (formato en `scripts/workouts.py`; `sport` dentro de los `spec_sports` de su ficha).
3. Tablas desde los specs, pegadas en la sección *Entrenos* de su fichero:
   ```
   uv run --project mcp python scripts/workouts.py table athlete/reviews/<hoy>/specs/<nombre>.json
   ```
   Si un spec falla (guards), corrígelo con la gorra de esa área.
4. 🔍 **Completa:** enséñale los entrenos de esa área (tablas completas) con el porqué de cada uno; él los cambia, los rebate o pide opinión (se discute con esa gorra, se cambia el spec, `table` otra vez y **vuelves a enseñar la tabla completa**). Con el **OK de los entrenos de esa área**, apúntalo literal en su fichero y márcalo en el brief.
   ⚡🗣️ Sigue sin parar: los entrenos se aprueban con el plan (fase 4).

## Fase 4 — Plan final y OK (gorra de jefe)

1. **Comprobación automática** (tiene que salir `check OK`):
   ```
   uv run --project mcp python scripts/workouts.py check athlete/reviews/<hoy>/
   ```
   Si falla: gorra del área → releer su ficha → corregir → `check` otra vez.
2. **Checklist del jefe** (`TEAM.md` §4).
3. Escribe `06_PLAN.md` (plantilla en `templates/athlete/reviews/AAAA-MM-DD/06_PLAN.md`):
   - la **línea de estado** justo debajo del título: `> Estado: ⏳ pendiente de tu OK`;
   - **resumen general** (cómo fue la semana y **cómo va el objetivo**, con números e iconos; puntos fuertes y a mejorar);
   - semana día a día, **todas las tablas completas**, carga total;
   - respuesta a lo que pidió cada área (✅ / ❌ motivo / ⏸️ hasta cuándo);
   - en la rápida, **lo que se decidió sin preguntar** (finde libre, sesiones sin nota, peso…), para que lo vea de un vistazo;
   - si hay calendario, los **eventos** a crear (`CONVENTIONS.md` §6).
4. **Commit + push** y dile que está en la **pestaña Plan de la web** (si la tiene montada, `site/README.md`; tarda 1–2 min en aparecer).
5. **Preséntaselo en el chat** y lanza en el mismo turno el **menú de OK de subida**:
   - ⚡ **Rápida:** un solo mensaje con el feedback de cada área en 2–3 líneas, el resumen general, la semana, **todas las tablas completas**, el recordatorio de pendientes y lo decidido sin preguntar.
   - 🗣️ **Normal:** igual, con el feedback de cada área entero.
   - 🔍 **Completa:** el plan final (la semana y los entrenos ya los aprobó por partes).
6. Si pide cambios: gorra del área → spec → `table` → `check` → actualiza `06_PLAN.md`, push y **vuelve a enseñar el plan completo** con el menú. Sin OK, no se sube nada.

## Fase 5 — Subir y cerrar (gorra de jefe)

1. Solo con el OK de subida de la fase 4 **y si este repo tiene permiso de subida** (`athlete/athlete.toml` → `[garmin] upload`; si es `false`, se queda en el plan y se dice).
2. Sube con el script (repite el `check`, valida todo antes de subir nada, no duplica):
   ```
   uv run --project mcp python scripts/workouts.py upload athlete/reviews/<hoy>/specs/*.json --yes
   ```
3. **Calendario** (solo si `athlete.toml` → `[calendar]` tiene `id` **y** `write = true`; si no, se salta sin decir nada): crea los eventos de `06_PLAN` en el calendario del atleta (`CONVENTIONS.md` §6; sin duplicados). Si el conector no está, díselo y deja la lista en el brief.
4. **Estado del plan:** cambia la línea a `> Estado: ✅ aprobado y subido el AAAA-MM-DD` (o `✅ aprobado (sin subir: upload = false)`).
5. Pídele que **lo revise en la app** (la app es la verdad) → ok / ko. Si ko: corregir → nueva tabla → nuevo OK. Borrar algo de Garmin **solo si él lo pide explícitamente** para esa cosa concreta; desprogramar sí, dentro del cambio acordado.
6. **Cierre** (marca cada punto en la tabla de progreso):
   - `athlete/goals/GOALS.md` → semana en curso: IDs subidos, decisiones y por qué, hilos abiertos, qué mirar la próxima vez.
   - `athlete/LEARNINGS.md` → lo aprendido sobre el atleta (con evidencia y fecha).
   - `athlete/LESSONS.md` → errores o correcciones del proceso (y `system/LESSONS.md` si sirve a cualquiera → proponerlo con `ctai-contribute`).
   - `athlete/*` → lo que haya cambiado (anclas, restricciones, disponibilidad).
7. **Lista de ficheros tocados** y commit + push final.

## Plantilla de `00_BRIEF.md`

```markdown
# Revisión AAAA-MM-DD — periodo AAAA-MM-DD → AAAA-MM-DD

**Modo:** ⚡ rápida / 🗣️ normal / 🔍 completa (cambios de modo, con la fase en que se hicieron)

## Progreso
| Fase | Estado |
|---|---|
| 0 · Datos + notas + conversación general (según el modo) | ⏳ |
| 1 · <label área 1> | ⏳ |
| 1 · … (una fila por área activa, en el orden de esta revisión) | ⏳ |
| 2 · La semana (05_WEEK) · OK en la completa | ⏳ |
| 3 · Planificación · OK por área en la completa: <área 1> / <área 2> / … | ⏳ |
| 4 · check + plan final (06_PLAN, en la web) · OK de subida | ⏳ |
| 5 · Subida · estado del plan · app · cierre | ⏳ |

## Paradas obligatorias (rápida) — cuáles saltaron y qué dijo

## Orden de las áreas y cambios de esta semana (respuesta literal)

## Recordatorio al empezar (solo recordatorio)

## Notas del buzón leídas

## Conversación general — respuestas literales

## Consultas desde la última revisión (LOG de las áreas)

## Datos del periodo
Ver `DATA.md` (generado por `scripts/garmin_data.py report`).
```
