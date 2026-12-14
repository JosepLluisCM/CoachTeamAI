---
name: ctai-contribute
description: Lleva al repo público de CoachTeamAI una mejora hecha en la copia privada (sistema, scripts, MCP, skills, plantillas), sin nada personal. Úsala cuando el atleta diga "ctai-contribute", "sube esto al público", "esto sirve para todos" o al cerrar una sesión en la que se mejoró el sistema.
---

# `ctai-contribute` — del privado al público

**Regla del reparto:** al público va **tecnología y método** (sirve a cualquiera). **Nada del atleta ni de su reloj**: ni `athlete/`, ni nombres, fechas de sus sesiones, sitios, datos, citas literales suyas ni casos de su reloj.

## Pasos

0. **Acceso al público:** `git remote -v`. Tiene que haber un remoto `upstream` apuntando al repo público. Si no está:
   - **En una sesión en la nube** (Claude Code en la web): el repo público no viene con la sesión. Primero pide acceso con la herramienta de añadir repositorio (`add_repo`: owner `JosepLluisCM`, repo `CoachTeamAI`, acceso `push`); al atleta le sale una confirmación. Sin eso, fallan el `fetch` y el `push`.
   - Después:
     ```
     git remote add upstream https://github.com/JosepLluisCM/CoachTeamAI.git
     ```
1. **Qué mejora:** lista los cambios desde la última sincronización que tocan `system/`, `scripts/`, `mcp/`, `.claude/`, `templates/`, `README.md`, `CLAUDE.md`:
   ```
   git fetch upstream
   git diff --stat upstream/main...HEAD -- system scripts mcp .claude templates README.md CLAUDE.md
   ```
   Si un cambio tiene un fichero nuevo en `athlete/`, **también tiene que llevar su plantilla** en `templates/athlete/`.
2. **Revisión de lo personal**, fichero a fichero: busca su nombre, sus sitios, fechas de sus sesiones, citas literales, rutas de su PC, IDs de calendario o de Garmin. Lo que sea suyo se queda en `athlete/` (y en `system/` solo la regla general). Enséñale al atleta el diff limpio y **pide el OK**.
3. **Con su OK**, en una rama **local y temporal** desde el público (no choca con la regla de trabajar siempre en `main`: solo sirve para preparar el commit del público y se borra en el paso 5):
   ```
   git switch -c mejora/<tema> upstream/main
   git checkout <rama privada> -- <ficheros de la mejora>
   git commit -m "<qué mejora y por qué>"
   ```
   Comprueba otra vez que el commit **no lleva nada de `athlete/`** (`git show --stat`).
4. **Subirla:**
   - si el atleta es el dueño del público: `git push upstream mejora/<tema>:main`;
   - si no: `git push` a su fork del público y abrir un pull request (`gh pr create`).
5. Vuelve a la rama privada (`git switch main`) y borra la rama local de la mejora. La próxima `ctai-update` la traerá de vuelta ya fusionada.
