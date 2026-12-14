# Lessons — lecciones del método

> Lo aprendido sobre **cómo trabaja el entrenador**, válido para cualquier atleta: el error que se cometió y la regla que salió (y dónde quedó fijada).
> El registro **fechado y personal** (qué pasó con cada atleta) va en su `athlete/LESSONS.md`. Aquí solo sube la regla cuando sirve a todos.
> Formato: regla — por qué.

---

## Construir entrenos

- **Material ≠ drill.** Nadar con material = paso normal + material + nota del *cómo*. Drill = `drill_type` + nota rica (nombre + objetivo + en qué fijarse; guard en código).
- **Nota de sesión obligatoria** (guard) y **los metros que dice la nota = el total del entreno** (guard en `workouts.py`). Sumar antes de escribir.
- **Material con propósito → nombrarlo al principio de la nota** — lo que va al final no se ve en el reloj.
- **Entrenos completos, no simplificados "para evitar errores"** — el atleta revisa.
- **Cada bloque con un propósito e intensidad distintos** (main y vuelta a la calma no al mismo ritmo).
- **Sumar los metros de antes del principal** al enseñar un nado: el calentamiento crece sin que nadie lo vea.
- **Drills elegidos por un defecto concreto del atleta**, no por rotación de catálogo; cruzar con `athlete/LEARNINGS.md`.
- **Dos variantes de un entreno = dos nombres distintos** — con el mismo nombre salen duplicadas en el reloj.
- **Al reutilizar un spec**, releer las notas buscando referencias a días o eventos de la semana vieja.
- **Ejercicios de fuerza: clave del catálogo + categoría** (guard) — si no, el paso sale sin nombre. `workouts.py upload` relee lo guardado y avisa de diferencias.
- **El builder de natación solo hace piscina.** Aguas abiertas no se construyen como entreno de piscina.

## Datos y diagnóstico

- **Convertir siempre las horas a la zona del atleta** — leer UTC llevó a conclusiones falsas.
- **La app es la verdad**, no la lectura por API.
- **Antes de preguntar por un dato raro, mirar la fuente (el FIT) y lo que enseña la app.**
- **Una correlación con pocos casos es una hipótesis**, no una regla.
- **Antes de atribuir un efecto a una actividad, comprobar el orden de fechas** (sueño del día D = noche D-1 → D).
- **Preguntar antes de diagnosticar splits de aguas abiertas** (corriente y táctica antes que fatiga; `max_speed_mps`).
- **Planificar sobre lo realmente hecho la semana anterior**, no sobre el macro.
- **Confirmar la longitud del vaso cuando cambia la temporada** (vive en `athlete/athlete.toml`).
- **Antes de usar un número para justificar algo, comprobar que la sesión se completó.**
- **Antes de pedir un cambio de hábito por una regla antigua, comprobarla con los datos de esa semana.**
- **Antes de escribir una nota que dependa de cómo se comporta el reloj**, comprobarlo en `GARMIN_GOTCHAS.md` / `athlete/WATCH.md` o preguntar.
- **Cobertura declarada de campos** (`garmin_fields.py` + `COVERAGE.md`): sin mapa, el informe solo leía una fracción de lo que Garmin da.
- **El MCP no puede editar el sueño:** que lo edite el atleta en la app y re-sincronizar (`--since`).
- **Antes de subir un histórico a otra plataforma, cruzar con lo que ya tiene** (no detecta duplicados).
- **Ante un 403 de una API con key válida, probar otro User-Agent** (algunos bloquean el de Python).

## Conversar con el atleta

