// CoachTeamAI — visor de gráficos y estado. Lee data/*.json (los genera scripts/build_site.py).
"use strict";

// Paleta categórica validada para daltonismo (claro / oscuro), en orden fijo: nunca se cicla.
const SERIES = {
  light: ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"],
  dark: ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"],
};
const HRV_STATUS = { BALANCED: ["good", "✓ Equilibrada"], UNBALANCED: ["warning", "! Desequilibrada"], LOW: ["serious", "↓ Baja"], POOR: ["critical", "✕ Muy baja"] };
const READINESS = { PRIME: ["good", "✓ Óptima"], HIGH: ["good", "✓ Alta"], MODERATE: ["warning", "! Moderada"], LOW: ["serious", "↓ Baja"], POOR: ["critical", "✕ Muy baja"] };
const TRAINING_STATUS = {
  PRODUCTIVE: ["good", "✓ Productivo"], PEAKING: ["good", "✓ En su mejor momento"], MAINTAINING: ["neutral", "= Mantenimiento"],
  RECOVERY: ["neutral", "◦ Recuperación"], UNPRODUCTIVE: ["warning", "! Improductivo"], DETRAINING: ["warning", "↓ Desentrenamiento"],
  OVERREACHING: ["critical", "✕ Sobreentrenamiento"], STRAINED: ["serious", "! Exigido"], NO_STATUS: ["neutral", "Sin estado"],
};
const ACWR = { LOW: ["neutral", "↓ Baja"], OPTIMAL: ["good", "✓ Óptima"], HIGH: ["warning", "! Alta"], VERY_HIGH: ["critical", "✕ Muy alta"] };
const FEEL = { 0: "Muy mal", 25: "Mal", 50: "Normal", 75: "Bien", 100: "Muy bien" };
const SPORT_GROUP = (t) => (/swimming/.test(t) ? "Natación" : t === "strength_training" ? "Gym" : /paddel|tennis|padel|squash|badminton/.test(t) ? "Raqueta" : "Otros");
const SPORT_NAME = { lap_swimming: "Piscina", open_water_swimming: "Aguas abiertas", strength_training: "Gym", paddelball: "Pádel",
  tennis_v2: "Tenis", running: "Carrera", hiking: "Senderismo", walking: "Caminar", cycling: "Bici", breathwork: "Respiración", other: "Otro" };
const DOW = ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"];
const MON = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sept", "oct", "nov", "dic"];

// ---------- estado ----------
const S = { daily: [], acts: [], profile: [], plan: { workouts: [] }, plans: [], meta: {} };
// Metas del atleta (athlete.toml → [site], vía meta.json): rhr, bedtime + bed_h, weekday_days. Sin meta, sin línea.
const G = () => S.meta.goals || {};
let charts = [];
let onRange = [];
let rangeDays = +(localStorage.getItem("range") ?? 90);
let FIRST, LAST;

// ---------- utilidades ----------
const root = document.documentElement;
const css = (v) => getComputedStyle(root).getPropertyValue(v).trim();
const mode = () => (root.dataset.theme === "dark" ? "dark" : "light");
const pal = (i) => SERIES[mode()][i];
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
const day = (s) => new Date(s.slice(0, 10) + "T12:00:00");
const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const addDays = (s, n) => { const d = day(s); d.setDate(d.getDate() + n); return iso(d); };
const monday = (s) => { const d = day(s); d.setDate(d.getDate() - ((d.getDay() + 6) % 7)); return iso(d); };
const fmtDate = (s) => (s ? day(s).toLocaleDateString("es-ES", { day: "numeric", month: "short" }) : "—");
const fmtDay = (s) => (s ? `${DOW[day(s).getDay()]} ${day(s).getDate()} ${MON[day(s).getMonth()]}` : "—");
const r1 = (v) => (v == null ? null : Math.round(v * 10) / 10);
const fmtNum = (v, d = 0) => (v == null ? "—" : Number(v).toLocaleString("es-ES", { maximumFractionDigits: d, minimumFractionDigits: d, useGrouping: "always" }));
const axisNum = (v) => fmtNum(v, Number.isInteger(v) ? 0 : 1);
// Fechas de los ejes en castellano: el día, y el mes cuando empieza.
const axisDate = (v) => { const d = new Date(v); return d.getDate() === 1 ? MON[d.getMonth()] : String(d.getDate()); };
const fmtPace = (sec) => (sec == null ? "—" : `${Math.floor(sec / 60)}:${String(Math.round(sec % 60)).padStart(2, "0")}`);
const fmtHM = (h) => (h == null ? "—" : `${Math.floor(h)} h ${String(Math.round((h % 1) * 60)).padStart(2, "0")}`);
const clock = (v) => { if (v == null) return "—"; const m = Math.round((v % 24) * 60); return `${String(Math.floor(m / 60) % 24).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`; };
const lastRow = (key) => { for (let i = S.daily.length - 1; i >= 0; i--) if (S.daily[i][key] != null) return S.daily[i]; return null; };
const mean = (xs) => { const v = xs.filter((x) => x != null); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null; };
const lastN = (key, n) => S.daily.slice(-n).map((r) => r[key]);
const series = (key) => S.daily.map((r) => [r.date, r[key]]);
const rangeStart = () => (rangeDays ? addDays(LAST, -rangeDays) : FIRST);
const inRange = (date) => date.slice(0, 10) >= rangeStart();
const paceSec = (a) => (a.avg_speed_ms ? 100 / a.avg_speed_ms : null);
// Hora de acostarse en horas decimales; después de medianoche, +24 (00:30 → 24,5).
const bedHour = (s) => { if (!s) return null; const [h, m] = s.slice(11, 16).split(":").map(Number); return (h < 12 ? h + 24 : h) + m / 60; };

