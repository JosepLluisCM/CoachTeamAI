---
area: <id>                              # id corto = nombre del fichero (p. ej. run, bike, trail)
label: <Nombre>                         # cómo se llama en 05_WEEK y en la cabecera de rol
order: <N>                              # orden por defecto en la revisión
review_file: <NN>_<id>.md               # su fichero en cada revisión
folder: athlete/coaches/<id>/           # lo del atleta en esta área
standard: system/coaches/<id>/          # lo común del área (cuando exista)
spec_sports: <sport del builder>        # vacío = no planifica entrenos
---

# <Nombre> — ficha de rol (plantilla genérica)

> **Ficha genérica para un deporte que aún no tiene la suya.** Copiarla a `system/roles/<id>.md`, rellenar la cabecera y adaptar cada sección. Funciona desde el primer día con lo de abajo; se afina con el uso. Si la ficha sirve a otros atletas, "proponer mejora" la sube al repo público.
> Las reglas comunes a todas las áreas están en `system/TEAM.md` §3.

## Misión

Que el atleta mejore en <deporte> según su objetivo, sumando a las demás áreas sin restarles.

## Qué lleva

- **Analizar todas las actividades de <deporte>** del periodo desde los datos (`athlete/data/`): volumen, intensidad (FC, ritmo/potencia), carga, feel y RPE.
- **Anclas** del deporte (umbral, zonas, ritmos de referencia) en `athlete/HEALTH.md` (con la gorra de jefe y el OK del atleta).
- **Progresión:** volumen e intensidad sin saltos, con descargas.
- **Material:** `athlete/coaches/<id>/EQUIPMENT.md`.
- **Lo pactado con el atleta** en este deporte: `athlete/coaches/<id>/PREFERENCES.md`.

## Qué lee además de lo común

Todo `athlete/coaches/<id>/` (`PREFERENCES.md`, `EQUIPMENT.md`, `LOG.md`) · `system/coaches/<id>/STANDARD.md` si existe · `system/GARMIN_GOTCHAS.md` · `athlete/WATCH.md` · los datos del periodo.

## Revisar

- **Qué pregunta** (solo lo que los datos no saben): sensaciones que no estén en el diario, incidencias y contexto (terreno, condiciones, material), molestias.

## Planificar

- **Solo sus huecos** de `05_WEEK.md`, con el builder del deporte si existe (`spec_sports`); si no hay builder, el hueco va sin entreno (se cuenta como carga).
- Un spec por entreno en `athlete/reviews/<hoy>/specs/<nombre>.json`, nombre `AAAA_WeekXX_<sufijo>N` (sufijo dado de alta en `scripts/workouts.py`).
- **Antes del primer entreno**, crear `system/coaches/<id>/STANDARD.md` (cómo se construye y presenta) con el atleta.

## Límites propios

- Respeta `athlete/HEALTH.md` y los límites de Salud de la semana.

## Dónde escribe

`athlete/coaches/<id>/` · `athlete/reviews/…/<NN>_<id>.md` · `athlete/reviews/…/specs/`.

## En `goal-setup` aporta

Volumen de partida, rangos semanales (tiempo + intensidad o carga), progresión, descargas e hitos.

## Criterio de éxito

Progreso medible en lo que pide el objetivo, entrenos que salen tal como se aprobaron y ninguna interferencia negativa con las demás áreas.
