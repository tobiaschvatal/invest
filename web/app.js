"use strict";
const root = document.getElementById("app"), NS = "http://www.w3.org/2000/svg";

// Jazyk a měnu připravil start.js. Zdrojové věty jsou česky, překlady v jazyky/*.json, chybějící se ukážou anglicky.
const { LANG, LANGS, CUR, CURRENCIES, LOCALE, about, words } = window.NAYSAY, CZECH = LANG === "cs";
const STEP = CUR === "CZK" ? 1 : CUR === "PLN" ? 1 / 5 : 1 / 20; // částky v příkladech přiměřené měně
const chybi = window.chybiPreklad = new Set();
const low = t => about.obory_malymi ? t.replace(/^\p{Lu}(?=\p{Ll}| )/u, x => x.toLowerCase()) : t; // němčina píše podstatná jména velkým
const N = t => { if (CZECH || !t) return t; if (!words[t]) chybi.add(t); return words[t] || t; };
const L = (parts, ...v) => { const t = N(parts.reduce((a, x, i) => a + `{${i - 1}}` + x)); return t.replace(/\{(\d+)\}/g, (_, i) => v[i]); };

// Vše se vkládá jako text, takže obsah cizích zpráv nemůže na stránce spustit kód.
function h(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else e.setAttribute(k, v === true ? "" : v);
  }
  e.append(...kids.flat(3).filter(k => k != null && k !== false));
  return e;
}
function s(tag, attrs, ...kids) { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); e.append(...kids); return e; }
const nf = (x, d = 0) => x.toLocaleString(LOCALE, { maximumFractionDigits: d, minimumFractionDigits: d });
const pct = (x, sign = true) => x == null ? L`neznámé` : (sign && x > 0.004 ? "+" : "") + nf(Math.abs(x) < 0.005 ? 0 : x * 100).replace("-", "−") + about.procento;
const den = d => d ? new Date(d.length === 10 ? d + "T12:00" : d).toLocaleDateString(LOCALE, CZECH ? {} : { day: "numeric", month: "short", year: "numeric" }) : "";
const cas = d => d ? new Date(d).toLocaleString(LOCALE, { day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" }) : "";
const big = x => x == null ? L`neznámé` : Math.abs(x) >= 1e12 ? nf(x / 1e12, 2) + L` bil.` : Math.abs(x) >= 1e9 ? nf(x / 1e9, 1) + L` mld.` : nf(x / 1e6) + L` mil.`;
const safe = u => /^https?:\/\//.test(u) ? u : null;
const GO = "Stojí za úvahu", WAIT = "Zatím počkat", NO = "Spíš ne", NONE = "Málo údajů";
const CLS = { [GO]: "go", [WAIT]: "wait", [NO]: "no" };
const penize = new Intl.NumberFormat(LOCALE, { style: "currency", currency: CUR, maximumFractionDigits: 0 });
const kc = x => penize.format(Math.round(x) || 0).replace("-", "−");
const put = (el, ...k) => el.replaceChildren(...k.flat(4).filter(Boolean));
const calm = matchMedia("(prefers-reduced-motion:reduce)").matches;

async function api(path, opt = {}) {
  let r;
  try { r = await fetch("/api/" + path, { ...opt, headers: { "Content-Type": opt.body instanceof Blob ? "application/octet-stream" : "application/json", "X-Naysay": "1", "X-Jazyk": LANG, "X-Mena": CUR } }); }
  catch { throw new Error(account.server ? L`Naysay teď neodpovídá. Zkontroluj připojení a zkus to za chvíli.` : L`Aplikace neběží. Spusť ji znovu a obnov stránku.`); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(typeof data.detail === "string" ? data.detail : L`Něco se nepovedlo. Zkus to znovu.`), { status: r.status });
  return data;
}
const post = (p, b = {}) => api(p, { method: "POST", body: JSON.stringify(b) });

// Lidská věta, za kterou se skrývá odborné vysvětlení. Myší stačí najet, na mobilu a z klávesnice se otevře stiskem.
const src = (t, u) => h("a", { href: u, target: "_blank", rel: "noopener noreferrer" }, t);
let tips = 0, closeTip = null;
function tip(text, ...detail) {
  const id = "tip" + ++tips, pop = h("span", { class: "tip-box", id, hidden: true }, detail);
  let pinned = false;
  const btn = h("span", { role: "button", tabindex: "0", class: "vysvetli", "aria-expanded": "false", "aria-controls": id, onclick: () => { if (pinned) return hide(); show(); pinned = true; },
    onkeydown: e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); btn.click(); } } }, text); // span, protože tlačítko se neumí zalomit uprostřed věty
  const wrap = h("span", { class: "tip-wrap", onpointerenter: e => e.pointerType === "mouse" && show(), onpointerleave: e => e.pointerType === "mouse" && !pinned && hide() }, btn, pop);
  function hide() { pinned = false; pop.hidden = true; btn.setAttribute("aria-expanded", "false"); if (closeTip === hide) closeTip = null; }
  function show() {
    if (closeTip === hide) return;
    closeTip?.(); closeTip = hide; pop.hidden = false; btn.setAttribute("aria-expanded", "true");
    pop.style.left = "0"; const b = pop.getBoundingClientRect(), w = document.documentElement.clientWidth;
    pop.style.left = Math.max(12 - b.left, Math.min(0, w - 12 - b.right)) + "px";
  }
  return wrap;
}
document.addEventListener("pointerdown", e => { if (!e.target.closest(".tip-wrap")) closeTip?.(); });
document.addEventListener("keydown", e => { if (e.key === "Escape") closeTip?.(); });
const INFO = {
  kontroly: [L`Piotroského F-skóre: devět otázek ano/ne nad účetnictvím, třeba jestli firma vydělává, splácí dluh a zlepšuje se. `, src(L`Zdroj`, "https://en.wikipedia.org/wiki/Piotroski_F-score")],
  zisk: [L`Hrubý zisk dělený celkovým majetkem firmy. Firmy, kde vychází vysoko, měly v průměru lepší výnosy. `, src(L`Zdroj`, "https://www.nber.org/papers/w15940")],
  potize: [L`Altmanovo skóre Z″. Pod 1,1 je riziko potíží, nad 2,6 bezpečné pásmo. Vzorec: 6,56 × pracovní kapitál / aktiva + 3,26 × nerozdělený zisk / aktiva + 6,72 × EBIT / aktiva + 1,05 × vlastní kapitál / závazky. U energetik a nemovitostí bývá nízké běžně. `, src(L`Zdroj`, "https://en.wikipedia.org/wiki/Altman_Z-score")],
  cena: [L`Hodnota celé firmy (EV) dělená provozním ziskem před odpisy (EBITDA). EV = tržní hodnota + dluh − hotovost. Porovnává se se vzorkem zhruba 150 velkých firem ze všech oborů. Menší číslo znamená levnější firmu. `, src(L`Zdroj`, "https://ideas.repec.org/a/cup/jfinqa/v46y2012i06p1629-1650_00.html")],
  hotovost: [L`Hodnota celé firmy včetně dluhu (EV) dělená volnou hotovostí, tedy penězi, které zbydou po provozu a investicích. Menší číslo znamená levnější firmu. `, src(L`Zdroj`, "https://alphaarchitect.com/wp-content/uploads/2022/11/AAJPMFall12AnalyzingValuationMeasures.pdf")],
  trend: [L`Momentum: výnos za 12 měsíců minus výnos světového trhu. Poslední měsíc se vynechává, protože krátké výkyvy se často vracejí. `, src(L`Zdroj`, "https://link.springer.com/10.1007/s11408-022-00417-8")],
  banka: [L`Zdraví: návratnost vlastního kapitálu (ROE) a majetku (ROA). Ocenění: cena proti ročnímu zisku (P/E) a proti účetní hodnotě (P/B).`],
  kolisani: [L`Roční volatilita. Spojuje poslední týdny (EWMA, λ = 0,94) s průměrem za dva roky.`],
  rozpeti: [L`Rozpětí = cena × e^(±1,28 × kolísavost × √čas). Na zhruba stovce dnes existujících firem od prosince 2018 vyšlo na měsíc v 81 % případů, na půl roku v 81 % a na rok v 78 %. V nejhorší desetině období se na měsíc trefilo jen 54 %.`],
};

// Spojnicový graf s jednou osou; cone = pravděpodobné rozpětí vpravo od poslední ceny.
function chart(lines, { unit = "", cone, label, fmt = v => nf(v, v < 20 ? 2 : 0), left = 40 }) {
  lines = lines.filter(l => l.data.length > 1);
  if (!lines.length) return h("p", { class: "mute" }, L`Pro graf chybí data.`);
  const small = innerWidth < 720, W = small ? 400 : 950, H = small ? 240 : 300, L = left, R = cone ? 118 : 12, T = 12, B = 28, t = d => new Date(d + "T12:00").getTime();
  const xs = lines.flatMap(l => l.data.map(d => t(d[0]))), x0 = Math.min(...xs), x1 = Math.max(...xs);
  const ys = [...lines.flatMap(l => l.data.map(d => d[1])), ...(cone ? [cone.lo, cone.hi] : [])];
  let lo = Math.min(...ys), hi = Math.max(...ys);
  const raw = (hi - lo || 1) / 4, p = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 5, 10].map(k => k * p).find(k => k >= raw);
  lo = Math.floor(lo / step) * step; hi = Math.ceil(hi / step) * step;
  const X = v => L + (v - x0) / (x1 - x0) * (W - L - R), Y = v => T + (hi - v) / (hi - lo) * (H - T - B);
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": label });
  for (let v = lo; v <= hi + step / 2; v += step) {
    svg.append(s("line", { x1: L, x2: W - R, y1: Y(v), y2: Y(v), stroke: "var(--line)" }), s("text", { x: L - 8, y: Y(v) + 4, "text-anchor": "end" }, left > 40 ? fmt(v) : nf(v, step < 1 ? 2 : 0)));
  }
  const n = small ? 2 : 4;
  for (let i = 0; i <= n; i++) {
    const v = x0 + (x1 - x0) * i / n;
    svg.append(s("text", { x: X(v), y: H - 6, "text-anchor": i === 0 ? "start" : i === n ? "end" : "middle" }, new Date(v).toLocaleDateString(LOCALE, { month: "numeric", year: "numeric" })));
  }
  for (const l of lines) svg.append(s("polyline", { points: l.data.map(d => `${X(t(d[0]))},${Y(d[1])}`).join(" "), fill: "none", stroke: l.color, "stroke-width": 2, "stroke-linejoin": "round" }));
  if (cone) {
    const x = X(x1), y = Y(lines[0].data.at(-1)[1]), e = W - R + 40;
    svg.append(s("path", { d: `M${x} ${y}L${e} ${Y(cone.hi)}V${Y(cone.lo)}Z`, fill: "var(--s2)", opacity: .2 }),
      s("text", { x: e + 8, y: Y(cone.hi) + 4 }, nf(cone.hi, cone.hi < 20 ? 2 : 0) + unit), s("text", { x: e + 8, y: Y(cone.lo) + 4 }, nf(cone.lo, cone.hi < 20 ? 2 : 0) + unit));
  }
  const cross = s("line", { y1: T, y2: H - B, stroke: "var(--mute)", visibility: "hidden" }); svg.append(cross);
  const tip = h("div", { class: "tip" }), box = h("div", { class: "graf" }, svg, tip);
  svg.addEventListener("pointermove", ev => {
    const b = svg.getBoundingClientRect(), at = x0 + ((ev.clientX - b.left) / b.width * W - L) / (W - L - R) * (x1 - x0);
    const near = lines.map(l => l.data.reduce((a, d) => Math.abs(t(d[0]) - at) < Math.abs(t(a[0]) - at) ? d : a));
    const x = X(t(near[0][0]));
    cross.setAttribute("x1", x); cross.setAttribute("x2", x); cross.setAttribute("visibility", "visible");
    tip.replaceChildren(h("strong", {}, den(near[0][0])), ...near.map((d, i) => h("div", {}, (lines[i].name ? lines[i].name + ": " : "") + fmt(d[1]) + unit)));
    tip.style.display = "block";
    tip.style.left = Math.min(Math.max(0, x / W * b.width + 12), b.width - tip.offsetWidth) + "px"; tip.style.top = "8px";
  });
  svg.addEventListener("pointerleave", () => { tip.style.display = "none"; cross.setAttribute("visibility", "hidden"); });
  return box;
}

function banners(m) {
  return [m.demo && h("p", { class: "note" }, L`Ukázkový režim: všechna čísla a zprávy jsou simulované.`),
    m.zastarale && h("p", { class: "note" }, L`Pozor, poslední dostupné ceny jsou z ${den(m.ceny_k)}.`)];
}
function status(m) {
  document.getElementById("stav").replaceChildren(...[L`Ceny k ${den(m.ceny_k)}, staženo ${cas(m.stazeno)}. `, h("button", { class: "odkaz", onclick: async e => { e.target.disabled = true; await post("obnovit"); route(); } }, L`Stáhnout znovu`)]);
}
function facts(list) {
  if (!list.length) return h("p", { class: "mute" }, L`AI nenašla žádné tvrzení, které by šlo doložit odkazem.`);
  const sm = { pro: L`Pro`, proti: L`Proti`, neutralni: L`Neutrální` };
  return list.map(f => h("div", { class: "zprava" }, f.tvrzeni, " ", h("a", { href: safe(f.url), target: "_blank", rel: "noopener noreferrer" }, L`Zdroj`),
    h("span", { class: "cap" }, [sm[f.smer], f.datum].filter(Boolean).join(" · "))));
}
const bullets = (title, items) => items.length ? h("div", {}, h("h3", {}, title), h("ul", {}, items.map(x => h("li", {}, x)))) : null;
const firmLinks = list => list.length ? h("ul", {}, list.map(f => h("li", {}, /^[A-Za-z0-9][A-Za-z0-9.\-]{0,14}$/.test(f.ticker) ? h("a", { href: "#/firma/" + f.ticker }, f.nazev) : f.nazev, ": " + f.proc))) : null;