// ---------- piezas ----------
function tile(label, value, unit, sub, chip) {
  const t = el("div", "tile");
  const v = el("div", "v", value ?? "—");
  if (unit) v.append(el("small", null, unit));
  const s = el("div", "s");
  if (chip) s.append(el("span", "chip " + chip[0], chip[1]));
  if (sub) s.append(document.createTextNode(sub));
  t.append(el("div", "k", label), v, s);
  return t;
}
function card(parent, title, sub, { wide = false, tall = false } = {}) {
  const c = el("div", "card" + (wide ? " wide" : ""));
  c.append(el("h3", null, title));
  if (sub) c.append(el("p", "sub", sub));
  const box = el("div", "chart" + (tall ? " tall" : ""));
  c.append(box);
  parent.append(c);
  return box;
}
function table(parent, headers, rows) {
  const wrap = el("div", "tbl-wrap"), t = el("table", "tbl"), thead = el("tr");
  headers.forEach(([h, n]) => thead.append(el("th", n ? "n" : null, h)));
  t.append(thead);
  rows.forEach((r) => {
    const tr = el("tr");
    r.forEach((cell, i) => {
      const td = el("td", headers[i][1] ? "n" : headers[i][2] || null);
      if (cell instanceof Node) td.append(cell); else td.textContent = cell ?? "—";
      tr.append(td);
    });
    t.append(tr);
  });
  wrap.append(t);
  parent.append(wrap);
}
function chip(map, key) { const c = map[key]; return c ? el("span", "chip " + c[0], c[1]) : el("span", null, key || "—"); }

// ---------- gráficos ----------
function base(legend, { yName, yFmt, valueFmt } = {}) {
  const ink2 = css("--ink2"), axis = css("--axis");
  return {
    backgroundColor: "transparent",
    textStyle: { fontFamily: "system-ui, -apple-system, Segoe UI, sans-serif", color: ink2 },
    grid: { left: 46, right: 16, top: legend ? 34 : 14, bottom: 28, containLabel: false },
    legend: legend ? { top: 0, left: 0, itemWidth: 16, itemHeight: 8, textStyle: { color: ink2 }, data: legend } : { show: false },
    tooltip: { trigger: "axis", axisPointer: { type: "line", lineStyle: { color: axis } }, confine: true,
               backgroundColor: css("--card"), borderColor: css("--ring"), textStyle: { color: css("--ink") },
               valueFormatter: valueFmt || ((v) => (v == null ? "—" : fmtNum(r1(v), 1))) },
    xAxis: { type: "time", min: FIRST, max: addDays(LAST, 1), axisLine: { lineStyle: { color: axis } }, axisTick: { show: false },
             splitLine: { show: false }, axisLabel: { color: ink2, hideOverlap: true, formatter: axisDate },
             axisPointer: { label: { formatter: (p) => fmtDay(iso(new Date(p.value))) } } },
    yAxis: { type: "value", scale: true, name: yName, nameTextStyle: { color: ink2 }, axisLabel: { color: ink2, formatter: yFmt || axisNum },
             splitLine: { lineStyle: { color: css("--grid") } } },
    dataZoom: [{ type: "inside", filterMode: "none" }],
  };
}
function line(name, data, slot, { thin = false, extra = {} } = {}) {
  return { name, type: "line", data, color: pal(slot), connectNulls: true, emphasis: { focus: "series" },
           showSymbol: thin, symbolSize: 4, lineStyle: { width: thin ? 1.4 : 2.4, opacity: thin ? 0.8 : 1 }, ...extra };
}
function bar(name, data, slot, { stack, top = true } = {}) {
  return { name, type: "bar", data, stack, color: pal(slot), barMaxWidth: 22, emphasis: { focus: "series" },
           itemStyle: { borderColor: css("--card"), borderWidth: 1, borderRadius: top ? [4, 4, 0, 0] : 0 } };
}
// Banda de rango (sombra neutra entre dos series), sin tooltip propio.
function band(name, low, high) {
  const color = css("--axis");
  return [
    { name, type: "line", data: low, stack: name, symbol: "none", lineStyle: { opacity: 0 }, color, silent: true, tooltip: { show: false } },
    { name, type: "line", stack: name, symbol: "none", lineStyle: { opacity: 0 }, color, silent: true, tooltip: { show: false },
      areaStyle: { color: css("--band") }, data: low.map(([d, l], i) => [d, l != null && high[i][1] != null ? high[i][1] - l : null]) },
  ];
}
function goal(value, label) {
  return { silent: true, symbol: "none", label: { formatter: label, position: "insideEndTop", color: css("--ink2") },
           lineStyle: { type: "dashed", color: css("--ink2") }, data: [{ yAxis: value }] };
}
function mount(box, option) {
  const c = echarts.init(box);
  c.setOption(option);
  c.group = "time";
  charts.push(c);
  return c;
}
function applyRange() {
  const start = day(rangeStart()).getTime(), end = day(addDays(LAST, 1)).getTime();
  charts.forEach((c) => c.dispatchAction({ type: "dataZoom", startValue: start, endValue: end }));
  onRange.forEach((f) => f());
}

