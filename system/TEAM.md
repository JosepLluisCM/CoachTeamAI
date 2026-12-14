# El equipo — cómo funciona

> Marco del sistema de entrenamiento. Lo lee siempre la sesión antes de actuar.
> **Un solo entrenador con fichas de rol** (no subagentes: con subagentes el atleta pierde la sensación de hablar con alguien y se gastan muchos más tokens; `LESSONS.md`).
> Si la estructura cambia, se cambia aquí y se anota en `LESSONS.md`.

---

## 1. Un entrenador, varias fichas

- **El atleta habla siempre con un solo entrenador**: la propia sesión de Claude. No se lanzan subagentes.
- El entrenador lleva **una gorra cada vez**: la de **jefe** o la de **un área**. Cada gorra es una **ficha de rol** en [`roles/`](roles/): qué lleva el área, qué lee, qué pregunta, cómo planifica, sus límites y **dónde escribe**.
- **Las áreas posibles son las fichas de esa carpeta**; **las del atleta son las que active `athlete/athlete.toml` (`areas`)**. **Nunca se escriben de memoria**: las skills y el script de comprobación leen la carpeta y la config.
- Cada ficha empieza con una cabecera que lee el código (`scripts/workouts.py check`):
  ```
  ---
  area: swim                          # id corto (= nombre del fichero)
  label: Natación                     # cómo se llama en 05_WEEK (columna Área) y en la cabecera de rol
  order: 2                            # orden por defecto en la revisión (lo puede cambiar el objetivo)
  review_file: 02_swim.md             # su fichero en cada revisión
  folder: athlete/coaches/swim/       # lo del atleta en esta área (escribe aquí)
  standard: system/coaches/swim/      # lo común del área (estándar, catálogos)
  spec_sports: swim                   # qué specs puede producir (vacío = no planifica entrenos)
  ---
  ```
- **Añadir un área (un deporte nuevo):**
  1. Copiar `roles/_generic.md` a `roles/<area>.md` y rellenarla (cabecera + secciones).
  2. Su carpeta del atleta: `athlete/coaches/<area>/` desde `templates/athlete/coaches/_sport/` (`LOG.md`, `PREFERENCES.md`, `EQUIPMENT.md`). Si planifica entrenos, su `system/coaches/<area>/STANDARD.md`.
  3. Si usa un deporte o sufijo de nombre nuevo, añadirlo en `scripts/workouts.py` (`NAME_SPORT`) y en `CONVENTIONS.md` §3.
  4. Activarla en `athlete/athlete.toml`.

  Con eso aparece sola en `ctai-review`, `ctai-setup`, `ctai-consult` y en el `check`. Las skills no se tocan. Si el área sirve a otros atletas, `ctai-contribute` la sube al repo público.

## 2. Los 3 tipos de sesión (= 3 skills)

| Skill | Frecuencia | Qué hace | Resultado |
|---|---|---|---|
| **`ctai-setup`** — crear (o reabrir) un objetivo | 1 por objetivo (tandas de 2–3 meses) | El entrenador recorre las fichas de **todas** las áreas activas para proponer el objetivo | `athlete/goals/`: prioridades, %, **rangos por área**, progresión, orden de las áreas |
| **`ctai-review`** — revisión y planificación | Periódica (la fija el atleta) | En **tres modos** que elige el atleta: ⚡ rápida (datos + notas → plan → un OK), 🗣️ normal (una ronda de preguntas → plan → cambios → OK), 🔍 completa (área por área → semana → OK → entrenos → OK → subida) | `athlete/reviews/AAAA-MM-DD/` + pestaña *Plan* de la web |
| **`ctai-consult`** — consulta | A demanda del atleta | Pregunta **de qué área** es la consulta, se pone esa gorra y conversan | Lo decidido, escrito donde toca + entrada en el `LOG.md` del área |

**Reglas comunes de las skills:**
- **Conversación, no formularios.** Menús (`AskUserQuestion`) **solo** para aprobar (semana, plan, subida, objetivo) y para elegir entre opciones cerradas (p. ej. el área de una consulta).
- **Extensibles:** las áreas salen de `system/roles/` y `athlete/athlete.toml`. Lo común vive en `system/` y en scripts; las skills lo referencian, no lo copian.

## 3. Reglas del cambio de rol (anti-lío) ⛔

El riesgo de un solo entrenador es mezclar áreas. Estas reglas lo evitan; las que se pueden romper sin querer las vigila además el código (§4, `check`).

