# site/ — la web privada del atleta

Visor de gráficos y estado, generado desde `athlete/data/` y los planes de las revisiones. Página estática: HTML + CSS + JS con [ECharts](https://echarts.apache.org/) (copiado en `vendor/`, licencia Apache 2.0, versión 6.1.0). Sin servidor y sin dependencias de build.

## Cómo se genera

```
python3 scripts/build_site.py          # → _site/ (no va a git)
python3 -m http.server -d _site 8000   # para verla en local: http://localhost:8000
```

`build_site.py` copia esta carpeta a `_site/`, escribe `_site/data/*.json` (solo las columnas que usa la web), el plan de la semana en curso y, para la pestaña *Plan*, el `06_PLAN.md` de cada revisión convertido con `scripts/mdlite.py` (`data/plans.json` + `data/plans/<revisión>.html`). Solo usa la biblioteca estándar de Python. En el repo no hay ningún HTML: todo se genera en el build.

## Cloudflare Pages (una vez, lo hace el atleta)

**Primero Access, luego Pages:** el primer build sale nada más crear el proyecto y la web lleva datos de salud.

1. Elegir el nombre del proyecto (será `<proyecto>.pages.dev`).
2. **Zero Trust → Access → Applications → Add → Self-hosted:** dominios `<proyecto>.pages.dev` y `*.<proyecto>.pages.dev`; política *Allow* con *Include → Emails* = el email del atleta, **añadida a la aplicación** (en el panel nuevo las políticas se crean aparte y hay que asignarlas: sin eso la web queda abierta); login por código al email o con la cuenta de Cloudflare.
   - Comprobar: en ventana privada debe pedir login; con otro email, rechazar.
   - El botón *Settings → General → Access policy* del proyecto de Pages **solo protege las versiones de prueba**, no la web principal: no basta.
3. **Workers & Pages → Create → Pages → Import an existing Git repository** → este repo privado (la app de Cloudflare en GitHub, solo con acceso a este repo). Nombre del proyecto = el del paso 1.
4. **Production branch:** `main` · **Framework preset:** None · **Build command:** `python3 scripts/build_site.py` · **Build output directory:** `_site` · **Root directory:** vacío.
5. Variable de entorno: `PYTHON_VERSION` = `3.12`.
6. Comprobar en una ventana privada que `<proyecto>.pages.dev` pide el código de Access. Si Cloudflare dio otro subdominio (nombre ocupado), corregir los dominios de la aplicación de Access al momento.
7. *Settings → Builds → Branch control* → solo `main` (sin versiones de prueba por rama).

8. **Notas (pestaña *Notas*):** la función `functions/api/notes.js` (Pages Functions: Cloudflare la despliega sola desde la carpeta `functions/` de la raíz) necesita, en *Settings → Variables and Secrets* del proyecto (Production):
   - `GITHUB_TOKEN` (**Secret**): token *fine-grained* de GitHub, **solo este repo**, permiso *Contents: Read and write*. Caduca: renovarlo antes de la fecha que se le ponga.
   - `GITHUB_REPO` (texto): `usuario/repo-privado`.
   - `ALLOWED_EMAILS` (texto): el email o los emails del atleta, **separados por comas** (los mismos de la política de Access).
   - Tras añadirlas, hace falta un deploy nuevo (*Deployments → Retry deployment*, o cualquier push) para que la función las vea.

A partir de ahí, **cada push a `main` reconstruye la web**: una revisión, una consulta o un `sync` la ponen al día.

Las **metas** que pinta (FC en reposo, hora de dormir, días entrenados entre semana) salen de `athlete/athlete.toml` → `[site]`; sin ellas, no hay línea de meta.

## Qué enseña (v1)

| Pestaña | Contenido |
|---|---|
| Estado | VFC, FC en reposo, sueño, disposición, Body Battery, estado y carga, peso · plan de la semana (hecho / pendiente) · constancia por semana · estrés |
| Plan | El plan final de la revisión (`06_PLAN.md`) con sus tablas y su estado (⏳ pendiente de OK / ✅ aprobado y subido) · selector con los de revisiones anteriores · `#plan/AAAA-MM-DD` abre uno concreto · en el móvil, las tablas anchas se desplazan de lado con la primera columna fija |
| Natación | Metros por semana · ritmo frente al CSS · SWOLF · brazadas por largo · FC · tabla de sesiones |
| Sueño | Horas y fases por noche · hora de dormir frente a la meta (`[site] bedtime`) · puntuación |
| Carga | Aguda y crónica con el rango óptimo · carga por semana y deporte · minutos de intensidad · estado de entrenamiento |
| Cuerpo | Peso · VO2 máx. · pasos |
| Gym | La guía de ejercicios (`athlete/coaches/gym/ROUTINES.md`, si existe; si no, la pestaña no sale) · índice arriba con un botón por ejercicio (`###`) agrupados por rutina (`##`), para ir directo en el gimnasio · botón «↑ Índice» |
| Notas | Escribir una nota para el entrenador (→ `athlete/INBOX.md`) y ver las últimas 30 |

Tema claro y oscuro (se recuerda), rango de tiempo común a todos los gráficos, zoom con rueda o pellizco y tooltips. Tema "Pizarra"; la paleta de las series está validada para daltonismo.

## Para cambiarla

- Una columna nueva de Garmin: añadirla a `DAILY_COLS` / `ACTIVITY_COLS` de `scripts/build_site.py` y usarla en `app.js`.
- Un gráfico nuevo: en la pestaña que toque de `TABS` en `app.js`, con `base()`, `line()` / `bar()` y `mount(card(...))`.
- Colores de las series: `SERIES` en `app.js` (validados; si se cambian, volver a validar). Superficies y acento: `style.css`.