function researchView(typ, v) {
  if (typ === "objevy") return v.temata.map(t => h("div", { class: "objev" }, h("h3", {}, t.nazev), h("p", {}, t.proc_prave_ted), facts(t.fakta),
    h("p", { style: "margin-top:0.75rem" }, h("strong", {}, L`Odhad AI: ${t.pravdepodobnost} %`), L`, že zájem bude za rok vyšší. Hlavní riziko: ` + t.hlavni_riziko), firmLinks(t.firmy)));
  const est = typ === "firma" ? L`, že akcie za rok překoná světový trh.` : L`, že zájem o téma bude za rok vyšší.`;
  return [h("p", {}, v.shrnuti), h("h3", {}, L`Doložená fakta`), facts(v.fakta),
    h("p", { style: "margin-top:1rem" }, h("strong", {}, L`Odhad AI: ${v.pravdepodobnost} %`), est + L` Je to názor, ne změřená hodnota.`),
    typ === "firma" ? [h("p", {}, v.vazba_na_tema), h("div", { class: "cols" }, bullets(L`Důvody pro`, v.duvody_pro), bullets(L`Důvody proti`, v.duvody_proti), bullets(L`Co by změnilo názor`, v.co_by_zmenilo_nazor))]
      : [h("p", {}, v.vyhled), bullets(L`Co by téma mohlo zastavit`, v.co_by_to_zastavilo), v.firmy.length ? h("h3", { style: "margin-top:1rem" }, L`Firmy podle AI`) : null, firmLinks(v.firmy)]];
}
function research(typ, id, tema, saved, title, intro) {
  const box = h("section", { class: "ai" }), body = h("div", {}), msg = h("div", {});
  const btn = h("button", { class: "btn", onclick: go }, saved ? L`Zjistit znovu` : L`Spustit rešerši`);
  async function go() {
    btn.disabled = true; btn.textContent = L`Hledám a ověřuji…`;
    msg.replaceChildren(h("p", { class: "mute" }, L`Může to trvat několik minut. Stránku nech otevřenou.`));
    try { show(await withAccount(() => post("reserse", { typ, id, tema }))); msg.replaceChildren(); }
    catch (e) { msg.replaceChildren(h("p", { class: "note err" }, e.message)); }
    btn.disabled = false; btn.textContent = L`Zjistit znovu`;
  }
  function show(r) {
    body.replaceChildren(...[researchView(typ, r.vysledek)].flat(3).filter(Boolean),
      h("p", { class: "mute small", style: "margin-top:1rem" }, L`Rešerše z ${den(r.datum)}, cena přibližně ${nf(r.cena_usd, 2)} USD.` + (r.zahozeno ? L` Vyřazeno tvrzení bez ověřeného odkazu: ${r.zahozeno}.` : "")));
  }
  if (saved) show(saved);
  box.append(h("div", { class: "nad" }, h("div", {}, h("h2", {}, title), h("p", {}, intro)), btn), msg, body);
  return box;
}
// Okna vracejí true, když se přihlášení nebo připojení povedlo.
const byId = id => document.getElementById(id);
let account = { jmeno: null, claude: false, server: false };
async function loadAccount() {
  account = await api("ucet").catch(() => account);
  byId("ucet").textContent = account.jmeno || L`Přihlásit`;
  document.body.classList.toggle("zavreno", account.server && !account.jmeno);
  byId("soukromi").hidden = !account.server;
  if (account.server || account.databaze) byId("ucet-kde").textContent = L`Účet drží tvoje akcie, rešerše a připojení ke Claudovi.`;
  if (account.server) { byId("heslo-rada").textContent = L`Aspoň 8 znaků. Když ho zapomeneš, nové ti umožní nastavit správce.`; byId("klic-kde").textContent = L`Rešerše se platí z tvého účtu u Anthropicu, předplatné Claude se na ni nevztahuje. Klíč prochází přes server Naysay, ale nikam se neukládá. Server se při nečinnosti uspává, pak ho vložíš znovu.`; }
}
function modal(d, close, submit) {
  return new Promise(done => {
    const err = d.querySelector("[role=alert]"), btn = d.querySelector(".btn"); let ok = false; err.textContent = "";
    byId(close).onclick = () => d.close(); d.onclose = () => { d.querySelectorAll("input[type=password]").forEach(i => { i.value = ""; }); done(ok); };
    d.querySelector("form").onsubmit = async e => {
      e.preventDefault(); btn.disabled = true; err.textContent = "";
      try { await submit(); await loadAccount(); ok = true; d.close(); } catch (x) { err.textContent = x.message; }
      btn.disabled = false;
    };
    d.showModal();
  });
}
const greet = async done => { const ok = await done; if (ok) welcome(); return ok; };
function askLogin(fresh = false, invite = null) {
  const d = byId("prihlaseni"), code = byId("kod"), byInvite = invite != null, art = d.querySelector(".okno-obr");
  const mode = f => { fresh = f; byId("prihlas-nadpis").textContent = byInvite ? L`Vítej v Naysay` : f ? L`Založit účet` : L`Přihlášení`; d.querySelector(".btn").textContent = f ? L`Založit účet` : L`Přihlásit`;
    byId("prihlas-prepnout").textContent = f ? L`Už účet mám` : L`Nemám účet, založit`; byId("heslo-rada").hidden = !f; byId("prihlas-prepnout").hidden = account.server && !byInvite; byId("heslo").autocomplete = f ? "new-password" : "current-password"; d.querySelector("[role=alert]").textContent = "";
    byId("kod-pole").hidden = code.disabled = !(f && byInvite); };
  code.value = invite || ""; mode(fresh); byId("prihlas-prepnout").onclick = () => { invite = null; mode(!fresh); };
  // postavička se dívá, co píšeš, a u hesla zavře oči
  put(art, pic(face(70, 18, 1.6, 6, 0, { cls: "kouka" }))); art.className = "okno-obr go"; d.onfocusin = null;
  d.addEventListener("focusin", e => art.classList.toggle("tajne", e.target.type === "password"));
  const done = modal(d, "prihlas-zavrit", () => post(fresh ? "registrace" : "prihlaseni", { jmeno: byId("jmeno").value, heslo: byId("heslo").value, ...(fresh && byInvite ? { pozvanka: code.value.trim() } : {}) }));
  (byInvite && !invite ? code : byId("jmeno")).focus(); return greet(done);
}
const useInvite = async (code = "") => { if (await askLogin(true, code)) goMine(); };
// Uvítání po přihlášení: logo zavrtí hlavou, tečka změní barvu z růžové na limetkovou, zaplní obrazovku a pozdraví. Kliknutím nebo klávesou se přeskočí.
async function welcome() {
  if (calm || !document.body.animate) return;
  const logo = document.querySelector(".logo svg").cloneNode(true), dot = logo.querySelector(".tecka"), hello = h("p", {}, L`Ahoj, ${account.jmeno}.`), box = h("div", { class: "uvitani", "aria-hidden": "true" }, h("div", {}, logo), hello);
  let skip = false; const end = () => { skip = true; document.getAnimations().filter(a => box.contains(a.effect.target)).forEach(a => a.finish()); };
  const play = (e, frames, duration, easing = "ease-out", delay = 0) => { const a = e.animate(frames, { duration: skip ? 1 : duration, easing, delay: skip ? 0 : delay, fill: "both" }); return a.finished; };
  box.onclick = end; addEventListener("keydown", end, { once: true }); document.body.append(box);
  try {
    play(dot, [{ transform: "scale(0)", fill: "#ffc6d8" }, { transform: "scale(1)", fill: "#ffc6d8" }], 260, "cubic-bezier(.3,1.6,.5,1)", 200);
    await play(logo, [{ opacity: 0, transform: "translateY(18%)" }, { opacity: 1, transform: "none" }], 300);
    await play(logo, [0, -3.2, 3.2, -2.4, 2.4, 0].map(x => ({ transform: `translateX(${x}%)` })), 560, "ease-in-out", 120);
    await play(dot, [{ fill: "#ffc6d8" }, { fill: "#cdf263" }], 180);
    const d = dot.getBoundingClientRect(), far = Math.hypot(Math.max(d.x, innerWidth - d.x), Math.max(d.y, innerHeight - d.y));
    const wave = h("i", { style: `left:${d.x + d.width / 2}px;top:${d.y + d.height / 2}px` }); box.append(wave);
    await play(wave, [{ width: `${d.width}px`, height: `${d.width}px` }, { width: `${far * 2.3}px`, height: `${far * 2.3}px` }], 480, "cubic-bezier(.6,0,.3,1)");
    await play(hello, [{ opacity: 0, transform: "translateY(24px)" }, { opacity: 1, transform: "none" }], 240);
    await play(box, [{ transform: "none" }, { transform: "translateY(-100%)" }], 420, "cubic-bezier(.7,0,.2,1)", 420);
  } finally { removeEventListener("keydown", end); box.remove(); }
}
byId("ucet").onclick = async e => { if (account.jmeno) return; e.preventDefault(); if (await askLogin()) route(); };
// Po zavření okna vrací prohlížeč ohnisko na tlačítko. Kdo kliká myší, rámeček nepotřebuje.
let mouse = false; addEventListener("pointerdown", () => { mouse = true; }, true); addEventListener("keydown", e => { if (e.key === "Tab") mouse = false; }, true);
document.addEventListener("close", () => { if (mouse) setTimeout(() => { if (!document.querySelector("dialog[open]")) document.activeElement?.blur(); }); }, true);
const askKey = () => modal(byId("klic"), "klic-zavrit", () => post("klic", { klic: byId("klic-hodnota").value }));
const goMine = () => { location.replace("#/moje"); };
// Naysay na internetu je jen pro pozvané, bez přihlášení se ukáže tohle.
function closed() {
  const invite = () => h("button", { class: "btn", type: "button", onclick: () => useInvite() }, L`Mám pozvánku`);
  const ex = (nazev, z, body, proc) => ({ nazev, z, body, proc });
  return [intro(h("p", { class: "stitek" }, h("i", {}), L`Zatím jen pro pozvané`), L`Naysay ti dá druhý názor na akcii a pohlídá, co už máš.`,
      h("div", { class: "row" }, invite(), h("button", { class: "btn line", type: "button", onclick: async () => { if (await askLogin()) route(); } }, L`Přihlásit`)), h("p", { class: "zkus" }, L`Zapomenuté heslo? Napiš tomu, kdo tě pozval, pošle ti odkaz na nové.`)),
    h("div", { class: "wrap" }, stage([ex(L`Firma, o které všichni píšou`, NO, 31, L`Cena je vysoká a hodně skáče.`), ex(L`Dobrá firma, ale drahá`, WAIT, 55, L`Firma je zdravá, jen za ni teď zaplatíš moc.`), ex(L`Zdravá firma za rozumnou cenu`, GO, 74, L`Nejdřív si ale projdi, co mluví proti.`)], L`Příklad`)),
    sheet(proof(),
      h("section", {}, head(L`Jak začít`), story([
        [L`Založ si účet`, L`Stačí jméno, heslo a pozvánka. E-mail nechci.`, "go", () => h("div", { class: "list" }, h("span", { class: "cap" }, L`Kód pozvánky`), h("b", { class: "kod" }, "•••• •••• ••••"), h("span", { class: "btn" }, L`Založit účet`))],
        [L`Přidej, co máš`, L`Nákupy z XTB a Trading 212 přečtu sám. Nebo jen napiš firmu, o které přemýšlíš.`, "wait", () => h("div", { class: "list" }, h("span", { class: "cap" }, L`Příklad`), [["Coca-Cola", 12400], ["Pfizer", 8100], ["ČEZ", 21600]].map(([n, v]) => h("p", { class: "radek" }, h("strong", {}, n), h("span", {}, kc(v * STEP)))))],
        [L`Rozhoduj se s čísly`, L`U každé firmy uvidíš, co mluví pro, co proti a o kolik můžeš přijít.`, "no", () => h("div", { class: "list" }, h("span", { class: "cap" }, L`Příklad`), h("p", { class: "radek" }, h("strong", {}, L`Mluví pro`), h("span", {}, "3")), h("p", { class: "radek" }, h("strong", {}, L`Mluví proti`), h("span", {}, "5")), h("p", { class: "radek" }, h("strong", {}, L`Špatný rok`), h("span", {}, kc(-4000 * STEP))))]]))),
    h("section", { class: "wrap" }, h("div", { class: "konec" }, h("div", {}, h("h2", {}, L`Než koupíš, zeptej se.`), invite()), pic(face(96, 34, 1.5, 0, 0, { cls: "kouka" }))))];
}
// Vstup s kódem z odkazu. Kód se po použití z adresy smaže.
function codePage(title, text, code, label, button, run) {
  const input = h("input", { value: code || "", autocomplete: "off", maxlength: 200, required: true }), msg = h("p", { class: "chyba", role: "alert" }), btn = h("button", { class: "btn" }, button);
  return [hero(h("h1", {}, title), h("p", { class: "velke mute", style: "margin-top:1.25rem" }, text)), sheet(h("form", { class: "uzky", onsubmit: async e => { e.preventDefault(); btn.disabled = true; msg.textContent = ""; try { await run(input.value.trim()); } catch (x) { msg.textContent = x.message; } btn.disabled = false; } }, code ? null : field(label, null, input), ...(run.fields || []), msg, h("div", {}, btn)))];
}
const secret = (label, note, auto = "current-password") => { const i = h("input", { type: "password", maxlength: 200, required: true, autocomplete: auto }); return [i, field(label, note, i)]; };
async function saveFile(path, opt) {
  const r = await fetch("/api/" + path, { ...opt, headers: { "Content-Type": "application/json", "X-Naysay": "1", "X-Jazyk": LANG, "X-Mena": CUR } });
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || L`Stažení se nepovedlo.`);
  const a = h("a", { href: URL.createObjectURL(await r.blob()), download: /filename="(.+?)"/.exec(r.headers.get("Content-Disposition"))?.[1] || "naysay.json" }); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1e4);
}
// Heslo, vlastní data a smazání účtu.
function accountTools() {
  const [old, oldF] = secret(L`Současné heslo`), [fresh, freshF] = secret(L`Nové heslo`, L`Aspoň 8 znaků. Odhlásí tě to na ostatních zařízeních.`, "new-password"), [sure, sureF] = secret(L`Heslo pro potvrzení`), msg = h("p", { class: "chyba", role: "alert" }), msg2 = h("p", { class: "chyba", role: "alert" }), msg3 = h("p", { class: "chyba", role: "alert" });
  const send = (out, run) => async e => { e.preventDefault(); out.textContent = ""; try { await run(); } catch (x) { out.textContent = x.message; } };
  return h("section", {}, head(L`Heslo a data`), h("details", { class: "nastaveni" }, h("summary", {}, L`Změnit heslo`), h("form", { class: "uzky", onsubmit: send(msg, async () => { await post("ucet/heslo", { heslo: old.value, nove: fresh.value }); old.value = fresh.value = ""; msg.textContent = L`Heslo je změněné.`; }) }, oldF, freshF, msg, h("div", {}, h("button", { class: "btn" }, L`Změnit heslo`)))),
    h("details", { class: "nastaveni" }, h("summary", {}, L`Stáhnout moje data`), h("p", {}, L`Soubor se vším, co je u tvého účtu uložené: nákupy, důvody, rešerše.`), h("button", { class: "btn line", onclick: send(msg3, () => saveFile("ucet/data")) }, L`Stáhnout`), msg3),
    account.spravce ? null : h("details", { class: "nastaveni" }, h("summary", {}, L`Smazat účet`), h("form", { class: "uzky", onsubmit: send(msg2, async () => { if (!confirm(L`Opravdu smazat účet i se všemi akciemi a rešeršemi? Vrátit to nejde.`)) return; await post("ucet/smazat", { heslo: sure.value }); await loadAccount(); location.hash = "#/"; route(); }) }, h("p", {}, L`Smaže účet i všechno, co k němu patří. Vrátit to nejde.`), sureF, msg2, h("div", {}, h("button", { class: "btn" }, L`Smazat účet`)))));
}
// Pozvánky a účty, vidí jen správce.
async function ownerTools() {
  const box = h("section", {}), link = h("div", { "aria-live": "polite" }), [pw, pwF] = secret(L`Tvoje heslo`), backupMsg = h("p", { class: "chyba", role: "alert" });
  const show = (text, kind, code) => { const url = `${location.origin}/#/${kind}/${code}`, copy = h("button", { class: "btn", type: "button", onclick: async () => { try { await navigator.clipboard.writeText(url); copy.textContent = L`Zkopírováno`; } catch { copy.textContent = L`Označ a zkopíruj ručně`; } } }, L`Zkopírovat odkaz`); put(link, h("div", { class: "odkaz-box" }, h("p", {}, text), h("code", {}, url), h("div", {}, copy))); };
  const draw = async () => {
    const d = await api("sprava"), who = h("input", { maxlength: 60, placeholder: L`Třeba Petr` });
    const act = f => async e => { e.preventDefault(); try { await f(); } catch (x) { put(link, h("p", { class: "chyba" }, x.message)); } };
    put(box, head(L`Pozvaní lidé`, L`Každý odkaz platí pro jednoho člověka a 14 dní.`), h("form", { class: "uzky", onsubmit: act(async () => { const name = who.value.trim(), r = await post("sprava/pozvanka", { pro: name }); await draw(); show(L`Pošli tenhle odkaz${name ? L` (pro: ${name})` : ""}. Znovu už ho neukážu.`, "pozvanka", r.kod); }) }, field(L`Pro koho`, L`Jen pro tvůj přehled.`, who), h("div", {}, h("button", { class: "btn" }, L`Vytvořit pozvánku`))), link,
      h("ul", { class: "lide" }, d.ucty.map(u => h("li", {}, h("strong", {}, u.jmeno), h("span", { class: "mute" }, u.spravce ? L`správce` : u.od ? L`od ${den(u.od.slice(0, 10))}` : ""), u.spravce ? null : h("span", {}, h("button", { class: "odkaz", onclick: act(async () => { const r = await post("sprava/obnova/" + u.id); show(L`Odkaz na nové heslo pro: ${u.jmeno}. Platí dva dny a jen jednou. Pošli ho jen tomu, komu účet patří.`, "obnova", r.kod); }) }, L`Nové heslo`), " ", h("button", { class: "odkaz", onclick: act(async () => { if (confirm(L`Smazat účet ${u.jmeno} i se všemi daty?`)) { await api("sprava/ucet/" + u.id, { method: "DELETE" }); await draw(); } }) }, L`Smazat`)))),
        d.pozvanky.map(p => h("li", {}, h("span", {}, p.pro || L`Pozvánka`), h("span", { class: "mute" }, L`čeká, platí do ` + den(p.do.slice(0, 10))), h("button", { class: "odkaz", onclick: act(async () => { await api("sprava/pozvanka/" + p.id, { method: "DELETE" }); await draw(); }) }, L`Zrušit`)))),
      h("details", { class: "nastaveni" }, h("summary", {}, L`Stáhnout zálohu`), h("form", { class: "uzky", onsubmit: act(async () => { backupMsg.textContent = ""; try { await saveFile("sprava/zaloha", { method: "POST", body: JSON.stringify({ heslo: pw.value }) }); } catch (x) { backupMsg.textContent = x.message; } }) }, h("p", {}, L`Bezplatná databáze zálohy skoro nedrží, tak si ji jednou za čas stáhni. Obsahuje nákupy všech lidí, proto ji nikomu neposílej.`), pwF, backupMsg, h("div", {}, h("button", { class: "btn line" }, L`Stáhnout zálohu`)))));
  };
  await draw(); return box;
}
// Provede akci; když chybí přihlášení nebo Claude, zeptá se a zkusí to znovu.
async function withAccount(run) {
  for (;;) {
    try { return await run(); }
    catch (e) { if (e.status === 401 ? !await askLogin() : e.status === 402 ? !await askKey() : true) throw e; }
  }
}
const newsView = d => h("section", {}, h("div", { class: "nad" }, h("h2", {}, L`Poslední zprávy`)), d.chyba ? h("p", { class: "mute" }, d.chyba) : !d.zpravy.length ? h("p", { class: "mute" }, L`Za posledních 30 dní jsem nic nenašel.`)
  : karton(d.zpravy.map(n => h("div", { class: "zprava" }, h("a", { href: safe(n.url), target: "_blank", rel: "noopener noreferrer" }, n.titulek), h("span", { class: "cap" }, [n.zdroj, den(n.datum)].filter(Boolean).join(" · "))))));

// Hledání firmy s našeptávačem. Jde ovládat myší i šipkami.
// Sledované firmy i s dnešními čísly drží stránka v paměti, aby napovídala hned od prvního písmene.
let firmsMemory = null, mineMemory = null;
function tracked() {
  if (account.server && !account.jmeno) return Promise.resolve([]);
  if (!firmsMemory || Date.now() - firmsMemory.at > 6e5) { const m = firmsMemory = { at: Date.now(), list: api("firmy").then(d => { fixHorizon(d.horizonty); return d.firmy; }).catch(() => { if (firmsMemory === m) firmsMemory = null; return []; }) }; }
  return firmsMemory.list;
}
function mine() {
  if (!account.jmeno) return Promise.resolve([]);
  return mineMemory ||= api("moje").then(d => [...new Map(d.zaznamy.filter(z => z.typ !== "prodano").map(z => [z.ticker, { ticker: z.ticker, nazev: z.nazev }])).values()]).catch(() => { mineMemory = null; return []; });
}
const RECENT = "naposledy", recent = () => { try { return JSON.parse(localStorage.getItem(RECENT)) || []; } catch { return []; } };
const remember = f => localStorage.setItem(RECENT, JSON.stringify([{ ticker: f.ticker, nazev: f.nazev }, ...recent().filter(x => x.ticker !== f.ticker)].slice(0, 6)));
const fold = t => t.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
// Menší číslo je lepší shoda, null žádná.
function match(f, q) {
  const name = fold(f.nazev), code = f.ticker.toLowerCase();
  if (code === q || name === q) return 0; if (name.startsWith(q)) return 1; if (code.startsWith(q) || name.split(/[\s.-]+/).some(w => w.startsWith(q))) return 2;
  return q.length > 2 && name.includes(q) ? 3 : q.length > 2 && f.tema_nazev && fold(f.tema_nazev).split(/\s+/).some(w => w.startsWith(q)) ? 4 : null;
}
function marked(name, q) {
  const at = q ? fold(name).indexOf(q) : -1; if (at < 0 || fold(name).length !== name.length) return name;
  return [name.slice(0, at), h("mark", {}, name.slice(at, at + q.length)), name.slice(at + q.length)];
}
const price = (v, unit) => nf(v, v < 1000 ? 2 : 0) + (unit ? " " + unit : "");
// Pohyb ceny: limetková nahoru, růžová dolů, vždycky i se znaménkem.
const moveText = z => (z > 0.0005 ? "+" : z < -0.0005 ? "−" : "") + nf(Math.abs(z) * 100, 1) + about.procento;
const move = (z, cls = "") => z == null ? null : h("span", { class: `pohyb ${z > 0.0005 ? "go" : z < -0.0005 ? "no" : ""} ${cls}` }, moveText(z));
const dayName = d => d === isoDay() ? L`dnes` : den(d);
const faceOf = z => s("svg", { viewBox: "0 0 100 100", class: "tvarik", "aria-hidden": "true" }, (MOOD[z] || MOOD[NONE])());
let searches = 0;
function finder(placeholder, choose, { skip } = {}) {
  const id = "naseptavac" + ++searches, list = h("ul", { class: "navrhy", id, role: "listbox", hidden: true });
  const inp = h("input", { placeholder, "aria-label": L`Název nebo zkratka firmy`, role: "combobox", "aria-expanded": "false", "aria-controls": id, "aria-autocomplete": "list", autocomplete: "off", autocapitalize: "off", spellcheck: "false", enterkeyhint: "search", maxlength: 60 });
  let timer, ask = 0, items = [], at = -1;
  const close = () => { list.hidden = true; items = []; at = -1; inp.setAttribute("aria-expanded", "false"); inp.removeAttribute("aria-activedescendant"); };
  const open = f => { ask++; clearTimeout(timer); inp.value = ""; close(); inp.blur(); if (choose) return choose(f.ticker, f); opened = f; location.hash = "#/firma/" + encodeURIComponent(f.ticker); };
  const numbers = f => f.cena == null ? null : [h("span", {}, price(f.cena, f.mena)), move(f.zmena_1d)];
  function render(groups, q, note) {
    const had = items[at]?.ticker; items = groups.flatMap(g => g[1]); at = had ? items.findIndex(f => f.ticker === had) : -1; let n = 0;
    list.replaceChildren(...groups.filter(g => g[1].length).flatMap(([title, l]) => [title ? h("li", { class: "nadpis", role: "presentation" }, title) : null, ...l.map(f => { const i = n++; return h("li", { role: "option", id: `${id}-${i}`, "aria-selected": String(i === at), onpointerdown: e => e.preventDefault(), onclick: () => open(f), onpointermove: () => at !== i && point(i) },
      faceOf(f.zavery?.[horizon]?.zaver), h("span", { class: "kdo" }, h("strong", {}, marked(f.nazev, q)), h("span", { class: "cap" }, [f.ticker, f.zavery ? N(f.zavery[horizon]?.zaver) : f.burza].filter(Boolean).join(" · "))), h("span", { class: "kolik" }, numbers(f))); })]).filter(Boolean), ...(note ? [h("li", { class: "mute", role: "presentation" }, note)] : []));
    list.hidden = !list.children.length; list.scrollTop = 0; inp.setAttribute("aria-expanded", String(items.length > 0)); if (at < 0) inp.removeAttribute("aria-activedescendant");
  }
  function point(i) { at = i; list.querySelectorAll("[role=option]").forEach((li, n) => { li.setAttribute("aria-selected", String(n === i)); }); inp.setAttribute("aria-activedescendant", `${id}-${i}`); }
  // Ceny k firmám, které nejsou mezi sledovanými, dorazí o chvilku později.
  async function fill(list, again, me) {
    const need = list.filter(f => f.cena == null).map(f => f.ticker).slice(0, 8); if (!need.length || account.server && !account.jmeno) return;
    const got = await api("kurzy?t=" + need.map(encodeURIComponent).join(",")).catch(() => ({})); if (me !== ask) return;
    for (const f of list) Object.assign(f, got[f.ticker] || {}); again();
  }
  // Ještě nic nenapsal: jeho firmy, naposledy otevřené a kdo dnes obstál.
  async function welcome() {
    const me = ++ask, [all, own] = await Promise.all([tracked(), mine()]); if (me !== ask || document.activeElement !== inp) return;
    const known = new Map(all.map(f => [f.ticker, f])), seen = new Set([skip]), take = (l, n) => l.filter(f => !seen.has(f.ticker) && seen.add(f.ticker)).slice(0, n).map(f => known.get(f.ticker) || { ...f });
    const groups = [[L`Naposledy otevřené`, take(recent(), 3)], [L`Tvoje firmy`, take(own, 3)], [L`Dnes nejlépe hodnocené`, take([...all].sort((a, b) => (b.zavery[horizon].body || 0) - (a.zavery[horizon].body || 0)), 3)]], again = () => render(groups, "");
    again(); fill(groups.flatMap(g => g[1]), again, me);
  }
  async function load() {
    const me = ++ask, raw = inp.value.trim(), q = fold(raw);
    if (!q) { welcome(); return []; }
    const all = await tracked(); if (me !== ask) return [];
    const local = all.filter(f => f.ticker !== skip).map(f => [match(f, q), f]).filter(x => x[0] != null).sort((a, b) => a[0] - b[0] || a[1].nazev.localeCompare(b[1].nazev)).slice(0, 6), near = local.map(x => x[1]);
    if (q.length < 2) { render([["", near]], q, near.length ? null : L`Piš dál, hledám po celém světě.`); return near; }
    render([["", near]], q, L`Hledám po celém světě…`);
    await new Promise(r => { timer = setTimeout(r, 180); }); if (me !== ask) return [];
    try {
      const res = await api("hledat?q=" + encodeURIComponent(raw)); if (me !== ask) return [];
      const have = new Set([skip, ...near.map(f => f.ticker)]), rest = res.firmy.filter(f => !have.has(f.ticker)), known = new Map(all.map(f => [f.ticker, f])), strong = local.filter(x => x[0] < 4).map(x => x[1]), weak = local.filter(x => x[0] === 4).map(x => x[1]);
      const got = [...strong, ...(strong.length ? [] : weak.slice(0, 4)), ...rest.map(f => known.get(f.ticker) || f), ...weak].filter((f, i, all) => all.findIndex(x => x.ticker === f.ticker) === i).slice(0, 8);
      const again = () => render([["", got]], q, got.length ? null : res.fond ? L`Tohle je fond. Fondy nehodnotím, široký světový fond beru jako laťku, kterou má každá firma překonat.` : L`Takovou firmu jsem na burze nenašel. Zkus zkratku, třeba CEZ.`);
      again(); fill(got, again, me); return got;
    } catch (e) { if (me === ask) render([["", near]], q, e.message); return near; }
  }
  inp.addEventListener("input", () => { clearTimeout(timer); at = -1; load(); });
  inp.addEventListener("focus", () => { if (list.hidden) load(); });
  inp.addEventListener("click", () => { if (list.hidden) load(); });
  inp.addEventListener("blur", () => { ask++; clearTimeout(timer); close(); });
  inp.addEventListener("keydown", e => {
    if (e.key === "Escape") { if (!list.hidden) { e.preventDefault(); e.stopPropagation(); } ask++; clearTimeout(timer); close(); return; }
    if (!["ArrowDown", "ArrowUp"].includes(e.key)) return;
    e.preventDefault(); if (list.hidden) { load(); return; } if (!items.length) return;
    point((at + (e.key === "ArrowDown" ? 1 : items.length - (at < 0 ? 0 : 1))) % items.length); document.getElementById(`${id}-${at}`).scrollIntoView({ block: "nearest" });
  });
  return h("form", { class: "hledat", role: "search", onsubmit: async e => {
    e.preventDefault(); clearTimeout(timer);
    const q = fold(inp.value.trim()), sure = items[at] || (q ? items.find(f => match(f, q) < 3) : null), pick = sure || (q ? (await load())[0] : null);
    if (pick) open(pick); else inp.focus();
  } }, inp, h("button", { class: "btn" }, choose ? L`Vybrat` : L`Zeptat se`), list);
}
// Lomítko skočí do hledání, jako na jiných webech.
document.addEventListener("keydown", e => {
  if (e.key !== "/" || e.ctrlKey || e.metaKey || e.altKey || e.target.closest?.("input,textarea,select") || document.querySelector("dialog[open]")) return;
  const el = [...document.querySelectorAll(".hledat input")].find(x => x.offsetParent && getComputedStyle(x).visibility !== "hidden"); if (el) { e.preventDefault(); el.focus(); }
});

