---
name: ctai-update
description: Trae a la copia privada del atleta las mejoras del repo público de CoachTeamAI (sistema, scripts, MCP, skills, plantillas), sin tocar nada de athlete/. Úsala cuando el atleta diga "ctai-update", "actualiza CoachTeamAI", "trae las mejoras" o "hay versión nueva".
---

# `ctai-update` — traer mejoras del público al privado

Solo en la **copia privada** (la que versiona `athlete/`). En el repo público no tiene sentido.

## Pasos

1. **Comprueba dónde estás:** `git remote -v`. Tiene que haber un remoto `upstream` apuntando al repo público. Si no está:
   - **En una sesión en la nube** (Claude Code en la web): el repo público no viene con la sesión. Primero pide acceso con la herramienta de añadir repositorio (`add_repo`: owner `JosepLluisCM`, repo `CoachTeamAI`, acceso `read`); al atleta le sale una confirmación. Sin eso, el `fetch` falla.
   - Después:
     ```
     git remote add upstream https://github.com/JosepLluisCM/CoachTeamAI.git
     ```
2. **Árbol limpio:** `git status`. Si hay cambios sin subir, commit + push antes.
3. **Qué llega:**
   ```
   git fetch upstream
   git log --oneline HEAD..upstream/main
   git diff --stat HEAD...upstream/main
   ```
   Enséñale al atleta la lista de cambios en lenguaje llano (qué mejora, a qué afecta) y **pide el OK**.
4. **Con su OK:**
   ```
   git merge upstream/main
   ```
   - **`.gitignore`:** si choca, se queda la versión privada (**sin** la línea `athlete/`) y con lo nuevo del público.
   - **Otro conflicto** en `system/`, `scripts/`, `mcp/`, `.claude/` o `templates/`: manda el público, salvo que la versión privada tenga una mejora propia sin proponer → díselo y propón subirla con `ctai-contribute`.
   - **`athlete/` no puede chocar** (el público no la tiene). Si aparece, para y avisa.
5. **Plantillas nuevas:** compara `templates/athlete/` con `athlete/` y lista los ficheros que faltan o las secciones nuevas. Con su OK, crea los que falten (nunca sobrescribas lo suyo).
6. **Comprueba** que todo sigue en pie: `uv run --project mcp python scripts/workouts.py --help` y, si hay datos, `uv run --project mcp python scripts/garmin_data.py normalize`.
7. Commit (si el merge no lo hizo) + push, y resumen de lo que cambió.