1. **Ritual de cambio de rol, siempre igual:**
   1. Anunciar el área en el chat (p. ej. "🏊 Natación").
   2. **Releer la ficha entera** del área (y, al planificar, su `STANDARD.md` y `athlete/coaches/<area>/PREFERENCES.md`). **Nunca de memoria**, aunque se haya leído hace una hora.
   3. Trabajar el área y escribir su fichero.
   4. Marcarla en la tabla de progreso del brief y **parar**: "¿algo más de <área> o seguimos?". En `ctai-review` rápida y normal no se para: el ritual (anunciar, releer, escribir, marcar) se hace igual.
2. **Se relee dos veces por área** en cada revisión: al revisarla y al planificar sus entrenos.
3. **Cabecera de rol** en cada fichero de área de la revisión: `> Rol: <label> · ficha: \`system/roles/<area>.md\` · escribe en: <folder>, este fichero`. Si algo se escribe fuera de lo que dice la ficha, se ve (y el `check` lo exige).
4. **Entre áreas, solo lo escrito.** Con la gorra de un área, lo que se toma de otra es lo que está en **su fichero** de la revisión, no lo que se recuerde de la conversación. Por eso cada área apunta las respuestas del atleta en su fichero **antes** de pasar a la siguiente.
5. **Cada cosa en su sitio:** lo del atleta en un área va a su `folder`; lo común del atleta (`athlete/*.md`, `athlete/goals/`) solo con la **gorra de jefe** y su OK cuando cambia algo suyo; `system/` solo si la lección sirve a cualquiera.
6. **Con la gorra de un área no se decide como jefe:** el área se revisa entera y dice lo que necesita; recortar, priorizar o dejar algo fuera se decide al montar la semana, con la gorra de jefe.
7. **Se escribe en cuanto se acuerda**, no al final. Al cerrar cualquier skill, el entrenador enseña la **lista de ficheros que ha tocado**.
8. **Commit + push a `main` al terminar cada fase** (o cada área en la fase 1). La sesión puede cortarse (límite de uso, máquina de la nube reciclada): lo subido no se pierde. **Siempre en `main`** (al empezar, `git checkout main && git pull`), nunca en ramas: la siguiente sesión arranca de `main` y lo que quede en otra rama no lo ve (ni el token de Garmin renovado). **Una sola sesión a la vez** (nube, PC o tarea programada).
9. **Retomar:** si la conversación se corta o se resume, releer `00_BRIEF.md` (tabla de progreso) y la ficha del área en curso antes de seguir. Si la sesión va muy cargada, la planificación puede hacerse en una conversación nueva que retome desde el brief.

**Reglas de siempre (no cambian):**
- **Las restricciones de `athlete/HEALTH.md` y los límites de Salud mandan** sobre cualquier plan.
- **Prioridades y % por área los fija el objetivo activo** (`athlete/goals/GOALS.md`); por defecto, el área `priority` de `athlete/athlete.toml`.
- **Todas las áreas activas revisan y planifican siempre.** Un área sin actividad se despacha en una línea, pero planifica igual; si no cabe esa semana, el jefe lo dice y lo justifica en `06_PLAN.md`.
- **Solo se sube a Garmin con la gorra de jefe**, con `workouts.py upload` y tras OK explícito. **Borrar: nunca**, salvo petición explícita del atleta para esa cosa concreta.
- Las actividades no planificadas **cuentan siempre como carga**.

## 4. La revisión (`ctai-review`)

### Principio: el jefe diseña la semana, las áreas la rellenan

**Lo que NO debe pasar:** cada área planifica lo suyo, la semana se llena de entrenos por todos lados → semana inasumible.
**Cómo se evita:** primero se revisan todas las áreas; después, **con la gorra de jefe**, se decide la estructura de la semana (el *esqueleto*); cada área crea **solo** lo que su hueco pide.

### Fases (ficheros en `athlete/reviews/AAAA-MM-DD/`)

