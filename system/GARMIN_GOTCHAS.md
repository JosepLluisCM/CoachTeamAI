# Garmin — gotchas de la API y de los datos

> Trampas **comprobadas** de Garmin Connect y de su API, que afectan a **cualquier atleta y cualquier reloj**. Leer antes de analizar cualquier semana o construir un entreno.
> Lo que hace **el reloj de un atleta concreto** (fallos, ajustes, casos con fecha) va en su `athlete/WATCH.md`, no aquí.
> Añadir aquí cada gotcha nuevo de tecnología, con su evidencia.

---

## Histórico

- Los datos anteriores a `athlete/athlete.toml` → `data_start` se ignoran (el sync empieza ese día).

## Horas y fechas

- **Los timestamps vienen en GMT/UTC** (inicios de body battery, strings y epochs `sleep_start`/`sleep_end` en ms). **Convertir a la zona horaria del atleta** (`athlete/athlete.toml` → `timezone`) antes de reportar una hora, con el cambio de horario incluido. Error típico: anunciar una "mejora de sueño" que era la hora en UTC.
  - Comprobación: el despertar local debe cuadrar con el inicio de los entrenos de primera hora.

## Peso

- **Las pesadas pueden subirse días después con fecha atrasada** (p. ej. el domingo se apunta la del miércoles). Con solo los 3 días de re-descarga no entraban nunca: el sync re-baja `weigh_ins` y `body_composition` de los **últimos 14 días** (`WEIGHT_REFETCH_DAYS` en `garmin_data.py`). Una pesada de hace más de 14 días se trae con `sync --since`. Sin esto, pueden faltar meses de pesadas sin que nada avise.
- El peso del perfil (`profile.csv` → `weight_kg`) es el último valor, sin fecha: la serie buena es `daily.csv` → `weight_kg`.

## Sueño

- **Noches editadas a mano** (columna `sleep_edit` = `manually_confirmed`; `enhanced_confirmed_final` = lo detectó el reloj): la ventana la puso el atleta y Garmin recalcula horas y fases con ella → **dato bueno, no corregir nada**. El sync re-baja los últimos 3 días, así que una edición hecha después del sync entra en el siguiente.
- **Noches de menos de 3 h o sin datos = detección fallida:** no usarlas en medias ni en conclusiones. El informe lo avisa.
- **Horario de sueño:** el bueno es `user_profile.userSleepWindows` (uno por día + `DAILY`). `userSleep.sleepTime/wakeTime` es el horario antiguo único y **no cambia** al editar los días en la app. **Cada ventana lleva el día en que te DESPIERTAS:** `SUNDAY 23:55→08:00` = la noche de sábado a domingo. `garmin_fields.py` lo traduce (`sleep_window` con el día en que te acuestas, `wake_window` con el día en que te despiertas). **No se puede escribir por API**: lo cambia el atleta en la app. **Es configuración del reloj, no dato de sueño.**
- Cuánto se fía uno del sueño que registra el reloj depende de cada atleta: ver su `athlete/WATCH.md` y preguntarle.

## Natación — actividades

- **El reloj adivina el estilo de cada largo** y lo guarda así en el FIT (también por vuelta). **La app enseña el estilo del paso del entreno** (FIT: `lap.wkt_step_index` → `workout_step.target_stroke_type`), que es lo que se nadó. **Manda el estilo del paso** (`scripts/analyze_swim.py` → `stroke_plan` / `effective_stroke`); el del reloj se guarda como `stroke_watch`. Sin entreno (nado libre, aguas abiertas), manda el reloj.
- **Cada largo se puede enlazar con su paso del entreno** (`wktStepIndex` en los splits): así se sabe si era calentamiento, drill, serie o vuelta a la calma. Requiere que el entreno se haya subido con el tipo de paso correcto.
- **Largos imposibles:** un largo de 25–100 m en 1–3 s no existe (salto de distancia). `analyze_swim.py` los marca; **verificar tiempos por largo antes de dar metros por buenos**. Ensucian cualquier curva de mejores ritmos.
- **Largos partidos:** un largo con muchas menos brazadas que la mediana puede ser medio largo partido en dos. `analyze_swim.py` los marca.
- **Vueltas cortas y rápidas = posible pulsación accidental del botón**; no darlas por buenas.
- **Paso cerrado en ~0,1 s justo al acabar un descanso por tiempo = doble pulsación fantasma del reloj** (visto en un FR265S; nadie pulsa dos veces tan rápido). Se descarta en el análisis y **no se le pide al atleta que cambie cómo pulsa**.
- **Sesiones imposibles** (modo piscina iniciado sin querer): regla `impossible_session` en `analyze_swim.py` — **DPS > 3,2 en piscina o ritmo más rápido que 1:00/100 m**. El informe la avisa y queda fuera de los gráficos. **La borra el atleta en Garmin** (nosotros nunca); el siguiente sync la quita de `athlete/data/`.
- **Cortar un entreno a medias:** parar la actividad y guardar. Pasar los pasos restantes con el botón hace que el reloj apunte metros que no se nadaron (en un drill apunta la distancia del plan).
- **Longitud de piscina:** **brazadas/largo = brazadas / longitud del vaso; DPS = longitud / brazadas.** En 25 m la DPS sale **inflada** (el doble de impulsos de pared): no comparar directamente con datos de 50 m.
- **`get_activity_splits` supera el límite de tokens** en nados largos → está completo en `athlete/data/` (`splits.json`); procesarlo con `scripts/analyze_swim.py`, no leerlo entero.
- **Aguas abiertas: un split lento no es fatiga por defecto.** Corriente, oleaje, aglomeración o tácticas mueven más los splits que la fisiología. **Preguntar primero.**
  - Test para separar **corriente** de **fatiga**: `max_speed_mps` del lap. Si el techo entero se hunde de forma uniforme → agua en contra. Con fatiga siguen apareciendo picos normales.
  - Si la FC media **sube** en el lap lento, estaba apretando contra algo.
  - El rumbo GPS de cada tramo ayuda a ver viento u olas de un lado.
  - La DPS en aguas abiertas se calcula sobre distancia GPS (sobre el fondo): **una corriente en contra hunde la DPS sin que cambie la técnica**.