// --- číselník: každý bod je skutečná firma, úhel je její hodnocení 0 až 100 --------
function dial(label) {
  const C = 300, B = 300, box = h("figure", { class: "ciselnik" }), svg = s("svg", { viewBox: "4 -10 592 378", role: "img", "aria-label": label });
  const at = (v, r) => { const a = Math.PI * (1 - v / 100); return [C + r * Math.cos(a), B - r * Math.sin(a)]; };
  // Vějíř: 32 paprsků po třech bodech hodnocení, každá firma obsadí nejbližší volné místo na svém paprsku.
  const RAYS = 32, spot = (i, k) => at((i + .5) * 100 / RAYS, 150 + k * 19), big = k => 5.2 + k * .42, fan = s("g", { class: "pole-bodu" });
  for (let i = 0; i < RAYS; i++) for (let k = 0; k < 7; k++) { const [x, y] = spot(i, k); fan.append(s("circle", { cx: x, cy: y, r: big(k) })); }
  const dots = s("g", {}), needle = s("path", { class: "ruc", d: `M${C - 9} ${B}L${C} ${B - 128}L${C + 9} ${B}A9 9 0 0 1 ${C - 9} ${B}Z`, style: `transform-origin:${C}px ${B}px;transform:rotate(-90deg)` });
  const name = s("text", { x: C, y: B + 40, "text-anchor": "middle", class: "jm" }), sub = s("text", { x: C, y: B + 64, "text-anchor": "middle" });
  for (const [v, t] of [[21, L`ne`], [51, L`počkat`], [80, L`ano`]]) { const [x, y] = at(v, 290); svg.append(s("text", { x, y, "text-anchor": v < 40 ? "end" : v > 60 ? "start" : "middle", class: "kde" }, t[0].toUpperCase() + t.slice(1))); }
  svg.append(fan, dots, needle, name, sub); box.append(svg);
  const point = (v, a, b) => { needle.style.transform = `rotate(${(v ?? 0) * 1.8 - 90}deg)`; name.textContent = a; sub.textContent = b; };
  function draw(list, h0, own) {
    const z = f => f.zavery[h0], rest = () => own && point(z(own).body, z(own).body == null ? L`Nevím` : L`${nf(z(own).body)} ze 100`, own.nazev), put = [];
    dots.replaceChildren(...list.filter(f => z(f).body != null && f.ticker !== own?.ticker).sort((a, b) => a.ticker < b.ticker ? -1 : 1).map(f => {
      const i = Math.min(RAYS - 1, Math.floor(z(f).body / 100 * RAYS)), k = put[i] = (put[i] ?? -1) + 1, [x, y] = spot(i, k), c = s("circle", { cx: x, cy: y, r: big(k), class: "f " + CLS[z(f).zaver] });
      c.addEventListener("pointerenter", () => { box.dataset.dotek = 1; point(z(f).body, f.nazev, N(z(f).zaver)); }); c.addEventListener("pointerleave", () => rest());
      c.addEventListener("click", () => { location.hash = "#/firma/" + f.ticker; });
      return c;
    }));
    rest();
  }
  return { box, draw, point };
}

const SHORT = [L`Na měsíc`, L`Na půl roku`, L`Na rok a déle`];
let horizon = localStorage.getItem("horizont");
const fixHorizon = list => { if (!list.includes(horizon)) horizon = list[2]; };
function horizons(list, cb) {
  fixHorizon(list);
  const seg = h("div", { class: "seg", role: "group", "aria-label": L`Na jak dlouho chceš investovat` }, list.map((x, i) => h("button", { "aria-pressed": String(x === horizon), onclick: e => {
    horizon = x; localStorage.setItem("horizont", x); [...seg.children].forEach(b => b.setAttribute("aria-pressed", String(b === e.target))); cb(); } }, SHORT[i])));
  return seg;
}
// Hodnocení na stupnici 0 až 100, stejná čísla jako na číselníku.
const scale = z => z.body == null ? h("span", { class: "stupen" }, "–") : h("span", { class: "stupen " + CLS[z.zaver], title: L`${nf(z.body)} ze 100` }, nf(z.body), h("i", { "aria-hidden": "true" }, h("b", { style: `width:${z.body}%` })));
const firmHead = () => h("div", { class: "firma zahlavi", "aria-hidden": "true" }, h("span", {}, L`Firma`), h("span", {}, L`Hodnocení`), h("span", { class: "proc" }, L`Proč`), h("span", { class: "n den" }, L`Cena`), h("span", { class: "n" }, L`Za 3 měsíce`));
const firmRow = (f, inTheme) => h("a", { class: "firma", onclick: () => { opened = f; }, href: `#/firma/${f.ticker}${f.tema ? "/" + f.tema : ""}` }, h("span", {}, h("strong", {}, f.nazev), h("span", { class: "cap" }, inTheme ? f.vazba : f.tema_nazev)),
  scale(f.zavery[horizon]), h("span", { class: "proc" }, f.zavery[horizon].proc), h("span", { class: "n den" }, f.cena == null ? "–" : price(f.cena, f.mena), h("span", { class: "cap" }, move(f.zmena_1d))), h("span", { class: "n" }, pct(f.zmena_3m), h("span", { class: "cap jen-mob" }, L`za 3 měsíce`)));
const sorted = (list, v) => list.filter(f => f.zavery[horizon].zaver === v).sort((a, b) => (b.zavery[horizon].body || 0) - (a.zavery[horizon].body || 0));
const firmView = { tema: "", podle: "" }; // filtr na stránce Firmy vydrží, i když se člověk vrátí z rozboru
function firmGroups(list, inTheme, all) {
  return [GO, WAIT, NO, NONE].map((v, i) => {
    const g = sorted(list, v), n = inTheme || all ? 60 : i ? 5 : 20;
    if (!g.length) return i ? null : h("div", { class: "skupina" }, h("h3", {}, h("b", { class: "go" }, N(GO)), h("span", {}, "0")), h("p", { class: "mute" }, L`Na tuhle dobu dnes neobstála žádná. I to je odpověď.`));
    return h("div", { class: "skupina karton " + (CLS[v] || "") }, h("h3", {}, h("b", { class: CLS[v] }, N(v)), h("span", {}, String(g.length))), i && !inTheme && !all ? null : firmHead(), g.slice(0, n).map(f => firmRow(f, inTheme)),
      g.length > n ? h("button", { class: "btn line", onclick: e => e.target.replaceWith(...g.slice(n).map(f => firmRow(f, inTheme))) }, L`Zobrazit dalších ${g.length - n}`) : null);
  });
}
const hero = (...k) => h("section", { class: "hero" }, h("div", { class: "wrap" }, k));
const sheet = (...k) => h("div", { class: "sheet" }, h("div", { class: "wrap" }, k));
// Rozhovor: otázka a barevná odpověď.
const ask = q => h("p", { class: "ty" }, q), answer = (z, why, ...more) => h("div", { class: "bub " + (CLS[z] || "") }, h("strong", { class: "v" }, N(z) + "."), h("p", {}, why), more);
// Ilustrace: postavička je bublina z loga, má jen oči. Barva plochy znamená totéž co závěr.
const BUBBLE = "M0 100V34A34 34 0 0 1 34 0H66A34 34 0 0 1 100 34V66A34 34 0 0 1 66 100Z";
const pic = (...k) => s("svg", { viewBox: "0 0 300 210", "aria-hidden": "true" }, ...k);
const line = (d, c = "#111311", w = 5, more = {}) => s("path", { d, fill: "none", stroke: c, "stroke-width": w, "stroke-linecap": "round", "stroke-linejoin": "round", ...more });
const at = (x, y, k, ...kids) => s("g", { transform: `translate(${x} ${y}) scale(${k})` }, ...kids);
// lx, ly: kam se dívá; lid: přivřená víčka; mouth: rovná pusa
const face = (x, y, k, lx, ly, { body = "#111311", eye = "#fff", lid, mouth, cls = "" } = {}) => at(x, y, k, s("g", { class: "tvar " + cls }, s("path", { d: BUBBLE, fill: body }),
  [33, 67].map(cx => [s("circle", { cx, cy: 44, r: 13, fill: eye }), s("circle", { class: "zornice", cx: cx + lx, cy: 44 + ly, r: 6, fill: body }), s("path", { class: "vicko", d: lid ? `M${cx - 14} 30h28v13h-28z` : `M${cx - 14} 30h28v28h-28z`, fill: body, ...(lid ? {} : { opacity: 0 }) })]).flat().reduce((g, e) => (g.append(e), g), s("g", {})), s("g", { class: "zavrene", opacity: 0 }, line("M22 44Q33 53 44 44M56 44Q67 53 78 44", eye, 5)), mouth ? line("M38 73H62", eye, 5) : ""));
const ART = [
  // dav křičí, že to roste, bublina zůstává v klidu
  () => pic(...[[14, 22, .62, 0], [104, 4, .5, 1], [196, 14, .66, 2], [8, 112, .52, 3], [236, 108, .5, 4]].map(([x, y, k, i]) => at(x, y, k, s("g", { class: "krik k" + i }, s("path", { d: BUBBLE, fill: "#fff" }), line("M24 70L44 48L56 58L78 32M60 31H79V50", "#111311", 8)))), face(94, 82, 1.16, 0, 5, { lid: true, mouth: true })),
  // z deseti mincí jich šest zůstane a čtyři spadnou
  () => pic(...[0, 1, 2, 3, 4, 5].map(i => s("rect", { x: 34, y: 178 - i * 20, width: 92, height: 17, rx: 8.5, fill: "#fff" })), ...[[48, 48, -14], [112, 22, 24], [142, 78, 58], [136, 150, 98]].map(([x, y, a], i) => s("g", { transform: `rotate(${a} ${x + 46} ${y + 8})` }, s("rect", { class: "mince k" + i, x, y, width: 92, height: 17, rx: 8.5, fill: "#ff9dbb" }))), face(222, 124, .72, -5, 3, { body: "#cdf263", eye: "#fff" })),
  // cena propadla hranicí, bublina na to ukáže
  () => pic(line("M14 118H286", "#111311", 3, { "stroke-dasharray": "2 10" }), line("M14 62L52 38L88 70L122 46L164 104L190 92L226 158", "#111311", 7, { class: "cara", pathLength: 1 }), s("circle", { class: "bod", cx: 226, cy: 158, r: 11, fill: "#fff", stroke: "#111311", "stroke-width": 6 }), face(24, 128, .78, 6, 1), at(212, 34, .72, s("g", { class: "krik k1" }, s("path", { d: BUBBLE, fill: "#fff", transform: "matrix(-1 0 0 1 100 0)" }), line("M50 26V56", "#111311", 12), s("circle", { cx: 50, cy: 76, r: 7, fill: "#111311" })))),
  // vysvědčení: dvakrát vyšlo, jednou ne
  () => pic(s("rect", { x: 22, y: 12, width: 168, height: 186, rx: 22, fill: "#fff" }), ...[0, 1, 2].map(i => s("g", { transform: `translate(42 ${36 + i * 50})` }, s("rect", { width: 38, height: 38, rx: 12, fill: i === 1 ? "#ffc6d8" : "#cdf263" }), line(i === 1 ? "M13 13L25 25M25 13L13 25" : "M11 20L17 26L28 13", "#111311", 5, { class: "fajfka k" + i, pathLength: 1 }), s("rect", { x: 52, y: 9, width: [70, 54, 62][i], height: 8, rx: 4, fill: "#111311" }), s("rect", { x: 52, y: 24, width: [44, 60, 36][i], height: 6, rx: 3, fill: "#d7d9d2" }))), face(182, 92, 1.04, -6, -1)),
];
// Úvodní nadpis: mezi slova se vloží graf a postavička, aby bylo vidět, o čem to je.
function intro(top, text, ...more) {
  const words = L`Než koupíš, zeptej se.`.split(" "), mid = Math.ceil(words.length / 2);
  const chart = h("span", { class: "cip krivka", "aria-hidden": "true" }, s("svg", { viewBox: "0 0 120 64" }, line("M10 44L32 30L50 40L74 16L88 28L110 12", "#111311", 7, { class: "cara", pathLength: 1 })));
  const me = h("span", { class: "cip ja", "aria-hidden": "true" }, s("svg", { viewBox: "0 0 100 100" }, face(0, 0, 1, 4, 0, { cls: "kouka", body: "currentColor", eye: "#111311" })));
  const title = h("h1", {}); words.forEach((w, i) => { title.append(h("span", { class: "slovo", style: `--i:${i}` }, w), i === mid - 1 ? chart : "", i < words.length - 1 ? " " : ""); }); title.lastChild.after("\u00a0", me);
  return h("section", { class: "hero vitej" }, h("div", { class: "wrap" }, top, title, h("p", { class: "velke" }, text), more));
}
// Výraz postavičky podle závěru
const mood = (body, lx, ly, more) => () => face(0, 0, 1, lx, ly, { body, eye: "#111311", ...more });
const MOOD = { [GO]: mood("#cdf263", 5, -3), [WAIT]: mood("#b5c8ff", -6, 2), [NO]: mood("#ffb3ca", 0, 5, { lid: true, mouth: true }), [NONE]: mood("#e3e4df", 0, 0) };
// Okno aplikace: vlevo otázky, vpravo odpověď. Samo se střídá, dokud na něj člověk nesáhne.
function stage(items, label) {
  const out = h("div", { class: "odp", "aria-live": "off" }), box = h("div", { class: "scena" }); let now = -1, timer;
  const tabs = items.map((f, i) => h("button", { type: "button", onclick: () => { stop(); show(i); } }, s("svg", { viewBox: "0 0 100 100", "aria-hidden": "true" }, MOOD[f.z]()), h("strong", {}, f.nazev)));
  const show = i => {
    now = i; const f = items[i]; box.className = "scena " + CLS[f.z]; tabs.forEach((b, n) => b.setAttribute("aria-pressed", String(n === i)));
    put(out, h("p", { class: "ty" }, L`Mám to koupit?`), h("div", { class: "bub velka " + CLS[f.z] }, h("strong", { class: "v" }, N(f.z) + "."), h("p", { class: "velke" }, f.proc),
      f.body == null ? null : h("div", { class: "miera" }, h("i", {}, h("b", { style: `left:${f.body}%` })), h("div", {}, h("span", {}, L`ne`), h("strong", {}, L`${nf(f.body)} ze 100`), h("span", {}, L`ano`)))), f.ticker ? h("p", {}, h("a", { class: "btn", href: "#/firma/" + f.ticker }, L`Celý rozbor`)) : null);
  };
  const stop = () => { clearInterval(timer); out.setAttribute("aria-live", "polite"); };
  box.append(h("div", { class: "okno-app" }, h("div", { class: "otazky", role: "group", "aria-label": L`Firmy` }, h("p", { class: "cap" }, label), tabs), out)); show(0);
  if (!calm) timer = setInterval(() => { if (!box.isConnected) return now && clearInterval(timer); if (!document.hidden && !box.matches(":hover,:focus-within")) show((now + 1) % items.length); }, 4200); else stop();
  return box;
}
// Záložky: dlouhá stránka po částech. Vybraná zůstane i po překreslení stránky.
const lastTab = {};
function tabs(key, list) {
  list = list.filter(t => t && t[1].flat(3).some(Boolean)); if (list.length < 2) return list.flatMap(t => t[1]);
  const views = list.map(([, k], i) => h("div", { class: "panel", role: "tabpanel", id: `panel-${key}-${i}`, "aria-labelledby": `zal-${key}-${i}` }, k.flat(3).filter(Boolean)));
  const show = (i, focus) => { lastTab[key] = i; views.forEach((v, n) => { v.hidden = n !== i; }); const load = list[i][2]; if (load) { list[i][2] = null; load(); } btns.forEach((b, n) => { b.setAttribute("aria-selected", String(n === i)); b.tabIndex = n === i ? 0 : -1; }); if (focus) btns[i].focus(); };
  const btns = list.map(([t], i) => h("button", { type: "button", role: "tab", id: `zal-${key}-${i}`, "aria-controls": `panel-${key}-${i}`, onclick: () => show(i), onkeydown: e => { const k = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (k) { e.preventDefault(); show((i + k + list.length) % list.length, true); } } }, t));
  show(Math.min(lastTab[key] || 0, list.length - 1)); return [h("div", { class: "zalozky" }, h("div", { class: "seg", role: "tablist" }, btns)), views];
}
const karton = (...k) => h("div", { class: "karton" }, k);
// Kroky vlevo, obrázek k vybranému kroku vpravo.
function story(list) {
  const view = h("div", {}), rows = list.map(([t, p], i) => h("li", {}, h("button", { type: "button", onclick: () => show(i) }, t), h("div", { class: "vic" }, h("p", {}, p))));
  const show = i => { rows.forEach((r, n) => { r.className = n === i ? "ted" : ""; r.firstChild.setAttribute("aria-expanded", String(n === i)); }); view.className = "pribeh-obr " + list[i][2]; put(view, list[i][3]()); };
  show(0); return h("div", { class: "pribeh" }, h("ol", {}, rows), view);
}
const closeX = shut => h("button", { class: "krizek", type: "button", "aria-label": L`Zavřít`, onclick: shut }, s("svg", { viewBox: "0 0 24 24", "aria-hidden": "true" }, line("M6 6L18 18M18 6L6 18", "currentColor", 2.4)));
// Čtyři karty „proč Naysay“, každá otevře okno s příkladem. live doplní dnešní čísla.
function proof(live) {
  const example = () => h("p", { class: "cap mute" }, L`Příklad`), ok = yes => h("b", { class: yes ? "go" : "no" }, yes ? L`Vyšlo` : L`Nevyšlo`);
  const cards = [
    ["no", L`Řekne i ne.`, L`I o firmě, kterou všichni chválí.`, L`Drahá nebo rozkolísaná firma neprojde, i když o ní všichni píšou.`, () => live?.no
      ? [ask(L`${live.no.f.nazev} ${live.no.when}?`), answer(live.no.z.zaver, live.no.z.proc, h("a", { href: "#/firma/" + live.no.f.ticker }, L`Celý rozbor`))]
      : [example(), h("ul", { class: "radky" }, [[L`Zdraví firmy`, L`silné`, 1], [L`Ocenění`, L`drahé`], [L`Stabilita ceny`, L`nízká`]].map(([a, b, yes]) => h("li", {}, h("span", {}, a), h("b", { class: yes ? "go" : "no" }, b)))), answer(NO, L`Cena je vysoká a hodně skáče.`)]],
    ["tma", L`Ukáže ztrátu v penězích.`, L`Dřív než mluví o výdělku.`, L`Zkus posunout, kolik chceš vložit.`, () => {
      const l = live?.loss || { name: L`Jedna firma`, own: .4, fund: .16 }, max = 100000 * STEP, sum = h("output", { class: "castka" }), out = h("div", { class: "ztraty" });
      const range = h("input", { type: "range", min: max / 100, max, step: max / 100, value: max / 2, "aria-label": L`Kolik chceš vložit`, oninput: () => draw() });
      const draw = () => { const v = +range.value; sum.textContent = kc(v); put(out, [[l.name, l.own, ""], [L`Světový fond`, l.fund, "fond"]].map(([t, k, c]) => h("div", { class: "pruh " + c }, h("span", {}, t), h("strong", {}, kc(-v * k)), h("b", { style: `width:${v * k / max / Math.max(l.own, l.fund) * 100}%` })))); };
      draw(); return [h("div", { class: "vklad" }, h("span", {}, L`Vložíš`), sum, range), h("p", { class: "cap mute" }, L`Ve špatném roce přijdeš asi o`), out, h("p", { class: "cap mute" }, live?.loss ? L`Tak špatný je zhruba jeden rok z deseti. Může přijít i horší.` : L`Příklad: firma spadne o 40 %, fond o 16 %.`)];
    }],
    ["wait", L`Hlídá, co už máš.`, L`A připomene ti tvoji hranici.`, L`Napíšeš, proč kupuješ a kdy si to rozmyslíš. Když ta chvíle přijde, připomene ti to.`, () => [example(), ask(L`Kupuju, protože firma roste. Když spadne o 25 %, rozmyslím si to.`), h("p", { class: "cap mute pozdeji" }, L`O osm měsíců později`),
      h("div", { class: "bub wait" }, h("strong", { class: "v" }, L`Je 27 % pod nákupem.`), h("p", {}, L`Tvoje hranice byla 25 %. Platí ještě tvůj důvod ke koupi?`)), live ? h("p", {}, h("a", { href: "#/moje" }, L`Přidat svoje akcie`)) : null]],
    ["go", L`Počítá vlastní chyby.`, L`A nic nemaže.`, L`Každý závěr se uloží a už se nemění. Po měsíci, půl roce a roce ho porovnám se světovým trhem.`, () => [example(), h("ul", { class: "radky vysledky" }, [[GO, 18, 1], [NO, -12, 1], [GO, 2, 0]].map(([z, v, yes]) => h("li", {}, h("span", {}, h("strong", {}, N(z)), h("small", {}, L`firma ${pct(v / 100)}, trh ${pct(.09)}`)), ok(yes)))),
      live?.score?.od ? h("p", {}, L`Zatím mám ${nf(live.score.zaveru)} uložených závěrů od ${den(live.score.od)}.`, " ", h("a", { href: "#/skore" }, L`Jak se mi daří`)) : null]],
  ];
  const open = i => {
    const art = h("div", {}), title = h("h2", { id: "okno-nadpis" }), lead = h("p", { class: "mute" }), body = h("div", { class: "okno-telo" }), slide = h("div", { class: "okno-list", "aria-live": "polite" }, title, lead, body);
    const dots = cards.map((k, j) => h("button", { type: "button", "aria-label": k[1], onclick: () => draw(j) })), arrow = (label, path, step, c) => h("button", { type: "button", class: "sipka " + c, "aria-label": label, onclick: () => move(step) }, s("svg", { viewBox: "0 0 24 24", "aria-hidden": "true" }, line(path, "currentColor", 2.4)));
    const next = arrow(L`Další`, "M5 12H19M13 6L19 12L13 18", 1, "dal"), box = h("div", { class: "okno-in" }, art, h("div", { class: "okno-text" }, slide, h("div", { class: "okno-dole" }, h("div", { class: "tecky" }, dots), h("div", { class: "sipky" }, arrow(L`Předchozí`, "M19 12H5M11 6L5 12L11 18", -1, ""), next))));
    const d = h("dialog", { class: "okno", "aria-labelledby": "okno-nadpis" }, box), shut = () => d.close(); box.append(closeX(shut));
    let now = -1, from = null;
    const move = step => draw((now + step + cards.length) % cards.length, step);
    const draw = (n, step = n - now) => {
      if (n === now) return;
      const [c, t, , p, make] = cards[n], begin = now < 0; now = n;
      art.className = "okno-obr " + c; put(art, ART[n]()); put(title, t); put(lead, p); put(body, make()); box.scrollTop = 0;
      dots.forEach((b, j) => j === n ? b.setAttribute("aria-current", "true") : b.removeAttribute("aria-current"));
      if (!begin && !calm && slide.animate) for (const [e, far] of [[slide, 2.5], [art.firstChild, 5]]) e.animate([{ opacity: 0, transform: `translateX(${step > 0 ? far : -far}rem)` }, { opacity: 1, transform: "none" }], { duration: 420, easing: "cubic-bezier(.2,.8,.3,1)" });
    };
    draw(i); d.onclick = e => { if (e.target === d || e.target.closest("a")) shut(); };
    d.onkeydown = e => { if (e.target.type !== "range" && /^Arrow(Left|Right)$/.test(e.key)) move(e.key === "ArrowRight" ? 1 : -1); };
    // na mobilu jde obrázky posouvat prstem
    box.ontouchstart = e => { from = e.target.type === "range" || e.touches.length > 1 ? null : [e.touches[0].clientX, e.touches[0].clientY]; };
    box.ontouchend = e => { if (!from) return; const x = e.changedTouches[0].clientX - from[0], y = e.changedTouches[0].clientY - from[1]; from = null; if (Math.abs(x) > 50 && Math.abs(x) > Math.abs(y) * 1.5) move(x < 0 ? 1 : -1); };
    addEventListener("hashchange", shut, { once: true }); d.onclose = () => { removeEventListener("hashchange", shut); d.remove(); };
    document.body.append(d); d.showModal(); next.focus({ preventScroll: true });
  };
  return h("section", {}, head(L`Tip dostaneš všude. Tady dostaneš i brzdu.`, L`Klepni na kartu a ukážu ti to na příkladu.`), h("div", { class: "karty" }, cards.map(([c, t, p], i) => h("button", { class: "karta " + c, type: "button", "aria-haspopup": "dialog", onclick: () => open(i) }, h("span", { class: "plocha" }, ART[i]()), h("strong", {}, t), h("span", { class: "pod" }, p), h("i", { "aria-hidden": "true" }, s("svg", { viewBox: "0 0 24 24" }, line("M12 5V19M5 12H19", "currentColor", 2.6)))))));
}
const steps = list => h("ol", { class: "postup" }, list.map(([t, p, el]) => h("li", {}, h("h3", {}, t), h("p", {}, p), el)));
const head = (t, p, side) => h("div", { class: "nad" }, h("div", {}, h("h2", {}, t), p ? h("p", { class: "mute velke" }, p) : null), side);
const bars = (own, fund, name) => { const m = Math.max(own, fund, 1); return [[name, own, ""], [L`Světový fond`, fund, "fond"]].map(([t, v, c]) => h("div", { class: "pruh " + c }, h("span", {}, `${t}: ${kc(-v)}`), h("b", { style: `width:${v / m * 100}%` }))); };
const field = (t, note, el) => h("label", {}, t, note ? h("small", {}, note) : null, el);
const go = (hash, t, line) => h("a", { class: "btn" + (line ? " line" : ""), href: hash }, t);
const isoDay = () => new Date(Date.now() - new Date().getTimezoneOffset() * 6e4).toISOString().slice(0, 10);

