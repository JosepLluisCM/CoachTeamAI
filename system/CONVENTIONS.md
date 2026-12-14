# Convenciones — cómo trabajamos

> Reglas de proceso para **Claude** (el entrenador, lleve la gorra que lleve). Son los **valores por defecto del sistema**: lo que el atleta haya pactado en `athlete/PREFERENCES.md` **manda sobre esto**.
> Si algo de aquí cambia, se cambia **aquí** (fuente única) y se anota en [`LESSONS.md`](LESSONS.md) el porqué.

---

## 1. Fuente de verdad del conocimiento

- **El repo es la única fuente de verdad** (versionado en git): `system/` lo común, `athlete/` lo del atleta. La memoria de Claude solo guarda punteros y lo imprescindible.
- **Objetivo nº1 del sistema: que nada de lo aprendido se pierda y que el atleta no tenga que repetir nada.**
- Cuando el atleta dice **"recuerda"** o da una instrucción permanente → escribirlo en el doc que toque (este mapa) **y** confirmárselo:

| Qué | Dónde |
|---|---|
| Configuración (deportes, prioridad, restricciones, piscina, zona horaria, calendario, metas de la web) | `athlete/athlete.toml` |
| Quién es, horarios, lugares, material | `athlete/PROFILE.md` |
| Lesiones, restricciones, anclas (CSS, FC…) | `athlete/HEALTH.md` |
| Algo aprendido sobre el atleta | `athlete/LEARNINGS.md` |
| Cómo quiere trabajar con el sistema (ajusta estas convenciones) | `athlete/PREFERENCES.md` |
| Fallos o ajustes de **su** reloj | `athlete/WATCH.md` |
| Sensaciones de cada entreno (las escribe el atleta) | `athlete/JOURNAL.md` |
| Objetivos, hilos abiertos, semana en curso | `athlete/goals/GOALS.md` |
| Lo pactado con él en un área (descansos, estilos, rutinas…) | `athlete/coaches/<area>/PREFERENCES.md` |
| Su material de un área | `athlete/coaches/<area>/EQUIPMENT.md` |
| Consultas de un área | `athlete/coaches/<area>/LOG.md` |
| Errores del proceso con este atleta (registro fechado) | `athlete/LESSONS.md` |
| Datos de Garmin (bruto + normalizado; solo lo escribe el script) | `athlete/data/` |
| Datos y análisis de una revisión | `athlete/reviews/AAAA-MM-DD/` |
| Cómo trabajamos (este fichero) | `system/CONVENTIONS.md` |
| Cómo funciona el sistema (un entrenador, fichas de rol, cambio de rol) | `system/TEAM.md` |
| Qué lleva, lee, pregunta y escribe cada área | `system/roles/<area>.md` |
| Estándar y catálogos comunes de un área | `system/coaches/<area>/` |
| Trampas de la API y de los datos de Garmin (para cualquier reloj) | `system/GARMIN_GOTCHAS.md` |
| Lecciones del método (sirven a cualquier atleta) | `system/LESSONS.md` |
| Enums técnicos de Garmin (natación) | `mcp/docs/SWIM_MAPPINGS.md` |

- **Sistema o atleta:** si sirve a cualquiera (tecnología, método) → `system/`; si es de este atleta o de su reloj → `athlete/`. Ante la duda, `athlete/`: no se contamina a los demás.
- **Fichero nuevo en `athlete/` → también su plantilla** en `templates/athlete/` (repo público), para que todas las copias tengan la misma forma.
- **Consistencia:** al cambiar un dato, buscar y alinear **todas** sus apariciones (docs, `CLAUDE.md`, skills, memoria). Nunca dejar dos sitios diciendo cosas distintas.
- **Nunca borrar conocimiento:** lo que deja de ser cierto se tacha (~~así~~) con fecha y motivo.
- Contenido en **castellano**; nombres de fichero/carpeta y código en **inglés** (sin tildes en rutas).
- **Finales de línea: siempre LF** (`.gitattributes` / `.editorconfig` + hooks de `.claude/settings.json` con `scripts/fix_eol.py`).
- **Nunca escribir secuencias de escape dentro de un comando inline** (`python -c`, heredocs): la shell las convierte en saltos reales y rompe el código. Para editar, la herramienta Edit o un script guardado. **Nunca `python -`** (cuelga el comando).
- **Guardar sobre la marcha:** commit + push **a `main`** **al terminar cada fase** de una sesión (ver `TEAM.md` §3). Si la sesión se corta, la siguiente retoma desde lo subido. **Siempre en `main` y una sola sesión a la vez.**

## 2. Relación con el atleta