// ---------- agregados por semana ----------
function weekly() {
  const W = new Map();
  const w = (d) => { const k = monday(d); if (!W.has(k)) W.set(k, { week: k, swimPool: 0, swimOw: 0, load: { Natación: 0, Gym: 0, Raqueta: 0, Otros: 0 }, trainDays: new Set(), nights: 0, nightsOk: 0, im: null, imGoal: null }); return W.get(k); };
  for (let d = monday(FIRST); d <= LAST; d = addDays(d, 7)) w(d);
  S.acts.forEach((a) => {
    const d = a.start_local.slice(0, 10), x = w(d), dow = day(d).getDay();
    if (a.type === "lap_swimming") x.swimPool += a.distance_m || 0;
    if (a.type === "open_water_swimming") x.swimOw += a.distance_m || 0;
    x.load[SPORT_GROUP(a.type)] += a.training_load || 0;
    if (dow >= 1 && dow <= 5 && !["walking", "breathwork"].includes(a.type)) x.trainDays.add(d);
  });
  S.daily.forEach((r) => {
    const x = w(r.date), dow = day(r.date).getDay();
    if (r.im_week_total != null) { x.im = r.im_week_total; x.imGoal = r.im_week_goal; }
    // Noches de domingo a jueves = despertar de lunes a viernes. Meta: dormido antes de G().bedtime.
    const b = bedHour(r.bed_local);
    if (dow >= 1 && dow <= 5 && b != null) { x.nights += 1; if (G().bed_h != null && b <= G().bed_h) x.nightsOk += 1; }
  });
  return [...W.values()].sort((a, b) => a.week.localeCompare(b.week));
}