## Natación — construir entrenos

- **Un paso `recovery` no graba distancia** (el reloj lo cuenta como descanso). Todo lo que se nada va como serie (`main`/`interval`); el descanso, como descanso. **El builder rechaza `recovery` en natación** (guard en código).
- **Objetivo de FC en natación:** se acepta al escribir pero **la app y el reloj lo ignoran**. Usar ritmo, esfuerzo u offset de CSS.
- **El ritmo de natación es un valor único** (sin rango).
- **Ritmo como intensidad del paso = pitido de pared:** el reloj pita en el momento en que tendría que estar tocando la pared a ese ritmo. **Llegar antes del pitido = vas rápido.** No es una alerta de "vas rápido/lento" (las **alertas de ritmo** son otra función del reloj). En la nota: *"llega a la pared con el pitido, no antes"*.
- **Un solo material por paso** (`equipmentType`). Si van dos (p. ej. pull buoy + palas), se sube uno y el otro se nombra al principio de la nota.
- **Repeats que acaban en descanso:** el builder fuerza `skipLastRestStep` siempre (si no, salen dos descansos seguidos en el reloj).
- **Lectura ≠ app:** Garmin acepta y guarda campos que luego ignora. Verificar siempre en la app.
- Enums (estilos, material, drills, condiciones de fin): [`../mcp/docs/SWIM_MAPPINGS.md`](../mcp/docs/SWIM_MAPPINGS.md). La fuente de verdad es `mcp/src/garmin_mcp/workout_builders.py`.

## Fuerza — construir entrenos

- **Nombre de ejercicio:** Garmin solo guarda el nombre si es una clave de su catálogo; sin categoría, el paso sale sin nombre. → `category` + `exercise` del catálogo (`system/coaches/gym/EXERCISES.md`; el builder lo valida) y el nombre propio en la nota.
- **Descansos con tipo `rest` (5)**, no `recovery` (4): con `recovery` la app los enseña sin la etiqueta de descanso.
- **Calentamiento y vuelta a la calma llevan siempre un ejercicio** (si no, sale "-").
- Las repeticiones que cuenta el reloj dependen del ejercicio y del modelo: ver `athlete/WATCH.md`. En fuerza, **manda lo que diga el atleta**.

## Métricas de entrenamiento

- **VO2max:** Garmin solo lo calcula **corriendo o en bici**. Para la natación es ruido.
- **`get_training_status`:** con versiones viejas de `garminconnect` devolvía `'NoneType' object has no attribute 'get'`. Arreglado en 0.3.15. Si vuelve a fallar: proxy = `acute_load` de `get_training_readiness`, y decirlo en la revisión.
- **CSS:** solo se lee por `get_critical_swim_speed` / `get_performance_profile` (endpoint `personal-information`, en **mm/s**). `get_lactate_threshold` es solo running. Caminos descartados: la ruta `(latest)CriticalSwimSpeed` de biometric-service solo admite DELETE; el CSS no está en metrics-service, userstats, fitnessstats, detalle de actividad, récords ni ajustes.
- **Zonas FC:** `get_heart_rate_zones` → perfiles DEFAULT y por deporte. Con el método **% FC máx (HR_MAX)** la FC en reposo **no mueve las zonas**. **`set_heart_rate_zones` con `resting_hr` desactiva la actualización automática**: para "usar promedio", que lo cambie el atleta en el reloj o en la app.
- **Algunos modelos no calculan endurance score ni hill score** (los endpoints responden vacío). Se descargan igual.

## Unidades y lecturas de la API (ya aplicado en `scripts/garmin_fields.py`)