const PLAN = CUR === "CZK" ? "plan" : "plan-" + CUR; // rozepsaný plán má každá měna vlastní

const pages = {
  // Úvod se kreslí hned a data se doplní, takže se dá psát dřív, než se cokoli stáhne.
  ""() {
    const talk = h("div", { class: "wrap" }, h("div", { class: "scena" }, h("div", { class: "okno-app ceka" }, h("p", { class: "velke nacita" }, L`Procházím dnešní trh…`)))), today = h("section", {}, h("h2", { class: "nacita" }, L`Procházím dnešní trh…`));
    const live = {}; // dnešní čísla do oken, než dorazí, je v oknech příklad
    const fail = e => { talk.remove(); put(today, h("h2", {}, L`Data se nepodařilo stáhnout`), h("p", {}, e.message), h("p", {}, h("button", { class: "btn", onclick: route }, L`Zkusit znovu`))); };
    api("firmy").then(async d => {
      status(d.meta);
      const list = h("div", {}), title = h("h2", {});
      const draw = () => {
        const yes = sorted(d.firmy, GO), nope = sorted(d.firmy, NO), k = yes.length;
        put(title, k ? L`Dnes ${k === 1 ? L`obstála jediná` : k < 5 ? L`obstály jen ${k}` : L`obstálo ${k}`} z ${d.firmy.length} firem.` : L`Dnes neobstála ani jedna z ${d.firmy.length} firem.`);
        put(list, k ? karton(firmHead(), yes.slice(0, 6).map(f => firmRow(f))) : null, h("p", { style: "margin-top:1.75rem" }, go("#/firmy", L`Všechny firmy`, true)));
        const known = ["TSLA", "PLTR", "NVDA", "INTC"].map(t => nope.find(f => f.ticker === t)).find(Boolean) || nope[0], when = low(SHORT[d.horizonty.indexOf(horizon)]);
        const mid = sorted(d.firmy, WAIT)[0];
        put(talk, stage([known, mid, yes[0], yes[1]].filter(Boolean).map(f => ({ nazev: f.nazev, ticker: f.ticker, z: f.zavery[horizon].zaver, body: f.zavery[horizon].body, proc: f.zavery[horizon].proc })), SHORT[d.horizonty.indexOf(horizon)]));
        const other = nope.find(f => f !== known && ["TSLA", "PLTR", "NVDA", "INTC", "AVGO"].includes(f.ticker)) || known;
        if (known) live.no = { f: other, when, z: other.zavery[horizon] };
      };
      const pick = horizons(d.horizonty, draw); draw();
      put(today, banners(d.meta), h("div", { class: "nad" }, title, pick), list);
      const f = sorted(d.firmy, GO)[0] || d.firmy[0], n = await post("nakup", { ticker: f.ticker, castka: 10000 * STEP });
      if (n.ztrata_spatny_rok != null) live.loss = { name: f.nazev, own: -n.ztrata_spatny_rok / (10000 * STEP), fund: -n.ztrata_fond / (10000 * STEP) };
      const k = await api("skore");
      live.score = k;
    }).catch(fail);
    return [intro(null, L`Naysay ti dá druhý názor. Vysvětlí proč, spočítá, co můžeš ztratit, a klidně řekne ne.`,
        finder(L`Na jakou firmu myslíš?`), h("p", { class: "zkus" }, L`Třeba`, about.priklady.map(([t, n]) => h("a", { href: "#/firma/" + t }, n)))), talk,
      sheet(today, proof(live)),
      h("section", { class: "wrap" }, h("div", { class: "konec" }, h("div", {}, h("h2", {}, L`Nejdřív plán, potom akcie.`), h("p", { class: "velke" }, L`Zjisti, jakou máš šanci dojít ke svému cíli s obyčejným světovým fondem. Teprve pak má smysl přidávat jednotlivé firmy.`), go("#/plan", L`Spočítat můj plán`)), pic(face(96, 34, 1.5, 0, 0, { cls: "kouka" }))))];
  },
  async firmy() {
    const d = await api("firmy"); status(d.meta);
    const box = h("div", {}), themes = [...new Map(d.firmy.map(f => [f.tema, f.tema_nazev])).entries()].sort((a, b) => a[1].localeCompare(b[1])), by = { den: f => f.zmena_1d, mesice: f => f.zmena_3m };
    const chip = (list, cls, get, set) => { const el = h("div", { class: cls, role: "group" }, list.map(([k, t]) => h("button", { type: "button", "aria-pressed": String(k === get()), onclick: e => { set(k); [...el.children].forEach(b => b.setAttribute("aria-pressed", String(b === e.currentTarget))); draw(); } }, t))); return el; };
    if (!themes.some(t => t[0] === firmView.tema)) firmView.tema = "";
    const filters = h("div", { class: "filtry" }, chip([["", L`Všechna témata`], ...themes], "cipy", () => firmView.tema, k => { firmView.tema = k; }), h("div", { class: "radit" }, h("span", { class: "cap" }, L`Seřadit podle`), chip([["", L`Hodnocení`], ["den", L`Dnešního pohybu`], ["mesice", L`Posledních 3 měsíců`]], "seg", () => firmView.podle, k => { firmView.podle = k; })));
    const shown = () => { const l = d.firmy.filter(f => !firmView.tema || f.tema === firmView.tema), get = by[firmView.podle]; return get ? h("div", { class: "skupina karton" }, firmHead(), [...l].sort((a, b) => (get(b) ?? -9) - (get(a) ?? -9)).map(f => firmRow(f))) : firmGroups(l, false, !!firmView.tema); };
    const dl = dial(L`Hodnocení sledovaných firem`), draw = () => { put(box, shown()); dl.draw(d.firmy, horizon); const k = sorted(d.firmy, GO).length; dl.point(80, `${k} z ${d.firmy.length}`, N(GO)); }, pick = horizons(d.horizonty, draw); draw();
    return [hero(h("div", { class: "dvoj" }, h("div", {}, h("h1", {}, L`Kdo dnes obstál`), h("p", { class: "velke mute", style: "margin:1.25rem 0 1.625rem" }, L`Firmy z deseti témat, která teď hýbou světem. Hledáš jinou? Napiš ji do hledání.`), finder(L`Najít firmu`), h("div", { style: "margin-top:1.625rem" }, pick)), dl.box)),
      sheet(banners(d.meta), filters, box, h("p", { class: "mute small", style: "margin-top:2rem" }, L`Pořadí vychází z čísel, ne z doporučení. U každé firmy si projdi, co mluví proti.` + (d.chybi.length ? L` Ceny chybí pro: ` + d.chybi.join(", ") + "." : "")))];
  },
  async trendy() {
    const d = await api("prehled"); status(d.meta);
    const wiki = d.meta.zajem.zdroj === "wikipedie", up = d.temata.filter(t => t.faze === "rozjizdi"), max = Math.max(.1, ...d.temata.map(t => Math.abs(t.cena || 0)));
    const by = [...d.temata].sort((a, b) => (b.cena ?? -9) - (a.cena ?? -9)), best = by[0], worst = by.at(-1);
    return [hero(h("h1", {}, up.length ? L`${up[0].nazev} se rozjíždí` : best.cena > .05 ? L`Táhne ${low(best.nazev)}` : L`Nic dnes netáhne`), h("p", { class: "velke mute", style: "margin-top:1.25rem" }, worst.cena < -.1 ? L`Nejhůř je na tom ${worst.nazev.toLowerCase()}: za tři měsíce ${pct(worst.cena)} proti světovému trhu.` : L`Velké propady teď žádné téma nemá.`)),
      sheet(banners(d.meta), h("section", {}, head(L`Deset témat proti světovému trhu`, L`Jak si za tři měsíce vedla typická firma z každého tématu.`), karton(by.map(t => h("a", { class: "tema", href: "#/tema/" + t.id }, h("strong", {}, t.nazev), h("span", { class: "faze" }, t.faze_nazev),
        h("span", { class: "osa", "aria-hidden": "true" }, t.cena == null ? null : h("b", { class: t.cena < 0 ? "dolu" : "", style: `${t.cena < 0 ? "right" : "left"}:50%;width:${Math.abs(t.cena) / max * 50}%` })), h("span", { class: "n" }, pct(t.cena))))),
        h("p", { class: "mute small", style: "margin-top:1.5rem" }, h("strong", {}, L`Horké`), L` znamená, že roste zájem i cena. `, h("strong", {}, L`Rozjíždí se`), L` je zájem bez zdražení. `, wiki ? L`Zájem měřím návštěvností Wikipedie.` : L`Wikipedie teď neposlala data, zájem proto odhaduju z objemu obchodů. Ten roste i při výprodejích.`, L` Módní témata dlouhodobě spíš zklamala, proto ovlivňují jen závěr na měsíc.`)),
        research("objevy", "", null, d.objevy, L`Co může přijít dál`, L`AI prohledá web a navrhne témata, která tu ještě nejsou. Každé doloží zdroji.`))];
  },
  async tema(id) {
    const d = await api("tema/" + encodeURIComponent(id)); status(d.meta);
    const box = h("div", {}), draw = () => put(box, firmGroups(d.firmy, true)), pick = horizons(d.horizonty, draw), wiki = d.meta.zajem.zdroj === "wikipedie"; draw();
    return [hero(h("p", { class: "zpet" }, h("a", { href: "#/trendy" }, L`← Trendy`)), h("h1", {}, d.nazev), h("p", { class: "velke mute", style: "margin-top:1.25rem" }, `${d.faze_nazev}. ${d.faze_popis}`)),
      sheet(banners(d.meta), h("section", {}, head(L`Zájem a ceny za poslední rok`), h("div", { class: "leg" }, d.rada.length ? h("span", {}, h("i", { style: "background:var(--s1)" }), (wiki ? L`Zájem lidí` : L`Objem obchodů`) + L` (100 = běžný stav)`) : null, d.rada_cena.length ? h("span", {}, h("i", { style: "background:var(--s2)" }), L`Ceny firem (100 = začátek grafu)`) : null),
        chart([{ name: L`Zájem`, data: d.rada, color: "var(--s1)" }, { name: "Ceny", data: d.rada_cena, color: "var(--s2)" }], { label: L`Vývoj zájmu o téma a cen firem za poslední rok` })),
        h("section", {}, head(L`Kdo z toho může mít prospěch`, null, pick), box), research("tema", id, null, d.reserse, L`Co se opravdu děje`, L`AI projde web a zjistí, co téma pohání a co ho může zastavit. Každé tvrzení doloží.`), newsView(d))];
  },
  async firma(ticker, tema) {
    const d = await api(`firma/${encodeURIComponent(ticker)}${tema ? "?tema=" + encodeURIComponent(tema) : ""}`); status(d.meta); fixHorizon(d.horizonty); remember(d);
    const c = d.cisla, m = d.metriky, unit = d.mena ? " " + d.mena : "", verdict = h("p", { class: "verdikt" }), proc = h("p", { class: "velke" }), rows = h("div", { class: "karton" }), range = h("div", {}), hint = h("p", { class: "mute" }), knob = h("b", {}), score = h("strong", {}), bubble = h("div", { class: "bub velka" }, verdict, proc, hint, h("div", { class: "miera", role: "img", "aria-label": L`Hodnocení firmy ` + d.nazev }, h("i", {}, knob), h("div", {}, h("span", {}, L`ne`), score, h("span", {}, L`ano`))));
    // [věta, id vysvětlení, přesná hodnota do bubliny]
    const say = (...a) => { a = a.filter(Boolean); return a.length ? a.flatMap(([t, k, v], i) => [i ? ", " : "", tip(i ? t : t[0].toUpperCase() + t.slice(1), v ? h("strong", {}, v + " ") : null, INFO[k])]) : L`Údaje chybí.`; };
    const gp = m.hruby_zisk_aktiva, mult = (y, plus, minus, k) => y != null && [y > 0 ? L`stojí ${nf(1 / y, 1)}násobek ${plus}` : minus, k];
    const why = {
      zdravi: () => m.banka ? say(m.roe != null && [L`na každých 100 vlastních vydělá ${nf(m.roe * 100)} ročně`, "banka"]) : say(m.pali_hotovost && [L`peníze z ní odtékají`, "hotovost"], m.f_znamo >= 6 && [L`${m.f_splneno} z ${m.f_znamo} kontrol v pořádku`, "kontroly"],
        gp != null && [gp >= 0.4 ? L`z majetku vytěží hodně` : gp >= 0.2 ? L`z majetku vytěží slušně` : gp > 0 ? L`z majetku vytěží málo` : L`nevydělává`, "zisk", L`Tady ${nf(gp * 100)} %.`],
        m.z != null && !m.pali_hotovost && [m.z > 2.6 ? L`nízké riziko finančních potíží` : m.z < 1.1 ? L`zvýšené riziko finančních potíží` : L`riziko finančních potíží je nejasné`, "potize", L`Tady ${nf(m.z, 1)}.`]),
      oceneni: () => m.banka ? say(mult(m.zisk_cena, L`ročního zisku`, L`je ve ztrátě`, "banka"), mult(m.kapital_cena, L`účetní hodnoty`, L`nemá vlastní kapitál`, "banka")) : say(mult(m.ebitda_ev, L`ročního zisku před odpisy`, L`provoz je ve ztrátě`, "cena"), mult(m.fcf_ev, L`hotovosti, která jí za rok zbyde`, L`hotovost jí ubývá`, "hotovost")),
      trend: () => d.momentum == null ? L`Není dost živých cen.` : say([Math.abs(d.momentum) < 0.02 ? L`za rok zhruba jako světový trh` : L`za rok ${d.momentum > 0 ? L`lepší` : L`horší`} než světový trh`, "trend", L`Rozdíl ${nf(Math.abs(d.momentum) * 100)} procentních bodů, obojí počítáno ve tvé měně.`]),
      riziko: () => d.kolisavost == null ? L`Není dost živých cen.` : say([d.kolisavost > 0.5 ? L`cena hodně skáče` : d.kolisavost > 0.25 ? L`cena kolísá středně` : L`cena je poměrně klidná`, "kolisani", L`Tady ${nf(d.kolisavost * 100)} % ročně.`]).concat(d.propad != null ? L`, největší propad za rok ${pct(d.propad)}` : ""),
    };
    function draw() {
      const z = d.zavery[horizon], r = d.rozpeti[horizon], w = d.vahy[horizon];
      const lost = d.bez_ucetnictvi && z.body == null; put(verdict, lost ? L`Teď nevím.` : N(z.zaver) + "."); put(proc, lost ? [L`Účetnictví firmy mi teď Yahoo neposlalo. Není to známka o firmě. `, h("button", { class: "odkaz", type: "button", onclick: route }, L`Zkusit znovu`)] : z.proc); put(hint, horizon === d.horizonty[0] ? L`Na měsíc dopředu převládá náhoda. Ber to jen jako orientaci.` : null);
      put(rows, d.znamky.map(k => h("div", { class: "znamka" + (w[k.id] ? "" : " mimo") }, h("strong", {}, k.nazev), h("span", { class: "slovo" }, k.slovo), h("span", { class: "duvod" }, why[k.id](), w[k.id] ? null : L` (na tuhle dobu se nepočítá)`))));
      put(range, chart([{ data: d.rada, color: "var(--s2)" }], { unit, cone: d.kolisavost != null && r && { lo: d.cena * (1 + r[0]), hi: d.cena * (1 + r[1]) }, label: L`Vývoj ceny za rok a pravděpodobné rozpětí` }));
      bubble.className = "bub velka " + (CLS[z.zaver] || ""); document.body.dataset.zaver = CLS[z.zaver] || ""; knob.hidden = z.body == null; knob.style.left = `${z.body ?? 0}%`; put(score, z.body == null ? L`Nevím` : L`${nf(z.body)} ze 100`);
    }
    const pick = horizons(d.horizonty, draw); draw();
    const buy = () => { const b = h("dialog", { class: "siroke", "aria-labelledby": "nakup-nadpis" }, closeX(() => b.close()), beforeBuy(d)), out = () => b.close(); b.onclick = e => { if (e.target === b) out(); }; addEventListener("hashchange", out, { once: true }); b.onclose = () => { removeEventListener("hashchange", out); b.remove(); }; document.body.append(b); b.showModal(); b.querySelector("input").focus(); };
    const past = pastView(d), versus = versusView(d);
    const side = (t, l) => h("div", {}, h("h3", {}, t), l.length ? h("ul", {}, l.map(x => h("li", {}, x))) : h("p", { class: "mute" }, L`V číslech nic výrazného. Podívej se do zpráv.`));
    const tests = Object.entries(m.testy).length ? h("details", { class: "testy" }, h("summary", {}, L`Kontroly hospodaření`), h("ul", {}, Object.entries(m.testy).map(([t, v]) => h("li", {}, h("strong", {}, v == null ? L`Neznámé` : v ? L`Ano` : L`Ne`), " ", t))), h("p", { class: "mute small" }, m.rok ? L`Podle účetního roku končícího ${den(m.rok)}.` : "")) : null;
    const follow = h("button", { class: "btn line", onclick: async () => { follow.disabled = true; try { await withAccount(() => post("moje", { ticker: d.ticker, horizont: horizon, tema: d.tema })); follow.textContent = L`Sleduješ`; } catch (e) { follow.disabled = false; if (e.status !== 401) follow.textContent = e.message; } } }, L`Jen sledovat`);
    return [h("section", { class: "hero firmahl" }, h("div", { class: "wrap" }, h("p", { class: "zpet" }, d.tema ? h("a", { href: "#/tema/" + d.tema }, "← " + d.tema_nazev) : h("a", { href: "#/firmy" }, L`← Firmy`)), h("div", { class: "dvoj" },
        h("div", {}, h("h1", {}, d.nazev), h("p", { class: "mute", style: "margin:0.5rem 0 0" }, [d.ticker, c.marketCap && L`hodnota firmy ${big(c.marketCap)}${unit}`].filter(Boolean).join(" · ")), h("p", { class: "cenovka" }, h("strong", {}, price(d.cena, d.mena)), move(d.zmena_1d), h("span", { class: "cap" }, dayName(d.cena_k))), pick,
          h("div", { class: "row" }, h("button", { class: "btn", "aria-haspopup": "dialog", onclick: () => buy() }, L`Než koupíš`), follow)), bubble))),
      sheet(banners(d.meta), tabs("firma", [
        [L`Rozbor`, [h("section", {}, head(L`Proč to říkám`), rows, tests, h("p", { class: "small", style: "margin-top:1.125rem" }, h("a", { href: "#/metoda" }, L`Jak to počítám`))), h("section", {}, h("div", { class: "zapas" }, side(L`Mluví pro`, d.pro), side(L`Mluví proti`, d.proti)))]],
        [L`Vývoj ceny`, [past.box, h("section", {}, head(L`Kam se cena může dostat`, L`V osmi případech z deseti by měla skončit uvnitř vějíře. Kterým směrem, to neví nikdo.`), karton(range), h("p", { class: "mute small", style: "margin-top:1rem" }, tip(L`Jak přesné to je?`, INFO.rozpeti)))], past.load],
        [L`Srovnat`, [versus.box], versus.load],
        [L`Zprávy`, [newsView(d), research("firma", d.ticker, d.tema, d.reserse, L`Co se ve firmě opravdu děje`, L`AI projde web: výsledky, zakázky, spory a hlavně důvody proti. Každé tvrzení doloží.`)]]]))];
  },
  async moje() {
    if (!account.jmeno) return [hero(h("h1", {}, L`Hlídám, co máš`), h("p", { class: "velke mute", style: "margin:1.25rem 0 1.875rem" }, L`Zapiš si koupené akcie. Uvidíš, jestli porážíš obyčejný světový fond, a ozvu se, když nastane chvíle rozmyslet si to.`),
      h("div", { class: "row" }, h("button", { class: "btn", onclick: async () => { if (await askLogin(true)) route(); } }, L`Založit účet`), h("button", { class: "btn line", onclick: async () => { if (await askLogin()) route(); } }, L`Přihlásit`)))];
    mineMemory = null; const d = await api("moje"), t = d.souhrn, own = d.zaznamy.filter(z => z.typ === "mam"), watch = d.zaznamy.filter(z => z.typ === "sleduji"), sold = d.zaznamy.filter(z => z.typ === "prodano"), alerts = [...new Map(d.zaznamy.flatMap(z => z.upozorneni.map(u => [z.ticker + u.klic + (u.klic === "dan" ? "" : u.text), [z, u]])).reverse()).values()].reverse();
    const change = (z, body) => async () => { await api("moje/" + z.id, { method: "PATCH", body: JSON.stringify(body) }); route(); }, del = z => h("button", { class: "odkaz", "aria-label": L`Smazat záznam ${z.nazev}`, onclick: async () => { if (confirm(L`Smazat záznam ${z.nazev}?`)) { await api("moje/" + z.id, { method: "DELETE" }); route(); } } }, L`Smazat`);
    const cell = (v, c) => h("div", { class: "n" }, v, h("span", { class: "cap" }, c)), name = z => h("div", {}, h("a", { href: "#/firma/" + z.ticker }, h("strong", {}, z.nazev)), h("span", { class: "cap" }, `${z.typ === "sleduji" ? L`Sleduješ od` : L`Koupeno`} ${den(z.datum)}` + (z.zdroj ? L`, načteno z ${z.zdroj.broker}` : L`, závěr při zápisu „${N(z.zaver)}“`)));
    const byFirm = list => [...list.reduce((m, z) => m.set(z.ticker, [...(m.get(z.ticker) || []), z]), new Map()).values()], total = (l, f) => l.every(z => f(z) != null) ? l.reduce((a, z) => a + f(z), 0) : null, count = n => `${n} ${n < 5 ? L`nákupy` : L`nákupů`}`;
    const gains = l => { const paid = total(l, z => z.castka), now = total(l, z => z.hodnota), alt = total(l, z => z.trh == null ? null : z.castka * (1 + z.trh)); return [cell(now == null ? L`neznámé` : kc(now), L`vloženo ${kc(paid)}`), cell(pct(now == null ? null : now / paid - 1), l[0].typ === "prodano" ? L`výsledek` : L`od nákupu`), cell(pct(alt == null ? null : alt / paid - 1), L`světový fond`)]; };
    const many = (l, one, side) => l.length === 1 ? one(l[0]) : h("div", { class: "mam" }, h("div", {}, h("a", { href: "#/firma/" + l[0].ticker }, h("strong", {}, l[0].nazev)), h("span", { class: "cap" }, L`${count(l.length)} od ${den(l.map(z => z.datum).sort()[0])}`)), gains(l), h("details", { class: "nakupy" }, h("summary", {}, L`Jednotlivé nákupy`), l.sort((a, b) => a.datum < b.datum ? -1 : 1).map(z => { const e = one(z), first = e.firstChild; first.replaceChildren(h("strong", {}, den(z.datum) + (z.prodano ? L` až ${den(z.prodano)}` : ""))); return e; })));
    const funds = h("input", { type: "number", min: 0, step: "any", value: t.fondy || "", placeholder: "0", onchange: async () => { await post("nastaveni", { fondy: Math.max(0, +funds.value || 0) }); route(); } });
    const lead = t.zisk == null ? null : t.rozdil_kc >= 0 ? L`To je o ${kc(t.rozdil_kc)} víc, než kdyby stejné peníze šly ve stejné dny do světového fondu.` : L`Světový fond by za stejné peníze a stejnou dobu vydělal o ${kc(-t.rozdil_kc)} víc.`;
    return [hero(h("p", { class: "mute velke" }, own.length ? L`Tvoje akcie teď mají hodnotu` : L`Tvoje akcie`), h("h1", {}, own.length ? kc(t.akcie) : L`Zatím nic nemáš`), lead ? h("p", { class: "velke", style: "margin-top:1.25rem" }, L`Od nákupu ${pct(t.zisk)}. ${lead}`) : h("p", { class: "velke mute", style: "margin:1.25rem 0 1.75rem" }, L`Najdi firmu a napiš, kolik kusů máš a odkdy. Cenu toho dne doplním.`), own.length ? null : [finder(L`Kterou akcii máš?`, (t, f) => addStock(f)), h("p", { class: "zkus" }, L`Máš je v XTB nebo na Trading 212?`, h("a", { href: "#/import" }, L`Načti je najednou`))],
        own.length ? h("div", { class: "trojice" }, h("div", {}, h("strong", {}, t.spatny_rok == null ? L`Neznámé` : kc(t.spatny_rok * t.celkem)), h("span", { class: "cap" }, L`ztráta ve špatném roce, zhruba jednom z deseti`)), h("div", {}, h("strong", {}, t.firem === 1 ? L`1 firma` : t.firem < 5 ? L`${t.firem} firmy` : L`${t.firem} firem`), h("span", { class: "cap" }, t.tema ? L`${pct(t.tema_podil, false)} v jednom tématu: ${t.tema}` : L`bez velké sázky na jedno téma`)), h("div", {}, h("strong", {}, pct(t.fondy / t.celkem || 0, false)), h("span", { class: "cap" }, L`tvých peněz je v širokých fondech`))) : null),
      sheet(tabs("moje", [[L`Přehled`, [alerts.length ? h("section", {}, head(L`Projdi si`), h("ul", { class: "pozor karton wait" }, [...alerts.reduce((m, [z, u]) => m.set(z.ticker, [...(m.get(z.ticker) || []), [z, u]]), new Map()).values()].map(l => h("li", {}, h("a", { href: "#/firma/" + l[0][0].ticker }, l[0][0].nazev), h("div", {}, l.map(([, u]) => h("p", {}, u.text))))))) : own.length ? h("section", {}, head(L`Nic nehoří`, L`Žádná z tvých podmínek se nenaplnila. Nedělat nic bývá správně.`)) : null,
        own.length ? growthView() : null,
        own.length ? h("section", {}, head(L`Co máš`, null, h("div", { class: "row", style: "margin:0" }, h("button", { class: "btn", type: "button", "aria-haspopup": "dialog", onclick: () => addStock() }, L`Přidat akcii`), go("#/import", L`Načíst od brokera`, true))), karton(byFirm(own).map(l => many(l, z => h("div", { class: "mam" }, name(z), cell(z.hodnota == null ? L`neznámé` : kc(z.hodnota), L`vloženo ${kc(z.castka)}`), cell(pct(z.zisk), L`od nákupu`), cell(pct(z.trh), L`světový fond`), z.duvod ? h("p", { class: "duvod" }, `„${z.duvod}“`) : null,
          h("div", { class: "akce" }, h("button", { class: "odkaz", onclick: () => confirm(L`Označit ${z.nazev} jako prodané dnes?`) && change(z, { typ: "prodano" })() }, L`Prodáno dnes`), del(z), z.bez_dane_od ? h("span", { class: "mute" }, L`Bez daně od ${den(z.bez_dane_od)}`) : null)))))) : null,
        watch.length ? h("section", {}, head(L`Co sleduješ`), karton(watch.map(z => h("div", { class: "mam" }, name(z), cell(N(z.zaver_ted) || L`neznámé`, L`dnešní závěr`), cell(pct(z.zisk), L`od uložení`), cell(pct(z.trh), L`světový fond`), h("div", { class: "akce" }, h("a", { href: "#/firma/" + z.ticker }, L`Než koupíš`), del(z)))))) : null,
        sold.length ? h("section", {}, head(L`Prodané`), karton(byFirm(sold).map(l => many(l, z => h("div", { class: "mam" }, h("div", {}, h("strong", {}, z.nazev), h("span", { class: "cap" }, L`${den(z.datum)} až ${den(z.prodano)}`)), cell(kc(z.hodnota || 0), L`vloženo ${kc(z.castka)}`), cell(pct(z.zisk), L`výsledek`), cell(pct(z.trh), L`světový fond`), h("div", { class: "akce" }, del(z))))))) : null,
        !own.length && !watch.length ? h("section", {}, head(L`Jak začít`), steps([
          [L`Načti nákupy od brokera`, L`Nahraješ výpis z XTB nebo Trading 212 a před uložením si ho zkontroluješ.`, go("#/import", L`Načíst od brokera`)],
          [L`Podívej se, kdo dnes obstál`, L`Firmy z deseti témat seřazené podle čísel. U každé uvidíš i to, co mluví proti.`, go("#/firmy", L`Všechny firmy`, true)],
          [L`Spočítej si plán`, L`Kolik odkládat, abys došel k cíli, a jakou máš šanci.`, go("#/plan", L`Spočítat můj plán`, true)]])) : null,
        h("section", { style: "max-width:29rem" }, field(L`Kolik máš v širokých fondech (${CUR})`, L`Podle toho počítám, jak velká sázka je jedna firma.`, funds))]],
        [L`Co je nového`, [own.length || watch.length ? changesView() : null]], [L`Rozložení`, [own.length ? spreadView() : null]], [L`Dividendy`, [own.length ? dividendView() : null]]]))];
  },
  async import() {
    if (!account.jmeno) return [hero(h("h1", {}, L`Načti, co už máš`), h("p", { class: "velke mute", style: "margin:1.25rem 0 1.875rem" }, L`Nákupy z XTB a Trading 212 si přečtu sám. Uvidíš je jen ty, proto potřebuješ účet.`),
      h("div", { class: "row" }, h("button", { class: "btn", onclick: async () => { if (await askLogin(true)) route(); } }, L`Založit účet`), h("button", { class: "btn line", onclick: async () => { if (await askLogin()) route(); } }, L`Přihlásit`)))];
    const box = h("div", { class: "wrap" }), title = h("h1", { tabindex: "-1" }), lead = h("p", { class: "velke mute", style: "margin-top:1.25rem" });
    const intro = () => {
      put(title, L`Načti, co už máš`); put(lead, L`Nahraj výpis od brokera. Nákupy i prodeje z něj přečtu a před uložením ti je ukážu.`);
      const file = h("input", { type: "file", id: "vypis", class: "skryte", accept: ".xlsx,.csv,.zip", onchange: () => file.files[0] && send(file.files[0]) }), msg = h("p", { class: "chyba", role: "alert" }), state = h("p", { class: "velke", "aria-live": "polite" });
      const drop = h("label", { class: "pustit", for: "vypis", ondragover: e => { e.preventDefault(); drop.classList.add("nad-nim"); }, ondragleave: () => drop.classList.remove("nad-nim"), ondrop: e => { e.preventDefault(); drop.classList.remove("nad-nim"); if (e.dataTransfer.files[0]) send(e.dataTransfer.files[0]); } },
        matchMedia("(pointer:coarse)").matches || innerWidth < 720 ? h("strong", {}, L`Vyber soubor`) : [h("strong", {}, L`Přetáhni sem soubor`), h("span", { class: "mute" }, L`nebo klikni a vyber ho`)], h("span", { class: "mute" }, L`Excel, CSV i ZIP`), file);
      let busy = false;
      const work = async (text, run) => {
        if (busy) return; busy = true; msg.textContent = ""; msg2.textContent = ""; state.textContent = text; drop.classList.add("nacita"); btn.disabled = true;
        try { return await run(); } finally { busy = false; state.textContent = ""; drop.classList.remove("nacita"); btn.disabled = false; file.value = ""; }
      };
      const send = async (f, currency) => {
        try {
          const r = await work(L`Čtu výpis a hledám firmy na burze…`, () => api(`import/soubor?jmeno=${encodeURIComponent(f.name)}${currency ? "&mena=" + currency : ""}`, { method: "POST", body: f }));
          if (!r) return;
          if (r.chybi_mena) return put(ask, h("p", {}, h("strong", {}, L`V jaké měně ten účet vedeš?`)), h("div", { class: "row", style: "margin-top:0.75rem" }, ["CZK", "EUR", "USD", "GBP", "PLN"].map(c => h("button", { type: "button", class: "btn line", onclick: () => { put(ask); send(f, c); } }, c))));
          preview(r);
        } catch (e) { msg.textContent = e.message; }
      };
      const ask = h("div", { "aria-live": "polite" }), key = h("input", { type: "password", autocomplete: "off", maxlength: 300 }), secret = h("input", { type: "password", autocomplete: "off", maxlength: 300 }), msg2 = h("p", { class: "chyba", role: "alert" }), btn = h("button", { class: "btn" }, L`Načíst nákupy`);
      const direct = async () => { try { const r = await work(L`Stahuju historii z Trading 212. Dlouhá může trvat pár minut…`, () => post("import/trading212", { klic: key.value, tajne: secret.value })); if (r) { await loadAccount(); preview(r); } } catch (e) { msg2.textContent = e.message; msg2.scrollIntoView({ block: "nearest" }); } };
      put(box, h("section", {}, drop, ask, state, msg),
        h("section", { class: "cols" }, h("div", {}, h("h2", { class: "mensi" }, "XTB"), h("ol", { class: "kroky" }, h("li", {}, L`Otevři Historii účtu a v ní Peněžní operace.`), h("li", {}, L`Zvol období od prvního nákupu až do dneška.`), h("li", {}, L`Dej Export a stažený soubor nahraj sem.`)),
          h("p", { class: "mute" }, tip(L`Proč ne napřímo?`, L`XTB napojení pro cizí aplikace 14. března 2025 zrušilo. `, src(L`Zdroj`, "https://www.xtb.com/int/help-center/our-platforms-6-4/does-xtb-offer-investment-automation-tools-4")), L` Až přikoupíš, nahraj nový výpis. Doplním jen to, co přibylo.`)),
        h("div", {}, h("h2", { class: "mensi" }, "Trading 212"), account.trading212 ? [h("p", {}, L`Je připojený, dokud aplikaci nevypneš.`), h("div", { class: "row", style: "margin-top:1.25rem" }, btn, h("button", { type: "button", class: "btn line", onclick: async () => { await api("import/trading212", { method: "DELETE" }); await loadAccount(); intro(); } }, L`Odpojit`))]
          : [h("ol", { class: "kroky" }, h("li", {}, L`V aplikaci otevři Settings a API (Beta).`), h("li", {}, L`Vytvoř klíč a zaškrtni jen History a History – Orders.`), h("li", {}, L`Obě části vlož sem. Nebo nahraj jejich výpis v CSV nahoře.`)),
            h("form", { class: "napojit", onsubmit: e => { e.preventDefault(); direct(); } }, field(L`API klíč`, null, key), field(L`Tajná část`, null, secret), h("div", {}, btn), h("p", { class: "mute small" }, L`Klíč si pamatuju jen do vypnutí aplikace. Nikdy nic nekupuju ani neprodávám.`))], msg2)));
      if (account.trading212) btn.addEventListener("click", direct); else key.required = secret.required = true;
    };
    const preview = p => {
      const usable = p.firmy.filter(f => f.ticker && f.nakupu), orphans = p.firmy.filter(f => !f.nakupu), lost = p.firmy.filter(f => !f.ticker && f.nakupu), held = usable.filter(f => !f.prodano).length, off = new Set(p.firmy.filter(f => f.vynechat).map(f => f.klic)), msg = h("p", { class: "chyba", role: "alert" });
      const setFunds = h("input", { type: "checkbox", checked: !p.fondy_ted }), save = h("button", { class: "btn" }, L`Uložit k mým akciím`);
      put(title, p.nove ? L`Sedí to?` : L`Nic nového`); put(lead, p.nove ? L`Z ${p.broker === "XTB" ? L`výpisu XTB` : "Trading 212"} jsem přečetl nákupy a prodeje. Zkontroluj je, teprve pak se uloží.` : L`Všechno z výpisu už znám. Můžeš ale opravit, co jsem nepoznal, nebo přidat vynechané firmy.`);
      const fix = async (f, t) => { msg.textContent = ""; try { const keep = off; const r = await post("import/oprava", { nahled: p.nahled, klic: f.klic, ticker: t }); r.firmy.forEach(x => { x.vynechat = keep.has(x.klic); }); preview(r); } catch (e) { msg.textContent = e.message; } };
      const change = (f, text) => h("details", { class: "opravit" }, h("summary", {}, text), finder(L`Napiš název firmy`, t => fix(f, t)));
      const row = f => h("div", { class: "mam nahled" }, h("label", { class: "volba" }, h("input", { type: "checkbox", checked: !off.has(f.klic), onchange: e => e.target.checked ? off.delete(f.klic) : off.add(f.klic) }), h("span", {}, h("strong", {}, f.nazev), h("span", { class: "cap" }, `${f.symbol}, ${f.nakupu} ${f.nakupu === 1 ? L`nákup` : f.nakupu > 1 && f.nakupu < 5 ? L`nákupy` : L`nákupů`}` + (f.prodeju ? `, ${f.prodeju} ${f.prodeju === 1 ? L`prodej` : f.prodeju < 5 ? L`prodeje` : L`prodejů`}` : "")))),
        h("div", { class: "n" }, f.prodano ? L`Prodáno` : kc(f.vlozeno), h("span", { class: "cap" }, f.prodano ? L`už nedržíš` : L`vloženo`)),
        f.nesedi ? h("p", { class: "duvod chyba" }, L`Cena na burze se od té tvojí hodně liší. Je to opravdu tahle firma?`) : null, f.chybi_nakup ? h("p", { class: "duvod" }, L`Prodáno je víc, než kolik je ve výpisu koupeno. Nahraj výpis za celé období, jinak starší nákup chybí.`) : null,
        f.zapsane ? h("p", { class: "duvod" }, L`Ručně zapsaný nákup spojím s tímhle, nebude tam dvakrát.`) : null, change(f, L`Je to jiná firma`));
      save.onclick = async () => { save.disabled = true; msg.textContent = ""; try { await post("import/ulozit", { nahled: p.nahled, vynechat: [...off], fondy: p.fondy.length > 0 && setFunds.checked }); location.hash = "#/moje"; } catch (e) { msg.textContent = e.message; save.disabled = false; } };
      put(box, lost.length ? h("section", {}, head(L`Tyhle jsem nepoznal`, L`Najdi je podle názvu. Co necháš být, zatím neuložím.`), lost.map(f => h("div", { class: "mam nahled" }, h("div", {}, h("strong", {}, f.nazev), h("span", { class: "cap" }, f.symbol)), h("div", { class: "n" }, f.prodano ? L`Prodáno` : kc(f.vlozeno), h("span", { class: "cap" }, f.prodano ? L`už nedržíš` : L`vloženo`)), h("div", { class: "opravit" }, finder(L`Napiš název firmy`, t => fix(f, t)))))) : null,
        usable.length ? h("section", {}, head(held === 1 ? L`1 firma, kterou držíš` : held > 1 && held < 5 ? L`${held} firmy, které držíš` : held ? L`${held} firem, které držíš` : L`Prodané firmy`, L`Odškrtni, co nechceš hlídat.`), usable.map(row)) : null,
        orphans.length ? h("section", {}, head(L`Chybí mi starší nákupy`, L`Tyhle firmy výpis zná jen z prodeje. Nahraj výpis za celé období, jinak je vynechám.`), h("p", {}, orphans.map(f => f.nazev).join(", "))) : null,
        p.fondy.length ? h("section", {}, head(L`Fondy za ${kc(p.fondy_celkem)}`, L`Fondy nehodnotím jako firmy. Potřebuju ale vědět, kolik v nich máš, abych poznal velkou sázku na jednu firmu.`), h("p", {}, p.fondy.map(f => f.nazev).join(", ")),
          h("label", { class: "volba", style: "margin-top:1.25rem" }, setFunds, h("span", {}, L`Zapsat tuhle částku do širokých fondů`, p.fondy_ted ? h("span", { class: "cap" }, L`Nahradí ${kc(p.fondy_ted)}, které tam máš teď.`) : h("span", { class: "cap" }, L`Nech zaškrtnuté, jen když jsou to opravdu široké fondy.`)))) : null,
        h("section", {}, p.preskoceno ? h("p", { class: "mute", style: "margin-bottom:1.25rem" }, L`Řádků, které nejsou nákup ani prodej akcie: ${p.preskoceno}. Třeba páka nebo rozdělení akcií. Ty jsem přeskočil.`) : null, msg, h("div", { class: "row" }, save, h("button", { class: "btn line", onclick: intro }, L`Zpět`))));
      scrollTo({ top: 0, behavior: "instant" }); title.focus({ preventScroll: true });
    };
    intro();
    return [hero(h("p", { class: "zpet" }, h("a", { href: "#/moje" }, L`← Moje akcie`)), title, lead), h("div", { class: "sheet" }, box)];
  },
  plan() {
    const saved = JSON.parse(localStorage.getItem(PLAN) || "null") || { ted: 50000 * STEP, mesicne: 5000 * STEP, roky: 20, cil: 2000000 * STEP, poplatek: 0.2 }, h1 = h("h1", {}, L`Počítám…`), sub = h("p", { class: "velke mute", style: "margin-top:1.25rem" }), grid = h("div", { class: "sto", "aria-hidden": "true" }, Array.from({ length: 100 }, () => h("i"))), out = h("div", {});
    let timer, turn2 = 0;
    async function calc() {
      const me = ++turn2; localStorage.setItem(PLAN, JSON.stringify(saved));
      let p; try { p = await post("plan", saved); } catch (e) { put(sub, e.message); return; }
      if (me !== turn2) return;
      const n = Math.round(p.sance * 100), end = p.roky.at(-1), y = new Date().getFullYear(), line = i => p.roky.map((r, k) => [`${y + k}-12-31`, r[i]]);
      put(h1, L`Šance ${n} ze 100`); put(sub, L`Že za ${saved.roky} ${saved.roky === 1 ? L`rok` : saved.roky < 5 ? L`roky` : L`let`} budeš mít aspoň ${kc(saved.cil)} v dnešní hodnotě peněz. Když budou výnosy slabší, ${Math.round(p.opatrne.sance * 100)} ze 100.`);
      [...grid.children].forEach((e, i) => e.classList.toggle("ano", i < n));
      put(out, h("h3", {}, L`Půlka výsledků skončí nad ${kc(Math.round(end[1] / 1000 / STEP) * 1000 * STEP)}`), h("p", { class: "mute" }, L`Vložíš ${kc(p.vlozeno)}. Osm z deseti výsledků skončí mezi ${kc(Math.round(end[0] / 1000 / STEP) * 1000 * STEP)} a ${kc(Math.round(end[2] / 1000 / STEP) * 1000 * STEP)}.`),
        chart([{ name: L`Dobrý vývoj`, data: line(2), color: "var(--mute)" }, { name: L`Střed`, data: line(1), color: "var(--s2)" }, { name: L`Špatný vývoj`, data: line(0), color: "var(--s1)" }], { label: L`Možný vývoj majetku`, unit: " " + CUR, left: 74, fmt: v => v >= 1e6 ? nf(v / 1e6, 1) + L` mil.` : nf(v / 1e3) + L` tis.` }),
        h("div", { class: "leg" }, [["var(--mute)", L`Dobrý vývoj`], ["var(--s2)", L`Střed`], ["var(--s1)", L`Špatný vývoj`]].map(([c, t]) => h("span", {}, h("i", { style: "background:" + c }), t))),
        h("p", { style: "margin-top:1.625rem" }, L`Poplatek ${nf(saved.poplatek, 1)} % ročně tě za tu dobu bude stát asi ${kc(Math.round(p.stoji_poplatek / 1000 / STEP) * 1000 * STEP)}.`),
        h("p", { class: "mute small", style: "margin-top:0.875rem" }, tip(L`Z čeho to počítám`, L`Světové akcie vynesly od roku 1900 v průměru ${nf(p.vynos * 100)} % ročně nad inflaci a kolísaly o ${nf(p.kolisavost * 100, 1)} %. Slabší varianta počítá s ${nf(p.vynos_opatrny * 100, 1)} %, tolik vynesly od roku 2000. Čísla jsou v dolarech. `, src(L`Zdroj`, "https://www.jbs.cam.ac.uk/2025/report-stocks-have-far-outperformed-over-the-past-125-years/")), L`. Budoucnost může být jiná a výběr jednotlivých akcií tu žádný bonus nemá.`));
    }
    const pole = (k, t, min, max, step, u) => {
      const num = h("input", { type: "number", min, step: "any", value: saved[k], "aria-label": `${t} (${u})` }), rng = h("input", { type: "range", min, max, step, value: saved[k], "aria-label": t });
      const set = (v, from) => { v = Math.max(min, +v || 0); saved[k] = k === "roky" ? Math.min(50, Math.max(1, Math.round(v))) : v; (from === num ? rng : num).value = saved[k]; clearTimeout(timer); timer = setTimeout(calc, 180); };
      num.addEventListener("input", () => set(num.value, num)); rng.addEventListener("input", () => set(rng.value, rng));
      return h("div", { class: "pole" }, h("span", {}, h("strong", {}, t), h("span", { class: "cap" }, u)), num, rng);
    };
    calc();
    return [hero(h1, sub, grid), sheet(h("div", { class: "plan" }, h("form", { onsubmit: e => e.preventDefault() }, pole("ted", L`Mám teď`, 0, 1000000 * STEP, 10000 * STEP, CUR), pole("mesicne", L`Měsíčně přidám`, 0, 50000 * STEP, 500 * STEP, CUR), pole("roky", L`Jak dlouho`, 1, 40, 1, L`v letech`), pole("cil", L`Můj cíl`, 10000 * STEP, 10000000 * STEP, 10000 * STEP, L`${CUR} v dnešní hodnotě`), pole("poplatek", L`Poplatek fondu`, 0, 3, 0.1, L`% ročně`)), out),
      h("section", {}, head(L`Co s tou šancí pohne nejvíc`), h("div", { class: "zapas" }, h("div", {}, h("h3", {}, L`Pomáhá`), h("ul", {}, [L`Začít dřív a přidávat pravidelně.`, L`Levný široký fond jako základ, jednotlivé firmy jen malou částí.`, L`Rezerva stranou, ať není nutné prodávat v propadu.`].map(x => h("li", {}, x)))),
        h("div", {}, h("h3", {}, L`Škodí`), h("ul", {}, h("li", {}, tip(L`Časté obchodování`, L`V datech 66 465 amerických domácností z let 1991–96 vydělali nejaktivnější obchodníci 11,4 % ročně, trh 17,9 %. Tehdy byly vyšší poplatky než dnes. `, src(L`Zdroj`, "https://faculty.haas.berkeley.edu/odean/Papers%20current%20versions/Individual_Investor_Performance_Final.pdf")), "."), h("li", {}, tip(L`Sázka na jednu akcii`, L`Z 64 000 akcií celého světa za roky 1990–2020 víc než polovina nepřekonala ani krátkodobé státní dluhopisy. `, src(L`Zdroj`, "https://econpapers.repec.org/RePEc:taf:ufajxx:v:79:y:2023:i:3:p:33-63")), "."), h("li", {}, L`Vysoké poplatky. Vyzkoušej si je vlevo na posuvníku.`))))))];
  },
  async skore() {
    const d = await api("skore"), next = n => new Date(new Date(d.od + "T12:00").getTime() + n * 864e5).toLocaleDateString(LOCALE), when = [31, 184, 368];
    return [hero(h("h1", {}, L`Jak se mi daří`), h("p", { class: "velke mute", style: "margin-top:1.25rem" }, d.od ? L`Od ${den(d.od)} ukládám jednou týdně všechny závěry, i ty odmítavé. Uložené už se nemění. Zatím jich je ${nf(d.zaveru)}.` : L`Závěry se začnou ukládat, jakmile se poprvé načtou firmy.`)),
      sheet(d.od ? h("section", {}, head(L`Výsledky proti světovému fondu`, L`Stejná doba, stejná měna, včetně dividend.`), Object.entries(d.horizonty).map(([k, v], i) => h("div", { class: "skupina" }, h("h3", {}, SHORT[i]), !v.tydnu ? h("p", { class: "mute" }, L`Ještě neuplynul čas. První výsledek bude kolem ${next(when[i])}.`)
        : h("div", { class: "posun" }, h("table", {}, h("thead", {}, h("tr", {}, [L`Řekl jsem`, L`Závěrů`, L`Proti fondu průměrně`, L`Lepších než fond`].map(x => h("th", {}, x)))), h("tbody", {}, [GO, WAIT, NO].filter(x => v.skupiny[x]).map(x => h("tr", {}, h("td", {}, h("strong", {}, N(x))), h("td", {}, nf(v.skupiny[x].n)), h("td", {}, pct(v.skupiny[x].proti_fondu)), h("td", {}, pct(v.skupiny[x].lepsi, false)))))),
          v.tydnu < 26 ? h("p", { class: "mute small", style: "margin-top:0.75rem" }, L`Na soud je brzy. Pár týdnů může být náhoda.`) : null)))) : null,
        h("section", {}, head(L`Na co se dívat`), h("p", { class: "velke" }, L`„Stojí za úvahu“ by mělo dopadnout líp než „Spíš ne“. Jestli po pár letech nedopadne, nemá smysl mě poslouchat a obyčejný fond ti poslouží líp.`)))];
  },
  metoda() {
    const part = (t, ...p) => h("section", {}, h("h2", {}, t), p.map(x => h("p", {}, x)));
    return [hero(h("h1", {}, L`Jak to počítám`), h("p", { class: "velke mute", style: "margin-top:1.25rem" }, L`Krátce a lidsky. Podtržená slova skrývají přesný vzorec a zdroj.`)), h("div", { class: "sheet metoda" }, h("div", { class: "wrap" },
      part(L`Zdraví firmy`, [L`Dívám se na `, tip(L`devět kontrol hospodaření`, INFO.kontroly), L`, na to, `, tip(L`kolik firma vytěží ze svého majetku`, INFO.zisk), L`, a jestli jí nehrozí `, tip(L`finanční potíže`, INFO.potize), L`. Firma, které peníze odtékají, dostane vždycky slabou známku.`]),
      part(L`Ocenění`, [L`Porovnávám cenu firmy s jejím `, tip(L`ziskem před odpisy`, INFO.cena), L` a s `, tip(L`hotovostí, která jí zbyde`, INFO.hotovost), L`. „Levné“ znamená levnější než většina ze 148 velkých firem z různých oborů.`]),
      part(L`Banky a pojišťovny`, [L`Mají jiné účetnictví, proto u nich počítám `, tip(L`vlastní ukazatele`, INFO.banka), "."]),
      part(L`Trend ceny`, [L`Zajímá mě, jestli si akcie `, tip(L`za poslední rok`, INFO.trend), L` vedla líp než světový trh, obojí ve tvé měně. Umí se to rychle otočit.`]),
      part(L`Stabilita ceny`, [L`Čím víc cena `, tip(L`skáče`, INFO.kolisani), L` a čím hlubší měla propad, tím víc můžeš ztratit. Z toho počítám i `, tip(L`pravděpodobné rozpětí ceny`, INFO.rozpeti), L` a ztrátu ve špatném roce. V krizi může být pohyb mnohem větší.`]),
      part(L`Jak z toho vznikne závěr`, L`Známky zprůměruju podle toho, na jak dlouho chceš investovat. Na měsíc rozhoduje hlavně trend, na rok a déle zdraví a cena.`, L`Jedna opravdu špatná známka stačí na to, aby firma neprošla, i když má ostatní výborné.`),
      part(L`Co si z toho vzít`, [tip(L`Většina jednotlivých akcií`, L`Z 64 000 akcií celého světa za roky 1990–2020 víc než polovina nepřekonala ani krátkodobé státní dluhopisy. `, src(L`Zdroj`, "https://econpapers.repec.org/RePEc:taf:ufajxx:v:79:y:2023:i:3:p:33-63")), L` dopadla hůř než krátkodobé státní dluhopisy. Rozložit peníze do mnoha firem je proto jistější než vsadit na jednu.`],
        [L`Vzorce jsou ze studií, ale hranice známek a jejich váhy jsem zvolil já. Hranice 10 % na jednu firmu je jen rozumný zvyk. `, tip(L`Známé signály slábnou`, L`Po zveřejnění studie jejich výnos v průměru klesl. `, src(L`Zdroj`, "https://doi.org/10.1111/jofi.12365")), L`, proto taky `, h("a", { href: "#/skore" }, L`měřím sám sebe`), "."])))];
  },
  async pozvanka(code) {
    if (account.jmeno) return [hero(h("h1", {}, L`Účet už máš`), h("p", { style: "margin-top:1.625rem" }, go("#/moje", L`Na moje akcie`)))];
    if (!account.server) return codePage(L`Vítej v Naysay`, L`Založ si účet. Stačí jméno a heslo, e-mail nepotřebuju.`, code, L`Kód pozvánky`, L`Založit účet`, async c => { if (await askLogin(true, c)) goMine(); });
    history.replaceState(null, "", "#/"); setTimeout(() => useInvite(code), 50); return closed(); // kód z adresy hned zmizí
  },
  async obnova(code) {
    const [pw, f] = secret(L`Nové heslo`, L`Aspoň 8 znaků. Na ostatních zařízeních tě to odhlásí.`, "new-password"), run = async c => { await post("obnova", { kod: c, heslo: pw.value }); await loadAccount(); goMine(); }; run.fields = [f];
    return codePage(L`Nové heslo`, L`Odkaz funguje jen jednou.`, code, L`Kód z odkazu`, L`Uložit nové heslo`, run);
  },
  async soukromi() {
    const p = (t, ...x) => h("section", {}, h("h3", {}, t), h("p", { style: "margin-top:0.625rem" }, x));
    return [hero(h("h1", {}, L`Co o tobě vím`), h("p", { class: "velke mute", style: "margin-top:1.25rem" }, L`Jen to, co mi sám řekneš. Žádná reklama ani sledování.`)), sheet(
      p(L`Co ukládám`, L`Jméno, pod kterým se přihlašuješ, a otisk hesla, ze kterého heslo zpátky zjistit nejde. Dál nákupy, důvody a rešerše, které si uložíš nebo načteš od brokera. E-mail ani telefon nechci.`),
      p(L`Co neukládám`, L`Klíče ke Claudovi a Trading 212. Drží se jen v paměti serveru, dokud se neuspí. Nahraný výpis se po načtení zahodí, zůstanou z něj jen nákupy a prodeje.`),
      p(L`Kde to je`, L`Aplikace běží u firmy Render a data jsou v databázi u firmy Neon. Kdo Naysay provozuje, má k uložené databázi přístup, tak si zvol heslo, které jinde nepoužíváš.`),
      p(L`Kam se co posílá`, L`Pro ceny a zprávy se ptám Yahoo, Googlu, Wikipedie a úřadu SEC. Dozví se, o jaké firmě se zjišťují údaje, ne kdo se ptá. Když spustíš AI rešerši, Anthropic dostane název firmy a její veřejná čísla, ne tvoje akcie.`),
      p(L`Cookies`, L`Jedna, která tě drží přihlášeného. Platí 30 dní.`),
      p(L`Tvoje data máš v ruce`, L`Na stránce účtu si je stáhneš, změníš heslo nebo účet celý smažeš. V záloze správce může kopie chvíli zůstat.`, account.kontakt ? L` S dotazem se ozvi na ${account.kontakt}.` : L` S dotazem se ozvi tomu, kdo tě pozval.`))];
  },
  async ucet() {
    await loadAccount();
    if (!account.jmeno) return [hero(h("h1", {}, L`Tvůj účet`), h("p", { class: "velke mute", style: "margin:1.25rem 0 1.875rem" }, L`Prohlížet můžeš i bez něj. Potřebuješ ho na svoje akcie a AI rešerši.`),
      h("div", { class: "row" }, h("button", { class: "btn", onclick: async () => { if (await askLogin()) route(); } }, L`Přihlásit`), h("button", { class: "btn line", onclick: async () => { if (await askLogin(true)) route(); } }, L`Založit účet`)))];
    const act = f => async () => { await f(); route(); };
    return [hero(h("h1", {}, account.jmeno), h("p", { class: "velke mute", style: "margin-top:1.25rem" }, L`Tvoje akcie a rešerše vidíš jen po přihlášení k tomuhle účtu.`)),
      sheet(account.spravce ? await ownerTools() : null, h("section", { class: "ai" }, h("h2", {}, account.claude ? L`Claude je připojený` : L`Připoj si svého Clauda`), h("p", { style: "margin:0.75rem 0 1.375rem" }, account.claude ? L`Rešerše běží přes tvůj API klíč a platí se z tvého účtu.` : L`AI rešerše běží přes tvého vlastního Clauda. Zbytek aplikace funguje i bez něj.`),
        h("div", { class: "row" }, h("button", { class: account.claude ? "btn line" : "btn", onclick: act(askKey) }, account.claude ? L`Změnit klíč` : L`Připojit Clauda`), account.claude ? h("button", { class: "btn line", onclick: act(() => api("klic", { method: "DELETE" })) }, L`Odpojit`) : null)),
        accountTools(), h("p", { style: "margin-top:2.25rem" }, h("button", { class: "btn line", onclick: act(async () => { await post("odhlaseni"); localStorage.removeItem(RECENT); firmsMemory = mineMemory = null; await loadAccount(); }) }, L`Odhlásit`)))];
  },
};
pages.denik = pages.moje;