| Fase | Gorra | Fichero | Qué |
|---|---|---|---|
| **0** | Jefe | `00_BRIEF.md` · `DATA.md` | Sincroniza **todo** el periodo (§8), diario, `LOG.md` de las áreas, recordatorio de pendientes, **conversación general** (ficha del jefe) y orden de las áreas. **Sin resumen de la semana**: datos, sensaciones y dudas. Respuestas **literales** |
| **1** | Cada área, **en orden** (una pasada) | `NN_<area>.md` (`review_file` de la ficha) | **Feedback de la semana** (cómo fue · puntos fuertes · a mejorar, con números) y **conversa** con el atleta. Salud fija los **límites**. Si algo cambia lo de un área anterior, se corrige su fichero y se dice. Aún no se planifica |
| **2** | Jefe | `05_WEEK.md` | **Diseño de la semana**: esqueleto con límites de Salud, rangos del objetivo y disponibilidad. **OK del atleta** (menú) |
| **3** | Cada área con huecos | sección *Entrenos* de su fichero + `specs/` | Rellena **solo sus huecos** con su `STANDARD.md` (releído). Tablas con `workouts.py table`. **El atleta las ve, las cambia o rebate al experto, y da el OK de los entrenos de esa área**. Las áreas sin huecos que planifican otra cosa (p. ej. Nutrición: menú y compra) lo hacen aquí |
| **4** | Jefe | `06_PLAN.md` | `workouts.py check` + checklist → **plan final** con el **resumen general** (cómo fue la semana y cómo va el objetivo) y todas las tablas. **OK de subida** (menú) |
| **5** | Jefe | — | `workouts.py upload` → revisión en la app → cierre (`GOALS`, `LEARNINGS`, `LESSONS`, carpetas de área) |

Los números de fichero siguen el `order` de las fichas; si un objetivo cambia el orden, los nombres no cambian.

### Modos (los elige el atleta al empezar)

Las fases, las gorras y los ficheros son **los mismos en los tres**; cambia cuántas veces se para a conversar. Detalle en la skill `ctai-review`.

- **⚡ Rápida:** sin conversación; se trabaja con los datos y las notas del buzón, con el estándar y la progresión del objetivo. Una parada: el OK del plan. Solo para antes si hay salud fuera de límites, una nota que pide una decisión o algo sin lo que no se puede planificar. No cambia el estándar, los rangos ni el objetivo.
- **🗣️ Normal:** una ronda de preguntas al principio (todas en un mensaje), y después el plan entero de golpe; cambios y OK.
- **🔍 Completa:** paradas en cada fase y en cada área (la tabla de arriba).

En los tres: `check`, **OK explícito sobre las tablas completas** antes de subir, y `06_PLAN.md` con su **línea de estado** (`> Estado: ⏳ pendiente de tu OK` → `✅ aprobado y subido el …`), que la web enseña en la pestaña *Plan*.

### Plantilla fija de los ficheros de área

```markdown
# NN · <label> — revisión AAAA-MM-DD

> Rol: <label> · ficha: `system/roles/<area>.md` · escribe en: `<folder>`, este fichero
> Periodo revisado: … · Semana a planificar: …

## 1. Análisis
## 2. Conversación
## 3. Límites o necesidades
## 4. Entrenos
## 5. Resumen ejecutivo
```

- **Análisis = el feedback de la semana**, siempre en este orden:
  1. **Cómo fue:** tabla `Qué · Ahora · Antes · ` con el icono de la comparación, más lo importante en pocas líneas. "Antes" = el periodo anterior (si no hay, la referencia que toque: base, ancla, objetivo; se dice cuál).
  2. **Puntos fuertes**, con números.
  3. **A mejorar**, con números.
  - **Iconos: 🔥 mejorando · 🟰 igual · ❄️ empeorando · 💯 extraordinario · ❌ sin datos**, siempre **para el atleta**, no para el número (FC en reposo que baja = 🔥). **💯** = récord o salto fuera de lo normal. Sin semáforos (no se refieren a nada).
- **Conversación:** preguntas del área y respuestas del atleta, **literales**.
- **Límites o necesidades:** Salud, los límites del periodo; el resto, lo que necesita su área (huecos, días, reglas de convivencia). Es lo que lee el jefe para el esqueleto.
- **Entrenos:** se rellena en la fase 3 (tabla completa de su `STANDARD.md`; "no aplica" si el área no planifica) + el **OK literal** del atleta.
- **Resumen ejecutivo:** numerado, con los iconos frente al periodo anterior.
- El `check` exige la cabecera de rol y estas cinco secciones, en este orden (`## N. Nombre`). Al rellenar, editar las secciones vacías existentes, no añadir otras.

### El esqueleto (`05_WEEK.md`)

Una fila por hueco. Es el **encargo** para cada área:

