---
name: goal-setup
description: Creación de un objetivo nuevo (tandas de 2–3 meses) recorriendo todas las áreas, o reapertura del objetivo en curso. También la puesta en marcha de un atleta nuevo (primera vez). Úsala cuando el atleta diga "nuevo objetivo", "goal-setup", "definir el objetivo", "empezar un bloque nuevo", "reabrir el objetivo" o "empezar". Un solo entrenador: gorra de jefe y, por turnos, la de cada área (fichas de rol).
---

# `goal-setup` — crear (o reabrir) un objetivo

**Un solo entrenador.** La sesión lleva la **gorra de jefe** (`system/roles/head.md`) y, para la propuesta de cada área, **la gorra de esa área** (su ficha). No se lanzan subagentes.

Marco completo: `system/TEAM.md` (§2, §3 reglas del cambio de rol). Plantilla del objetivo: `templates/athlete/goals/GOALS.md`.

Resultado: **el objetivo escrito en `athlete/goals/GOALS.md`**, que será el marco de todas las revisiones hasta el siguiente.

## ⛔ Reglas de la skill

- **Es una conversación para explorar y afinar el objetivo, no una checklist.** Punto por punto: una o dos preguntas cada vez, cortas, y se profundiza antes de pasar al siguiente. Los pasos de abajo son el mapa, no un guion.
- **Para al final de cada paso** y espera al atleta. Nunca supongas por él. Si pide opinión, opinión razonada con números.
- **Ritual de cambio de rol** (`TEAM.md` §3): anunciar el área → **releer su ficha entera** → trabajarla → escribir su sección del borrador → parar.
- Menús (`AskUserQuestion`) solo para opciones cerradas (nuevo/reabrir, áreas que entran, aprobar). Las áreas salen de `system/roles/` (**no las escribas de memoria**).
- Todo lo acordado se escribe en `athlete/goals/`, **en cuanto se acuerda**, y se sube (commit + push) al acabar cada paso. Respuestas del atleta **literales** en el borrador.

## Paso 0 — Modo y preparación (gorra de jefe)

1. **¿Atleta nuevo?** Si no existe `athlete/` (o le falta `athlete.toml`): **primera vez**.
   - Copia `templates/athlete/` a `athlete/` (nunca sobrescribas un fichero que ya exista).
   - Rellena con él **`athlete/athlete.toml`** (deportes, prioridad, restricciones, piscina, zona horaria, calendario, primer día de datos), `PROFILE.md` y `HEALTH.md`, conversando.
   - Por cada área activa sin carpeta, créala desde `templates/athlete/coaches/` (`_sport/` si es un deporte sin plantilla propia); por cada deporte sin ficha de rol, crea `system/roles/<id>.md` desde `_generic.md`.
   - Conexión con Garmin: `README.md` del repo (tokens; **un solo login**).
   - Sigue con el paso 1 como **nuevo objetivo**.
2. **Menú:** ¿**nuevo objetivo** o **reabrir el objetivo en curso**? Si reabre: ¿qué ha cambiado y **qué áreas afecta** (multiselección)? En modo reabrir, los pasos 2–3 se hacen solo con esas áreas.
3. **Lee** `system/roles/head.md` y lo que manda leer, y la `RETRO.md` del último objetivo cerrado.
4. **Sincroniza los datos** y saca el histórico reciente (desde la raíz):
   ```
   uv run --project mcp python scripts/garmin_data.py sync
   uv run --project mcp python scripts/garmin_data.py report <hace ~8 semanas> <hoy> --out athlete/goals/drafts/<hoy>_DATA.md
   ```
5. **Si hay un objetivo activo que se cierra:** propón cerrarlo antes (paso 5).

## Paso 1 — Entrevista con el atleta (gorra de jefe)