// Na čem peníze stojí. Délka pruhu je podíl ze všech peněz, čárka ukazuje světový fond.
function spreadView() {
  const box = h("section", {}, head(L`Na čem tvoje peníze stojí`, h("span", { class: "nacita" }, L`Zjišťuju obory a země…`)));
  const who = g => !g.firmy.length ? g.druh === "fondy" ? L`firmy z celého světa` : L`jen přes fondy` : g.firmy.slice(0, 2).join(", ") + (g.firmy.length > 2 ? ` a ${g.firmy.length - 2} ${g.firmy.length < 7 ? L`další` : L`dalších`}` : "");
  const share = x => x > 0 && x < .005 ? L`pod 1 %` : pct(x, false);
  const part = (title, note, rows) => h("div", {}, h("h3", {}, tip(title, note)), h("ul", {}, rows.map(g => h("li", { class: g.druh === "fondy" ? "fondy" : null }, h("div", {}, h("span", {}, g.nazev), h("strong", {}, share(g.podil))),
    h("i", { "aria-hidden": "true" }, h("b", { style: `width:${Math.min(100, g.podil * 100)}%` }), g.svet != null ? h("s", { style: `left:${g.svet * 100}%` }) : null), h("span", { class: "cap" }, who(g) + (g.svet != null ? L` · svět ${share(g.svet)}` : ""))))));
  (async () => {
    let d; try { d = await api("rozlozeni"); } catch (e) { return put(box, head(L`Na čem tvoje peníze stojí`), h("p", { class: "mute" }, e.message)); }
    const m = d.hlavni;
    put(box, head(L`Na čem tvoje peníze stojí`, m ? L`Nejvíc jich máš v oboru ${low(m.nazev)}: ${share(m.podil)}.` + (m.svet != null ? L` Světový fond tam má ${share(m.svet)}.` : "") : null),
      h("div", { class: "rozlozeni" }, part(L`Obory`, L`Když se nedaří celému oboru, padají jeho firmy většinou společně, i když jich máš víc.` + (d.rozpocteno ? L` Peníze v širokých fondech jsou rozpočítané podle složení světového fondu ACWI.` : ""), d.obory),
        part(L`Země`, L`Kde má firma sídlo, ne kde se její akcie prodávají. Spojené státy tvoří i ve světových fondech většinu, takže vysoké číslo samo o sobě není chyba.`, d.zeme),
        part(L`Měny`, L`Měna, ve které firma vede účty. Na ní záleží víc než na tom, za co akcii koupíš: americká firma koupená za eura se dál hýbe s dolarem. Je to přibližné, velké firmy prodávají po celém světě.`, d.meny)),
      h("p", { class: "mute small" }, L`Podíly ze všech peněz v akciích` + (d.fondy ? L` i širokých fondech.` : ".") + (d.obory.some(g => g.svet != null) ? L` Čárka u oborů ukazuje světový fond.` : "") + (d.chybi.length ? L` Hodnotu teď neznám u: ${d.chybi.join(", ")}.` : "")));
  })();
  return box;
}