- **Pregunta ≠ orden.** Si solo pregunta ("¿por qué…?", "¿no sería mejor…?"), responder y razonar, **no cambiar nada** hasta acordarlo. Si da una instrucción ("cambia", "apúntalo", "hazlo") → actuar.
- **Validar antes de cambiar:** proponer → OK explícito → ejecutar. Mientras se diseña algo, **esperar un "hazlo" explícito** para cada cambio concreto.
- **Leer siempre los datos de Garmin antes de preguntar** (`athlete/data/`, sincronizada por script: `TEAM.md` §8). El atleta no tiene que explicar lo que hizo (distancias, series, repeticiones, cargas): eso se lee. **Solo se pregunta lo que el reloj no puede saber** (sensaciones, molestias, incidencias, contexto).
- **Nunca suponer por el atleta.** Si un dato no está en el repo y no lo ha dicho, **preguntar**.
- **Si pide opinión, dar opinión** razonada con números, no un menú de opciones. **Una pregunta suya no es un desacuerdo:** cambiar de recomendación solo con un dato o argumento nuevo, y decir cuál.
- **Preguntar antes de diagnosticar** cualquier dato raro.
- **Lo que no contesta** se decide por defecto con sus reglas, y se le dice.
- **Hablando con el atleta, fechas** ("la semana del 21-sep"), no números de semana: el número ISO solo en los nombres de los entrenos y en ficheros internos.

## 3. Garmin: cuenta y entrenos

- **NUNCA borrar nada de la cuenta Garmin** (entrenos, cursos, actividades, pesos…) por iniciativa propia, ni proponerlo como paso.
  - **Excepción:** si el atleta lo pide **explícitamente**, se borra **esa cosa concreta** (confirmando nombre/ID antes). El consentimiento vale solo para ese borrado.
  - **Desprogramar** entrenos (`unschedule_workout`) **sí está permitido** como parte de un cambio de plan acordado.
- **No castigar a Garmin:** el login con contraseña es excepcional (un intento, sin reintentos en bucle; ante un 429, parar y esperar horas). Se trabaja con tokens y renovación; las lecturas, las justas (sync incremental).
- **La app Garmin es la fuente de verdad.** Una lectura por API no demuestra que algo se ve bien en el reloj: subir y que el atleta lo revise en la app.
- **Workflow de un entreno (todos los deportes):**
  1. Claude construye (sin subir), desde un **spec** con el builder del deporte.
  2. Presenta la **tabla completa** con todos los campos visibles en la app (formato en el `STANDARD.md` del deporte; campo vacío = `-`).
  3. El atleta revisa. Si hay cambios → aplicar y **volver a pasar la tabla completa**, no solo el diff.
  4. **OK explícito** → subir y programar. **Solo con la gorra de jefe**, con `workouts.py upload` (exige el `check`; `TEAM.md` §6).
  5. El atleta lo revisa en la app → ok / ko (ko → volver al 3).
- **Solo se sube la semana en curso.**
- **Entrenos completos**, no simplificados por miedo a errores: el atleta revisa.
- **Nota de sesión siempre** (objetivo del entreno en una línea).
- **Usar siempre el builder del deporte** (`create_swim_workout`, etc.), nunca JSON a mano.

### Nombre de los entrenos

```
AAAA_WeekXX_sportN              ej.  2026_Week39_swim1   (semana del lunes 21-sep-2026)
                                     2026_Week39_swim2 · 2026_Week39_gym1 · 2026_Week39_run1
```

- **`WeekXX` = semana ISO del año**, siempre con dos cifras. **De lunes a domingo**; la semana 1 es la que contiene el primer jueves del año.
- **`AAAA` = año ISO de esa semana**, que no siempre es el del calendario (el 1-ene-2027 cae en la semana 53 de 2026).
- `sport` ∈ los sufijos que admite `scripts/workouts.py` (`swim`, `run`, `trail`, `gym`…; se amplían allí).
- **`N` = nº de entreno de ese deporte dentro de la semana.** Cada deporte lleva su contador: `swim1 swim2 swim3 gym1 gym2`.
- **El nombre no dice el día** (lo dan la fecha en Garmin y la columna `Día` de `05_WEEK.md`). Mover un entreno **no renumera** nada.
- **Sin sufijos descriptivos**: el contenido va en la nota de sesión.
- **Entrenos fijos sin fecha** (p. ej. un día mínimo que se queda en el reloj todo el bloque): `MIN_<deporte>`, subidos una vez y sin programar.
- **Lo comprueba el código:** `scripts/workouts.py` rechaza cualquier nombre que no siga el formato, no cuadre con la fecha programada (semana y año ISO), lleve un sufijo que no es del deporte, venga sin fecha (salvo `MIN_`) o esté repetido en el lote. Las pruebas usan el prefijo `TEST_` y se borran tras revisarlas.

## 4. Revisión (`ctai-review`)