| Día | Área | Nombre en Garmin | Tipo / objetivo | Intensidad | Duración o volumen | Notas y restricciones |
|---|---|---|---|---|---|---|
| Mar 29 | Natación | `2026_Week40_swim1` | Técnica + aeróbico | Media | 45 min / ~2.500 m | — |
| Mié 30 | Gym | `2026_Week40_gym1` | Tracción + core | Media | 40 min | No el día antes de calidad de nado |
| Jue 1 | — | — | Descanso | — | — | — |
| Vie 2 | Ocio (fijo) | — (sin entreno) | Pádel | Social | ≤90 min | Cuenta como carga |

- **Columnas obligatorias:** `Día` (con el número del día), `Área` (el `label` de una ficha) y `Nombre en Garmin` (entre comillas invertidas si lleva entreno **a subir**). Las filas sin nombre entre comillas invertidas (descanso, ocio fijo, entrenos ya guardados en el reloj como `MIN_`) no llevan spec.
- Además: **presupuesto de carga** de la semana (tiempo total y días duros como máximo), días de descanso y reglas de convivencia.
- Si un entreno no cuadra con su hueco, se corrige el hueco **a la vista**, nunca en silencio.

### Validación (fase 4)

**Automática** — `uv run --project mcp python scripts/workouts.py check athlete/reviews/<hoy>/` (la subida la repite y **no sube nada si falla**):
- están los ficheros de **todas** las áreas activas, con su cabecera de rol y las cinco secciones en orden;
- cada hueco con nombre de `05_WEEK.md` tiene su spec, y **no hay ningún spec sin hueco**;
- el deporte de cada spec es de su área (`spec_sports`), el nombre coincide y la fecha cae en el día del hueco;
- todos los specs pasan los guards del builder y la convención de nombres.

**Del jefe** (lo que el código no ve):
- [ ] Cada entreno respeta el tipo, la intensidad y la duración de su hueco.
- [ ] La suma cabe en el presupuesto de carga y en la disponibilidad real.
- [ ] Se respetan los límites de Salud y `athlete/HEALTH.md`.
- [ ] Se cumplen las reglas de convivencia.
- [ ] Cada necesidad que pidieron las áreas tiene respuesta en `06_PLAN.md` (✅ / ❌ motivo / ⏸️ hasta cuándo).

Si algo falla: gorra del área → releer su ficha y su `STANDARD.md` → rehacer ese entreno → `table` y `check` otra vez.

### Decisiones del atleta en cada revisión

Con el estándar del objetivo por defecto, el atleta decide si lo sigue o lo cambia para esa semana: orden de las áreas, prioridades y %, mover entrenos, dejar un área fuera. Se pregunta en la conversación general (fase 0).

## 5. Consultas (`ctai-consult`)

- Al arrancar, **menú: ¿de qué área es la consulta?** (sale de `system/roles/` ∩ áreas activas; incluye "general / objetivo" = jefe).
- El entrenador se pone **esa gorra** (relee la ficha) y conversan. Puede cambiar de gorra si la consulta toca otra área, con el mismo ritual (§3).
- Al empezar, **sincroniza los datos** (`garmin_data.py sync`, §8).
- **Con el OK del atleta, lo decidido se escribe en el momento** donde toca.
- **Si afecta a entrenos ya subidos de la semana en curso**, se le dice y se le pregunta si se cambian ya (flujo completo: tabla → OK → subir) o en la próxima revisión. Nunca se queda sin avisar.
- **Cambios grandes** (prioridades, rangos, objetivo) → `athlete/goals/GOALS.md`; si son de calado, proponer reabrir el objetivo con `ctai-setup`.
- **Registro:** entrada en el `LOG.md` del área: fecha · pregunta · respuesta/decisión · **ficheros cambiados** · efecto en la semana en curso. La siguiente revisión lo lee en la fase 0.

## 6. Del plan al reloj (subidas)

Objetivo: **lo que el atleta aprueba es exactamente lo que se sube**, sin que nada lo reescriba por el camino.

1. Cada entreno es un **fichero de datos** (spec del builder) en `athlete/reviews/AAAA-MM-DD/specs/`.
2. `scripts/workouts.py table` genera la tabla de revisión **desde ese fichero**.
3. `scripts/workouts.py check` valida la revisión entera (§4).
4. Tras el OK, `scripts/workouts.py upload --yes` (repite el `check`, valida todo antes de subir nada, no duplica, sube en orden de día y relee lo guardado en Garmin).
5. El atleta revisa en la app → ok / ko.

## 7. Definición de cada área

En su ficha: [`roles/`](roles/). **La ficha es la única definición del área.** Lo que el atleta haya pactado en un área está en `athlete/coaches/<area>/PREFERENCES.md`.