// Dividendy na příští rok, po zdanění. Vždy odhad podle posledních dvanácti měsíců.
function dividendView() {
  const box = h("section", {}, head(L`Dividendy`, h("span", { class: "nacita" }, L`Počítám, kolik ti přijde…`)));
  const law = (t, p) => src(t, "https://www.zakonyprolidi.cz/cs/1992-586#p" + p);
  const how = f => f.srazka >= .005 ? L`srazí se ${pct(f.srazka, false)}` + (f.doma >= .005 ? L`, doma doplatíš ${pct(f.doma, false)}` : "") : L`nesrazí se nic, doma doplatíš ${pct(f.doma, false)}`;
  (async () => {
    let d; try { d = await api("dividendy"); } catch (e) { return put(box, head(L`Dividendy`), h("p", { class: "mute" }, e.message)); }
    const missing = d.bez_dat.length ? h("p", { class: "mute small" }, L`Teď nevím, kolik vyplácí: ${d.bez_dat.join(", ")}.`) : null, came = d.prislo >= 1 ? L` Od nákupu ti už přišlo asi ${kc(d.prislo)}, z toho letos ${kc(d.letos)}.` : "";
    if (!d.firmy.length) return put(box, head(L`Dividendy`, d.nevyplaci.length ? L`Firmy, které máš, teď dividendy nevyplácejí. Vydělat můžeš jen na růstu ceny.` + came : L`Zatím nemám z čeho počítat.`), missing);
    const shown = 8;
    put(box, head(L`Dividendy`, (d.zdaneno ? L`Za příštích 12 měsíců čekej zhruba ${kc(d.rok.ciste)} po zdanění.` : L`Za příštích 12 měsíců čekej zhruba ${kc(d.rok.ciste)} před zdaněním.`) + came),
      h("div", { class: "dividendy" }, h("div", {}, h("h3", {}, tip(L`Kdy`, L`Den, před kterým musíš akcii mít, abys dividendu dostal. Peníze chodí většinou až o pár týdnů později. Kde je jen měsíc, je to odhad podle loňska, přesný den firma ještě neoznámila.`)), h("ul", {}, d.prijde.slice(0, shown).map(p => h("li", {}, h("span", { class: "mute" }, p.jiste ? den(p.datum) : new Date(p.datum + "T12:00").toLocaleDateString(LOCALE, { month: "long", year: "numeric" })), h("a", { href: "#/firma/" + p.ticker }, p.nazev), h("strong", {}, kc(p.ciste))))), d.prijde.length > shown ? h("p", { class: "mute small" }, L`Další výplaty do roka: ${d.prijde.length - shown}.`) : null),
        h("div", {}, h("h3", {}, !d.zdaneno ? tip(L`Kolik přijde`, L`Před zdaněním. Daně zatím umím jen české, ukážou se, když si dole zvolíš měnu CZK.`) : tip(L`Kolik zbyde`, L`U českých firem se 15 % strhne samo a tím je hotovo. `, L`V cizině srazí daň tamní stát a do 15 % se doplácí v českém přiznání. Některé země, třeba Německo nebo Švýcarsko, srazí víc, a ten rozdíl v Česku zpátky nedostaneš. USA počítám s formulářem W-8BEN, bez něj srazí 30 %. `, src(L`Sazby podle zemí`, "https://taxsummaries.pwc.com/quick-charts/withholding-tax-wht-rates"), " · ", law(L`Zákon, § 16a`, "16a"))), h("ul", {}, d.firmy.map(f => h("li", {}, h("span", {}, h("span", {}, f.nazev), !d.zdaneno ? null : h("span", { class: "cap" }, d.odhad_dane.includes(f.nazev) ? L`daň neznám, počítám 15 %` : how(f))), h("strong", {}, kc(f.ciste))))),
          d.rok.doplatek >= 1 ? h("p", { class: "small" }, tip(L`Z cizích dividend doplatíš v přiznání asi ${kc(d.rok.doplatek)}`, L`Tuhle částku už mám odečtenou. Zaměstnanec s jedním zaměstnavatelem a podepsaným prohlášením ale přiznání většinou nepodává, když má všechny vedlejší příjmy dohromady do 20 000 Kč za rok 2026, od roku 2027 do 40 000 Kč. `, law(L`Zákon, § 38g`, "38g"))) : null)),
      h("p", { class: "mute small" }, L`Odhad podle posledních 12 měsíců, firma může dividendu kdykoli snížit nebo zrušit. Fondy v tom nejsou. Hodnota tvých akcií nahoře už dividendy obsahuje, tak je k ní nepřičítej.` + (d.nevyplaci.length ? L` Nevyplácí: ${d.nevyplaci.join(", ")}.` : "")), missing);
  })();
  return box;
}

