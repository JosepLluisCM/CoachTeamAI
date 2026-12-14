---
name: ctai-consult
description: Consulta extra fuera de la revisión, sobre el área que elija el atleta (salud, natación, gym, deportes, nutrición… o general/objetivo). Úsala cuando el atleta diga "ctai-consult", "consulta", "quiero hablar de natación/salud/gym/deportes", "tengo una duda sobre…", o quiera dar contexto o ampliar el conocimiento de un área fuera de la revisión.
---

# `ctai-consult` — consulta

Un solo entrenador: pregunta **de qué área es la consulta**, se pone **esa gorra** (su ficha de `system/roles/`) y conversan. Marco completo: `system/TEAM.md` §5 y §3 (**manda sobre esta skill** si discrepan).

## Paso 1 — ¿De qué área es la consulta?

1. Lista las fichas de `system/roles/` **activas en `athlete/athlete.toml` → `areas`** (**no las escribas de memoria**). `head.md` = "General / objetivo".
2. **Menú** (`AskUserQuestion`) con esas áreas. Admite 2–4 opciones por pregunta: si hay más, agrupa (p. ej. "General / objetivo" · "Un área" → después el área).
3. Pregunta también **de qué quiere hablar** (texto libre), si no lo ha dicho.

## Paso 2 — Ponerse la gorra y conversar

1. Lee lo obligatorio de `CLAUDE.md` y **la ficha entera del área** (`system/roles/<area>.md`), más lo que ella manda leer. Si es "General / objetivo", la ficha del jefe (`head.md`).
2. **Sincroniza los datos** si la consulta los necesita:
   ```
   uv run --project mcp python scripts/garmin_data.py sync
   ```
   Para un detalle muy concreto, las herramientas de lectura del MCP.
3. Lee lo nuevo de `athlete/INBOX.md` (si lo hay); pásalo a su sitio y no preguntes lo que ya contó ahí.
4. Conversa: resuelve la duda, amplía el conocimiento del área o recoge el contexto que dé. Opinión razonada si la pide. **Pregunta ≠ orden:** si solo pregunta, no cambies nada.
5. **Si la consulta toca otra área**, cambia de gorra con el ritual (`TEAM.md` §3): anúncialo y relee esa ficha.
6. **Si se acuerda un cambio**, con su OK escríbelo **en el momento** donde toca:
   - lo del atleta en el área → su carpeta (`folder` de la ficha);
   - lo común del atleta (`athlete/*.md`, `athlete/goals/`) → con la gorra de jefe;
   - "recuerda X" → el doc que toque según `CONVENTIONS.md`;
   - algo que sirve a cualquier atleta (método, tecnología) → `system/` y proponerlo con `ctai-contribute`.
7. **Si afecta a la semana en curso** (entrenos ya subidos o programados), díselo y pregúntale: ¿se cambian ya (flujo completo: spec → tabla → OK → `workouts.py upload`) o en la próxima revisión? Nunca lo dejes sin avisar.
8. **Si sale algo con fecha** (cita, entreno movido o nuevo) **y hay calendario** (`[calendar]` con `id` y `write = true`), propón el evento de calendario y, con su OK, créalo o muévelo (`CONVENTIONS.md` §6).
9. **Si es un cambio de calado** (prioridades, rangos, el objetivo), va a `athlete/goals/GOALS.md`; si lo es mucho, propón reabrir el objetivo con `/ctai-setup`.

## Paso 3 — Cierre

1. Entrada en el `LOG.md` del área (el de la carpeta de la ficha; para "General / objetivo", el del área que más toque o, si no hay, en `athlete/goals/GOALS.md`):
   ```
   ## AAAA-MM-DD — <tema>
   - **Pregunta / contexto:** …
   - **Respuesta / decisión:** …
   - **Ficheros cambiados:** … (o "—")
   - **Efecto en la semana en curso:** … (cambiado ya / para la próxima revisión / "—")
   ```
2. Confirma con el atleta que su duda quedó resuelta y enséñale la **lista de ficheros tocados**.
3. Commit + push si hubo cambios.