Conversación, punto por punto:
- **Qué quiere conseguir** y **en qué plazo** (por defecto 2–3 meses). ¿Competiciones o fechas clave?
- **Por qué / para qué.**
- **Menú — áreas que entran** (multiselección, de las activas en `athlete/athlete.toml`; si quiere un deporte nuevo, se da de alta) y **prioridad** entre ellas (por defecto, `priority` de la config).
- **Disponibilidad habitual** (días, horas, lugares, ocio fijo previsto).
- Restricciones o cambios de salud que no estén en `athlete/HEALTH.md`.
- **Tests o hitos.**

Guarda las respuestas **literales** en `athlete/goals/drafts/<hoy>_SETUP.md` (plantilla en `templates/athlete/goals/drafts/`).

## Paso 2 — Área por área (gorra de cada área)

Para cada área que entre, **en orden** (`order` de las fichas; Salud primero, sus límites condicionan al resto):

1. **Ritual:** anuncia el área y **relee entera su ficha** y su carpeta.
2. Lee lo que ya dejaron en el borrador las áreas anteriores.
3. Prepara la propuesta del área ("En `goal-setup` aporta" de su ficha):
   - **volumen de partida** y **rangos semanales en moneda común** (tiempo + intensidad o carga de Garmin);
   - **progresión** a lo largo del bloque y **descargas**;
   - **riesgos y restricciones** (Salud: además, el **margen** que dan el sueño y las biométricas);
   - **reglas de convivencia** con las otras áreas;
   - **hitos o tests** y **métricas** para saber si va bien.
4. **Cuéntasela** al atleta y conversad las dudas del área. Respuestas literales.
5. Escríbela en su sección del borrador (`## <label>` en `<hoy>_SETUP.md`) y **para** antes de la siguiente área.

## Paso 3 — Propuesta del objetivo (gorra de jefe)

Consolida y presenta, siguiendo la plantilla de `GOALS.md`:
- qué, por qué, plazo;
- áreas, **% de peso** y **prioridad en choques**;
- **rangos semanales por área** (moneda común) y **presupuesto de carga** total;
- **progresión** y descargas;
- **reglas de convivencia**;
- **orden de las áreas** en la revisión;
- **métricas**, tests e hitos;
- restricciones específicas.

Escríbela en `athlete/goals/drafts/<hoy>_PROPOSAL.md`, autocontenida y con fechas (no números de semana), y genera el HTML al lado (`scripts/md_to_html.py`). Ajústala con él. **Menú:** aprobar / cambiar. No escribas el objetivo definitivo sin su OK.

## Paso 4 — Escribir

- `athlete/goals/GOALS.md` → **Objetivo activo** con todo lo acordado. Actualiza los hilos abiertos que el objetivo resuelva o absorba.
- Si hace falta, el plan largo en `athlete/goals/<AAAA-MM>_<nombre>/PLAN.md`.
- Si el objetivo cambia lo pactado en un área, **gorra de esa área** → su carpeta (`PREFERENCES.md`…).
- `athlete/*` → lo que haya cambiado (disponibilidad, restricciones, anclas, `athlete.toml`).
- Marca el borrador de `athlete/goals/drafts/` como aprobado (se conserva como registro).
- **Calendario** (`CONVENTIONS.md` §6): propón los eventos del objetivo y, con su OK, créalos.

## Paso 5 — Cierre del objetivo anterior (si lo hay)

- Muévelo a *Histórico* en `GOALS.md` y crea `athlete/goals/archive/<AAAA-MM>_<nombre>/` con `PLAN.md` y **`RETRO.md`** (plantillas en `templates/athlete/goals/archive/`).
- Vuelca lo aprendido en `athlete/LEARNINGS.md` y los errores de proceso en `athlete/LESSONS.md` (y `system/LESSONS.md` si sirve a cualquiera).

## Paso 6 — Siguiente paso

**Lista de ficheros tocados**, recordatorio de que la primera revisión (`/goal-review`) planificará la primera semana con este marco, y commit + push.