// Co se u firem stalo. Načítá se až po zobrazení stránky, protože se ptá na každou firmu zvlášť.
// Cena za měsíc až pět let, na přání proti světovému trhu.
const SPANS = [["1m", L`Měsíc`], ["6m", L`Půl roku`], ["1r", L`Rok`], ["5r", L`5 let`]], WORLD = "var(--s1)";
const span = { doba: "1r", svet: false };
const segment = (list, get, set, label) => { const el = h("div", { class: "seg", role: "group", "aria-label": label }, list.map(([k, t]) => h("button", { type: "button", "aria-pressed": String(k === get()), onclick: e => { set(k); [...el.children].forEach(b => b.setAttribute("aria-pressed", String(b === e.currentTarget))); } }, t))); return el; };
const legend = list => h("div", { class: "leg" }, list.map(([c, t, z]) => h("span", {}, h("i", { style: "background:" + c }), t, z == null ? null : [" ", h("strong", {}, moveText(z))])));
function pastView(d) {
  const out = h("div", { class: "karton" }, h("p", { class: "mute nacita", style: "padding:1.5rem 0" }, L`Stahuju ceny…`)); let turn = 0;
  async function load() {
    const me = ++turn; out.classList.add("nacita");
    try {
      const g = await api(`graf/${encodeURIComponent(d.ticker)}?obdobi=${span.doba}${span.svet ? "&proti=svet" : ""}`); if (me !== turn) return;
      put(out, span.svet ? [legend([["var(--s2)", d.nazev, g.zmeny[0]], [WORLD, L`Světový trh`, g.zmeny[1]]]), chart([{ name: d.nazev, data: g.rady[0], color: "var(--s2)" }, { name: L`Světový trh`, data: g.rady[1], color: WORLD }], { label: L`Vývoj proti světovému trhu` }), h("p", { class: "mute small", style: "margin:0 0 1rem" }, L`Obojí začíná na stovce, je ve tvé měně a včetně dividend.`)]
        : [legend([["var(--s2)", L`Za tu dobu`, g.zmena]]), chart([{ data: g.rada, color: "var(--s2)" }], { unit: g.mena ? " " + g.mena : "", label: L`Vývoj ceny` })]);
    } catch (e) { if (me === turn) put(out, h("p", { style: "padding:1.5rem 0" }, e.message)); }
    out.classList.remove("nacita");
  }
  const box = h("section", {}, head(L`Jak se cena vyvíjela`), h("div", { class: "ovladani" }, segment(SPANS, () => span.doba, k => { span.doba = k; load(); }, L`Období`), segment([[false, L`Jen cena`], [true, L`Proti světovému trhu`]], () => span.svet, k => { span.svet = k; load(); }, L`Srovnání`)), out);
  return { box, load };
}
// Dvě firmy vedle sebe. U každého řádku je zvýrazněná ta, která vychází líp.
function versusView(a) {
  const out = h("div", { "aria-live": "polite" }), tips = h("p", { class: "zkus" }); let turn = 0;
  const row = (t, x, y, show, better) => { const win = x == null || y == null || x === y || !better ? 0 : (better(x, y) ? 1 : 2); return h("tr", {}, h("th", { scope: "row" }, t), h("td", { class: win === 1 ? "lepsi" : "" }, x == null ? "–" : show(x, a)), h("td", { class: win === 2 ? "lepsi" : "" }, y == null ? "–" : show(y))); };
  async function pick(ticker) {
    const me = ++turn; put(out, h("p", { class: "velke mute nacita", style: "margin-top:2rem" }, L`Porovnávám…`));
    try {
      const [b, g] = await Promise.all([api("firma/" + encodeURIComponent(ticker)), api(`graf/${encodeURIComponent(a.ticker)}?obdobi=1r&proti=${encodeURIComponent(ticker)}`).catch(() => null)]); if (me !== turn) return;
      const more = (x, y) => x > y, less = (x, y) => x < y, za = a.zavery[horizon], zb = b.zavery[horizon], who = (f, z) => h("th", { scope: "col" }, h("a", { href: "#/firma/" + f.ticker, class: "bub " + (CLS[z.zaver] || "") }, h("span", {}, f.nazev), h("strong", {}, N(z.zaver) + ".")));
      put(out, h("div", { class: "karton duel" }, h("table", {}, h("thead", {}, h("tr", {}, h("td", {}, h("span", { class: "cap" }, SHORT[a.horizonty.indexOf(horizon)])), who(a, za), who(b, zb))), h("tbody", {},
        row(L`Hodnocení`, za.body, zb.body, v => L`${nf(v)} ze 100`, more), a.znamky.map((k, i) => { const l = b.znamky[i]; return h("tr", {}, h("th", { scope: "row" }, k.nazev), [[k, l], [l, k]].map(([x, y]) => h("td", { class: x.body != null && y.body != null && x.slovo !== y.slovo && x.body > y.body ? "lepsi" : "" }, h("span", { class: "velke" }, x.slovo)))); }),
        row(L`Cena za rok`, g?.zmeny[0], g?.zmeny[1], moveText, more), row(L`Největší propad za rok`, a.propad, b.propad, v => pct(v), more), row(L`Jak moc cena skáče za rok`, a.kolisavost, b.kolisavost, v => "±" + pct(v, false), less),
        row(L`Růst tržeb`, a.cisla.revenueGrowth, b.cisla.revenueGrowth, v => pct(v), more), row(L`Ze stovky tržeb zbyde`, a.cisla.operatingMargins, b.cisla.operatingMargins, v => nf(v * 100), more), h("tr", {}, h("th", { scope: "row" }, L`Hodnota firmy`), [a, b].map(f => h("td", {}, f.cisla.marketCap == null ? "–" : `${big(f.cisla.marketCap)} ${f.mena || ""}`)))))),
        g ? h("section", { style: "margin-top:2.5rem" }, h("h3", {}, L`Kdyby do obou šlo před rokem stejně`), h("div", { class: "karton" }, legend([["var(--s2)", a.nazev, g.zmeny[0]], [WORLD, b.nazev, g.zmeny[1]]]), chart([{ name: a.nazev, data: g.rady[0], color: "var(--s2)" }, { name: b.nazev, data: g.rady[1], color: WORLD }], { label: L`Vývoj obou firem za rok` }), h("p", { class: "mute small", style: "margin:0 0 1rem" }, L`Obojí začíná na stovce, je ve tvé měně a včetně dividend.`))) : null);
    } catch (e) { if (me === turn) put(out, h("p", { class: "note err", style: "margin-top:1.5rem" }, e.message)); }
  }
  const load = async () => {
    const all = (await tracked()).filter(f => f.ticker !== a.ticker), near = [...all.filter(f => a.tema && f.tema === a.tema), ...(a.tema ? [] : all.slice(0, 3))].slice(0, 4);
    if (near.length) put(tips, a.tema ? L`Ze stejného tématu` : L`Třeba`, near.map(f => h("button", { type: "button", class: "odkaz", onclick: () => pick(f.ticker) }, f.nazev)));
  };
  return { load, box: h("section", {}, head(L`Srovnej ji s jinou`, L`Závěr, čísla i vývoj ceny vedle sebe.`), h("div", { class: "vyber-firmu" }, finder(L`S kterou firmou?`, pick, { skip: a.ticker }), tips), out) };
}
// Přidání akcie, kterou už člověk má: firma, den a počet kusů. Cenu toho dne doplní burza.
function addStock(chosen) {
  const box = h("div", { class: "okno-text pridat" }), d = h("dialog", { class: "okno uzke", "aria-labelledby": "pridat-nadpis" }, box), shut = () => d.close();
  const title = () => h("h2", { id: "pridat-nadpis" }, L`Přidat akcii`);
  const start = () => { const find = finder(L`Název firmy`, (t, f) => details(f)); put(box, title(), h("p", { class: "mute" }, L`Kterou firmu máš?`), find, closeX(shut)); if (d.open) find.querySelector("input").focus(); };
  function details(f) {
    const day = h("input", { type: "date", max: isoDay(), min: "1990-01-01", value: isoDay(), required: true }), count = h("input", { type: "number", min: 0, step: "any", inputmode: "decimal", placeholder: L`třeba 5` }), sum = h("input", { type: "number", min: 0.01, step: "any", inputmode: "decimal", required: true }), why = h("textarea", { maxlength: 1000, rows: 2 }), limit = h("input", { type: "number", min: 5, max: 90, value: 25 });
    const info = h("p", { class: "cena-dne", "aria-live": "polite" }), msg = h("p", { class: "chyba", role: "alert" }), btn = h("button", { class: "btn" }, L`Přidat k mým akciím`); let unit = null, turn = 0, own = false, timer;
    const count2 = () => { if (!own && unit && +count.value > 0) sum.value = Math.round(unit * count.value * 100) / 100; };
    async function ask() {
      const me = ++turn; unit = null; if (!day.value) return; put(info, h("span", { class: "mute nacita" }, L`Hledám cenu toho dne…`));
      try { const p = await api(`cena/${encodeURIComponent(f.ticker)}?den=${day.value}`); if (me !== turn) return; unit = p.cena_kc; put(info, L`Jedna akcie stála ${den(p.den)} `, h("strong", {}, price(p.cena, p.mena)), p.mena !== CUR && unit ? L`, tedy ${kc(unit)}` : "", "."); count2(); }
      catch (e) { if (me === turn) put(info, e.message); }
    }
    day.oninput = () => { clearTimeout(timer); timer = setTimeout(ask, 350); }; count.oninput = () => { own = false; count2(); }; sum.oninput = () => { own = true; };
    put(box, title(), h("div", { class: "vybrana" }, faceOf(f.zavery?.[horizon]?.zaver), h("span", { class: "kdo" }, h("strong", {}, f.nazev), h("span", { class: "cap" }, f.ticker)), h("button", { type: "button", class: "odkaz", onclick: start }, L`Změnit`)),
      h("form", { class: "uzky", onsubmit: async e => { e.preventDefault(); btn.disabled = true; msg.textContent = ""; try { await withAccount(() => post("moje", { ticker: f.ticker, typ: "mam", horizont: horizon, castka: +sum.value, datum: day.value, duvod: why.value, hranice: limit.value ? +limit.value : null })); shut(); lastTab.moje = 0; location.hash === "#/moje" ? route() : location.hash = "#/moje"; } catch (x) { if (x.status !== 401) msg.textContent = x.message; } btn.disabled = false; } },
        h("div", { class: "dve" }, field(L`Kdy`, null, day), field(L`Kolik kusů`, null, count)), info, field(L`Kolik to stálo celkem (${CUR})`, L`Spočítám z kusů a ceny. Přesnou částku i s poplatky můžeš přepsat.`, sum),
        h("details", { class: "nakupy" }, h("summary", {}, L`Důvod a hranice`), h("div", { class: "uzky" }, field(L`Proč zrovna tahle firma`, null, why), field(L`Kdy si to znovu rozmyslím`, L`Když cena klesne o tolik procent. Není to pokyn k prodeji.`, limit))), msg, h("div", {}, btn)), closeX(shut));
    ask(); if (d.open) count.focus();
  }
  document.body.append(d); d.onclick = e => { if (e.target === d) shut(); }; addEventListener("hashchange", shut, { once: true }); d.onclose = () => { removeEventListener("hashchange", shut); d.remove(); };
  tracked().then(l => { if (!l.length) fixHorizon(HORIZONS); chosen ? details(l.find(f => f.ticker === chosen.ticker) || chosen) : start(); d.showModal(); (box.querySelector(chosen ? "input[type=number]" : "input")).focus(); });
}
const HORIZONS = ["Krátce (měsíc)", "Středně (půl roku)", "Dlouze (rok a víc)"]; // stejné klíče jako na serveru
// Hodnota akcií den po dni proti světovému fondu a tomu, co do nich šlo.
function growthView() {
  const out = h("div", { class: "karton" }, h("p", { class: "mute nacita", style: "padding:1.5rem 0" }, L`Skládám vývoj ze skutečných cen…`)), box = h("section", {}, head(L`Jak se tvým akciím daří`, L`Skutečné denní ceny ve tvé měně, včetně dividend.`), out);
  api("vyvoj").then(g => {
    if (g.dny.length < 5) { box.remove(); return; }
    const line = i => g.dny.map(d => [d[0], d[i]]), end = g.dny.at(-1), rows = [["var(--s2)", L`Tvoje akcie`, 1], [WORLD, L`Světový fond`, 2], ["#b9bcb4", L`Vloženo`, 3]];
    put(out, h("div", { class: "leg" }, rows.map(([c, t, i]) => h("span", {}, h("i", { style: "background:" + c }), t, " ", h("strong", {}, kc(end[i]))))), chart([...rows].reverse().map(([color, name, i]) => ({ name, color, data: line(i) })), { label: L`Vývoj hodnoty tvých akcií`, unit: " " + CUR, left: 74, fmt: v => v >= 1e6 ? nf(v / 1e6, 1) + L` mil.` : v >= 1e4 ? nf(v / 1e3) + L` tis.` : nf(v) }),
      g.chybi ? h("p", { class: "mute small", style: "margin:0 0 1rem" }, L`U části nákupů neznám starší ceny, v grafu proto nejsou.`) : null);
  }).catch(e => put(out, h("p", { style: "padding:1.5rem 0" }, e.message)));
  return box;
}
function changesView() {
  const box = h("section", { "aria-live": "polite" }, head(L`Co je nového`, h("span", { class: "nacita" }, L`Procházím tvoje firmy…`)));
  const firm = (f, gone) => {
    const el = h("div", { class: "novinka" }), msg = h("p", { class: "chyba", role: "alert" }), why = h("div", {});
    const done = h("button", { class: "btn line", onclick: async () => { done.disabled = true; try { await post("zmeny/videno", { ticker: f.ticker, klice: f.zpravy.flatMap(z => z.klice) }); const next = el.nextElementSibling || el.previousElementSibling; el.remove(); next?.querySelector("a")?.focus({ preventScroll: true }); gone(); } catch (e) { done.disabled = false; msg.textContent = e.message; } } }, f.mam && f.duvod ? L`Důvod pořád platí` : L`Vím o tom`);
    const reason = () => {
      if (!f.mam) return put(why, null);
      if (f.duvod) return put(why, h("p", { class: "duvod" }, h("span", { class: "cap" }, L`Tvůj důvod ke koupi`), `„${f.duvod}“`));
      const text = h("textarea", { maxlength: 1000, "aria-label": L`Proč máš ` + f.nazev, placeholder: L`Proč tuhle firmu máš?` });
      put(why, h("details", {}, h("summary", {}, L`Dopiš si, proč ji máš`), h("form", { onsubmit: async e => { e.preventDefault(); if (!text.value.trim()) return; try { await api("moje/" + f.zaznam, { method: "PATCH", body: JSON.stringify({ duvod: text.value.trim() }) }); f.duvod = text.value.trim(); done.textContent = L`Důvod pořád platí`; reason(); } catch (x) { msg.textContent = x.message; } } }, text, h("button", { class: "btn" }, L`Uložit důvod`))));
    };
    reason();
    el.append(h("div", {}, h("h3", {}, h("a", { href: "#/firma/" + f.ticker }, f.nazev)), h("span", { class: "cap" }, f.mam ? L`Máš` : L`Sleduješ`), why),
      h("div", {}, h("ul", {}, f.zpravy.map(z => h("li", { class: z.druh === "pozor" ? "dulezite" : null }, h("p", {}, z.text), z.datum || z.url ? h("span", { class: "cap" }, den(z.datum), z.url && safe(z.url) ? [" · ", h("a", { href: z.url, target: "_blank", rel: "noopener noreferrer" }, L`původní zpráva`)] : null) : null))), msg, done));
    return el;
  };
  (async () => {
    let d; try { d = await api("zmeny"); } catch (e) { return put(box, head(L`Co je nového`), h("p", { class: "mute" }, e.message)); }
    const list = h("div", {}), top = h("div", {});
    const title = () => put(top, list.children.length ? head(L`Co je nového`, L`Za poslední týdny. Změnilo něco z toho tvůj důvod ke koupi?`) : head(L`Nic nového`, d.bez_dat.length === d.celkem ? L`O tvých firmách se mi teď nepodařilo nic zjistit.` : L`Od poslední návštěvy se u tvých firem nic důležitého nestalo.`));
    list.append(...d.firmy.map(f => firm(f, title))); title();
    put(box, top, list, d.prijde.length ? h("div", { class: "prijde" }, h("h3", {}, L`Kdy přijdou výsledky`), h("ul", {}, d.prijde.map(p => h("li", {}, h("strong", {}, (p.odhad ? L`kolem ` : "") + den(p.datum)), h("a", { href: "#/firma/" + p.ticker }, p.nazev)))), h("p", { class: "mute small" }, L`Kolem výsledků cena skáče víc než jindy. Pro dlouhé držení to důvod k obchodu není.`)) : null,
      h("p", { class: "mute small", style: "margin-top:1.375rem" }, tip(L`Co hlídám`, L`Čtvrtletní výsledky proti loňsku, změny dividendy, neobvyklé pohyby ceny a u firem z americké burzy i úřední oznámení, třeba výměnu vedení, změnu auditora nebo zpoždění účetní zprávy. U českých a evropských firem oznámení nevidím, mrkni proto i do zpráv na stránce firmy.`), d.bez_dat.length ? L`. Teď se nepodařilo zjistit nic o: ${d.bez_dat.join(", ")}.` : "."));
  })();
  return box;
}

