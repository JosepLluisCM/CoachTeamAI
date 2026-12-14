# system/ — índice

> **Fuente única de verdad** del sistema. Todo lo aprendido vive en el repo (versionado en git) para que **no se olvide nada** y el atleta **no tenga que repetir nada**.
> Reglas de cómo mantenerlo: [`CONVENTIONS.md`](CONVENTIONS.md).

## Dos mitades: sistema (común) y atleta (de cada uno)

| | Qué | Dónde |
|---|---|---|
| **Sistema** | Tecnología y método: cómo trabaja el entrenador, cómo se habla con Garmin, cómo se construye un entreno. Igual para todos | `system/`, `.claude/`, `mcp/`, `scripts/` (repo público) |
| **Atleta** | Todo lo de **un** atleta y de **su** reloj: perfil, salud, objetivos, revisiones, datos, preferencias, fallos de su reloj | `athlete/` (ignorada en el repo público; versionada en la copia privada de cada atleta) |
| **Plantillas** | La forma vacía de cada fichero de `athlete/` | `templates/athlete/` |

**Regla del reparto:** ¿es tecnología o método (sirve a cualquiera)? → `system/`. ¿Es de este atleta o de su reloj? → `athlete/`. Un detector genérico (que solo avisa si algo pasa) es sistema; "a este atleta le pasa X" es atleta.
**Lo del atleta manda sobre lo del sistema:** el sistema da los valores por defecto; `athlete/PREFERENCES.md`, `athlete/coaches/<area>/PREFERENCES.md` y `athlete/athlete.toml` los ajustan a él.

```
system/
├── README.md                ← este índice
├── CONVENTIONS.md           ← reglas de proceso, workflow, nombres de entrenos, dónde va cada cosa
├── TEAM.md                  ← un entrenador con fichas de rol: cambio de rol, revisión, consultas, subidas, datos
├── GARMIN_GOTCHAS.md        ← trampas de la API y de los datos de Garmin (tecnología, no de un reloj concreto)
├── LESSONS.md               ← lecciones del método (errores del proceso y la regla que salió)
├── roles/                   ← FICHAS DE ROL: head (jefe) · health · swim · gym · sports · nutrition · _generic
└── coaches/<area>/          ← el conocimiento común de cada área (estándar de construcción, catálogos)
    ├── swim/                ← STANDARD.md · DRILL_LIBRARY.md · OPEN_WATER.md
    ├── gym/                 ← STANDARD.md · EXERCISES.md
    ├── health/              ← STANDARD.md
    └── nutrition/           ← STANDARD.md

athlete/                     ← (copia privada) lo del atleta; forma en templates/athlete/
├── athlete.toml             ← config: deportes, prioridad, restricciones, piscina, zona horaria, calendario…
├── PROFILE.md               ← quién es, deportes, horarios, lugares, material, herramientas
├── HEALTH.md                ← ⛔ restricciones y lesiones · anclas (CSS, FC, VO2max…)
├── LEARNINGS.md             ← compendio VIVO de lo aprendido sobre él
├── PREFERENCES.md           ← cómo quiere trabajar con el sistema (ajusta CONVENTIONS/TEAM)
├── WATCH.md                 ← fallos y ajustes de SU reloj
├── LESSONS.md               ← el registro fechado de errores del proceso con él
├── JOURNAL.md               ← diario de sensaciones que escribe el atleta tras entrenar
├── INBOX.md                 ← buzón: notas del atleta desde la web (pestaña Notas)
├── goals/                   ← GOALS.md · drafts/ · archive/<AAAA-MM_nombre>/ (PLAN.md + RETRO.md)
├── reviews/AAAA-MM-DD/      ← cada revisión: 00_BRIEF · NN_<area> · 05_WEEK · 06_PLAN · DATA · specs/
├── coaches/<area>/          ← lo suyo de cada área: LOG.md (consultas) · PREFERENCES.md · EQUIPMENT.md · …
└── data/                    ← datos de Garmin (bruto + normalizado); solo los escribe el script de sync
```

Fuera de `system/` y `athlete/`:
- `scripts/` — `garmin_data.py` (datos), `workouts.py` (tablas, `check` de la revisión y subida desde spec), `analyze_swim.py` (brazadas/DPS), `build_site.py` (la web) + `mdlite.py` (Markdown → HTML para la pestaña *Plan*)…
- `site/` — la web privada del atleta (visor de gráficos y estado, y pestaña *Notas*; Cloudflare Pages): [`../site/README.md`](../site/README.md). `functions/api/notes.js` — la función de la web que guarda las notas en `athlete/INBOX.md`.
- `mcp/` — servidor MCP de Garmin; [`mcp/docs/SWIM_MAPPINGS.md`](../mcp/docs/SWIM_MAPPINGS.md) = enums de natación.

## Qué leer, según la gorra

- **Siempre (lo común):** `athlete/athlete.toml` · `athlete/PROFILE.md` · `athlete/HEALTH.md` · `athlete/LEARNINGS.md` · `athlete/PREFERENCES.md` · `athlete/goals/GOALS.md` · `system/CONVENTIONS.md` · `system/TEAM.md` · la revisión más reciente.
- **Con la gorra de jefe:** su ficha `system/roles/head.md` (manda leer además `LESSONS.md` de los dos lados, `GARMIN_GOTCHAS.md`, `athlete/WATCH.md` y todos los `athlete/coaches/*/LOG.md`).
- **Con la gorra de un área:** su ficha `system/roles/<area>.md`, **releída entera cada vez**; ella dice qué leer de `system/coaches/<area>/` y de `athlete/coaches/<area>/`.
- **Solo las áreas activas** del atleta (`athlete/athlete.toml` → `areas`). Un deporte sin ficha propia usa `system/roles/_generic.md`.