// ---------- pestañas ----------
const TABS = {
  estado() {
    const v = document.getElementById("view");
    const h = lastRow("hrv_night"), rhr = lastRow("rhr_7d"), sl = lastRow("sleep_score"), rd = lastRow("readiness"),
          bb = lastRow("bb_wake"), ts = lastRow("ts_status"), ld = lastRow("load_acute"), w = latestWeight();
    v.append(el("h2", "sec", "Cómo estás · " + fmtDate(LAST)));
    const tiles = el("section", "tiles");
    tiles.append(
      tile("VFC (noche)", h?.hrv_night, "ms", ` rango ${h?.hrv_base_low ?? "—"}–${h?.hrv_base_high ?? "—"}`, HRV_STATUS[h?.hrv_status]),
      tile("FC en reposo (7 d)", rhr?.rhr_7d, "lpm", G().rhr == null ? "" : rhr && rhr.rhr_7d <= G().rhr ? ` meta ≤ ${G().rhr} ✓` : ` meta ≤ ${G().rhr}`),
      tile("Sueño", sl?.sleep_score, "/100", ` ${fmtHM(sl?.sleep_h_garmin)} · ${fmtDate(sl?.date)}`),
      tile("Disposición", rd?.readiness, "/100", ` ${fmtDate(rd?.date)}`, READINESS[rd?.readiness_level]),
      tile("Body Battery al despertar", bb?.bb_wake, "", ` máx. ${bb?.bb_high ?? "—"} · mín. ${bb?.bb_low ?? "—"}`),
      tile("Estado de entrenamiento", null, "", "", TRAINING_STATUS[ts?.ts_status]),
      tile("Carga aguda (7 d)", ld?.load_acute, "", ` crónica ${ld?.load_chronic ?? "—"}`, ACWR[ld?.acwr_status]),
      tile("Peso", w ? fmtNum(w.kg, 1) : null, "kg", w ? ` ${fmtDate(w.date)}` : ""),
    );
    tiles.children[5].querySelector(".v").textContent = ts ? "" : "—";
    v.append(tiles);

    planSection(v);

    const g = el("section", "grid"); v.append(g);
    const hrv = base(["VFC noche", "Media 7 días", "Rango normal"], { valueFmt: (x) => (x == null ? "—" : `${x} ms`) });
    hrv.series = [...band("Rango normal", series("hrv_base_low"), series("hrv_base_high")),
      line("VFC noche", series("hrv_night"), 0, { thin: true }), line("Media 7 días", series("hrv_week"), 1)];
    mount(card(g, "VFC nocturna", "ms · banda = tu rango normal según Garmin"), hrv);

    const fc = base(["FC en reposo", "Media 7 días"], { valueFmt: (x) => (x == null ? "—" : `${x} lpm`) });
    fc.series = [line("FC en reposo", series("rhr"), 0, { thin: true }), line("Media 7 días", series("rhr_7d"), 1)];
    if (G().rhr != null) fc.series[1].markLine = goal(G().rhr, `meta ${G().rhr}`);
    mount(card(g, "FC en reposo", G().rhr != null ? `lpm · línea discontinua = meta del objetivo (≤ ${G().rhr})` : "lpm"), fc);

    const sd = base(["Sueño", "Disposición"]);
    sd.yAxis = { ...sd.yAxis, scale: false, min: 0, max: 100 };
    sd.series = [line("Sueño", series("sleep_score"), 0), line("Disposición", series("readiness"), 1, { thin: true })];
    mount(card(g, "Sueño y disposición", "puntuación de 0 a 100"), sd);

    const bbo = base(["Al despertar", "Mínimo del día"]);
    bbo.yAxis = { ...bbo.yAxis, scale: false, min: 0, max: 100 };
    bbo.series = [line("Al despertar", series("bb_wake"), 0), line("Mínimo del día", series("bb_low"), 1, { thin: true })];
    mount(card(g, "Body Battery", "de 0 a 100"), bbo);

    const weeks = weekly();
    const daysLbl = "Días entrenados (lun–vie)", bedLbl = `Noches dormido ≤ ${G().bedtime} (dom–jue)`;
    const cons = base(G().bedtime ? [daysLbl, bedLbl] : [daysLbl], { valueFmt: (x) => (x == null ? "—" : `${x} de 5`) });
    cons.yAxis = { ...cons.yAxis, scale: false, min: 0, max: 5, interval: 1 };
    cons.xAxis = { ...cons.xAxis, min: monday(FIRST) };
    cons.tooltip.axisPointer = { type: "shadow" };
    cons.series = [bar(daysLbl, weeks.map((x) => [x.week, x.trainDays.size || null]), 0)];
    if (G().bedtime) cons.series.push(bar(bedLbl, weeks.map((x) => [x.week, x.nightsOk || null]), 2));
    if (G().weekday_days) cons.series[0].markLine = goal(G().weekday_days, `meta ${G().weekday_days}`);
    const metas = [G().weekday_days && `${G().weekday_days} días entre semana`, G().bedtime && `a dormir ≤ ${G().bedtime} (noches de domingo a jueves)`].filter(Boolean);
    mount(card(g, "Constancia por semana", metas.length ? "meta: " + metas.join(" y ") : "días con algún entreno, de lunes a viernes"), cons);

    const st = base(["Estrés medio"]);
    st.series = [line("Estrés medio", series("stress_avg"), 0)];
    mount(card(g, "Estrés", "media del día, de 0 a 100"), st);
  },

  natacion() {
    const v = document.getElementById("view");
    const swims = S.acts.filter((a) => /swimming/.test(a.type));
    const css100 = latestCss();
    const weeks = weekly(), thisWeek = weeks[weeks.length - 1];
    const last28 = swims.filter((a) => a.start_local.slice(0, 10) > addDays(LAST, -28));
    v.append(el("h2", "sec", "Natación"));
    const tiles = el("section", "tiles");
    tiles.append(
      tile("Esta semana", fmtNum(thisWeek.swimPool + thisWeek.swimOw), "m", ` desde el ${fmtDate(thisWeek.week)}`),
      tile("Últimos 28 días", fmtNum(last28.reduce((s, a) => s + (a.distance_m || 0), 0)), "m", ` ${last28.length} sesiones`),
      tile("CSS", css100 ? fmtPace(css100.sec) : null, "/100 m", css100 ? ` ${fmtDate(css100.date)}` : ""),
      tile("Ritmo medio (últimas 5)", fmtPace(mean(swims.filter((a) => a.type === "lap_swimming").slice(-5).map(paceSec))), "/100 m", " piscina"),
      tile("SWOLF medio (últimas 5)", fmtNum(mean(swims.filter((a) => a.type === "lap_swimming").slice(-5).map((a) => a.swolf)), 0), "", " piscina"),
    );
    v.append(tiles);
    const g = el("section", "grid"); v.append(g);

    const wk = base(["Piscina", "Aguas abiertas"], { valueFmt: (x) => (x == null ? "—" : `${fmtNum(x)} m`) });
    wk.xAxis = { ...wk.xAxis, min: monday(FIRST) };
    wk.tooltip.axisPointer = { type: "shadow" };
    wk.series = [bar("Piscina", weeks.map((x) => [x.week, Math.round(x.swimPool) || null]), 0, { stack: "m", top: false }),
      bar("Aguas abiertas", weeks.map((x) => [x.week, Math.round(x.swimOw) || null]), 2, { stack: "m" })];
    mount(card(g, "Metros por semana", "piscina y aguas abiertas", { wide: true }), wk);

    const pool = swims.filter((a) => a.type === "lap_swimming");
    const pc = base(["Ritmo medio", "Más rápido en 100 m"], { yFmt: fmtPace, valueFmt: (x) => (x == null ? "—" : `${fmtPace(x)} /100 m`) });
    pc.yAxis = { ...pc.yAxis, inverse: true };
    const fast = (s) => { if (!s) return null; const [m, x] = s.split(":"); const v = +m * 60 + +x; return v >= 60 ? v : null; };
    pc.series = [line("Ritmo medio", pool.map((a) => [a.start_local, r1(paceSec(a))]), 0, { thin: true }),
      line("Más rápido en 100 m", pool.map((a) => [a.start_local, fast(a.fastest_100m)]), 1, { thin: true })];
    if (css100) pc.series[0].markLine = goal(css100.sec, `CSS ${fmtPace(css100.sec)}`);
    mount(card(g, "Ritmo por sesión (piscina)", "min por 100 m · más arriba = más rápido · el medio incluye técnica; fuera los 100 m imposibles (< 1 min)"), pc);

    const sw = base(["SWOLF"]);
    sw.series = [line("SWOLF", pool.map((a) => [a.start_local, a.swolf]), 0, { thin: true })];
    mount(card(g, "SWOLF por sesión (piscina)", "tiempo + brazadas por largo · más bajo = más eficiente"), sw);

    const sp = base(["Brazadas por largo"]);
    sp.series = [line("Brazadas por largo", pool.map((a) => [a.start_local, a.strokes_per_length]), 2, { thin: true })];
    mount(card(g, "Brazadas por largo (piscina)", "más bajo = brazada más larga · no comparar 25 m con 50 m"), sp);

    const hr = base(["FC media"], { valueFmt: (x) => (x == null ? "—" : `${x} lpm`) });
    hr.series = [line("FC media", swims.map((a) => [a.start_local, a.avg_hr]), 1, { thin: true })];
    mount(card(g, "FC media por sesión", "lpm · natación (el sensor de muñeca en el agua es aproximado)"), hr);

    const box = el("div", "card wide"); box.append(el("h3", null, "Sesiones"), el("p", "sub", "las del rango elegido, la más reciente primero"));
    const holder = el("div"); box.append(holder); g.append(box);
    const draw = () => {
      holder.replaceChildren();
      const rows = swims.filter((a) => inRange(a.start_local)).reverse().map((a) => [
        fmtDay(a.start_local), SPORT_NAME[a.type] || a.type, a.name, fmtNum(a.distance_m), fmtNum(a.duration_min, 0) + " min",
        fmtPace(paceSec(a)), a.swolf ?? "—", a.strokes_per_length ?? "—", a.avg_hr ?? "—", a.training_load ?? "—",
        a.rpe != null ? `${a.rpe}/10` : "—", FEEL[a.feel] || "—"]);
      if (!rows.length) { holder.append(el("p", "empty", "Sin sesiones en este rango.")); return; }
      table(holder, [["Fecha"], ["Tipo"], ["Nombre"], ["Metros", 1], ["Tiempo", 1], ["Ritmo", 1], ["SWOLF", 1], ["Braz./largo", 1], ["FC", 1], ["Carga", 1], ["Esfuerzo", 1], ["Sensación"]], rows);
    };
    draw(); onRange.push(draw);
  },

  sueno() {
    const v = document.getElementById("view");
    const weeks = weekly();
    const prev = weeks[weeks.length - 1].nights ? weeks[weeks.length - 1] : weeks[weeks.length - 2];
    v.append(el("h2", "sec", "Sueño"));
    const tiles = el("section", "tiles");
    tiles.append(
      tile("Horas (media 7 d)", fmtHM(mean(lastN("sleep_h_garmin", 7))), "", ""),
      tile("Puntuación (media 7 d)", fmtNum(mean(lastN("sleep_score", 7)), 0), "/100", ""),
      tile("Hora de dormir (media 7 d)", clock(mean(S.daily.slice(-7).map((r) => bedHour(r.bed_local)))), "", G().bedtime ? ` meta ${G().bedtime} entre semana` : ""),
      ...(G().bedtime ? [tile(`Noches ≤ ${G().bedtime} (dom–jue)`, prev ? `${prev.nightsOk} de ${prev.nights}` : null, "", prev ? ` semana del ${fmtDate(prev.week)}` : "")] : []),
    );
    v.append(tiles);
    const g = el("section", "grid"); v.append(g);

    const ph = base(["Profundo", "Ligero", "REM", "Despierto"], { valueFmt: (x) => fmtHM(x) });
    ph.tooltip.axisPointer = { type: "shadow" };
    ph.series = [bar("Profundo", series("sleep_deep_h"), 0, { stack: "s", top: false }), bar("Ligero", series("sleep_light_h"), 1, { stack: "s", top: false }),
      bar("REM", series("sleep_rem_h"), 2, { stack: "s", top: false }), bar("Despierto", series("sleep_awake_h"), 3, { stack: "s" })];
    ph.series.forEach((s) => (s.barMaxWidth = 12));
    mount(card(g, "Horas y fases por noche", "fecha = el día en que te despiertas", { wide: true, tall: true }), ph);

    const bd = base(["Entre semana (dom–jue)", "Viernes y sábado"], { yFmt: clock, valueFmt: clock });
    bd.yAxis = { ...bd.yAxis, scale: false, min: 21, max: 27, interval: 1 };
    const weekday = (r) => { const d = day(r.date).getDay(); return d >= 1 && d <= 5; };
    bd.series = [
      { name: "Entre semana (dom–jue)", type: "scatter", symbolSize: 8, color: pal(0), data: S.daily.filter(weekday).map((r) => [r.date, r1(bedHour(r.bed_local))]) },
      { name: "Viernes y sábado", type: "scatter", symbolSize: 8, color: pal(1), data: S.daily.filter((r) => !weekday(r)).map((r) => [r.date, r1(bedHour(r.bed_local))]) },
    ];
    if (G().bed_h != null) bd.series[0].markLine = goal(G().bed_h, G().bedtime);
    mount(card(g, "Hora de dormir", G().bedtime ? `según el reloj · línea = meta ${G().bedtime} (noches de domingo a jueves)` : "según el reloj"), bd);

    const sc = base(["Puntuación de sueño"]);
    sc.yAxis = { ...sc.yAxis, scale: false, min: 0, max: 100 };
    sc.series = [line("Puntuación de sueño", series("sleep_score"), 0)];
    mount(card(g, "Puntuación de sueño", "de 0 a 100"), sc);
  },

  carga() {
    const v = document.getElementById("view");
    const weeks = weekly();
    v.append(el("h2", "sec", "Carga de entrenamiento"));
    const g = el("section", "grid"); v.append(g);

    const lc = base(["Aguda (7 d)", "Crónica (28 d)", "Rango óptimo"]);
    lc.series = [...band("Rango óptimo", series("load_chronic_min"), series("load_chronic_max")),
      line("Aguda (7 d)", series("load_acute"), 0), line("Crónica (28 d)", series("load_chronic"), 1)];
    mount(card(g, "Carga aguda y crónica", "banda = el rango óptimo de carga aguda según Garmin", { wide: true }), lc);

    const groups = ["Natación", "Gym", "Raqueta", "Otros"];
    const ws = base(groups);
    ws.xAxis = { ...ws.xAxis, min: monday(FIRST) };
    ws.tooltip.axisPointer = { type: "shadow" };
    ws.series = groups.map((k, i) => bar(k, weeks.map((x) => [x.week, Math.round(x.load[k]) || null]), i, { stack: "l", top: i === groups.length - 1 }));
    mount(card(g, "Carga por semana y deporte", "suma de la carga de cada actividad"), ws);

    const im = base(["Minutos de intensidad"], { valueFmt: (x) => (x == null ? "—" : `${x} min`) });
    im.xAxis = { ...im.xAxis, min: monday(FIRST) };
    im.tooltip.axisPointer = { type: "shadow" };
    im.series = [bar("Minutos de intensidad", weeks.map((x) => [x.week, x.im]), 0)];
    const goalIm = weeks.map((x) => x.imGoal).filter((x) => x != null).pop();
    if (goalIm) im.series[0].markLine = goal(goalIm, `meta ${goalIm}`);
    mount(card(g, "Minutos de intensidad por semana", "los vigorosos cuentan doble"), im);

    const box = el("div", "card wide"); box.append(el("h3", null, "Estado de entrenamiento"), el("p", "sub", "cambios en el rango elegido, el más reciente primero"));
    const holder = el("div"); box.append(holder); g.append(box);
    const draw = () => {
      holder.replaceChildren();
      const runs = [];
      S.daily.forEach((r) => { if (!r.ts_status) return; const l = runs[runs.length - 1]; if (l && l.s === r.ts_status) l.to = r.date; else runs.push({ s: r.ts_status, from: r.date, to: r.date }); });
      const rows = runs.filter((x) => x.to >= rangeStart()).reverse().map((x) => [fmtDate(x.from), fmtDate(x.to), chip(TRAINING_STATUS, x.s),
        (n => `${n} ${n === 1 ? "día" : "días"}`)(Math.round((day(x.to) - day(x.from)) / 864e5) + 1)]);
      if (!rows.length) { holder.append(el("p", "empty", "Sin datos en este rango.")); return; }
      table(holder, [["Desde"], ["Hasta"], ["Estado"], ["Duración", 1]], rows);
    };
    draw(); onRange.push(draw);

    const gym = S.acts.filter((a) => a.type === "strength_training");
    const gbox = el("div", "card wide"); gbox.append(el("h3", null, "Sesiones de gimnasio"), el("p", "sub", "ejercicio series×reps (totales) y peso máximo · volumen = peso × reps"));
    const gh = el("div"); gbox.append(gh); g.append(gbox);
    const drawGym = () => {
      gh.replaceChildren();
      const rows = gym.filter((a) => inRange(a.start_local)).reverse().map((a) => [
        fmtDay(a.start_local), a.name, fmtNum(a.duration_min, 0) + " min", a.sets ?? "—",
        a.volume_kg != null ? `${fmtNum(a.volume_kg, 0)} kg` : "—", a.exercises || "—", a.notes || ""]);
      if (!rows.length) { gh.append(el("p", "empty", "Sin sesiones en este rango.")); return; }
      const heads = [["Fecha"], ["Nombre"], ["Tiempo", 1], ["Series", 1], ["Volumen", 1], ["Ejercicios", 0, "wrap"], ["Nota", 0, "wrap"]];
      const noted = rows.some((r) => r[6]);  // la columna Nota solo si alguna sesión tiene nota
      table(gh, noted ? heads : heads.slice(0, 6), noted ? rows : rows.map((r) => r.slice(0, 6)));
    };
    drawGym(); onRange.push(drawGym);
  },

  cuerpo() {
    const v = document.getElementById("view");
    const w = latestWeight(), vo = lastRow("vo2max");
    v.append(el("h2", "sec", "Cuerpo"));
    const tiles = el("section", "tiles");
    tiles.append(
      tile("Peso", w ? fmtNum(w.kg, 1) : null, "kg", w ? ` ${fmtDate(w.date)}` : ""),
      tile("VO2 máx.", vo ? fmtNum(vo.vo2max, 1) : null, "", ` ${fmtDate(vo?.date)}`),
      tile("Pasos (media 7 d)", fmtNum(mean(lastN("steps", 7))), "", ""),
    );
    v.append(tiles);
    const g = el("section", "grid"); v.append(g);

    const wt = base(["Peso"], { yFmt: (v) => fmtNum(v, 1), valueFmt: (x) => (x == null ? "—" : `${fmtNum(x, 1)} kg`) });
    wt.series = [line("Peso", weights().map((x) => [x.date, x.kg]), 0, { thin: true, extra: { symbolSize: 7 } })];
    mount(card(g, "Peso", "pesajes de Garmin; si falta el del día, el del perfil de Garmin en esa fecha"), wt);

    const vm = base(["VO2 máx."]);
    vm.series = [line("VO2 máx.", series("vo2max"), 0)];
    mount(card(g, "VO2 máx.", "estimación del reloj"), vm);

    const st = base(["Pasos"], { valueFmt: (x) => (x == null ? "—" : fmtNum(x)) });
    st.tooltip.axisPointer = { type: "shadow" };
    st.series = [bar("Pasos", series("steps"), 0)];
    st.series[0].barMaxWidth = 10;
    mount(card(g, "Pasos por día", "", { wide: true }), st);
  },

  // Plan final de cada revisión: 06_PLAN.md → data/plans/<revisión>.html (scripts/build_site.py).
  // #plan = el último; #plan/AAAA-MM-DD = el de esa revisión.
  plan() {
    const v = document.getElementById("view");
    const P = S.plans;
    if (!P.length) { v.append(el("p", "empty", "Aún no hay ningún plan.")); return; }
    const cur = P.find((p) => p.review === location.hash.split("/")[1]) || P[0];
    const bar = el("div", "plan-bar");
    const sel = el("select");
    P.forEach((p) => {
      const o = el("option", null, `${fmtDate(p.review)} ${p.review.slice(0, 4)} · ${p.title}`);
      o.value = p.review; o.selected = p === cur; sel.append(o);
    });
    sel.onchange = () => { location.hash = "plan/" + sel.value; };
    bar.append(el("span", "sub", "Revisión"), sel);
    if (cur.status) bar.append(el("span", "chip " + ({ pending: "warning", ok: "good" }[cur.kind] || "neutral"), cur.status));
    const doc = el("article", "card md-doc", "cargando…");
    v.append(bar, doc);
    fetch(`data/plans/${cur.review}.html`, { cache: "no-cache" })
      .then((r) => (r.ok ? r.text() : Promise.reject(new Error(r.status))))
      .then((h) => { doc.innerHTML = h; }) // HTML ya escapado por scripts/mdlite.py
      .catch((e) => { doc.textContent = `No se pudo cargar el plan: ${e.message}`; });
  },

  // Guía de ejercicios del gym: athlete/coaches/gym/ROUTINES.md → data/gym.html (scripts/build_site.py).
  // Arriba, un índice para ir directo al ejercicio (pensado para el móvil, en el gimnasio).
  gym() {
    const v = document.getElementById("view");
    const idx = el("nav", "card guide-index");
    const doc = el("article", "card md-doc", "cargando…");
    const up = el("button", "fab", "↑ Índice"); up.type = "button";
    up.onclick = () => window.scrollTo({ top: 0 });
    v.append(idx, doc, up);
    const short = (s) => s.split(" · ")[0].split(" (")[0].trim();
    fetch("data/gym.html", { cache: "no-cache" })
      .then((r) => (r.ok ? r.text() : Promise.reject(new Error(r.status))))
      .then((h) => {
        doc.innerHTML = h; // HTML ya escapado por scripts/mdlite.py
        let row = null;
        doc.querySelectorAll("h2, h3").forEach((hd) => {
          if (hd.firstChild?.nodeName === "DEL") { hd.classList.add("old"); return; } // tachado: ya no va
          if (hd.tagName === "H2") { row = el("div", "guide-row"); row.append(el("div", "guide-h", short(hd.textContent))); idx.append(row); return; }
          if (!row) { row = el("div", "guide-row"); idx.append(row); }
          const b = el("button", "guide-btn", short(hd.textContent)); b.type = "button";
          b.onclick = () => hd.scrollIntoView({ block: "start" });
          row.append(b);
        });
        [...idx.children].forEach((r) => r.children.length < 2 && r.remove()); // secciones sin ejercicios
        if (!idx.children.length) idx.remove();
      })
      .catch((e) => { doc.textContent = `No se pudo cargar la guía: ${e.message}`; });
  },

  // Notas del atleta → athlete/INBOX.md (functions/api/notes.js). Las revisiones y consultas las leen al empezar.
  notas() {
    const v = document.getElementById("view");
    v.append(el("h2", "sec", "Notas para el entrenador"));
    const form = el("form", "card note-form");
    form.append(el("p", "sub", "Se guardan en el buzón del repo; la próxima revisión o consulta las lee y pasa cada cosa a su sitio."));
    const kinds = [["entreno", "Entreno"], ["comida", "Comida"], ["salud", "Salud"], ["recordar", "Recordar"], ["peso", "Peso"], ["otro", "Otro"]];
    const seg = el("div", "seg"); let kind = "entreno";
    kinds.forEach(([k, label]) => {
      const b = el("button", k === kind ? "on" : null, label); b.type = "button";
      b.onclick = () => { kind = k; seg.querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b)); swap(); };
      seg.append(b);
    });
    const date = el("input"); date.type = "date"; date.value = iso(new Date()); date.max = iso(new Date());
    const row = el("div", "note-row"); row.append(seg, el("label", "sub", "día"), date);
    const ta = el("textarea"); ta.rows = 5; ta.maxLength = 4000; ta.placeholder = "Qué quieres que sepa: cómo fue un entreno, qué comiste, molestias, algo que recordar…";
    // Peso: campo numérico (kg) en vez del texto; la revisión lo sube a Garmin con la regla del atleta
    const kg = el("input", "kg"); kg.type = "number"; kg.step = "0.1"; kg.min = "30"; kg.max = "250"; kg.inputMode = "decimal"; kg.placeholder = "68,5";
    const kgRow = el("div", "note-row hidden"); kgRow.append(kg, el("span", "sub", "kg"));
    const swap = () => { const w = kind === "peso"; kgRow.classList.toggle("hidden", !w); ta.classList.toggle("hidden", w); };
    const send = el("button", "btn", "Guardar nota"); send.type = "submit";
    const msg = el("span", "sub note-msg");
    const foot = el("div", "note-row"); foot.append(send, msg);
    form.append(row, ta, kgRow, foot);
    const list = el("div", "card wide note-list");
    const g = el("section", "grid"); g.append(form, list); v.append(g);

    const show = async () => {
      list.replaceChildren(el("h3", null, "Últimas notas"), el("p", "sub", "cargando…"));
      try {
        const r = await fetch("api/notes", { cache: "no-store" }); const d = await r.json();
        if (!r.ok) throw new Error(d.error || r.status);
        list.lastChild.remove();
        if (!d.notes.length) { list.append(el("p", "empty", "Aún no hay notas.")); return; }
        d.notes.forEach((n) => { const it = el("div", "note"); it.append(el("div", "sub", n.head), el("div", "note-text", n.text)); list.append(it); });
      } catch (e) { list.lastChild.textContent = `No se pudieron leer las notas: ${e.message}`; }
    };
    form.onsubmit = async (e) => {
      e.preventDefault();
      const weight = kind === "peso" ? Number(String(kg.value).replace(",", ".")) : null;
      const text = kind === "peso" ? "" : ta.value.trim();
      if (kind === "peso" ? !(weight >= 30 && weight <= 250) : !text) { msg.textContent = kind === "peso" ? "Pon el peso en kg (p. ej. 68,5)." : "Escribe algo primero."; return; }
      send.disabled = true; msg.textContent = "guardando…";
      try {
        const r = await fetch("api/notes", { method: "POST", headers: { "content-type": "application/json" },
          body: JSON.stringify({ text, weight, kind, date: date.value, tz: Intl.DateTimeFormat().resolvedOptions().timeZone }) });
        const d = await r.json();
        if (!r.ok) throw new Error(d.error || r.status);
        ta.value = ""; kg.value = ""; msg.textContent = "✓ Guardada"; show();
      } catch (err) { msg.textContent = `✕ No se guardó: ${err.message}`; }
      send.disabled = false;
    };
    show();
  },
};