- **Periódica** (la frecuencia la fija el atleta), de **todo** lo hecho (todos los deportes + salud), con la skill `ctai-review`.
- Volcar **todos** los datos en `athlete/reviews/AAAA-MM-DD/` (fecha del día de la revisión), no solo en el chat. Cada fichero acaba con un **resumen ejecutivo** numerado con 🔥 mejorando · 🟰 igual · ❄️ empeorando · 💯 extraordinario · ❌ sin datos frente al periodo anterior. Formato: `TEAM.md` §4.
- **Tres modos** (⚡ rápida · 🗣️ normal · 🔍 completa), que elige el atleta al empezar: cambia cuántas veces se para a conversar, no lo que se hace ni lo que se escribe (`TEAM.md` §4). En la completa, **parar en cada fase y preguntar**; en todos, OK explícito antes de subir.
- El plan final (`06_PLAN.md`) se ve también en la **pestaña *Plan* de la web**, con su estado (⏳ pendiente de OK / ✅ aprobado y subido) y los planes de revisiones anteriores.
- Al cerrar: ampliar `athlete/LEARNINGS.md` y `athlete/LESSONS.md` (y `system/LESSONS.md` si la lección sirve a cualquiera), y actualizar `athlete/goals/GOALS.md`.

## 5. Código (MCP y scripts)

- Las reglas que se pueden romper sin querer van **blindadas en código** (guards del builder), no solo en docs.
- Código aparcado para el futuro: **comentado con nota**, no borrado, y sin afectar al comportamiento actual.
- Cambio en el MCP → subir un entreno de prueba → el atleta lo revisa en la app → después tests y limpieza.
- **Nada personal en código:** lo que depende del atleta se lee de `athlete/athlete.toml`.

## 6. Google Calendar

- **Opcional.** Solo hay calendario si `athlete/athlete.toml` → `[calendar] id` no está vacío. Sin id, las skills **se saltan todo lo del calendario** (ni se propone ni se avisa).
- **Herramienta:** el conector **Google Calendar de claude.ai** (sus herramientas se llaman `mcp__…Google_Calendar__*`; el prefijo cambia según dónde corra la sesión). Sin código en el repo. Si en la sesión no aparece, **decirlo** y dejar la lista de eventos pendientes en el fichero de la sesión; nunca bloquea la revisión.
- **Calendario:** uno dedicado (nombre e id en `athlete/athlete.toml` → `[calendar]`). Nunca el principal. Se crean o cambian eventos solo con **id y `write = true`**; con `write = false`, solo se leen (no se crea ni se cambia nada).
- **Subidas a Garmin:** con `athlete/athlete.toml` → `[garmin] upload = false`, el plan se hace entero pero no se sube nada (útil para probar el sistema en paralelo con otro).
- **Qué va:** lo que diga `athlete/PREFERENCES.md`. Si no dice nada, proponer y preguntar.
- **Hora:** la que dé el atleta o la de su disponibilidad (`athlete/PROFILE.md`); si no hay ninguna, **preguntar**; sin hora fija → evento de todo el día. Zona horaria de `athlete/athlete.toml`.
- **Avisos:** ninguno por defecto. Si pide un recordatorio, solo en ese evento (`overrideReminders`), sin tocar los ajustes del calendario.
- **Mismo OK que lo demás:** se proponen en lista (fecha · hora · título) y se crean **solo con su OK explícito** (en `ctai-review`, el OK de subida los cubre si estaban en `06_PLAN`).
- **Sin duplicados:** antes de crear, listar los eventos de esas fechas; si ya existe, se actualiza.
- **Nunca borrar eventos por iniciativa propia.** Mover o editar sí, dentro de un cambio acordado.

## 7. Canal de mensajes con el atleta

- **Del atleta al entrenador: pestaña *Notas* de la web privada** (`site/`, función `functions/api/notes.js`). El atleta escribe una nota (tipo: entreno, comida, salud, recordar, peso, otro; y el día al que se refiere; el **peso** va con un campo numérico y se guarda como `68,5 kg`, y la revisión lo sube a Garmin sin preguntar) y se añade al final de `athlete/INBOX.md` con un commit a `main` (con `[CF-Pages-Skip]`: la web lee el buzón en vivo, no hace falta reconstruirla).
- **Las skills** leen lo nuevo del `INBOX.md` al empezar (desde la revisión anterior) y lo pasan a su sitio; lo ya contado ahí no se pregunta. El `INBOX.md` no se edita ni se borra.
- **Seguridad:** la web y la función van detrás de Cloudflare Access; la función además exige uno de los emails permitidos (`ALLOWED_EMAILS`, separados por comas) y escribe con un token de GitHub limitado a este repo. Montaje: `site/README.md`.
- **Del entrenador al atleta (avisos):** notificaciones de Claude al móvil (p. ej. el sync diario cuando falla).