## 8. Datos: una sola capa para todos

**"Leer del reloj"** significa: el entrenador saca lo que hizo el atleta de los **datos de Garmin**, no de preguntárselo. Y todos usan **la misma capa de datos**.

**El script de sincronización** (`scripts/garmin_data.py`) descarga **TODO** de Garmin a `athlete/data/`:
- actividades de cualquier deporte **con los splits, series y repeticiones completos, siempre**;
- sueño, HRV, FC, body battery, estrés, readiness, carga, peso, composición… (todas las métricas del reloj).

Propiedades:
- **Código, no agente:** mismo resultado siempre, sin saltarse días, rápido y barato.
- **Incremental:** solo baja lo que falta desde la última vez. Se puede lanzar en cualquier momento.
- **Guarda el bruto y además normaliza:** resúmenes limpios con los gotchas ya aplicados (horas locales, largos fantasma marcados, estilo del paso del entreno, carga por actividad…), para que todos trabajen con **los mismos números**.
- **Todo va a git** (en la copia privada), bruto incluido: **no se pierde ninguna información** aunque Garmin cambie o cierre el acceso.
- **`athlete/data/` solo la escribe el script.** El entrenador la lee; nadie la edita a mano.
- **Primer día de datos** = `athlete/athlete.toml` → `data_start` (lo anterior se ignora).

**Qué se lee y cómo se garantiza que no falta nada:**
- **Mapa declarado:** `scripts/garmin_fields.py` define cada columna de `athlete/data/normalized/` con su fichero bruto, su ruta y su conversión de unidades (`daily.csv`, `activities.csv`, `profile.csv`).
- **Cobertura:** cada `normalize`/`sync` recorre **todo** `athlete/data/raw/` y escribe `athlete/data/COVERAGE.md`. Ahí aparece cualquier campo con datos que no esté mapeado ni descartado con motivo, y el sync avisa. Si Garmin añade una métrica, sale ahí → se mapea en `garmin_fields.py`.
- **Informe del periodo:** `scripts/garmin_report.py` (con `garmin_data.py report`): resumen comparado con el periodo anterior · carga y estado · planificado vs hecho · actividades por deporte · sueño · recuperación · día a día · cuerpo y hábitos · perfil y umbrales · avisos automáticos. Las columnas sin datos se ocultan.
- **No se pregunta lo que ya está en el informe** (p. ej. sensación/RPE de cada entreno).

| Sesión | Quién sincroniza | Qué se lee |
|---|---|---|
| `ctai-review` | El **jefe**, en la fase 0, para todo el periodo | El volcado del periodo en `athlete/reviews/AAAA-MM-DD/DATA.md`. **Todas las áreas parten de esa misma foto** |
| `ctai-consult` | **El entrenador**, al empezar (rápido: solo baja lo nuevo) | Los datos al día. Para un detalle concreto, las herramientas de lectura del MCP |
| `ctai-setup` | El **jefe** | El histórico completo (tendencias largas) |

Comandos (desde la raíz):
```
uv run --project mcp python scripts/garmin_data.py sync [--since AAAA-MM-DD]        # incremental
uv run --project mcp python scripts/garmin_data.py report INICIO FIN --out <fichero>  # informe del periodo
python scripts/analyze_swim.py athlete/data/raw/activities/<año>/<fecha>_<id>/splits.json  # brazadas/DPS
```
**Borrados:** si el atleta borra una actividad en Garmin, el `sync` la quita de `athlete/data/`. Protección: si Garmin devuelve la lista vacía o faltan más de 3 de golpe, no borra nada y lo apunta como error en `athlete/data/state.json`.

Estructura: `raw/daily/<año>/<fecha>/*.json` · `raw/activities/<año>/<fecha>_<id>/` (endpoints + `original.zip` con el FIT) · `raw/profile/<fecha>/` · `raw/scheduled/` · `normalized/{daily,activities,profile}.csv` · `state.json`. **Sin comprimir** (git ya comprime; así se pueden leer y buscar). ~200 MB/año en disco; ~25 MB/año en git.

**Visualización:** la web privada del atleta (`site/`, generada con `scripts/build_site.py` desde `athlete/data/` y el plan de la última revisión) en Cloudflare Pages, protegida con Cloudflare Access. **Cada push a `main` la reconstruye sola.** No se genera ningún HTML aparte. Montaje y cómo ampliarla: [`../site/README.md`](../site/README.md).