// ---------- datos derivados ----------
function weights() {
  const byDate = new Map();
  S.profile.forEach((p) => p.weight_kg != null && byDate.set(p.date, p.weight_kg));
  S.daily.forEach((r) => r.weight_kg != null && byDate.set(r.date, r.weight_kg)); // el pesaje del día manda
  return [...byDate.entries()].map(([date, kg]) => ({ date, kg })).sort((a, b) => a.date.localeCompare(b.date));
}
function latestWeight() { const w = weights(); return w[w.length - 1] || null; }
function latestCss() {
  for (let i = S.profile.length - 1; i >= 0; i--) if (S.profile[i].css_ms) return { sec: 100 / S.profile[i].css_ms, date: S.profile[i].date };
  return null;
}
function planSection(v) {
  const W = S.plan.workouts || [];
  if (!W.length) return;
  const today = iso(new Date());
  const done = new Map(S.acts.map((a) => [a.name, a]));
  const box = el("div", "card wide");
  const sub = el("p", "sub", `de la revisión del ${fmtDate(S.plan.review)} · hecho = hay una actividad con el nombre del entreno · `);
  const more = el("a", null, "ver el plan completo →"); more.href = "#plan"; sub.append(more);
  box.append(el("h3", null, "Plan de la semana"), sub);
  const rows = W.map((w) => {
    const a = done.get(w.name);
    const st = a ? ["good", "✓ Hecho"] : w.date && w.date < today ? ["serious", "✕ No hecho"] : w.date === today ? ["warning", "● Hoy"] : ["neutral", "◦ Pendiente"];
    return [w.date ? fmtDay(w.date) : "Sin fecha", w.name, w.description, el("span", "chip " + st[0], st[1])];
  });
  table(box, [["Día"], ["Entreno"], ["Nota", 0, "note"], ["Estado"]], rows);
  const g = el("section", "grid"); g.append(box); v.append(g);
}

