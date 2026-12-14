# CLAUDE.md — CoachTeamAI

Sistema de entrenamiento personal: habla con Garmin Connect a través de un servidor MCP propio (`mcp/`) y lo lleva **un solo entrenador** (Claude), que se pone la gorra de jefe o la de cada área con **fichas de rol** (`system/roles/`). Sin subagentes.

**Objetivo nº1 del sistema: que todo lo aprendido quede escrito y no se olvide, y que el atleta no tenga que repetir nada.**

## Dos mitades

- **Sistema** (este repo público): `system/` (método), `.claude/skills/`, `scripts/`, `mcp/`, `templates/athlete/`.
- **Atleta** (`athlete/`, solo en su copia privada): su configuración (`athlete.toml`), perfil, salud, objetivos, revisiones, datos, preferencias y los fallos de su reloj.
- **Regla del reparto:** tecnología y método → `system/`; lo de este atleta o de su reloj → `athlete/`. Lo del atleta manda sobre los valores por defecto del sistema.

## ⛔ OBLIGATORIO antes de actuar

Antes de **cualquier** entreno, consulta de datos o decisión de planificación, leer en esta sesión:

1. `system/README.md` — índice y qué leer según la gorra.
2. `athlete/athlete.toml` y `athlete/HEALTH.md` — **restricciones y lesiones** (mandan sobre todo).
3. `athlete/PROFILE.md` · `athlete/LEARNINGS.md` · `athlete/PREFERENCES.md` · `athlete/goals/GOALS.md`.
4. `system/CONVENTIONS.md` — cómo trabajamos, nombres de entrenos, dónde va cada cosa.
5. `system/TEAM.md` — un entrenador con fichas de rol: **reglas del cambio de rol**, revisión, consultas, subidas. Y la ficha del área que toque, **releída entera** al ponerse su gorra.
6. Natación: `system/coaches/swim/STANDARD.md` + `athlete/coaches/swim/PREFERENCES.md` + `mcp/docs/SWIM_MAPPINGS.md`.
7. Datos de Garmin: `system/GARMIN_GOTCHAS.md` + `athlete/WATCH.md`.

**Si no existe `athlete/`**: falta la puesta en marcha técnica, que hace el atleta por su cuenta (desde `templates/athlete/`). Díselo y para: ninguna skill la hace.

## Sesiones → skills

- **`ctai-setup`** — definir (o reabrir) el objetivo · **`ctai-review`** — revisión y planificación periódica (⚡ rápida · 🗣️ normal · 🔍 completa; la elige el atleta) · **`ctai-consult`** — consulta de un área. Detalle en `system/TEAM.md` §2.
- **`ctai-update`** — traer a la copia privada las mejoras del repo público · **`ctai-contribute`** — llevar al público una mejora hecha en la copia privada (sin nada personal).
- Scripts, desde la raíz: `uv run --project mcp python scripts/<script>.py …`.

**Para en cada fase y pregunta — nunca supone por el atleta.** (En `ctai-review`, cuántas paradas hay lo fija el modo que elige él; en todos, OK explícito antes de subir.) Al cerrar: ampliar `athlete/LEARNINGS.md`, `athlete/LESSONS.md` y `athlete/goals/GOALS.md`.

## Reglas duras

| Regla | Mecanismo |
|---|---|
| Las restricciones de `athlete/HEALTH.md` (p. ej. estilos prohibidos) mandan sobre todo | Seguridad + `athlete.toml` → `[restrictions]` |
| **NUNCA borrar nada de la cuenta Garmin** por iniciativa propia. Solo si el atleta lo pide **explícitamente**, para esa cosa concreta. Desprogramar entrenos sí | Instrucción permanente |
| **No castigar a Garmin:** login con contraseña excepcional, un intento, sin bucles; ante un 429, parar. Tokens + renovación | `system/GARMIN_GOTCHAS.md` |
| Tabla completa → revisión → **OK explícito** → subir → revisión en la app | Workflow (`system/CONVENTIONS.md`) |
| La app Garmin es la fuente de verdad (no las lecturas por API) | Instrucción permanente |
| Pregunta ≠ orden: si solo pregunta, no cambiar nada | Instrucción permanente |
| Nombres: `AAAA_WeekXX_sportN` (semana ISO; `N` = nº de entreno de ese deporte en la semana) | **Código** (`workouts.py`) |
| Natación solo con `create_swim_workout`; distancias múltiplo del permitido; drills con nota rica; descansos por tiempo; una intensidad por paso; nota de sesión | **Código** (el builder falla) |
| "Recuerda X" → escribirlo en el doc que toque | `system/CONVENTIONS.md` §1 |
| No mezclar áreas: ritual de cambio de rol, ficha releída, cabecera de rol, entre áreas solo lo escrito | `system/TEAM.md` §3 + **Código** (`workouts.py check`) |
| Secretos (tokens de Garmin, claves) **nunca a git en claro**; el token, solo cifrado (`athlete/garmin_tokens.enc`) y la clave fuera del repo | `.gitignore` + `scripts/garmin_tokens.py` |
| **Siempre en `main`:** al empezar, `git checkout main && git pull`; commit + push **a `main`** al acabar cada fase (en la nube la máquina se recicla). Nada de ramas `claude/…`: este permiso del atleta es permanente | `system/TEAM.md` §3 |
| **Una sola sesión a la vez** (nube, PC o tarea programada): dos sesiones renuevan el token de Garmin cada una por su lado y una se queda con la llave muerta | `system/GARMIN_GOTCHAS.md` + hook `pack --push` (el token renovado sube solo a `main`) |