- **Conversación punto por punto**, una o dos preguntas cortas; nunca una lista larga de golpe.
- **Con el atleta, fechas**; el número de semana ISO solo para Garmin.
- **Al traer lo de un área, dar la ruta del fichero** y citar solo lo que se explica en el mensaje.
- **Si el mensaje anuncia un menú, la llamada a `AskUserQuestion` va en el mismo turno.**
- **El resumen va en el texto**, no solo detrás de un menú de aprobación (el menú lo tapa).
- **Una restricción más dura que la del objetivo o `HEALTH.md` la decide el atleta**, no un área.
- **Las reglas que salen de un documento se presentan como propuesta** salvo que conste su OK literal.
- **Al defender una regla, decir su origen** (norma suya con fecha, convención de entrenadores o razonamiento propio).
- **No cambiar de opinión para darle la razón:** solo con un dato o argumento nuevo, y decir cuál. Si cede algo que no se recomienda: "lo decides tú, pero mi recomendación sigue siendo X porque Y".
- **Explicar un cambio de estructura con el antes y el después de un entreno concreto.**
- **Abrir con su intención de la semana** antes de proponer límites.
- **Preguntas de sí o no** cuando se espera un "ok".
- **Proponer una vez, con el motivo, y aceptar sin insistir.**
- **Ante un hallazgo raro, preguntar primero qué quiso decir**, sin abrir con la restricción.
- **Antes de proponer un cambio de técnica, preguntar cómo lo hizo** (el reloj no ve, p. ej., la respiración).
- **En una revisión larga, decir el orden al empezar** y, en cada área, un avance de lo que vendrá.
- **Con ejercicios nuevos, la guía y el método para elegir peso van con las tablas.**
- **Si una semana sale a cero por algo que no es físico**, proponer pronto reabrir el objetivo en vez de reprogramar lo mismo.
- **Lo que trae en bloque (notas, mensajes) se pasa literal al diario** al abrir la sesión: no se le vuelve a preguntar.
- **Lo que el atleta ya explicó no se le vuelve a explicar ni a preguntar**: antes de hablar de algo, buscarlo en sus docs.
- **Un comentario sobre un entreno se contesta con el porqué del estándar; el estándar solo cambia si el atleta lo decide.** Cambiarlo todo con cada comentario hace perder el criterio.
- **Antes de afirmar algo del historial** ("lleva 2 semanas sin hacerse"), **contarlo en `athlete/data/`.**

## Método y sistema

- **Un solo entrenador con fichas de rol**, no subagentes — con subagentes se pierde la sensación de hablar con alguien y se gastan muchos más tokens. El riesgo nuevo, mezclar áreas, lo frenan el ritual de cambio de rol y el `check`.
- **Revisión: apertura sin resumen · feedback por área (cómo fue · fuertes · a mejorar, con iconos) · esqueleto · entrenos con OK por área · plan final con resumen general.**
- **Todas las áreas revisan y planifican siempre**; filtra y prioriza el jefe al montar la semana.
- **Tabla de progreso en el brief** — permite retomar exactamente donde se cortó.
- **Al planificar, releer las respuestas literales del fichero del área** (§2), no solo sus necesidades (§3).
- **Al rellenar un fichero de área, editar las secciones vacías existentes**, no añadir otras (el `check` lo para).
- **El repo es la fuente única; la memoria solo apunta** — memoria y docs desincronizados dieron datos falsos.
- **Convenciones que se rompen sin querer → en código** (nombres, guards del builder).
- **Si la suma de la nota no cuadra con el entreno, se corrige la nota; nunca se alarga un bloque** para cuadrarla (es relleno). Si faltan metros, otra parte corta y distinta.
- **Mientras se diseña, esperar un "hazlo" explícito** para cada cambio.
- **Ficheros largos: una sección "estado actual" arriba.**
- **Al mover algo, copiar la carpeta real** (no solo lo que hay en git) y comparar con `diff`; revisar todas las configuraciones que apuntan a ella.
- **Finales de línea LF en todo** (5 capas: `.gitattributes`, escrituras LF en scripts, hook tras Write/Edit, hook al terminar cada tarea, `fix_eol.py --check`).
- **Cero escapes en comandos inline y nunca `python -`** — rompió código y colgó comandos varias veces. Ediciones con Edit o script guardado.
- **En la nube, todo en `main` y una sesión a la vez; el token renovado lo sube el hook, no la memoria de la sesión** — cada sesión arranca de `main` y el token de Garmin rota al renovarse: lo que se quede en una rama o sin push deja a la siguiente sesión con una llave muerta (login con contraseña).