// ---------- arranque ----------
function render() {
  charts.forEach((c) => c.dispose());
  charts = []; onRange = [];
  const tab = (location.hash || "#estado").slice(1).split("/")[0];
  const fn = TABS[tab] || TABS.estado;
  document.querySelectorAll("#tabs a").forEach((a) => a.classList.toggle("on", a.getAttribute("href") === "#" + (TABS[tab] ? tab : "estado")));
  document.getElementById("filters").classList.toggle("hidden", ["notas", "plan", "gym"].includes(tab));
  document.getElementById("theme").textContent = mode() === "dark" ? "☀︎ Claro" : "☾ Oscuro";
  const v = document.getElementById("view"); v.replaceChildren();
  fn();
  echarts.connect("time");
  applyRange();
}
async function load() {
  const get = (f) => fetch(`data/${f}.json`, { cache: "no-cache" }).then((r) => (r.ok ? r.json() : null));
  const [daily, acts, profile, plan, plans, meta] = await Promise.all(["daily", "activities", "profile", "plan", "plans", "meta"].map(get));
  Object.assign(S, { daily: daily || [], acts: acts || [], profile: profile || [], plan: plan || { workouts: [] }, plans: plans || [], meta: meta || {} });
  if (!S.daily.length) { document.getElementById("view").append(el("p", "empty", "No hay datos.")); return; }
  FIRST = S.daily[0].date; LAST = S.daily[S.daily.length - 1].date;
  document.getElementById("tab-gym").hidden = !S.meta.gym_guide;
  document.getElementById("who").textContent = `${S.meta.athlete || ""} · datos hasta el ${fmtDate(LAST)}`;
  const built = S.meta.built ? new Date(S.meta.built).toLocaleString("es-ES", { dateStyle: "medium", timeStyle: "short" }) : "—";
  document.getElementById("foot").textContent = `Web generada el ${built}${S.meta.commit ? " · " + S.meta.commit : ""} · datos de Garmin hasta el ${fmtDate(LAST)}`;
  render();
}

document.getElementById("ranges").addEventListener("click", (e) => {
  const b = e.target.closest("button"); if (!b) return;
  rangeDays = +b.dataset.d; localStorage.setItem("range", rangeDays);
  document.querySelectorAll("#ranges button").forEach((x) => x.classList.toggle("on", x === b));
  applyRange();
});
document.querySelectorAll("#ranges button").forEach((x) => x.classList.toggle("on", +x.dataset.d === rangeDays));
document.getElementById("theme").addEventListener("click", () => {
  root.dataset.theme = mode() === "dark" ? "light" : "dark";
  localStorage.setItem("theme", root.dataset.theme);
  render();
});
window.addEventListener("hashchange", render);
window.addEventListener("resize", () => charts.forEach((c) => c.resize()));
load();
