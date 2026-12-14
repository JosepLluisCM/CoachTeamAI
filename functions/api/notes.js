// Notas del atleta desde la web → athlete/INBOX.md del repo (Cloudflare Pages Function).
// GET  /api/notes  → las últimas notas del buzón (JSON)
// POST /api/notes  → {text, kind, date?, tz?} añade una nota y la sube a main
//                    tipo «peso»: {kind: "peso", weight: 68.5, date?} → cuerpo «68,5 kg»
//
// Variables del proyecto de Pages (Settings → Variables and Secrets):
//   GITHUB_TOKEN  (secreto) token fine-grained: solo este repo, Contents read/write
//   GITHUB_REPO   p. ej. "usuario/CoachTeamAI-atleta"
//   ALLOWED_EMAILS los emails del atleta, separados por comas (los mismos de la política de Cloudflare Access)
// La web entera va detrás de Cloudflare Access; además aquí se exige el email que Access
// añade a cada petición, por si la política se rompiera.

const PATH = "athlete/INBOX.md";
const KINDS = { entreno: "entreno", comida: "comida", salud: "salud", recordar: "recordar", peso: "peso", otro: "otro" };
const MAX = 4000;

const json = (data, status = 200) =>
  new Response(JSON.stringify(data), { status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" } });

function guard(request, env) {
  if (!env.GITHUB_TOKEN || !env.GITHUB_REPO || !env.ALLOWED_EMAILS) return json({ error: "Faltan variables en Cloudflare (GITHUB_TOKEN, GITHUB_REPO, ALLOWED_EMAILS)." }, 500);
  const who = (request.headers.get("cf-access-authenticated-user-email") || "").trim().toLowerCase();
  const allowed = env.ALLOWED_EMAILS.split(",").map((e) => e.trim().toLowerCase()).filter(Boolean);
  if (!who || !allowed.includes(who)) return json({ error: "No autorizado (sin sesión de Cloudflare Access con el email permitido)." }, 403);
  return null;
}

function gh(env, method, body) {
  return fetch(`https://api.github.com/repos/${env.GITHUB_REPO}/contents/${PATH}${method === "GET" ? "?ref=main" : ""}`, {
    method,
    headers: {
      authorization: `Bearer ${env.GITHUB_TOKEN}`,
      accept: "application/vnd.github+json",
      "user-agent": "coachteamai-notes",
      "x-github-api-version": "2022-11-28",
      ...(body ? { "content-type": "application/json" } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
}

const b64decode = (s) => new TextDecoder().decode(Uint8Array.from(atob(s.replace(/\n/g, "")), (c) => c.charCodeAt(0)));
function b64encode(text) {
  const bytes = new TextEncoder().encode(text);
  let bin = "";
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(bin);
}

async function readInbox(env) {
  const r = await gh(env, "GET");
  if (!r.ok) throw new Error(`GitHub ${r.status} al leer ${PATH}`);
  const f = await r.json();
  return { text: b64decode(f.content), sha: f.sha };
}

// "## cabecera\n> línea\n> línea" → [{head, text}] (lo de después del primer ---)
export function parse(md) {
  const body = md.includes("\n---\n") ? md.slice(md.indexOf("\n---\n") + 5) : md;
  return body.split(/^## /m).slice(1).map((b) => {
    const [head, ...rest] = b.split("\n");
    return { head: head.trim(), text: rest.map((l) => l.replace(/^> ?/, "")).join("\n").trim() };
  });
}

function localNow(tz) {
  let zone = "UTC";
  try { new Intl.DateTimeFormat("en", { timeZone: tz }); zone = tz || "UTC"; } catch { /* zona no válida → UTC */ }
  const p = Object.fromEntries(new Intl.DateTimeFormat("en-CA", { timeZone: zone, year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).formatToParts(new Date()).map((x) => [x.type, x.value]));
  return { date: `${p.year}-${p.month}-${p.day}`, time: `${p.hour}:${p.minute}` };
}

export function entry({ text, kind, date, tz }) {
  const now = localNow(tz);
  const k = KINDS[kind] || "otro";
  const forDay = /^\d{4}-\d{2}-\d{2}$/.test(date || "") && date !== now.date ? ` · para el ${date}` : "";
  const lines = text.trim().split(/\r?\n/).map((l) => `> ${l}`.trimEnd());
  return { md: `\n## ${now.date} ${now.time} · web · ${k}${forDay}\n${lines.join("\n")}\n`, head: `${now.date} ${now.time} · web · ${k}${forDay}` };
}

export async function onRequestGet({ request, env }) {
  const bad = guard(request, env);
  if (bad) return bad;
  try {
    const { text } = await readInbox(env);
    return json({ notes: parse(text).slice(-30).reverse() });
  } catch (e) {
    return json({ error: String(e.message || e) }, 502);
  }
}

export async function onRequestPost({ request, env }) {
  const bad = guard(request, env);
  if (bad) return bad;
  let input;
  try { input = await request.json(); } catch { return json({ error: "JSON no válido." }, 400); }
  let text = String(input.text || "").trim();
  if (input.kind === "peso") {  // formato fijo: la revisión lo encuentra y lo sube sin interpretar
    const w = Number(String(input.weight ?? "").replace(",", "."));
    if (!(w >= 30 && w <= 250)) return json({ error: "Peso no válido (kg, entre 30 y 250)." }, 400);
    text = `${w.toFixed(1).replace(".", ",")} kg`;
  }
  if (!text) return json({ error: "La nota está vacía." }, 400);
  if (text.length > MAX) return json({ error: `Máximo ${MAX} caracteres.` }, 400);
  const e = entry({ text, kind: input.kind, date: input.date, tz: input.tz });
  for (let attempt = 0; attempt < 2; attempt++) {  // si main avanzó entre leer y escribir (409), se reintenta una vez
    try {
      const { text: md, sha } = await readInbox(env);
      const r = await gh(env, "PUT", {
        message: `Nota desde la web: ${e.head} [CF-Pages-Skip]`,  // la web lee el buzón en vivo: sin rebuild
        content: b64encode(md.replace(/\s*$/, "\n") + e.md),
        sha,
        branch: "main",
      });
      if (r.ok) return json({ ok: true, head: e.head });
      if (r.status !== 409 && r.status !== 422) return json({ error: `GitHub ${r.status} al guardar.` }, 502);
    } catch (err) {
      return json({ error: String(err.message || err) }, 502);
    }
  }
  return json({ error: "El repo cambió mientras se guardaba; vuelve a intentarlo." }, 409);
}