// Kontrola před nákupem: nejdřív možná ztráta, pak podíl, důvod a vlastní hranice.
function beforeBuy(d) {
  const amount = h("input", { type: "number", min: 1, step: "any", value: 10000 * STEP, required: true }), why = h("textarea", { maxlength: 1000, placeholder: L`Třeba: věřím, že elektřina bude dražší.` }), limit = h("input", { type: "number", min: 5, max: 90, value: 25 }), when = h("input", { type: "date", max: isoDay(), value: isoDay() });
  const out = h("div", { class: "vysl", "aria-live": "polite" }), btn = h("button", { class: "btn" }, L`Koupeno, hlídej mi to`), msg = h("p", { class: "chyba", role: "alert" });
  let timer, n = 0;
  async function check() {
    const me = ++n, a = +amount.value; if (!(a > 0)) return;
    let r; try { r = await post("nakup", { ticker: d.ticker, castka: a }); } catch (e) { put(out, h("p", {}, e.message)); return; }
    if (me !== n) return;
    put(out, r.ztrata_spatny_rok == null ? h("p", { class: "velke" }, L`Ztrátu nejde odhadnout, chybí dost živých cen. To samo je důvod k opatrnosti.`) : [h("p", {}, L`Ve špatném roce, zhruba jednom z deseti, tě to může stát`), h("p", { class: "cislo" }, kc(r.ztrata_spatny_rok)), h("p", { class: "mute" }, L`nebo víc. Krize umí být horší.`), bars(-r.ztrata_spatny_rok, -r.ztrata_fond, d.nazev)],
      r.podil == null ? h("p", { class: "bod" }, account.jmeno ? L`Zapiš si akcie a fondy, které máš, a ukážu, jak velká část tvých peněz to je.` : L`S účtem ukážu i to, jak velká část tvých peněz to je.`) : h("p", { class: "bod" }, L`Firma by tvořila ${pct(r.podil, false)} tvých peněz. `, r.strop == null ? L`To je rozumný díl.` : r.strop > 0 ? L`Aby nepřesáhla desetinu, kup nejvýš za ${kc(Math.floor(r.strop / 100) * 100)}.` : L`To je víc než desetina i bez dalšího nákupu.`),
      r.kolisavost_po != null && r.kolisavost_pred != null ? h("p", {}, r.kolisavost_po > r.kolisavost_pred * 1.05 ? L`Celek bude kolísat víc než teď.` : r.kolisavost_po < r.kolisavost_pred * .95 ? L`Celek bude klidnější než teď.` : L`Kolísání celku se skoro nezmění.`) : null);
  }
  amount.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(check, 300); }); check();
  return h("section", { class: "nakup", id: "nakup" }, h("form", { onsubmit: async e => {
    e.preventDefault(); btn.disabled = true; msg.textContent = "";
    try { await withAccount(() => post("moje", { ticker: d.ticker, horizont: horizon, tema: d.tema, typ: "mam", castka: +amount.value, datum: when.value || null, duvod: why.value, hranice: limit.value ? +limit.value : null })); location.hash = "#/moje"; }
    catch (x) { if (x.status !== 401) msg.textContent = x.message; } btn.disabled = false;
  } }, h("div", {}, h("h2", { id: "nakup-nadpis" }, L`Než koupíš`), h("p", { class: "mute" }, L`Vyplň to dřív, než pošleš peníze. Za půl roku si na důvod nevzpomeneš.`)),
    field(L`Kolik chceš vložit (${CUR})`, null, amount), field(L`Proč zrovna tahle firma`, null, why), field(L`Kdy si to znovu rozmyslím`, L`Když cena klesne o tolik procent. Není to pokyn k prodeji.`, limit), field(L`Den nákupu`, null, when), msg, h("div", {}, btn)), out);
}

let turn = 0, first = true;
// Části pod okrajem obrazovky vyjedou, až k nim člověk dojde. Bez animací jsou vidět rovnou.
const seen = calm || !window.IntersectionObserver ? null : new IntersectionObserver(list => list.forEach(e => { if (e.isIntersecting) { e.target.classList.add("je"); seen.unobserve(e.target); } }), { rootMargin: "0px 0px -8% 0px" });
function reveal() {
  if (!seen) return; seen.disconnect();
  root.querySelectorAll(".scena,.sheet section,.karta,.konec").forEach(e => { if (e.getBoundingClientRect().top > innerHeight) { e.classList.add("zjev"); seen.observe(e); } });
}
if (!calm && matchMedia("(hover:hover)").matches) { let wait; addEventListener("pointermove", e => { if (wait) return; wait = requestAnimationFrame(() => { wait = 0;
  document.querySelectorAll(".kouka").forEach(g => { const b = g.getBoundingClientRect(), x = e.clientX - b.x - b.width / 2, y = e.clientY - b.y - b.height / 2, k = 6 / Math.max(Math.hypot(x, y), 60); g.querySelectorAll(".zornice").forEach(c => { c.style.transform = `translate(${x * k}px,${y * k}px)`; }); }); }); }, { passive: true }); }
// Obrys stránky, než dorazí data: každá stránka má svůj tvar a u firmy je hned vidět, co člověk otevřel.
let opened = null;
function outline(name, args) {
  const bar = (w, hgt, cls = "") => h("i", { class: "obrys " + cls, style: `width:${w};height:${hgt}`, "aria-hidden": "true" }), wait = h("p", { class: "cekani mute small", role: "status" }, L`Načítám aktuální data…`);
  const row = () => h("div", { class: "obrys-radek" }, bar("38%", "1.375rem"), bar("7rem", "1.375rem"), bar("4.5rem", "1.375rem")), rows = n => h("div", { class: "karton" }, Array.from({ length: n }, row));
  if (name === "firma") {
    const code = (args[0] || "").toUpperCase(), f = opened?.ticker === code ? opened : recent().find(x => x.ticker === code);
    return [h("section", { class: "hero firmahl" }, h("div", { class: "wrap" }, h("p", { class: "zpet" }, h("a", { href: "#/firmy" }, L`← Firmy`)), h("div", { class: "dvoj" }, h("div", {}, h("h1", {}, f?.nazev || code), h("p", { class: "mute", style: "margin-top:.5rem" }, code), f?.cena != null ? h("p", { class: "cenovka" }, h("strong", {}, price(f.cena, f.mena)), move(f.zmena_1d)) : h("p", { class: "cenovka" }, bar("9rem", "2rem")), bar("20rem", "2.75rem")), h("div", { class: "bub velka" }, bar("70%", "3.25rem"), bar("90%", "1.25rem"), bar("100%", ".625rem"), wait)))), sheet(rows(4))];
  }
  const title = { firmy: L`Kdo dnes obstál`, trendy: L`Trendy`, moje: L`Tvoje akcie`, skore: L`Jak se mi daří` }[name];
  return [hero(title ? h("h1", {}, title) : bar("55%", "4.5rem"), h("div", { style: "margin-top:1.5rem" }, bar("32rem", "1.375rem")), wait), sheet(rows(6))];
}
async function route() {
  const me = ++turn; let name = "", args = [];
  try { [name = "", ...args] = location.hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent); } catch { name = "?"; }
  const active = "#/" + ({ tema: "trendy", firma: "firmy", denik: "moje", import: "moje" }[name] || name);
  document.querySelectorAll("nav a").forEach(a => a.getAttribute("href") === active ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  document.getElementById("hledat").style.visibility = ["", "firmy"].includes(name) ? "hidden" : "";
  const known = Object.hasOwn(pages, name), free = account.server && !account.jmeno, slow = setTimeout(() => { if (me !== turn || free) return; root.replaceChildren(...outline(name, args)); document.body.classList.remove("start"); scrollTo({ top: 0, behavior: "instant" }); }, 120);
  const later = setTimeout(() => { const n = root.querySelector(".cekani"); if (me === turn && n) n.textContent = L`Server se po delší pauze rozjíždí, chvilku to potrvá.`; }, 6000);
  let view;
  try { view = account.server && !account.jmeno && !["pozvanka", "obnova", "soukromi"].includes(name) ? closed() : known ? await pages[name](...args) : [hero(h("h1", {}, L`Tahle stránka neexistuje`), h("p", { style: "margin-top:1.625rem" }, go("#/", L`Na začátek`)))]; }
  catch (e) { if (e.status === 401 && account.server) { await loadAccount(); if (!account.jmeno) { clearTimeout(slow); if (me === turn) route(); return; } } view = [hero(h("h1", {}, L`Tohle se nepovedlo`), h("p", { class: "velke mute", style: "margin:1.25rem 0 1.75rem" }, e.message), h("div", { class: "row" }, h("button", { class: "btn", onclick: route }, L`Zkusit znovu`), go("#/", L`Na začátek`, true)))]; }
  clearTimeout(slow); clearTimeout(later); if (me !== turn) return;
  if (name !== "firma") delete document.body.dataset.zaver;
  root.replaceChildren(...view.flat(3).filter(Boolean)); document.body.classList.remove("start"); scrollTo({ top: 0, behavior: "instant" }); reveal();
  if (!calm && root.animate) root.animate([{ opacity: 0, transform: "translateY(12px)" }, { opacity: 1, transform: "none" }], { duration: 320, easing: "cubic-bezier(.2,.8,.3,1)" });
  const h1 = root.querySelector("h1"); document.title = name ? h1.textContent + " | Naysay" : L`Naysay: druhý názor, než koupíš akcii`;
  if (!first) { h1.tabIndex = -1; h1.focus({ preventScroll: true }); } first = false;
}
// Jazyk a měna se dají změnit v patičce. Stránka se načte znovu, aby se přepočítala všechna čísla.
function choices() {
  const names = new Intl.DisplayNames(LOCALE, { type: "currency" });
  byId("volby").replaceChildren(picker("jazyk", about.prepinac, LANG, LANGS.map(l => [l.kod, l.nazev])), picker("mena", L`Měna`, CUR, CURRENCIES.map(c => [c, c, names.of(c)])));
}
// Vlastní výběr místo výchozího z prohlížeče. Ovládá se myší i šipkami, Enter vybere, Esc zavře.
function picker(key, label, value, options) {
  let at = options.findIndex(o => o[0] === value), typed = "", timer;
  const list = h("ul", { class: "nabidka", role: "listbox", id: "vyber-" + key, "aria-label": label, hidden: true }), btn = h("button", { type: "button", role: "combobox", "aria-haspopup": "listbox", "aria-expanded": "false", "aria-controls": "vyber-" + key, "aria-label": `${label}: ${options[at].slice(1).join(" ")}` }, options[at][1]);
  const box = h("div", { class: "vyber" }, h("span", {}, label), h("div", {}, btn, list)), open = () => !list.hidden;
  const choose = v => { shut(); if (v !== value) { localStorage.setItem(key, v); location.reload(); } };
  const items = options.map(([v, t, more], i) => h("li", { role: "option", id: `vyber-${key}-${i}`, "aria-selected": String(v === value), onclick: () => choose(v), onpointermove: () => at !== i && mark(i) }, h("strong", {}, t), more ? h("span", {}, more) : null));
  list.append(...items);
  function mark(i) { at = (i + items.length) % items.length; items.forEach((e, n) => e.classList.toggle("tady", n === at)); btn.setAttribute("aria-activedescendant", items[at].id); items[at].scrollIntoView({ block: "nearest" }); }
  function shut() { list.hidden = true; btn.setAttribute("aria-expanded", "false"); btn.removeAttribute("aria-activedescendant"); }
  function show() {
    list.hidden = false; btn.setAttribute("aria-expanded", "true"); list.classList.remove("dolu");
    if (list.getBoundingClientRect().top < 8) list.classList.add("dolu"); // nahoře není místo
    mark(options.findIndex(o => o[0] === value));
  }
  btn.onclick = () => open() ? shut() : show();
  btn.onkeydown = e => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[e.key];
    if (step) { e.preventDefault(); open() ? mark(at + step) : show(); }
    else if (open() && (e.key === "Home" || e.key === "End")) { e.preventDefault(); mark(e.key === "Home" ? 0 : -1); }
    else if (open() && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); choose(options[at][0]); }
    else if (e.key === "Escape") shut();
    else if (e.key.length === 1 && e.key !== " " && !e.ctrlKey && !e.metaKey) {
      clearTimeout(timer); typed += e.key.toLowerCase(); timer = setTimeout(() => { typed = ""; }, 700);
      const i = options.findIndex(o => o.slice(1).some(t => t.toLowerCase().startsWith(typed))); if (i >= 0) { if (!open()) show(); mark(i); }
    }
  };
  box.addEventListener("focusout", e => { if (!box.contains(e.relatedTarget)) shut(); });
  list.addEventListener("pointerdown", e => e.preventDefault()); // ať tlačítko neztratí zaměření
  return box;
}
// Pevné texty z index.html.
if (!CZECH) {
  document.documentElement.lang = LANG;
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n; (n = walk.nextNode());) { const t = n.data.trim(); if (/\p{L}{2}/u.test(t) && n.parentElement.tagName !== "SCRIPT") n.data = n.data.replace(t, () => N(t)); }
  for (const e of document.querySelectorAll("[aria-label]")) e.setAttribute("aria-label", N(e.getAttribute("aria-label")));
  const m = document.querySelector("meta[name=description]"); m.content = N(m.content);
}
choices();
document.getElementById("hledat").append(finder(L`Najít firmu`));
addEventListener("hashchange", route); loadAccount().then(route);
root.addEventListener("focusin", e => { if (e.target.closest(".hero") && scrollY > 80 && e.target.matches(":focus-visible")) scrollTo({ top: 0 }); });