- **Meteo de la actividad en °F** (`weather.temp`, `apparentTemp`, `dewPoint`). **El viento (`windSpeed`, `windGust`) en nudos**: datos de una estación de aeropuerto (METAR) cercana.
- **`avgStrokeDistance` (DPS de Garmin) en cm**, y **0 en piscina**. En piscina, la DPS fiable = largo ÷ brazadas por largo (`dps_len_m`). La de toda la sesión (`dps_m`) la inflan los largos de patada.
- `poolLength` en cm · `avgStrideLength` en cm · peso en **gramos** · CSS en **mm/s**.
- **Velocidad del umbral de lactato** (`lactate_threshold.speed_and_heart_rate.speed`): en décimas de m/s (0,286 → 2,86 m/s → 5:50/km).
- **Sensación y esfuerzo que anota el atleta al acabar** (en `activity.json`, `summaryDTO`):
  - `directWorkoutFeel`: 0 muy débil · 25 débil · 50 normal · 75 fuerte · 100 muy fuerte;
  - `directWorkoutRpe`: 10–100, equivale a un RPE de 1 a 10.
- **`get_training_readiness` devuelve varias lecturas al día**, de la más reciente a la más antigua. La que cuenta para planificar es la de la mañana (`get_morning_training_readiness`, `AFTER_WAKEUP_RESET`), que es la que enseña la app. Tras entrenar baja mucho.
- **Registro de hábitos (lifestyle):** se recogen en `lifestyle_yes` y `lifestyle_no`.
  - **Escribir: no se sabe cómo.** `garminconnect` solo trae el GET `/lifestylelogging-service/dailyLog/{fecha}`; esa ruta da **405** a POST/PUT y las variantes probadas dan **404**. La web de Connect no tiene el Lifestyle Log (solo la app del móvil). No seguir probando rutas a ciegas (riesgo de bloqueo de IP).
  - `completionStats` trae **los 7 últimos días**, del más antiguo al del fichero: el del día es el **último** (`-1`).
  - Los hábitos **de cantidad** (p. ej. `Mood` 1–10) traen el valor en `details[].amount`; `habits()` lo añade al nombre.

## Lista de entrenos en la app: orden

- Garmin ordena la lista de entrenos por **hora de creación, al segundo, el más nuevo arriba**; subiendo varios en pocos segundos salen mezclados.
- **Arreglo (`scripts/workouts.py upload`):** sube del último día al primero, con 1,2 s entre uno y otro → en la app salen en orden de día, el primero arriba.

## MCP: despliegue y configuración

- **Claude Code:** `.mcp.json` en la raíz → `uv run --directory mcp garmin-mcp` (ruta relativa: funciona en el PC y en la nube).
- **Tokens:** variable `GARMINTOKENS` (carpeta; por defecto `~/.garminconnect`). En claro, nunca a git. Para la nube viajan **cifrados** en el repo privado: `athlete/garmin_tokens.enc`, clave en la variable `GARMIN_TOKENS_KEY` (entorno de la nube, nunca en el repo). Los hooks lo hacen solos: al empezar la sesión `scripts/garmin_tokens.py unpack`, al acabar cada turno `pack --push`; **gana siempre el más nuevo** (caducidad del token), así una copia vieja nunca pisa la buena. Si `pack` lo cambia, **el propio hook hace commit (solo de ese fichero) y push a `main`**: un token renovado que no llega a `main` está muerto para la siguiente sesión. Fuera de `main` no sube nada y lo avisa.
- **Filtro de herramientas:** `GARMIN_DISABLED_TOOLS` (lista negra) o `GARMIN_ENABLED_TOOLS` (lista blanca, tiene prioridad), nombres separados por comas, en el `env` del servidor. Las herramientas de borrado siguen activas a propósito (solo se usan si el atleta lo pide).
- `python-dotenv` es dependencia pero `load_dotenv()` está **comentado** en `mcp/src/garmin_mcp/__init__.py`: un `.env` no se carga solo.
- **Empaquetado `.dxt`: aparcado y desfasado.** Replantear antes de empaquetar.

## Login y librería

- Garmin bloquea por huella TLS (Cloudflare); `garminconnect` 0.3.x lo esquiva con `curl_cffi`. **Si falla el login, lo primero es subir la versión de `garminconnect`** en `mcp/pyproject.toml` (Python ≥3.12).
- **Tokens:** el de acceso dura ~30 h; la llave de renovación (`refresh_token`), **30 días**, y **rota en cada renovación** → hay que guardar la nueva cada vez y renovar al menos una vez cada <30 días (si no, toca login con contraseña).
- **Login con contraseña = lo que Garmin limita** (429 *IP rate limited*). Un intento, sin bucles; ante un 429, parar y esperar horas. Funciona también desde centros de datos (nube de Anthropic), igual que la renovación.
- **Un solo juego de tokens, una sesión a la vez:** el que viaja con el repo. Dos sesiones a la vez (PC y nube, dos en la nube, o una tarea programada) renuevan cada una por su lado y una se queda con un token muerto → login con contraseña. Por eso: **siempre en `main` y una sola sesión a la vez**. Un PC sin `GARMIN_TOKENS_KEY` usa su propio juego, aparte.
