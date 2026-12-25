"use strict";
const root = document.getElementById("app"), NS = "http://www.w3.org/2000/svg";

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
const nf = (x, d = 0) => x.toLocaleString("cs-CZ", { maximumFractionDigits: d, minimumFractionDigits: d });
const pct = (x, sign = true) => x == null ? "neznámé" : (sign && x > 0.004 ? "+" : "") + nf(Math.abs(x) < 0.005 ? 0 : x * 100).replace("-", "−") + " %";
const den = d => d ? new Date(d.length === 10 ? d + "T12:00" : d).toLocaleDateString("cs-CZ") : "";
const cas = d => d ? new Date(d).toLocaleString("cs-CZ", { day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" }) : "";
const big = x => x == null ? "neznámé" : Math.abs(x) >= 1e12 ? nf(x / 1e12, 2) + " bil." : Math.abs(x) >= 1e9 ? nf(x / 1e9, 1) + " mld." : nf(x / 1e6) + " mil.";
const safe = u => /^https?:\/\//.test(u) ? u : null;
const GO = "Stojí za úvahu", WAIT = "Zatím počkat", NO = "Spíš ne", NONE = "Málo údajů";
const CLS = { [GO]: "go", [WAIT]: "wait", [NO]: "no" };
const kc = x => nf(Math.round(x)).replace("-", "−") + " Kč";
const put = (el, ...k) => el.replaceChildren(...k.flat(4).filter(Boolean));
const calm = matchMedia("(prefers-reduced-motion:reduce)").matches;

async function api(path, opt = {}) {
  let r;
  try { r = await fetch("/api/" + path, { ...opt, headers: { "Content-Type": opt.body instanceof Blob ? "application/octet-stream" : "application/json", "X-Kompas": "1" } }); }
  catch { throw new Error(account.server ? "Kompas teď neodpovídá. Zkontroluj připojení a zkus to za chvíli." : "Aplikace neběží. Spusť ji znovu a obnov stránku."); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(typeof data.detail === "string" ? data.detail : "Něco se nepovedlo. Zkus to znovu."), { status: r.status });
  return data;
}
const post = (p, b = {}) => api(p, { method: "POST", body: JSON.stringify(b) });

// Lidská věta, za kterou se skrývá odborné vysvětlení. Myší stačí najet, na mobilu a z klávesnice se otevře stiskem.
const src = (t, u) => h("a", { href: u, target: "_blank", rel: "noopener noreferrer" }, t);
let tips = 0, closeTip = null;
function tip(text, ...detail) {
  const id = "tip" + ++tips, pop = h("span", { class: "tip-box", id, hidden: true }, detail);
  let pinned = false;
  const btn = h("button", { type: "button", class: "vysvetli", "aria-expanded": "false", "aria-controls": id, onclick: () => { if (pinned) return hide(); show(); pinned = true; } }, text);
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
  kontroly: ["Piotroského F-skóre: devět otázek ano/ne nad účetnictvím, třeba jestli firma vydělává, splácí dluh a zlepšuje se. ", src("Zdroj", "https://en.wikipedia.org/wiki/Piotroski_F-score")],
  zisk: ["Hrubý zisk dělený celkovým majetkem firmy. Firmy, kde vychází vysoko, měly v průměru lepší výnosy. ", src("Zdroj", "https://www.nber.org/papers/w15940")],
  potize: ["Altmanovo skóre Z″. Pod 1,1 je riziko potíží, nad 2,6 bezpečné pásmo. Vzorec: 6,56 × pracovní kapitál / aktiva + 3,26 × nerozdělený zisk / aktiva + 6,72 × EBIT / aktiva + 1,05 × vlastní kapitál / závazky. U energetik a nemovitostí bývá nízké běžně. ", src("Zdroj", "https://en.wikipedia.org/wiki/Altman_Z-score")],
  cena: ["Hodnota celé firmy (EV) dělená provozním ziskem před odpisy (EBITDA). EV = tržní hodnota + dluh − hotovost. Porovnává se se vzorkem zhruba 150 velkých firem ze všech oborů. Menší číslo znamená levnější firmu. ", src("Zdroj", "https://ideas.repec.org/a/cup/jfinqa/v46y2012i06p1629-1650_00.html")],
  hotovost: ["Hodnota celé firmy včetně dluhu (EV) dělená volnou hotovostí, tedy penězi, které zbydou po provozu a investicích. Menší číslo znamená levnější firmu. ", src("Zdroj", "https://alphaarchitect.com/wp-content/uploads/2022/11/AAJPMFall12AnalyzingValuationMeasures.pdf")],
  trend: ["Momentum: výnos za 12 měsíců minus výnos světového trhu. Poslední měsíc se vynechává, protože krátké výkyvy se často vracejí. ", src("Zdroj", "https://link.springer.com/10.1007/s11408-022-00417-8")],
  banka: ["Zdraví: návratnost vlastního kapitálu (ROE) a majetku (ROA). Ocenění: cena proti ročnímu zisku (P/E) a proti účetní hodnotě (P/B)."],
  kolisani: ["Roční volatilita. Spojuje poslední týdny (EWMA, λ = 0,94) s průměrem za dva roky."],
  rozpeti: ["Rozpětí = cena × e^(±1,28 × kolísavost × √čas). Na zhruba stovce dnes existujících firem od prosince 2018 vyšlo na měsíc v 81 % případů, na půl roku v 81 % a na rok v 78 %. V nejhorší desetině období se na měsíc trefilo jen 54 %."],
};

// Spojnicový graf s jednou osou; cone = pravděpodobné rozpětí vpravo od poslední ceny.
function chart(lines, { unit = "", cone, label, fmt = v => nf(v, v < 20 ? 2 : 0), left = 40 }) {
  lines = lines.filter(l => l.data.length > 1);
  if (!lines.length) return h("p", { class: "mute" }, "Pro graf chybí data.");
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
    svg.append(s("text", { x: X(v), y: H - 6, "text-anchor": i === 0 ? "start" : i === n ? "end" : "middle" }, new Date(v).toLocaleDateString("cs-CZ", { month: "numeric", year: "numeric" })));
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
  return [m.demo && h("p", { class: "note" }, "Ukázkový režim: všechna čísla a zprávy jsou simulované."),
    m.zastarale && h("p", { class: "note" }, `Pozor, poslední dostupné ceny jsou z ${den(m.ceny_k)}.`)];
}
function status(m) {
  document.getElementById("stav").replaceChildren(...[`Ceny k ${den(m.ceny_k)}, staženo ${cas(m.stazeno)}. `, h("button", { class: "odkaz", onclick: async e => { e.target.disabled = true; await post("obnovit"); route(); } }, "Stáhnout znovu")]);
}
function facts(list) {
  if (!list.length) return h("p", { class: "mute" }, "AI nenašla žádné tvrzení, které by šlo doložit odkazem.");
  const sm = { pro: "Pro", proti: "Proti", neutralni: "Neutrální" };
  return list.map(f => h("div", { class: "zprava" }, f.tvrzeni, " ", h("a", { href: safe(f.url), target: "_blank", rel: "noopener noreferrer" }, "Zdroj"),
    h("span", { class: "cap" }, [sm[f.smer], f.datum].filter(Boolean).join(" · "))));
}
const bullets = (title, items) => items.length ? h("div", {}, h("h3", {}, title), h("ul", {}, items.map(x => h("li", {}, x)))) : null;
const firmLinks = list => list.length ? h("ul", {}, list.map(f => h("li", {}, /^[A-Za-z0-9][A-Za-z0-9.\-]{0,14}$/.test(f.ticker) ? h("a", { href: "#/firma/" + f.ticker }, f.nazev) : f.nazev, ": " + f.proc))) : null;

function researchView(typ, v) {
  if (typ === "objevy") return v.temata.map(t => h("div", { class: "objev" }, h("h3", {}, t.nazev), h("p", {}, t.proc_prave_ted), facts(t.fakta),
    h("p", { style: "margin-top:12px" }, h("strong", {}, `Odhad AI: ${t.pravdepodobnost} %`), ", že zájem bude za rok vyšší. Hlavní riziko: " + t.hlavni_riziko), firmLinks(t.firmy)));
  const est = typ === "firma" ? ", že akcie za rok překoná světový trh." : ", že zájem o téma bude za rok vyšší.";
  return [h("p", {}, v.shrnuti), h("h3", {}, "Doložená fakta"), facts(v.fakta),
    h("p", { style: "margin-top:16px" }, h("strong", {}, `Odhad AI: ${v.pravdepodobnost} %`), est + " Je to názor, ne změřená hodnota."),
    typ === "firma" ? [h("p", {}, v.vazba_na_tema), h("div", { class: "cols" }, bullets("Důvody pro", v.duvody_pro), bullets("Důvody proti", v.duvody_proti), bullets("Co by změnilo názor", v.co_by_zmenilo_nazor))]
      : [h("p", {}, v.vyhled), bullets("Co by téma mohlo zastavit", v.co_by_to_zastavilo), v.firmy.length ? h("h3", { style: "margin-top:16px" }, "Firmy podle AI") : null, firmLinks(v.firmy)]];
}
function research(typ, id, tema, saved, title, intro) {
  const box = h("section", { class: "ai" }), body = h("div", {}), msg = h("div", {});
  const btn = h("button", { class: "btn", onclick: go }, saved ? "Zjistit znovu" : "Spustit rešerši");
  async function go() {
    btn.disabled = true; btn.textContent = "Hledám a ověřuji…";
    msg.replaceChildren(h("p", { class: "mute" }, "Může to trvat několik minut. Stránku nech otevřenou."));
    try { show(await withAccount(() => post("reserse", { typ, id, tema }))); msg.replaceChildren(); }
    catch (e) { msg.replaceChildren(h("p", { class: "note err" }, e.message)); }
    btn.disabled = false; btn.textContent = "Zjistit znovu";
  }
  function show(r) {
    body.replaceChildren(...[researchView(typ, r.vysledek)].flat(3).filter(Boolean),
      h("p", { class: "mute small", style: "margin-top:16px" }, `Rešerše z ${den(r.datum)}, cena přibližně ${nf(r.cena_usd, 2)} USD.` + (r.zahozeno ? ` Vyřazeno tvrzení bez ověřeného odkazu: ${r.zahozeno}.` : "")));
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
  byId("ucet").textContent = account.jmeno || "Přihlásit";
  document.body.classList.toggle("zavreno", account.server && !account.jmeno);
  byId("soukromi").hidden = !account.server;
  if (account.server) { byId("ucet-kde").textContent = "Účet drží tvoje akcie, rešerše a připojení ke Claudovi."; byId("heslo-rada").textContent = "Aspoň 8 znaků. Když ho zapomeneš, nové ti umožní nastavit správce."; byId("klic-kde").textContent = "Rešerše se platí z tvého účtu u Anthropicu, předplatné Claude se na ni nevztahuje. Klíč prochází přes server Kompasu, ale nikam se neukládá. Server se při nečinnosti uspává, pak ho vložíš znovu."; }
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
function askLogin(fresh = false, invite = "") {
  const d = byId("prihlaseni"), mode = f => { fresh = f; byId("prihlas-nadpis").textContent = f ? "Založit účet" : "Přihlášení"; d.querySelector(".btn").textContent = f ? "Založit účet" : "Přihlásit";
    byId("prihlas-prepnout").textContent = f ? "Už účet mám" : "Nemám účet, založit"; byId("heslo-rada").hidden = !f; byId("prihlas-prepnout").hidden = account.server && !invite; byId("heslo").autocomplete = f ? "new-password" : "current-password"; d.querySelector("[role=alert]").textContent = ""; };
  mode(fresh); byId("prihlas-prepnout").onclick = () => mode(!fresh);
  return modal(d, "prihlas-zavrit", () => post(fresh ? "registrace" : "prihlaseni", { jmeno: byId("jmeno").value, heslo: byId("heslo").value, ...(fresh && invite ? { pozvanka: invite } : {}) }));
}
const askKey = () => modal(byId("klic"), "klic-zavrit", () => post("klic", { klic: byId("klic-hodnota").value }));
const goMine = () => { location.replace("#/moje"); };
// Kompas na internetu je jen pro pozvané, bez přihlášení se ukáže tohle.
const closed = () => [hero(h("h1", {}, "Než koupíš, zeptej se."), h("p", { class: "velke mute", style: "margin:20px 0 30px" }, "Kompas ti dá druhý názor na akcii a pohlídá, co už máš. Zatím je jen pro pozvané."),
  h("div", { class: "row" }, h("button", { class: "btn", onclick: async () => { if (await askLogin()) route(); } }, "Přihlásit"), go("#/pozvanka", "Mám pozvánku", true)), h("p", { class: "zkus" }, "Zapomenuté heslo? Napiš tomu, kdo tě pozval, pošle ti odkaz na nové."))];
// Vstup s kódem z odkazu. Kód se po použití z adresy smaže.
function codePage(title, text, code, label, button, run) {
  const input = h("input", { value: code || "", autocomplete: "off", maxlength: 200, required: true }), msg = h("p", { class: "chyba", role: "alert" }), btn = h("button", { class: "btn" }, button);
  return [hero(h("h1", {}, title), h("p", { class: "velke mute", style: "margin-top:20px" }, text)), sheet(h("form", { class: "uzky", onsubmit: async e => { e.preventDefault(); btn.disabled = true; msg.textContent = ""; try { await run(input.value.trim()); } catch (x) { msg.textContent = x.message; } btn.disabled = false; } }, code ? null : field(label, null, input), ...(run.fields || []), msg, h("div", {}, btn)))];
}
const secret = (label, note, auto = "current-password") => { const i = h("input", { type: "password", maxlength: 200, required: true, autocomplete: auto }); return [i, field(label, note, i)]; };
async function saveFile(path, opt) {
  const r = await fetch("/api/" + path, { ...opt, headers: { "Content-Type": "application/json", "X-Kompas": "1" } });
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || "Stažení se nepovedlo.");
  const a = h("a", { href: URL.createObjectURL(await r.blob()), download: /filename="(.+?)"/.exec(r.headers.get("Content-Disposition"))?.[1] || "kompas.json" }); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1e4);
}
// Heslo, vlastní data a smazání účtu.
function accountTools() {
  const [old, oldF] = secret("Současné heslo"), [fresh, freshF] = secret("Nové heslo", "Aspoň 8 znaků. Odhlásí tě to na ostatních zařízeních.", "new-password"), [sure, sureF] = secret("Heslo pro potvrzení"), msg = h("p", { class: "chyba", role: "alert" }), msg2 = h("p", { class: "chyba", role: "alert" }), msg3 = h("p", { class: "chyba", role: "alert" });
  const send = (out, run) => async e => { e.preventDefault(); out.textContent = ""; try { await run(); } catch (x) { out.textContent = x.message; } };
  return h("section", {}, head("Heslo a data"), h("details", { class: "nastaveni" }, h("summary", {}, "Změnit heslo"), h("form", { class: "uzky", onsubmit: send(msg, async () => { await post("ucet/heslo", { heslo: old.value, nove: fresh.value }); old.value = fresh.value = ""; msg.textContent = "Heslo je změněné."; }) }, oldF, freshF, msg, h("div", {}, h("button", { class: "btn" }, "Změnit heslo")))),
    h("details", { class: "nastaveni" }, h("summary", {}, "Stáhnout moje data"), h("p", {}, "Soubor se vším, co je u tvého účtu uložené: nákupy, důvody, rešerše."), h("button", { class: "btn line", onclick: send(msg3, () => saveFile("ucet/data")) }, "Stáhnout"), msg3),
    account.spravce ? null : h("details", { class: "nastaveni" }, h("summary", {}, "Smazat účet"), h("form", { class: "uzky", onsubmit: send(msg2, async () => { if (!confirm("Opravdu smazat účet i se všemi akciemi a rešeršemi? Vrátit to nejde.")) return; await post("ucet/smazat", { heslo: sure.value }); await loadAccount(); location.hash = "#/"; route(); }) }, h("p", {}, "Smaže účet i všechno, co k němu patří. Vrátit to nejde."), sureF, msg2, h("div", {}, h("button", { class: "btn" }, "Smazat účet")))));
}
// Pozvánky a účty, vidí jen správce.
async function ownerTools() {
  const box = h("section", {}), link = h("div", { "aria-live": "polite" }), [pw, pwF] = secret("Tvoje heslo"), backupMsg = h("p", { class: "chyba", role: "alert" });
  const show = (text, kind, code) => { const url = `${location.origin}/#/${kind}/${code}`, copy = h("button", { class: "btn", type: "button", onclick: async () => { try { await navigator.clipboard.writeText(url); copy.textContent = "Zkopírováno"; } catch { copy.textContent = "Označ a zkopíruj ručně"; } } }, "Zkopírovat odkaz"); put(link, h("div", { class: "odkaz-box" }, h("p", {}, text), h("code", {}, url), h("div", {}, copy))); };
  const draw = async () => {
    const d = await api("sprava"), who = h("input", { maxlength: 60, placeholder: "Třeba Petr" });
    const act = f => async e => { e.preventDefault(); try { await f(); } catch (x) { put(link, h("p", { class: "chyba" }, x.message)); } };
    put(box, head("Pozvaní lidé", "Každý odkaz platí pro jednoho člověka a 14 dní."), h("form", { class: "uzky", onsubmit: act(async () => { const name = who.value.trim(), r = await post("sprava/pozvanka", { pro: name }); await draw(); show(`Pošli tenhle odkaz${name ? " (pro: " + name + ")" : ""}. Znovu už ho neukážu.`, "pozvanka", r.kod); }) }, field("Pro koho", "Jen pro tvůj přehled.", who), h("div", {}, h("button", { class: "btn" }, "Vytvořit pozvánku"))), link,
      h("ul", { class: "lide" }, d.ucty.map(u => h("li", {}, h("strong", {}, u.jmeno), h("span", { class: "mute" }, u.spravce ? "správce" : u.od ? "od " + den(u.od.slice(0, 10)) : ""), u.spravce ? null : h("span", {}, h("button", { class: "odkaz", onclick: act(async () => { const r = await post("sprava/obnova/" + u.id); show(`Odkaz na nové heslo pro: ${u.jmeno}. Platí dva dny a jen jednou. Pošli ho jen tomu, komu účet patří.`, "obnova", r.kod); }) }, "Nové heslo"), " ", h("button", { class: "odkaz", onclick: act(async () => { if (confirm(`Smazat účet ${u.jmeno} i se všemi daty?`)) { await api("sprava/ucet/" + u.id, { method: "DELETE" }); await draw(); } }) }, "Smazat")))),
        d.pozvanky.map(p => h("li", {}, h("span", {}, p.pro || "Pozvánka"), h("span", { class: "mute" }, "čeká, platí do " + den(p.do.slice(0, 10))), h("button", { class: "odkaz", onclick: act(async () => { await api("sprava/pozvanka/" + p.id, { method: "DELETE" }); await draw(); }) }, "Zrušit")))),
      h("details", { class: "nastaveni" }, h("summary", {}, "Stáhnout zálohu"), h("form", { class: "uzky", onsubmit: act(async () => { backupMsg.textContent = ""; try { await saveFile("sprava/zaloha", { method: "POST", body: JSON.stringify({ heslo: pw.value }) }); } catch (x) { backupMsg.textContent = x.message; } }) }, h("p", {}, "Bezplatná databáze zálohy skoro nedrží, tak si ji jednou za čas stáhni. Obsahuje nákupy všech lidí, proto ji nikomu neposílej."), pwF, backupMsg, h("div", {}, h("button", { class: "btn line" }, "Stáhnout zálohu")))));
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
const newsView = d => h("section", {}, h("div", { class: "nad" }, h("h2", {}, "Poslední zprávy")), d.chyba ? h("p", { class: "mute" }, d.chyba) : !d.zpravy.length ? h("p", { class: "mute" }, "Za posledních 30 dní jsem nic nenašel.")
  : d.zpravy.map(n => h("div", { class: "zprava" }, h("a", { href: safe(n.url), target: "_blank", rel: "noopener noreferrer" }, n.titulek), h("span", { class: "cap" }, [n.zdroj, den(n.datum)].filter(Boolean).join(" · ")))));

// Hledání firmy s našeptávačem. Jde ovládat myší i šipkami.
let searches = 0;
function finder(placeholder, choose) {
  const id = "naseptavac" + ++searches, list = h("ul", { class: "navrhy", id, role: "listbox", hidden: true });
  const inp = h("input", { placeholder, "aria-label": "Název nebo zkratka firmy", role: "combobox", "aria-expanded": "false", "aria-controls": id, "aria-autocomplete": "list", autocomplete: "off", maxlength: 60 });
  let timer, ask = 0, items = [], at = -1;
  const close = () => { list.hidden = true; items = []; at = -1; inp.setAttribute("aria-expanded", "false"); inp.removeAttribute("aria-activedescendant"); };
  const open = t => { ask++; clearTimeout(timer); inp.value = ""; close(); inp.blur(); if (choose) return choose(t); location.hash = "#/firma/" + encodeURIComponent(t); };
  const say = t => { list.replaceChildren(h("li", { class: "mute" }, t)); list.hidden = false; };
  async function load() {
    const me = ++ask, q = inp.value.trim();
    if (q.length < 2) { close(); return []; }
    try {
      const res = await api("hledat?q=" + encodeURIComponent(q)), got = res.firmy;
      if (me !== ask) return [];
      close(); items = got;
      if (!got.length) { say(res.fond ? "Tohle je fond. Fondy nehodnotím, široký světový fond beru jako laťku, kterou má každá firma překonat." : "Takovou firmu jsem na burze nenašel. Zkus zkratku, třeba CEZ."); return []; }
      list.replaceChildren(...got.map((f, i) => h("li", { role: "option", id: `${id}-${i}`, "aria-selected": "false", onpointerdown: e => { e.preventDefault(); open(f.ticker); } }, h("strong", {}, f.nazev), h("span", { class: "cap" }, [f.ticker, f.burza].filter(Boolean).join(", ")))));
      list.hidden = false; inp.setAttribute("aria-expanded", "true");
      return got;
    } catch (e) { if (me === ask) say(e.message); return []; }
  }
  inp.addEventListener("input", () => { clearTimeout(timer); ask++; timer = setTimeout(load, 250); });
  inp.addEventListener("blur", () => { ask++; clearTimeout(timer); close(); });
  inp.addEventListener("keydown", e => {
    if (e.key === "Escape") close();
    if (!items.length || !["ArrowDown", "ArrowUp"].includes(e.key)) return;
    e.preventDefault(); at = (at + (e.key === "ArrowDown" ? 1 : items.length - (at < 0 ? 0 : 1))) % items.length;
    [...list.children].forEach((li, i) => li.setAttribute("aria-selected", String(i === at))); inp.setAttribute("aria-activedescendant", `${id}-${at}`);
  });
  return h("form", { class: "hledat", role: "search", onsubmit: async e => {
    e.preventDefault(); clearTimeout(timer);
    const pick = items[Math.max(at, 0)] || (await load())[0];
    if (pick) open(pick.ticker);
  } }, inp, h("button", { class: "btn" }, choose ? "Vybrat" : "Zeptat se"), list);
}

// --- číselník: každý bod je skutečná firma, úhel je její hodnocení 0 až 100 --------
function dial(label) {
  const C = 300, B = 300, box = h("figure", { class: "ciselnik" }), svg = s("svg", { viewBox: "4 -10 592 378", role: "img", "aria-label": label });
  const at = (v, r) => { const a = Math.PI * (1 - v / 100); return [C + r * Math.cos(a), B - r * Math.sin(a)]; };
  // Vějíř: 32 paprsků po třech bodech hodnocení, každá firma obsadí nejbližší volné místo na svém paprsku.
  const RAYS = 32, spot = (i, k) => at((i + .5) * 100 / RAYS, 150 + k * 19), big = k => 5.2 + k * .42, fan = s("g", { class: "pole-bodu" });
  for (let i = 0; i < RAYS; i++) for (let k = 0; k < 7; k++) { const [x, y] = spot(i, k); fan.append(s("circle", { cx: x, cy: y, r: big(k) })); }
  const dots = s("g", {}), needle = s("path", { class: "ruc", d: `M${C - 9} ${B}L${C} ${B - 128}L${C + 9} ${B}A9 9 0 0 1 ${C - 9} ${B}Z`, style: `transform-origin:${C}px ${B}px;transform:rotate(-90deg)` });
  const name = s("text", { x: C, y: B + 40, "text-anchor": "middle", class: "jm" }), sub = s("text", { x: C, y: B + 64, "text-anchor": "middle" });
  for (const [v, t] of [[21, "ne"], [51, "počkat"], [80, "ano"]]) { const [x, y] = at(v, 290); svg.append(s("text", { x, y, "text-anchor": v < 40 ? "end" : v > 60 ? "start" : "middle", class: "kde" }, t)); }
  svg.append(fan, dots, needle, name, sub); box.append(svg);
  const point = (v, a, b) => { needle.style.transform = `rotate(${(v ?? 0) * 1.8 - 90}deg)`; name.textContent = a; sub.textContent = b; };
  function draw(list, h0, own) {
    const z = f => f.zavery[h0], rest = () => own && point(z(own).body, z(own).body == null ? "Nevím" : `${nf(z(own).body)} ze 100`, own.nazev), put = [];
    dots.replaceChildren(...list.filter(f => z(f).body != null && f.ticker !== own?.ticker).sort((a, b) => a.ticker < b.ticker ? -1 : 1).map(f => {
      const i = Math.min(RAYS - 1, Math.floor(z(f).body / 100 * RAYS)), k = put[i] = (put[i] ?? -1) + 1, [x, y] = spot(i, k), c = s("circle", { cx: x, cy: y, r: big(k), class: "f " + CLS[z(f).zaver] });
      c.addEventListener("pointerenter", () => { box.dataset.dotek = 1; point(z(f).body, f.nazev, z(f).zaver); }); c.addEventListener("pointerleave", () => rest());
      c.addEventListener("click", () => { location.hash = "#/firma/" + f.ticker; });
      return c;
    }));
    rest();
  }
  return { box, draw, point };
}

const SHORT = ["Na měsíc", "Na půl roku", "Na rok a déle"];
let horizon = localStorage.getItem("horizont");
const fixHorizon = list => { if (!list.includes(horizon)) horizon = list[2]; };
function horizons(list, cb) {
  fixHorizon(list);
  const seg = h("div", { class: "seg", role: "group", "aria-label": "Na jak dlouho chceš investovat" }, list.map((x, i) => h("button", { "aria-pressed": String(x === horizon), onclick: e => {
    horizon = x; localStorage.setItem("horizont", x); [...seg.children].forEach(b => b.setAttribute("aria-pressed", String(b === e.target))); cb(); } }, SHORT[i])));
  return seg;
}
const firmRow = (f, inTheme) => h("a", { class: "firma", href: `#/firma/${f.ticker}${f.tema ? "/" + f.tema : ""}` }, h("span", {}, h("strong", {}, f.nazev), h("span", { class: "cap" }, inTheme ? f.vazba : f.tema_nazev)),
  h("span", { class: "proc" }, f.zavery[horizon].proc), h("span", { class: "n" }, pct(f.zmena_3m), h("span", { class: "cap" }, "za 3 měsíce")));
const sorted = (list, v) => list.filter(f => f.zavery[horizon].zaver === v).sort((a, b) => (b.zavery[horizon].body || 0) - (a.zavery[horizon].body || 0));
function firmGroups(list, inTheme) {
  return [GO, WAIT, NO, NONE].map((v, i) => {
    const g = sorted(list, v), n = inTheme ? 20 : i ? 5 : 20;
    if (!g.length) return i ? null : h("div", { class: "skupina" }, h("h3", {}, GO, h("span", {}, "0")), h("p", { class: "mute" }, "Na tuhle dobu dnes neobstála žádná. I to je odpověď."));
    return h("div", { class: "skupina" }, h("h3", {}, v, h("span", {}, String(g.length))), g.slice(0, n).map(f => firmRow(f, inTheme)),
      g.length > n ? h("button", { class: "btn line", onclick: e => e.target.replaceWith(...g.slice(n).map(f => firmRow(f, inTheme))) }, `Zobrazit dalších ${g.length - n}`) : null);
  });
}
const hero = (...k) => h("section", { class: "hero" }, h("div", { class: "wrap" }, k));
const sheet = (...k) => h("div", { class: "sheet" }, h("div", { class: "wrap" }, k));
const head = (t, p, side) => h("div", { class: "nad" }, h("div", {}, h("h2", {}, t), p ? h("p", { class: "mute velke" }, p) : null), side);
const bars = (own, fund, name) => { const m = Math.max(own, fund, 1); return [[name, own, ""], ["Světový fond", fund, "fond"]].map(([t, v, c]) => h("div", { class: "pruh " + c }, h("span", {}, `${t}: ${kc(-v)}`), h("b", { style: `width:${v / m * 100}%` }))); };
const field = (t, note, el) => h("label", {}, t, note ? h("small", {}, note) : null, el);
const go = (hash, t, line) => h("a", { class: "btn" + (line ? " line" : ""), href: hash }, t);
const isoDay = () => new Date(Date.now() - new Date().getTimezoneOffset() * 6e4).toISOString().slice(0, 10);

const pages = {
  // Úvod se kreslí hned a data se doplní, takže se dá psát dřív, než se cokoli stáhne.
  ""() {
    const d0 = dial("Číselník hodnocení sledovaných firem"), today = h("section", {}, h("h2", { class: "nacita" }, "Procházím dnešní trh…"));
    const no = h("div", { class: "vzorek" }), loss = h("div", { class: "vzorek" }), score = h("div", { class: "vzorek" });
    d0.point(0, "Měřím trh", "chvilku to trvá"); for (const b of [no, loss, score]) b.append(h("p", { class: "mute nacita" }, "Načítám dnešní příklad…"));
    const show = (t, p, el) => h("div", { class: "dukaz" }, h("div", {}, h("h3", {}, t), h("p", { class: "velke" }, p)), el);
    const fail = e => put(today, h("h2", {}, "Data se nepodařilo stáhnout"), h("p", {}, e.message), h("p", {}, h("button", { class: "btn", onclick: route }, "Zkusit znovu")));
    api("firmy").then(async d => {
      status(d.meta);
      const list = h("div", {}), title = h("h2", {});
      const draw = () => {
        const yes = sorted(d.firmy, GO), nope = sorted(d.firmy, NO), k = yes.length;
        put(title, k ? `Dnes ${k === 1 ? "obstála jediná" : k < 5 ? `obstály jen ${k}` : `obstálo ${k}`} z ${d.firmy.length} firem.` : `Dnes neobstála ani jedna z ${d.firmy.length} firem.`);
        put(list, yes.slice(0, 6).map(f => firmRow(f)), h("p", { style: "margin-top:28px" }, go("#/firmy", "Všechny firmy", true)));
        d0.draw(d.firmy, horizon);
        const wait = sorted(d.firmy, WAIT), tour = [nope.at(-1), wait[0], yes[0]].filter(Boolean), known = ["TSLA", "PLTR", "NVDA", "INTC"].map(t => nope.find(f => f.ticker === t)).find(Boolean) || nope[0];
        delete d0.box.dataset.dotek;
        tour.forEach((f, i) => setTimeout(() => d0.box.isConnected && !d0.box.dataset.dotek && d0.point(f.zavery[horizon].body, f.nazev, f.zavery[horizon].zaver), calm ? 0 : i * 2200));
        if (known) put(no, h("span", { class: "cap" }, known.nazev + ", " + SHORT[d.horizonty.indexOf(horizon)].toLowerCase()), h("strong", { class: "v" }, NO + "."), h("p", {}, known.zavery[horizon].proc), h("p", {}, h("a", { href: "#/firma/" + known.ticker }, "Celý rozbor")));
      };
      const pick = horizons(d.horizonty, draw); draw();
      put(today, banners(d.meta), h("div", { class: "nad" }, title, pick), list);
      const f = sorted(d.firmy, GO)[0] || d.firmy[0], n = await post("nakup", { ticker: f.ticker, castka: 10000 });
      if (n.ztrata_spatny_rok != null) put(loss, h("span", { class: "cap" }, "Vložíš 10 000 Kč a přijde špatný rok"), bars(-n.ztrata_spatny_rok, -n.ztrata_fond, f.nazev));
      const k = await api("skore");
      const first = k.od && new Date(new Date(k.od + "T12:00").getTime() + 31 * 864e5);
      put(score, h("strong", { class: "v" }, k.od ? `${nf(k.zaveru)} uložených závěrů` : "Zatím nic uloženého"), h("p", {}, k.od ? `Zapisuju je od ${den(k.od)}. ${first > new Date() ? `První vyhodnocení bude kolem ${first.toLocaleDateString("cs-CZ")}.` : ""}` : ""), h("p", {}, h("a", { href: "#/skore" }, "Jak se mi daří")));
    }).catch(fail);
    return [h("section", { class: "hero uvod" }, h("div", { class: "wrap" }, h("div", {}, h("h1", {}, "Než koupíš, zeptej se."), h("p", { class: "velke" }, "Kompas ti dá druhý názor. Vysvětlí proč, spočítá, co můžeš ztratit, a klidně řekne ne."),
        finder("Na jakou firmu myslíš?"), h("p", { class: "zkus" }, "Třeba", [["ČEZ", "CEZ.PR"], ["Nvidia", "NVDA"], ["Komerční banka", "KOMB.PR"]].map(([n, t]) => h("a", { href: "#/firma/" + t }, n)))), d0.box)),
      sheet(today, h("section", {}, h("div", { class: "nad" }, h("h2", {}, "Tip dostaneš všude. Tady dostaneš i brzdu.")),
        show("Řekne i ne.", "Drahá nebo rozkolísaná firma neprojde, i když o ní všichni píšou.", no),
        show("Ukáže ztrátu v korunách.", "Dřív než výdělek uvidíš, kolik by tě stál špatný rok. A kolik by stál obyčejný fond.", loss),
        show("Hlídá, co už máš.", "Napíšeš, proč kupuješ a kdy si to rozmyslíš. Když ta chvíle přijde, připomene ti to.", h("div", { class: "vzorek" }, h("span", { class: "cap" }, "Příklad"), h("strong", { class: "v" }, "Je 27 % pod nákupem."), h("p", {}, "Tvoje hranice byla 25 %. Platí ještě tvůj důvod ke koupi?"), h("p", {}, h("a", { href: "#/moje" }, "Přidat svoje akcie")))),
        show("Počítá vlastní chyby.", "Každý závěr se uloží a už se nemění. Časem uvidíš, jestli má cenu mě poslouchat.", score))),
      h("section", { class: "zaver flood" }, h("div", { class: "wrap" }, h("h2", {}, "Nejdřív plán, potom akcie."), h("p", { class: "velke" }, "Zjisti, jakou máš šanci dojít ke svému cíli s obyčejným světovým fondem. Teprve pak má smysl přidávat jednotlivé firmy."), go("#/plan", "Spočítat můj plán")))];
  },
  async firmy() {
    const d = await api("firmy"); status(d.meta);
    const box = h("div", {}), dl = dial("Hodnocení sledovaných firem"), draw = () => { put(box, firmGroups(d.firmy)); dl.draw(d.firmy, horizon); const k = sorted(d.firmy, GO).length; dl.point(80, `${k} z ${d.firmy.length}`, GO.toLowerCase()); }, pick = horizons(d.horizonty, draw); draw();
    return [hero(h("div", { class: "dvoj" }, h("div", {}, h("h1", {}, "Kdo dnes obstál"), h("p", { class: "velke mute", style: "margin:20px 0 26px" }, "Firmy z deseti témat, která teď hýbou světem. Hledáš jinou? Napiš ji do hledání."), finder("Najít firmu"), h("div", { style: "margin-top:26px" }, pick)), dl.box)),
      sheet(banners(d.meta), box, h("p", { class: "mute small", style: "margin-top:32px" }, "Pořadí vychází z čísel, ne z doporučení. U každé firmy si projdi, co mluví proti." + (d.chybi.length ? " Ceny chybí pro: " + d.chybi.join(", ") + "." : "")))];
  },
  async trendy() {
    const d = await api("prehled"); status(d.meta);
    const wiki = d.meta.zajem.zdroj === "wikipedie", up = d.temata.filter(t => t.faze === "rozjizdi"), max = Math.max(.1, ...d.temata.map(t => Math.abs(t.cena || 0)));
    const by = [...d.temata].sort((a, b) => (b.cena ?? -9) - (a.cena ?? -9)), best = by[0], worst = by.at(-1);
    return [hero(h("h1", {}, up.length ? `${up[0].nazev} se rozjíždí` : best.cena > .05 ? `Táhne ${best.nazev.toLowerCase()}` : "Nic dnes netáhne"), h("p", { class: "velke mute", style: "margin-top:20px" }, worst.cena < -.1 ? `Nejhůř je na tom ${worst.nazev.toLowerCase()}: za tři měsíce ${pct(worst.cena)} proti světovému trhu.` : "Velké propady teď žádné téma nemá.")),
      sheet(banners(d.meta), h("section", {}, head("Deset témat proti světovému trhu", "Jak si za tři měsíce vedla typická firma z každého tématu."), by.map(t => h("a", { class: "tema", href: "#/tema/" + t.id }, h("strong", {}, t.nazev), h("span", { class: "faze" }, t.faze_nazev),
        h("span", { class: "osa", "aria-hidden": "true" }, t.cena == null ? null : h("b", { class: t.cena < 0 ? "dolu" : "", style: `${t.cena < 0 ? "right" : "left"}:50%;width:${Math.abs(t.cena) / max * 50}%` })), h("span", { class: "n" }, pct(t.cena)))),
        h("p", { class: "mute small", style: "margin-top:24px" }, h("strong", {}, "Horké"), " znamená, že roste zájem i cena. ", h("strong", {}, "Rozjíždí se"), " je zájem bez zdražení. ", wiki ? "Zájem měřím návštěvností Wikipedie." : "Wikipedie teď neposlala data, zájem proto odhaduju z objemu obchodů. Ten roste i při výprodejích.", " Módní témata dlouhodobě spíš zklamala, proto ovlivňují jen závěr na měsíc.")),
        research("objevy", "", null, d.objevy, "Co může přijít dál", "AI prohledá web a navrhne témata, která tu ještě nejsou. Každé doloží zdroji."))];
  },
  async tema(id) {
    const d = await api("tema/" + encodeURIComponent(id)); status(d.meta);
    const box = h("div", {}), draw = () => put(box, firmGroups(d.firmy, true)), pick = horizons(d.horizonty, draw), wiki = d.meta.zajem.zdroj === "wikipedie"; draw();
    return [hero(h("p", { class: "zpet" }, h("a", { href: "#/trendy" }, "← Trendy")), h("h1", {}, d.nazev), h("p", { class: "velke mute", style: "margin-top:20px" }, `${d.faze_nazev}. ${d.faze_popis}`)),
      sheet(banners(d.meta), h("section", {}, head("Zájem a ceny za poslední rok"), h("div", { class: "leg" }, d.rada.length ? h("span", {}, h("i", { style: "background:var(--s1)" }), (wiki ? "Zájem lidí" : "Objem obchodů") + " (100 = běžný stav)") : null, d.rada_cena.length ? h("span", {}, h("i", { style: "background:var(--s2)" }), "Ceny firem (100 = začátek grafu)") : null),
        chart([{ name: "Zájem", data: d.rada, color: "var(--s1)" }, { name: "Ceny", data: d.rada_cena, color: "var(--s2)" }], { label: "Vývoj zájmu o téma a cen firem za poslední rok" })),
        h("section", {}, head("Kdo z toho může mít prospěch", null, pick), box), research("tema", id, null, d.reserse, "Co se opravdu děje", "AI projde web a zjistí, co téma pohání a co ho může zastavit. Každé tvrzení doloží."), newsView(d))];
  },
  async firma(ticker, tema) {
    const d = await api(`firma/${encodeURIComponent(ticker)}${tema ? "?tema=" + encodeURIComponent(tema) : ""}`); status(d.meta); fixHorizon(d.horizonty);
    const c = d.cisla, m = d.metriky, unit = d.mena ? " " + d.mena : "", verdict = h("p", { class: "verdikt" }), proc = h("p", { class: "velke" }), rows = h("div", {}), range = h("div", {}), hint = h("p", { class: "mute" }), dl = dial("Hodnocení firmy " + d.nazev);
    // [věta, id vysvětlení, přesná hodnota do bubliny]
    const say = (...a) => { a = a.filter(Boolean); return a.length ? a.flatMap(([t, k, v], i) => [i ? ", " : "", tip(i ? t : t[0].toUpperCase() + t.slice(1), v ? h("strong", {}, v + " ") : null, INFO[k])]) : "Údaje chybí."; };
    const gp = m.hruby_zisk_aktiva, mult = (y, plus, minus, k) => y != null && [y > 0 ? `stojí ${nf(1 / y, 1)}násobek ${plus}` : minus, k];
    const why = {
      zdravi: () => m.banka ? say(m.roe != null && [`na každých 100 vlastních vydělá ${nf(m.roe * 100)} ročně`, "banka"]) : say(m.pali_hotovost && ["peníze z ní odtékají", "hotovost"], m.f_znamo >= 6 && [`${m.f_splneno} z ${m.f_znamo} kontrol v pořádku`, "kontroly"],
        gp != null && [gp >= 0.4 ? "z majetku vytěží hodně" : gp >= 0.2 ? "z majetku vytěží slušně" : gp > 0 ? "z majetku vytěží málo" : "nevydělává", "zisk", `Tady ${nf(gp * 100)} %.`],
        m.z != null && !m.pali_hotovost && [m.z > 2.6 ? "nízké riziko finančních potíží" : m.z < 1.1 ? "zvýšené riziko finančních potíží" : "riziko finančních potíží je nejasné", "potize", `Tady ${nf(m.z, 1)}.`]),
      oceneni: () => m.banka ? say(mult(m.zisk_cena, "ročního zisku", "je ve ztrátě", "banka"), mult(m.kapital_cena, "účetní hodnoty", "nemá vlastní kapitál", "banka")) : say(mult(m.ebitda_ev, "ročního zisku před odpisy", "provoz je ve ztrátě", "cena"), mult(m.fcf_ev, "hotovosti, která jí za rok zbyde", "hotovost jí ubývá", "hotovost")),
      trend: () => d.momentum == null ? "Není dost živých cen." : say([Math.abs(d.momentum) < 0.02 ? "za rok zhruba jako světový trh" : `za rok ${d.momentum > 0 ? "lepší" : "horší"} než světový trh`, "trend", `Rozdíl ${nf(Math.abs(d.momentum) * 100)} procentních bodů, počítáno v korunách.`]),
      riziko: () => d.kolisavost == null ? "Není dost živých cen." : say([d.kolisavost > 0.5 ? "cena hodně skáče" : d.kolisavost > 0.25 ? "cena kolísá středně" : "cena je poměrně klidná", "kolisani", `Tady ${nf(d.kolisavost * 100)} % ročně.`]).concat(d.propad != null ? `, největší propad za rok ${pct(d.propad)}` : ""),
    };
    let others = [];
    function draw() {
      const z = d.zavery[horizon], r = d.rozpeti[horizon], w = d.vahy[horizon];
      put(verdict, z.zaver + "."); put(proc, z.proc); put(hint, horizon === d.horizonty[0] ? "Na měsíc dopředu převládá náhoda. Ber to jen jako orientaci." : null);
      put(rows, d.znamky.map(k => h("div", { class: "znamka" + (w[k.id] ? "" : " mimo") }, h("strong", {}, k.nazev), h("span", { class: "slovo" }, k.slovo), h("span", { class: "duvod" }, why[k.id](), w[k.id] ? null : " (na tuhle dobu se nepočítá)"))));
      put(range, chart([{ data: d.rada, color: "var(--s2)" }], { unit, cone: d.kolisavost != null && r && { lo: d.cena * (1 + r[0]), hi: d.cena * (1 + r[1]) }, label: "Vývoj ceny za rok a pravděpodobné rozpětí" }));
      dl.draw(others, horizon, d);
    }
    const pick = horizons(d.horizonty, draw); draw(); api("firmy").then(x => { others = x.firmy; if (dl.box.isConnected) dl.draw(others, horizon, d); }).catch(() => {});
    const side = (t, l) => h("div", {}, h("h3", {}, t), l.length ? h("ul", {}, l.map(x => h("li", {}, x))) : h("p", { class: "mute" }, "V číslech nic výrazného. Podívej se do zpráv."));
    const tests = Object.entries(m.testy).length ? h("details", { class: "testy" }, h("summary", {}, "Kontroly hospodaření"), h("ul", {}, Object.entries(m.testy).map(([t, v]) => h("li", {}, h("strong", {}, v == null ? "Neznámé" : v ? "Ano" : "Ne"), " ", t))), h("p", { class: "mute small" }, m.rok ? `Podle účetního roku končícího ${den(m.rok)}.` : "")) : null;
    const follow = h("button", { class: "btn line", onclick: async () => { follow.disabled = true; try { await withAccount(() => post("moje", { ticker: d.ticker, horizont: horizon, tema: d.tema })); follow.textContent = "Sleduješ"; } catch (e) { follow.disabled = false; if (e.status !== 401) follow.textContent = e.message; } } }, "Jen sledovat");
    return [h("section", { class: "hero firmahl" }, h("div", { class: "wrap" }, h("p", { class: "zpet" }, d.tema ? h("a", { href: "#/tema/" + d.tema }, "← " + d.tema_nazev) : h("a", { href: "#/firmy" }, "← Firmy")), h("div", { class: "dvoj" },
        h("div", {}, h("h1", {}, d.nazev), h("p", { class: "mute", style: "margin:8px 0 30px" }, [d.ticker, `${nf(d.cena, 2)}${unit}`, c.marketCap && `hodnota firmy ${big(c.marketCap)}${unit}`].filter(Boolean).join(" · ")), pick, verdict, proc, hint,
          h("div", { class: "row" }, h("button", { class: "btn", onclick: () => byId("nakup").scrollIntoView() }, "Než koupíš"), follow)), dl.box))),
      sheet(banners(d.meta), h("section", {}, head("Proč to říkám"), rows, tests, h("p", { class: "small", style: "margin-top:18px" }, h("a", { href: "#/metoda" }, "Jak to počítám"))),
        h("section", {}, h("div", { class: "cols" }, side("Mluví pro", d.pro), side("Mluví proti", d.proti))), beforeBuy(d),
        h("section", {}, head("Kam se cena může dostat", "V osmi případech z deseti by měla skončit uvnitř vějíře. Kterým směrem, to neví nikdo."), range, h("p", { class: "mute small" }, tip("Jak přesné to je?", INFO.rozpeti))),
        research("firma", d.ticker, d.tema, d.reserse, "Co se ve firmě opravdu děje", "AI projde web: výsledky, zakázky, spory a hlavně důvody proti. Každé tvrzení doloží."), newsView(d))];
  },
  async moje() {
    if (!account.jmeno) return [hero(h("h1", {}, "Hlídám, co máš"), h("p", { class: "velke mute", style: "margin:20px 0 30px" }, "Zapiš si koupené akcie. Uvidíš, jestli porážíš obyčejný světový fond, a ozvu se, když nastane chvíle rozmyslet si to."),
      h("div", { class: "row" }, h("button", { class: "btn", onclick: async () => { if (await askLogin(true)) route(); } }, "Založit účet"), h("button", { class: "btn line", onclick: async () => { if (await askLogin()) route(); } }, "Přihlásit")))];
    const d = await api("moje"), t = d.souhrn, own = d.zaznamy.filter(z => z.typ === "mam"), watch = d.zaznamy.filter(z => z.typ === "sleduji"), sold = d.zaznamy.filter(z => z.typ === "prodano"), alerts = [...new Map(d.zaznamy.flatMap(z => z.upozorneni.map(u => [z.ticker + u.klic + (u.klic === "dan" ? "" : u.text), [z, u]])).reverse()).values()].reverse();
    const change = (z, body) => async () => { await api("moje/" + z.id, { method: "PATCH", body: JSON.stringify(body) }); route(); }, del = z => h("button", { class: "odkaz", "aria-label": "Smazat " + z.nazev, onclick: async () => { if (confirm(`Smazat záznam ${z.nazev}?`)) { await api("moje/" + z.id, { method: "DELETE" }); route(); } } }, "Smazat");
    const cell = (v, c) => h("div", { class: "n" }, v, h("span", { class: "cap" }, c)), name = z => h("div", {}, h("a", { href: "#/firma/" + z.ticker }, h("strong", {}, z.nazev)), h("span", { class: "cap" }, `${z.typ === "sleduji" ? "Sleduješ od" : "Koupeno"} ${den(z.datum)}` + (z.zdroj ? `, načteno z ${z.zdroj.broker}` : `, závěr při zápisu „${z.zaver}“`)));
    const byFirm = list => [...list.reduce((m, z) => m.set(z.ticker, [...(m.get(z.ticker) || []), z]), new Map()).values()], total = (l, f) => l.every(z => f(z) != null) ? l.reduce((a, z) => a + f(z), 0) : null, count = n => `${n} ${n < 5 ? "nákupy" : "nákupů"}`;
    const gains = l => { const paid = total(l, z => z.castka), now = total(l, z => z.hodnota), alt = total(l, z => z.trh == null ? null : z.castka * (1 + z.trh)); return [cell(now == null ? "neznámé" : kc(now), `vloženo ${kc(paid)}`), cell(pct(now == null ? null : now / paid - 1), l[0].typ === "prodano" ? "výsledek" : "od nákupu"), cell(pct(alt == null ? null : alt / paid - 1), "světový fond")]; };
    const many = (l, one, side) => l.length === 1 ? one(l[0]) : h("div", { class: "mam" }, h("div", {}, h("a", { href: "#/firma/" + l[0].ticker }, h("strong", {}, l[0].nazev)), h("span", { class: "cap" }, `${count(l.length)} od ${den(l.map(z => z.datum).sort()[0])}`)), gains(l), h("details", { class: "nakupy" }, h("summary", {}, "Jednotlivé nákupy"), l.sort((a, b) => a.datum < b.datum ? -1 : 1).map(z => { const e = one(z), first = e.firstChild; first.replaceChildren(h("strong", {}, den(z.datum) + (z.prodano ? ` až ${den(z.prodano)}` : ""))); return e; })));
    const funds = h("input", { type: "number", min: 0, step: "any", value: t.fondy || "", placeholder: "0", onchange: async () => { await post("nastaveni", { fondy: Math.max(0, +funds.value || 0) }); route(); } });
    const lead = t.zisk == null ? null : t.rozdil_kc >= 0 ? `To je o ${kc(t.rozdil_kc)} víc, než kdyby stejné peníze šly ve stejné dny do světového fondu.` : `Světový fond by za stejné peníze a stejnou dobu vydělal o ${kc(-t.rozdil_kc)} víc.`;
    return [hero(h("p", { class: "mute velke" }, own.length ? "Tvoje akcie teď mají hodnotu" : "Tvoje akcie"), h("h1", {}, own.length ? kc(t.akcie) : "Zatím nic nemáš"), lead ? h("p", { class: "velke", style: "margin-top:20px" }, `Od nákupu ${pct(t.zisk)}. ${lead}`) : h("p", { class: "velke mute", style: "margin:20px 0 28px" }, "Najdi firmu a dole na její stránce zvol „Koupeno, hlídej mi to“."), own.length ? null : [finder("Kterou akcii máš?"), h("p", { class: "zkus" }, "Máš je v XTB nebo na Trading 212?", h("a", { href: "#/import" }, "Načti je najednou"))],
        own.length ? h("div", { class: "trojice" }, h("div", {}, h("strong", {}, t.spatny_rok == null ? "Neznámé" : kc(t.spatny_rok * t.celkem)), h("span", { class: "cap" }, "ztráta ve špatném roce, zhruba jednom z deseti")), h("div", {}, h("strong", {}, t.firem === 1 ? "1 firma" : t.firem < 5 ? `${t.firem} firmy` : `${t.firem} firem`), h("span", { class: "cap" }, t.tema ? `${pct(t.tema_podil, false)} v jednom tématu: ${t.tema}` : "bez velké sázky na jedno téma")), h("div", {}, h("strong", {}, pct(t.fondy / t.celkem || 0, false)), h("span", { class: "cap" }, "tvých peněz je v širokých fondech"))) : null),
      sheet(alerts.length ? h("section", {}, head("Projdi si"), h("ul", { class: "pozor" }, alerts.map(([z, u]) => h("li", {}, h("a", { href: "#/firma/" + z.ticker }, z.nazev), h("span", {}, u.text))))) : own.length ? h("section", {}, head("Nic nehoří", "Žádná z tvých podmínek se nenaplnila. Nedělat nic bývá správně.")) : null,
        own.length || watch.length ? changesView() : null,
        own.length ? h("section", {}, head("Co máš", null, go("#/import", "Načíst od brokera", true)), byFirm(own).map(l => many(l, z => h("div", { class: "mam" }, name(z), cell(z.hodnota == null ? "neznámé" : kc(z.hodnota), `vloženo ${kc(z.castka)}`), cell(pct(z.zisk), "od nákupu"), cell(pct(z.trh), "světový fond"), z.duvod ? h("p", { class: "duvod" }, `„${z.duvod}“`) : null,
          h("div", { class: "akce" }, h("button", { class: "odkaz", onclick: () => confirm(`Označit ${z.nazev} jako prodané dnes?`) && change(z, { typ: "prodano" })() }, "Prodáno dnes"), del(z), z.bez_dane_od ? h("span", { class: "mute" }, `Bez daně od ${den(z.bez_dane_od)}`) : null))))) : null,
        own.length ? spreadView() : null,
        own.length ? dividendView() : null,
        watch.length ? h("section", {}, head("Co sleduješ"), watch.map(z => h("div", { class: "mam" }, name(z), cell(z.zaver_ted || "neznámé", "dnešní závěr"), cell(pct(z.zisk), "od uložení"), cell(pct(z.trh), "světový fond"), h("div", { class: "akce" }, h("a", { href: "#/firma/" + z.ticker }, "Než koupíš"), del(z))))) : null,
        sold.length ? h("section", {}, head("Prodané"), byFirm(sold).map(l => many(l, z => h("div", { class: "mam" }, h("div", {}, h("strong", {}, z.nazev), h("span", { class: "cap" }, `${den(z.datum)} až ${den(z.prodano)}`)), cell(kc(z.hodnota || 0), `vloženo ${kc(z.castka)}`), cell(pct(z.zisk), "výsledek"), cell(pct(z.trh), "světový fond"), h("div", { class: "akce" }, del(z)))))) : null,
        h("section", { style: "max-width:460px" }, field("Kolik máš v širokých fondech (Kč)", "Podle toho počítám, jak velká sázka je jedna firma.", funds)))];
  },
  async import() {
    if (!account.jmeno) return [hero(h("h1", {}, "Načti, co už máš"), h("p", { class: "velke mute", style: "margin:20px 0 30px" }, "Nákupy z XTB a Trading 212 si přečtu sám. Uvidíš je jen ty, proto potřebuješ účet."),
      h("div", { class: "row" }, h("button", { class: "btn", onclick: async () => { if (await askLogin(true)) route(); } }, "Založit účet"), h("button", { class: "btn line", onclick: async () => { if (await askLogin()) route(); } }, "Přihlásit")))];
    const box = h("div", { class: "wrap" }), title = h("h1", { tabindex: "-1" }), lead = h("p", { class: "velke mute", style: "margin-top:20px" });
    const intro = () => {
      put(title, "Načti, co už máš"); put(lead, "Nahraj výpis od brokera. Nákupy i prodeje z něj přečtu a před uložením ti je ukážu.");
      const file = h("input", { type: "file", id: "vypis", class: "skryte", accept: ".xlsx,.csv,.zip", onchange: () => file.files[0] && send(file.files[0]) }), msg = h("p", { class: "chyba", role: "alert" }), state = h("p", { class: "velke", "aria-live": "polite" });
      const drop = h("label", { class: "pustit", for: "vypis", ondragover: e => { e.preventDefault(); drop.classList.add("nad-nim"); }, ondragleave: () => drop.classList.remove("nad-nim"), ondrop: e => { e.preventDefault(); drop.classList.remove("nad-nim"); if (e.dataTransfer.files[0]) send(e.dataTransfer.files[0]); } },
        matchMedia("(pointer:coarse)").matches || innerWidth < 720 ? h("strong", {}, "Vyber soubor") : [h("strong", {}, "Přetáhni sem soubor"), h("span", { class: "mute" }, "nebo klikni a vyber ho")], h("span", { class: "mute" }, "Excel, CSV i ZIP"), file);
      let busy = false;
      const work = async (text, run) => {
        if (busy) return; busy = true; msg.textContent = ""; msg2.textContent = ""; state.textContent = text; drop.classList.add("nacita"); btn.disabled = true;
        try { return await run(); } finally { busy = false; state.textContent = ""; drop.classList.remove("nacita"); btn.disabled = false; file.value = ""; }
      };
      const send = async (f, currency) => {
        try {
          const r = await work("Čtu výpis a hledám firmy na burze…", () => api(`import/soubor?jmeno=${encodeURIComponent(f.name)}${currency ? "&mena=" + currency : ""}`, { method: "POST", body: f }));
          if (!r) return;
          if (r.chybi_mena) return put(ask, h("p", {}, h("strong", {}, "V jaké měně ten účet vedeš?")), h("div", { class: "row", style: "margin-top:12px" }, ["CZK", "EUR", "USD"].map(c => h("button", { type: "button", class: "btn line", onclick: () => { put(ask); send(f, c); } }, c))));
          preview(r);
        } catch (e) { msg.textContent = e.message; }
      };
      const ask = h("div", { "aria-live": "polite" }), key = h("input", { type: "password", autocomplete: "off", maxlength: 300 }), secret = h("input", { type: "password", autocomplete: "off", maxlength: 300 }), msg2 = h("p", { class: "chyba", role: "alert" }), btn = h("button", { class: "btn" }, "Načíst nákupy");
      const direct = async () => { try { const r = await work("Stahuju historii z Trading 212. Dlouhá může trvat pár minut…", () => post("import/trading212", { klic: key.value, tajne: secret.value })); if (r) { await loadAccount(); preview(r); } } catch (e) { msg2.textContent = e.message; msg2.scrollIntoView({ block: "nearest" }); } };
      put(box, h("section", {}, drop, ask, state, msg),
        h("section", { class: "cols" }, h("div", {}, h("h2", { class: "mensi" }, "XTB"), h("ol", { class: "kroky" }, h("li", {}, "Otevři Historii účtu a v ní Peněžní operace."), h("li", {}, "Zvol období od prvního nákupu až do dneška."), h("li", {}, "Dej Export a stažený soubor nahraj sem.")),
          h("p", { class: "mute" }, tip("Proč ne napřímo?", "XTB napojení pro cizí aplikace 14. března 2025 zrušilo. ", src("Zdroj", "https://www.xtb.com/int/help-center/our-platforms-6-4/does-xtb-offer-investment-automation-tools-4")), " Až přikoupíš, nahraj nový výpis. Doplním jen to, co přibylo.")),
        h("div", {}, h("h2", { class: "mensi" }, "Trading 212"), account.trading212 ? [h("p", {}, "Je připojený, dokud aplikaci nevypneš."), h("div", { class: "row", style: "margin-top:20px" }, btn, h("button", { type: "button", class: "btn line", onclick: async () => { await api("import/trading212", { method: "DELETE" }); await loadAccount(); intro(); } }, "Odpojit"))]
          : [h("ol", { class: "kroky" }, h("li", {}, "V aplikaci otevři Settings a API (Beta)."), h("li", {}, "Vytvoř klíč a zaškrtni jen History a History – Orders."), h("li", {}, "Obě části vlož sem. Nebo nahraj jejich výpis v CSV nahoře.")),
            h("form", { class: "napojit", onsubmit: e => { e.preventDefault(); direct(); } }, field("API klíč", null, key), field("Tajná část", null, secret), h("div", {}, btn), h("p", { class: "mute small" }, "Klíč si pamatuju jen do vypnutí aplikace. Nikdy nic nekupuju ani neprodávám."))], msg2)));
      if (account.trading212) btn.addEventListener("click", direct); else key.required = secret.required = true;
    };
    const preview = p => {
      const usable = p.firmy.filter(f => f.ticker && f.nakupu), orphans = p.firmy.filter(f => !f.nakupu), lost = p.firmy.filter(f => !f.ticker && f.nakupu), held = usable.filter(f => !f.prodano).length, off = new Set(p.firmy.filter(f => f.vynechat).map(f => f.klic)), msg = h("p", { class: "chyba", role: "alert" });
      const setFunds = h("input", { type: "checkbox", checked: !p.fondy_ted }), save = h("button", { class: "btn" }, "Uložit k mým akciím");
      put(title, p.nove ? "Sedí to?" : "Nic nového"); put(lead, p.nove ? `Z ${p.broker === "XTB" ? "výpisu XTB" : "Trading 212"} jsem přečetl nákupy a prodeje. Zkontroluj je, teprve pak se uloží.` : "Všechno z výpisu už znám. Můžeš ale opravit, co jsem nepoznal, nebo přidat vynechané firmy.");
      const fix = async (f, t) => { msg.textContent = ""; try { const keep = off; const r = await post("import/oprava", { nahled: p.nahled, klic: f.klic, ticker: t }); r.firmy.forEach(x => { x.vynechat = keep.has(x.klic); }); preview(r); } catch (e) { msg.textContent = e.message; } };
      const change = (f, text) => h("details", { class: "opravit" }, h("summary", {}, text), finder("Napiš název firmy", t => fix(f, t)));
      const row = f => h("div", { class: "mam nahled" }, h("label", { class: "volba" }, h("input", { type: "checkbox", checked: !off.has(f.klic), onchange: e => e.target.checked ? off.delete(f.klic) : off.add(f.klic) }), h("span", {}, h("strong", {}, f.nazev), h("span", { class: "cap" }, `${f.symbol}, ${f.nakupu} ${f.nakupu === 1 ? "nákup" : f.nakupu > 1 && f.nakupu < 5 ? "nákupy" : "nákupů"}` + (f.prodeju ? `, ${f.prodeju} ${f.prodeju === 1 ? "prodej" : f.prodeju < 5 ? "prodeje" : "prodejů"}` : "")))),
        h("div", { class: "n" }, f.prodano ? "Prodáno" : kc(f.vlozeno), h("span", { class: "cap" }, f.prodano ? "už nedržíš" : "vloženo")),
        f.nesedi ? h("p", { class: "duvod chyba" }, "Cena na burze se od té tvojí hodně liší. Je to opravdu tahle firma?") : null, f.chybi_nakup ? h("p", { class: "duvod" }, "Prodáno je víc, než kolik je ve výpisu koupeno. Nahraj výpis za celé období, jinak starší nákup chybí.") : null,
        f.zapsane ? h("p", { class: "duvod" }, "Ručně zapsaný nákup spojím s tímhle, nebude tam dvakrát.") : null, change(f, "Je to jiná firma"));
      save.onclick = async () => { save.disabled = true; msg.textContent = ""; try { await post("import/ulozit", { nahled: p.nahled, vynechat: [...off], fondy: p.fondy.length > 0 && setFunds.checked }); location.hash = "#/moje"; } catch (e) { msg.textContent = e.message; save.disabled = false; } };
      put(box, lost.length ? h("section", {}, head("Tyhle jsem nepoznal", "Najdi je podle názvu. Co necháš být, zatím neuložím."), lost.map(f => h("div", { class: "mam nahled" }, h("div", {}, h("strong", {}, f.nazev), h("span", { class: "cap" }, f.symbol)), h("div", { class: "n" }, f.prodano ? "Prodáno" : kc(f.vlozeno), h("span", { class: "cap" }, f.prodano ? "už nedržíš" : "vloženo")), h("div", { class: "opravit" }, finder("Napiš název firmy", t => fix(f, t)))))) : null,
        usable.length ? h("section", {}, head(held === 1 ? "1 firma, kterou držíš" : held > 1 && held < 5 ? `${held} firmy, které držíš` : held ? `${held} firem, které držíš` : "Prodané firmy", "Odškrtni, co nechceš hlídat."), usable.map(row)) : null,
        orphans.length ? h("section", {}, head("Chybí mi starší nákupy", "Tyhle firmy výpis zná jen z prodeje. Nahraj výpis za celé období, jinak je vynechám."), h("p", {}, orphans.map(f => f.nazev).join(", "))) : null,
        p.fondy.length ? h("section", {}, head(`Fondy za ${kc(p.fondy_celkem)}`, "Fondy nehodnotím jako firmy. Potřebuju ale vědět, kolik v nich máš, abych poznal velkou sázku na jednu firmu."), h("p", {}, p.fondy.map(f => f.nazev).join(", ")),
          h("label", { class: "volba", style: "margin-top:20px" }, setFunds, h("span", {}, "Zapsat tuhle částku do širokých fondů", p.fondy_ted ? h("span", { class: "cap" }, `Nahradí ${kc(p.fondy_ted)}, které tam máš teď.`) : h("span", { class: "cap" }, "Nech zaškrtnuté, jen když jsou to opravdu široké fondy.")))) : null,
        h("section", {}, p.preskoceno ? h("p", { class: "mute", style: "margin-bottom:20px" }, `Řádků, které nejsou nákup ani prodej akcie: ${p.preskoceno}. Třeba páka nebo rozdělení akcií. Ty jsem přeskočil.`) : null, msg, h("div", { class: "row" }, save, h("button", { class: "btn line", onclick: intro }, "Zpět"))));
      scrollTo({ top: 0, behavior: "instant" }); title.focus({ preventScroll: true });
    };
    intro();
    return [hero(h("p", { class: "zpet" }, h("a", { href: "#/moje" }, "← Moje akcie")), title, lead), h("div", { class: "sheet" }, box)];
  },
  plan() {
    const saved = JSON.parse(localStorage.getItem("plan") || "null") || { ted: 50000, mesicne: 5000, roky: 20, cil: 2000000, poplatek: 0.2 }, h1 = h("h1", {}, "Počítám…"), sub = h("p", { class: "velke mute", style: "margin-top:20px" }), grid = h("div", { class: "sto", "aria-hidden": "true" }, Array.from({ length: 100 }, () => h("i"))), out = h("div", {});
    let timer, turn2 = 0;
    async function calc() {
      const me = ++turn2; localStorage.setItem("plan", JSON.stringify(saved));
      let p; try { p = await post("plan", saved); } catch (e) { put(sub, e.message); return; }
      if (me !== turn2) return;
      const n = Math.round(p.sance * 100), end = p.roky.at(-1), y = new Date().getFullYear(), line = i => p.roky.map((r, k) => [`${y + k}-12-31`, r[i]]);
      put(h1, `Šance ${n} ze 100`); put(sub, `Že za ${saved.roky} ${saved.roky === 1 ? "rok" : saved.roky < 5 ? "roky" : "let"} budeš mít aspoň ${kc(saved.cil)} v dnešní hodnotě peněz. Když budou výnosy slabší, ${Math.round(p.opatrne.sance * 100)} ze 100.`);
      [...grid.children].forEach((e, i) => e.classList.toggle("ano", i < n));
      put(out, h("h3", {}, `Půlka výsledků skončí nad ${kc(Math.round(end[1] / 1000) * 1000)}`), h("p", { class: "mute" }, `Vložíš ${kc(p.vlozeno)}. Osm z deseti výsledků skončí mezi ${kc(Math.round(end[0] / 1000) * 1000)} a ${kc(Math.round(end[2] / 1000) * 1000)}.`),
        chart([{ name: "Dobrý vývoj", data: line(2), color: "var(--mute)" }, { name: "Střed", data: line(1), color: "var(--s2)" }, { name: "Špatný vývoj", data: line(0), color: "var(--s1)" }], { label: "Možný vývoj majetku", unit: " Kč", left: 74, fmt: v => v >= 1e6 ? nf(v / 1e6, 1) + " mil." : nf(v / 1e3) + " tis." }),
        h("div", { class: "leg" }, [["var(--mute)", "Dobrý vývoj"], ["var(--s2)", "Střed"], ["var(--s1)", "Špatný vývoj"]].map(([c, t]) => h("span", {}, h("i", { style: "background:" + c }), t))),
        h("p", { style: "margin-top:26px" }, `Poplatek ${nf(saved.poplatek, 1)} % ročně tě za tu dobu bude stát asi ${kc(Math.round(p.stoji_poplatek / 1000) * 1000)}.`),
        h("p", { class: "mute small", style: "margin-top:14px" }, tip("Z čeho to počítám", `Světové akcie vynesly od roku 1900 v průměru ${nf(p.vynos * 100)} % ročně nad inflaci a kolísaly o ${nf(p.kolisavost * 100, 1)} %. Slabší varianta počítá s ${nf(p.vynos_opatrny * 100, 1)} %, tolik vynesly od roku 2000. Čísla jsou v dolarech. `, src("Zdroj", "https://www.jbs.cam.ac.uk/2025/report-stocks-have-far-outperformed-over-the-past-125-years/")), ". Budoucnost může být jiná a výběr jednotlivých akcií tu žádný bonus nemá."));
    }
    const pole = (k, t, min, max, step, u) => {
      const num = h("input", { type: "number", min, step: "any", value: saved[k], "aria-label": `${t} (${u})` }), rng = h("input", { type: "range", min, max, step, value: saved[k], "aria-label": t });
      const set = (v, from) => { v = Math.max(min, +v || 0); saved[k] = k === "roky" ? Math.min(50, Math.max(1, Math.round(v))) : v; (from === num ? rng : num).value = saved[k]; clearTimeout(timer); timer = setTimeout(calc, 180); };
      num.addEventListener("input", () => set(num.value, num)); rng.addEventListener("input", () => set(rng.value, rng));
      return h("div", { class: "pole" }, h("span", {}, h("strong", {}, t), h("span", { class: "cap" }, u)), num, rng);
    };
    calc();
    return [hero(h1, sub, grid), sheet(h("div", { class: "plan" }, h("form", { onsubmit: e => e.preventDefault() }, pole("ted", "Mám teď", 0, 1000000, 10000, "Kč"), pole("mesicne", "Měsíčně přidám", 0, 50000, 500, "Kč"), pole("roky", "Jak dlouho", 1, 40, 1, "roky"), pole("cil", "Můj cíl", 10000, 10000000, 10000, "Kč v dnešní hodnotě"), pole("poplatek", "Poplatek fondu", 0, 3, 0.1, "% ročně")), out),
      h("section", {}, head("Co s tou šancí pohne nejvíc"), h("div", { class: "cols" }, h("div", {}, h("h3", {}, "Pomáhá"), h("ul", {}, ["Začít dřív a přidávat pravidelně.", "Levný široký fond jako základ, jednotlivé firmy jen malou částí.", "Rezerva stranou, ať není nutné prodávat v propadu."].map(x => h("li", {}, x)))),
        h("div", {}, h("h3", {}, "Škodí"), h("ul", {}, h("li", {}, tip("Časté obchodování", "V datech 66 465 amerických domácností z let 1991–96 vydělali nejaktivnější obchodníci 11,4 % ročně, trh 17,9 %. Tehdy byly vyšší poplatky než dnes. ", src("Zdroj", "https://faculty.haas.berkeley.edu/odean/Papers%20current%20versions/Individual_Investor_Performance_Final.pdf")), "."), h("li", {}, tip("Sázka na jednu akcii", "Z 64 000 akcií celého světa za roky 1990–2020 víc než polovina nepřekonala ani krátkodobé státní dluhopisy. ", src("Zdroj", "https://econpapers.repec.org/RePEc:taf:ufajxx:v:79:y:2023:i:3:p:33-63")), "."), h("li", {}, "Vysoké poplatky. Vyzkoušej si je vlevo na posuvníku."))))))];
  },
  async skore() {
    const d = await api("skore"), next = n => new Date(new Date(d.od + "T12:00").getTime() + n * 864e5).toLocaleDateString("cs-CZ"), when = [31, 184, 368];
    return [hero(h("h1", {}, "Jak se mi daří"), h("p", { class: "velke mute", style: "margin-top:20px" }, d.od ? `Od ${den(d.od)} ukládám jednou týdně všechny závěry, i ty odmítavé. Uložené už se nemění. Zatím jich je ${nf(d.zaveru)}.` : "Závěry se začnou ukládat, jakmile se poprvé načtou firmy.")),
      sheet(d.od ? h("section", {}, head("Výsledky proti světovému fondu", "Stejná doba, stejná měna, včetně dividend."), Object.entries(d.horizonty).map(([k, v], i) => h("div", { class: "skupina" }, h("h3", {}, SHORT[i]), !v.tydnu ? h("p", { class: "mute" }, `Ještě neuplynul čas. První výsledek bude kolem ${next(when[i])}.`)
        : h("div", { class: "posun" }, h("table", {}, h("thead", {}, h("tr", {}, ["Řekl jsem", "Závěrů", "Proti fondu průměrně", "Lepších než fond"].map(x => h("th", {}, x)))), h("tbody", {}, [GO, WAIT, NO].filter(x => v.skupiny[x]).map(x => h("tr", {}, h("td", {}, h("strong", {}, x)), h("td", {}, nf(v.skupiny[x].n)), h("td", {}, pct(v.skupiny[x].proti_fondu)), h("td", {}, pct(v.skupiny[x].lepsi, false)))))),
          v.tydnu < 26 ? h("p", { class: "mute small", style: "margin-top:12px" }, "Na soud je brzy. Pár týdnů může být náhoda.") : null)))) : null,
        h("section", {}, head("Na co se dívat"), h("p", { class: "velke" }, "„Stojí za úvahu“ by mělo dopadnout líp než „Spíš ne“. Jestli po pár letech nedopadne, nemá smysl mě poslouchat a obyčejný fond ti poslouží líp.")))];
  },
  metoda() {
    const part = (t, ...p) => h("section", {}, h("h2", {}, t), p.map(x => h("p", {}, x)));
    return [hero(h("h1", {}, "Jak to počítám"), h("p", { class: "velke mute", style: "margin-top:20px" }, "Krátce a lidsky. Podtržená slova skrývají přesný vzorec a zdroj.")), h("div", { class: "sheet metoda" }, h("div", { class: "wrap" },
      part("Zdraví firmy", ["Dívám se na ", tip("devět kontrol hospodaření", INFO.kontroly), ", na to, ", tip("kolik firma vytěží ze svého majetku", INFO.zisk), ", a jestli jí nehrozí ", tip("finanční potíže", INFO.potize), ". Firma, které peníze odtékají, dostane vždycky slabou známku."]),
      part("Ocenění", ["Porovnávám cenu firmy s jejím ", tip("ziskem před odpisy", INFO.cena), " a s ", tip("hotovostí, která jí zbyde", INFO.hotovost), ". „Levné“ znamená levnější než většina ze 148 velkých firem z různých oborů."]),
      part("Banky a pojišťovny", ["Mají jiné účetnictví, proto u nich počítám ", tip("vlastní ukazatele", INFO.banka), "."]),
      part("Trend ceny", ["Zajímá mě, jestli si akcie ", tip("za poslední rok", INFO.trend), " vedla líp než světový trh, obojí v korunách. Umí se to rychle otočit."]),
      part("Stabilita ceny", ["Čím víc cena ", tip("skáče", INFO.kolisani), " a čím hlubší měla propad, tím víc můžeš ztratit. Z toho počítám i ", tip("pravděpodobné rozpětí ceny", INFO.rozpeti), " a ztrátu ve špatném roce. V krizi může být pohyb mnohem větší."]),
      part("Jak z toho vznikne závěr", "Známky zprůměruju podle toho, na jak dlouho chceš investovat. Na měsíc rozhoduje hlavně trend, na rok a déle zdraví a cena.", "Jedna opravdu špatná známka stačí na to, aby firma neprošla, i když má ostatní výborné."),
      part("Co si z toho vzít", [tip("Většina jednotlivých akcií", "Z 64 000 akcií celého světa za roky 1990–2020 víc než polovina nepřekonala ani krátkodobé státní dluhopisy. ", src("Zdroj", "https://econpapers.repec.org/RePEc:taf:ufajxx:v:79:y:2023:i:3:p:33-63")), " dopadla hůř než krátkodobé státní dluhopisy. Rozložit peníze do mnoha firem je proto jistější než vsadit na jednu."],
        ["Vzorce jsou ze studií, ale hranice známek a jejich váhy jsem zvolil já. Hranice 10 % na jednu firmu je jen rozumný zvyk. ", tip("Známé signály slábnou", "Po zveřejnění studie jejich výnos v průměru klesl. ", src("Zdroj", "https://doi.org/10.1111/jofi.12365")), ", proto taky ", h("a", { href: "#/skore" }, "měřím sám sebe"), "."])))];
  },
  async pozvanka(code) {
    if (account.jmeno) return [hero(h("h1", {}, "Účet už máš"), h("p", { style: "margin-top:26px" }, go("#/moje", "Na moje akcie")))];
    return codePage("Vítej v Kompasu", "Založ si účet. Stačí jméno a heslo, e-mail nepotřebuju.", code, "Kód pozvánky", "Založit účet", async c => { if (await askLogin(true, c)) goMine(); });
  },
  async obnova(code) {
    const [pw, f] = secret("Nové heslo", "Aspoň 8 znaků. Na ostatních zařízeních tě to odhlásí.", "new-password"), run = async c => { await post("obnova", { kod: c, heslo: pw.value }); await loadAccount(); goMine(); }; run.fields = [f];
    return codePage("Nové heslo", "Odkaz funguje jen jednou.", code, "Kód z odkazu", "Uložit nové heslo", run);
  },
  async soukromi() {
    const p = (t, ...x) => h("section", {}, h("h3", {}, t), h("p", { style: "margin-top:10px" }, x));
    return [hero(h("h1", {}, "Co o tobě vím"), h("p", { class: "velke mute", style: "margin-top:20px" }, "Jen to, co mi sám řekneš. Žádná reklama ani sledování.")), sheet(
      p("Co ukládám", "Jméno, pod kterým se přihlašuješ, a otisk hesla, ze kterého heslo zpátky zjistit nejde. Dál nákupy, důvody a rešerše, které si uložíš nebo načteš od brokera. E-mail ani telefon nechci."),
      p("Co neukládám", "Klíče ke Claudovi a Trading 212. Drží se jen v paměti serveru, dokud se neuspí. Nahraný výpis se po načtení zahodí, zůstanou z něj jen nákupy a prodeje."),
      p("Kde to je", "Aplikace běží u firmy Render a data jsou v databázi u firmy Neon. Kdo Kompas provozuje, má k uložené databázi přístup, tak si zvol heslo, které jinde nepoužíváš."),
      p("Kam se co posílá", "Pro ceny a zprávy se ptám Yahoo, Googlu, Wikipedie a úřadu SEC. Dozví se, o jaké firmě se zjišťují údaje, ne kdo se ptá. Když spustíš AI rešerši, Anthropic dostane název firmy a její veřejná čísla, ne tvoje akcie."),
      p("Cookies", "Jedna, která tě drží přihlášeného. Platí 30 dní."),
      p("Tvoje data máš v ruce", "Na stránce účtu si je stáhneš, změníš heslo nebo účet celý smažeš. V záloze správce může kopie chvíli zůstat.", account.kontakt ? ` S dotazem se ozvi na ${account.kontakt}.` : " S dotazem se ozvi tomu, kdo tě pozval."))];
  },
  async ucet() {
    await loadAccount();
    if (!account.jmeno) return [hero(h("h1", {}, "Tvůj účet"), h("p", { class: "velke mute", style: "margin:20px 0 30px" }, "Prohlížet můžeš i bez něj. Potřebuješ ho na svoje akcie a AI rešerši."),
      h("div", { class: "row" }, h("button", { class: "btn", onclick: async () => { if (await askLogin()) route(); } }, "Přihlásit"), h("button", { class: "btn line", onclick: async () => { if (await askLogin(true)) route(); } }, "Založit účet")))];
    const act = f => async () => { await f(); route(); };
    return [hero(h("h1", {}, account.jmeno), h("p", { class: "velke mute", style: "margin-top:20px" }, "Tvoje akcie a rešerše vidíš jen po přihlášení k tomuhle účtu.")),
      sheet(account.spravce ? await ownerTools() : null, h("section", { class: "ai" }, h("h2", {}, account.claude ? "Claude je připojený" : "Připoj si svého Clauda"), h("p", { style: "margin:12px 0 22px" }, account.claude ? "Rešerše běží přes tvůj API klíč a platí se z tvého účtu." : "AI rešerše běží přes tvého vlastního Clauda. Zbytek aplikace funguje i bez něj."),
        h("div", { class: "row" }, h("button", { class: account.claude ? "btn line" : "btn", onclick: act(askKey) }, account.claude ? "Změnit klíč" : "Připojit Clauda"), account.claude ? h("button", { class: "btn line", onclick: act(() => api("klic", { method: "DELETE" })) }, "Odpojit") : null)),
        accountTools(), h("p", { style: "margin-top:36px" }, h("button", { class: "btn line", onclick: act(async () => { await post("odhlaseni"); await loadAccount(); }) }, "Odhlásit")))];
  },
};
pages.denik = pages.moje;

// Na čem peníze stojí. Délka pruhu je podíl ze všech peněz, čárka ukazuje světový fond.
function spreadView() {
  const box = h("section", {}, head("Na čem tvoje peníze stojí", h("span", { class: "nacita" }, "Zjišťuju obory a země…")));
  const who = g => !g.firmy.length ? g.nazev === "Široké fondy" ? "firmy z celého světa" : "jen přes fondy" : g.firmy.slice(0, 2).join(", ") + (g.firmy.length > 2 ? ` a ${g.firmy.length - 2} ${g.firmy.length < 7 ? "další" : "dalších"}` : "");
  const share = x => x > 0 && x < .005 ? "pod 1 %" : pct(x, false);
  const part = (title, note, rows) => h("div", {}, h("h3", {}, tip(title, note)), h("ul", {}, rows.map(g => h("li", { class: g.nazev === "Široké fondy" ? "fondy" : null }, h("div", {}, h("span", {}, g.nazev), h("strong", {}, share(g.podil))),
    h("i", { "aria-hidden": "true" }, h("b", { style: `width:${Math.min(100, g.podil * 100)}%` }), g.svet != null ? h("s", { style: `left:${g.svet * 100}%` }) : null), h("span", { class: "cap" }, who(g) + (g.svet != null ? ` · svět ${share(g.svet)}` : ""))))));
  (async () => {
    let d; try { d = await api("rozlozeni"); } catch (e) { return put(box, head("Na čem tvoje peníze stojí"), h("p", { class: "mute" }, e.message)); }
    const m = d.hlavni;
    put(box, head("Na čem tvoje peníze stojí", m ? `Nejvíc jich máš v oboru ${m.nazev.toLowerCase()}: ${share(m.podil)}.` + (m.svet != null ? ` Světový fond tam má ${share(m.svet)}.` : "") : null),
      h("div", { class: "rozlozeni" }, part("Obory", "Když se nedaří celému oboru, padají jeho firmy většinou společně, i když jich máš víc." + (d.rozpocteno ? " Peníze v širokých fondech jsou rozpočítané podle složení světového fondu ACWI." : ""), d.obory),
        part("Země", "Kde má firma sídlo, ne kde se její akcie prodávají. Spojené státy tvoří i ve světových fondech většinu, takže vysoké číslo samo o sobě není chyba.", d.zeme),
        part("Měny", "Měna, ve které firma vede účty. Na ní záleží víc než na tom, za co akcii koupíš: americká firma koupená za eura se dál hýbe s dolarem. Je to přibližné, velké firmy prodávají po celém světě.", d.meny)),
      h("p", { class: "mute small" }, "Podíly ze všech peněz v akciích" + (d.fondy ? " i širokých fondech." : ".") + (d.obory.some(g => g.svet != null) ? " Čárka u oborů ukazuje světový fond." : "") + (d.chybi.length ? ` Hodnotu teď neznám u: ${d.chybi.join(", ")}.` : "")));
  })();
  return box;
}

// Dividendy na příští rok, po zdanění. Vždy odhad podle posledních dvanácti měsíců.
function dividendView() {
  const box = h("section", {}, head("Dividendy", h("span", { class: "nacita" }, "Počítám, kolik ti zbyde…")));
  const law = (t, p) => src(t, "https://www.zakonyprolidi.cz/cs/1992-586#p" + p);
  const how = f => f.srazka >= .005 ? `srazí se ${pct(f.srazka, false)}` + (f.doma >= .005 ? `, doma doplatíš ${pct(f.doma, false)}` : "") : `nesrazí se nic, doma doplatíš ${pct(f.doma, false)}`;
  (async () => {
    let d; try { d = await api("dividendy"); } catch (e) { return put(box, head("Dividendy"), h("p", { class: "mute" }, e.message)); }
    const missing = d.bez_dat.length ? h("p", { class: "mute small" }, `Teď nevím, kolik vyplácí: ${d.bez_dat.join(", ")}.`) : null, came = d.prislo >= 1 ? ` Od nákupu ti už přišlo asi ${kc(d.prislo)}, z toho letos ${kc(d.letos)}.` : "";
    if (!d.firmy.length) return put(box, head("Dividendy", d.nevyplaci.length ? "Firmy, které máš, teď dividendy nevyplácejí. Vydělat můžeš jen na růstu ceny." + came : "Zatím nemám z čeho počítat."), missing);
    const shown = 8;
    put(box, head("Dividendy", `Za příštích 12 měsíců čekej zhruba ${kc(d.rok.ciste)} po zdanění.${came}`),
      h("div", { class: "dividendy" }, h("div", {}, h("h3", {}, tip("Kdy", "Den, před kterým musíš akcii mít, abys dividendu dostal. Peníze chodí většinou až o pár týdnů později. Kde je jen měsíc, je to odhad podle loňska, přesný den firma ještě neoznámila.")), h("ul", {}, d.prijde.slice(0, shown).map(p => h("li", {}, h("span", { class: "mute" }, p.jiste ? den(p.datum) : new Date(p.datum + "T12:00").toLocaleDateString("cs-CZ", { month: "long", year: "numeric" })), h("a", { href: "#/firma/" + p.ticker }, p.nazev), h("strong", {}, kc(p.ciste))))), d.prijde.length > shown ? h("p", { class: "mute small" }, `Další výplaty do roka: ${d.prijde.length - shown}.`) : null),
        h("div", {}, h("h3", {}, tip("Kolik zbyde", "U českých firem se 15 % strhne samo a tím je hotovo. ", "V cizině srazí daň tamní stát a do 15 % se doplácí v českém přiznání. Některé země, třeba Německo nebo Švýcarsko, srazí víc, a ten rozdíl v Česku zpátky nedostaneš. USA počítám s formulářem W-8BEN, bez něj srazí 30 %. ", src("Sazby podle zemí", "https://taxsummaries.pwc.com/quick-charts/withholding-tax-wht-rates"), " · ", law("Zákon, § 16a", "16a"))), h("ul", {}, d.firmy.map(f => h("li", {}, h("span", {}, h("span", {}, f.nazev), h("span", { class: "cap" }, d.odhad_dane.includes(f.nazev) ? "daň neznám, počítám 15 %" : how(f))), h("strong", {}, kc(f.ciste))))),
          d.rok.doplatek >= 1 ? h("p", { class: "small" }, tip(`Z cizích dividend doplatíš v přiznání asi ${kc(d.rok.doplatek)}`, "Tuhle částku už mám odečtenou. Zaměstnanec s jedním zaměstnavatelem a podepsaným prohlášením ale přiznání většinou nepodává, když má všechny vedlejší příjmy dohromady do 20 000 Kč za rok 2026, od roku 2027 do 40 000 Kč. ", law("Zákon, § 38g", "38g"))) : null)),
      h("p", { class: "mute small" }, "Odhad podle posledních 12 měsíců, firma může dividendu kdykoli snížit nebo zrušit. Fondy v tom nejsou. Hodnota tvých akcií nahoře už dividendy obsahuje, tak je k ní nepřičítej." + (d.nevyplaci.length ? ` Nevyplácí: ${d.nevyplaci.join(", ")}.` : "")), missing);
  })();
  return box;
}

// Co se u firem stalo. Načítá se až po zobrazení stránky, protože se ptá na každou firmu zvlášť.
function changesView() {
  const box = h("section", { "aria-live": "polite" }, head("Co je nového", h("span", { class: "nacita" }, "Procházím tvoje firmy…")));
  const firm = (f, gone) => {
    const el = h("div", { class: "novinka" }), msg = h("p", { class: "chyba", role: "alert" }), why = h("div", {});
    const done = h("button", { class: "btn line", onclick: async () => { done.disabled = true; try { await post("zmeny/videno", { ticker: f.ticker, klice: f.zpravy.flatMap(z => z.klice) }); const next = el.nextElementSibling || el.previousElementSibling; el.remove(); next?.querySelector("a")?.focus({ preventScroll: true }); gone(); } catch (e) { done.disabled = false; msg.textContent = e.message; } } }, f.mam && f.duvod ? "Důvod pořád platí" : "Vím o tom");
    const reason = () => {
      if (!f.mam) return put(why, null);
      if (f.duvod) return put(why, h("p", { class: "duvod" }, h("span", { class: "cap" }, "Tvůj důvod ke koupi"), `„${f.duvod}“`));
      const text = h("textarea", { maxlength: 1000, "aria-label": "Proč máš " + f.nazev, placeholder: "Proč tuhle firmu máš?" });
      put(why, h("details", {}, h("summary", {}, "Dopiš si, proč ji máš"), h("form", { onsubmit: async e => { e.preventDefault(); if (!text.value.trim()) return; try { await api("moje/" + f.zaznam, { method: "PATCH", body: JSON.stringify({ duvod: text.value.trim() }) }); f.duvod = text.value.trim(); done.textContent = "Důvod pořád platí"; reason(); } catch (x) { msg.textContent = x.message; } } }, text, h("button", { class: "btn" }, "Uložit důvod"))));
    };
    reason();
    el.append(h("div", {}, h("h3", {}, h("a", { href: "#/firma/" + f.ticker }, f.nazev)), h("span", { class: "cap" }, f.mam ? "Máš" : "Sleduješ"), why),
      h("div", {}, h("ul", {}, f.zpravy.map(z => h("li", { class: z.druh === "pozor" ? "dulezite" : null }, h("p", {}, z.text), z.datum || z.url ? h("span", { class: "cap" }, den(z.datum), z.url && safe(z.url) ? [" · ", h("a", { href: z.url, target: "_blank", rel: "noopener noreferrer" }, "původní zpráva")] : null) : null))), msg, done));
    return el;
  };
  (async () => {
    let d; try { d = await api("zmeny"); } catch (e) { return put(box, head("Co je nového"), h("p", { class: "mute" }, e.message)); }
    const list = h("div", {}), top = h("div", {});
    const title = () => put(top, list.children.length ? head("Co je nového", "Za poslední týdny. Změnilo něco z toho tvůj důvod ke koupi?") : head("Nic nového", d.bez_dat.length === d.celkem ? "O tvých firmách se mi teď nepodařilo nic zjistit." : "Od poslední návštěvy se u tvých firem nic důležitého nestalo."));
    list.append(...d.firmy.map(f => firm(f, title))); title();
    put(box, top, list, d.prijde.length ? h("div", { class: "prijde" }, h("h3", {}, "Kdy přijdou výsledky"), h("ul", {}, d.prijde.map(p => h("li", {}, h("strong", {}, (p.odhad ? "kolem " : "") + den(p.datum)), h("a", { href: "#/firma/" + p.ticker }, p.nazev)))), h("p", { class: "mute small" }, "Kolem výsledků cena skáče víc než jindy. Pro dlouhé držení to důvod k obchodu není.")) : null,
      h("p", { class: "mute small", style: "margin-top:22px" }, tip("Co hlídám", "Čtvrtletní výsledky proti loňsku, změny dividendy, neobvyklé pohyby ceny a u firem z americké burzy i úřední oznámení, třeba výměnu vedení, změnu auditora nebo zpoždění účetní zprávy. U českých a evropských firem oznámení nevidím, mrkni proto i do zpráv na stránce firmy."), d.bez_dat.length ? `. Teď se nepodařilo zjistit nic o: ${d.bez_dat.join(", ")}.` : "."));
  })();
  return box;
}

// Kontrola před nákupem: nejdřív možná ztráta, pak podíl, důvod a vlastní hranice.
function beforeBuy(d) {
  const amount = h("input", { type: "number", min: 1, step: "any", value: 10000, required: true }), why = h("textarea", { maxlength: 1000, placeholder: "Třeba: věřím, že elektřina bude dražší." }), limit = h("input", { type: "number", min: 5, max: 90, value: 25 }), when = h("input", { type: "date", max: isoDay(), value: isoDay() });
  const out = h("div", { class: "vysl", "aria-live": "polite" }), btn = h("button", { class: "btn" }, "Koupeno, hlídej mi to"), msg = h("p", { class: "chyba", role: "alert" });
  let timer, n = 0;
  async function check() {
    const me = ++n, a = +amount.value; if (!(a > 0)) return;
    let r; try { r = await post("nakup", { ticker: d.ticker, castka: a }); } catch (e) { put(out, h("p", {}, e.message)); return; }
    if (me !== n) return;
    put(out, r.ztrata_spatny_rok == null ? h("p", { class: "velke" }, "Ztrátu nejde odhadnout, chybí dost živých cen. To samo je důvod k opatrnosti.") : [h("p", {}, "Ve špatném roce, zhruba jednom z deseti, tě to může stát"), h("p", { class: "cislo" }, kc(r.ztrata_spatny_rok)), h("p", { class: "mute" }, "nebo víc. Krize umí být horší."), bars(-r.ztrata_spatny_rok, -r.ztrata_fond, d.nazev)],
      r.podil == null ? h("p", { class: "bod" }, account.jmeno ? "Zapiš si akcie a fondy, které máš, a ukážu, jak velká část tvých peněz to je." : "S účtem ukážu i to, jak velká část tvých peněz to je.") : h("p", { class: "bod" }, `Firma by tvořila ${pct(r.podil, false)} tvých peněz. `, r.strop == null ? "To je rozumný díl." : r.strop > 0 ? `Aby nepřesáhla desetinu, kup nejvýš za ${kc(Math.floor(r.strop / 100) * 100)}.` : "To je víc než desetina i bez dalšího nákupu."),
      r.kolisavost_po != null && r.kolisavost_pred != null ? h("p", {}, r.kolisavost_po > r.kolisavost_pred * 1.05 ? "Celek bude kolísat víc než teď." : r.kolisavost_po < r.kolisavost_pred * .95 ? "Celek bude klidnější než teď." : "Kolísání celku se skoro nezmění.") : null);
  }
  amount.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(check, 300); }); check();
  return h("section", { class: "nakup", id: "nakup" }, h("form", { onsubmit: async e => {
    e.preventDefault(); btn.disabled = true; msg.textContent = "";
    try { await withAccount(() => post("moje", { ticker: d.ticker, horizont: horizon, tema: d.tema, typ: "mam", castka: +amount.value, datum: when.value || null, duvod: why.value, hranice: limit.value ? +limit.value : null })); location.hash = "#/moje"; }
    catch (x) { if (x.status !== 401) msg.textContent = x.message; } btn.disabled = false;
  } }, h("div", {}, h("h2", {}, "Než koupíš"), h("p", { class: "mute" }, "Vyplň to dřív, než pošleš peníze. Za půl roku si na důvod nevzpomeneš.")),
    field("Kolik chceš vložit (Kč)", null, amount), field("Proč zrovna tahle firma", null, why), field("Kdy si to znovu rozmyslím", "Když cena klesne o tolik procent. Není to pokyn k prodeji.", limit), field("Den nákupu", null, when), msg, h("div", {}, btn)), out);
}

let turn = 0, first = true;
async function route() {
  const me = ++turn; let name = "", args = [];
  try { [name = "", ...args] = location.hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent); } catch { name = "?"; }
  const active = "#/" + ({ tema: "trendy", firma: "firmy", denik: "moje", import: "moje" }[name] || name);
  document.querySelectorAll("nav a").forEach(a => a.getAttribute("href") === active ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  document.getElementById("hledat").style.visibility = ["", "firmy"].includes(name) ? "hidden" : "";
  const known = Object.hasOwn(pages, name), slow = setTimeout(() => me === turn && root.replaceChildren(hero(h("h1", { class: "nacita" }, "Stahuju data…"), h("p", { class: "velke mute", style: "margin-top:20px" }, "Poprvé to může trvat i půl minuty."))), 150);
  let view;
  try { view = account.server && !account.jmeno && !["pozvanka", "obnova", "soukromi"].includes(name) ? closed() : known ? await pages[name](...args) : [hero(h("h1", {}, "Tahle stránka neexistuje"), h("p", { style: "margin-top:26px" }, go("#/", "Na začátek")))]; }
  catch (e) { if (e.status === 401 && account.server) { await loadAccount(); if (!account.jmeno) { clearTimeout(slow); if (me === turn) route(); return; } } view = [hero(h("h1", {}, "Tohle se nepovedlo"), h("p", { class: "velke mute", style: "margin:20px 0 28px" }, e.message), h("div", { class: "row" }, h("button", { class: "btn", onclick: route }, "Zkusit znovu"), go("#/", "Na začátek", true)))]; }
  clearTimeout(slow); if (me !== turn) return;
  root.replaceChildren(...view.flat(3).filter(Boolean)); scrollTo({ top: 0, behavior: "instant" });
  const h1 = root.querySelector("h1"); document.title = name ? h1.textContent + " | Kompas" : "Kompas: druhý názor, než koupíš akcii";
  if (!first) { h1.tabIndex = -1; h1.focus({ preventScroll: true }); } first = false; stick();
}
// Zelená plocha se zastaví, až je vidět celá, a bílý list přes ni přejede.
function stick() { const e = root.querySelector(".hero"); if (e) e.style.setProperty("--drz", Math.min(76, innerHeight - e.offsetHeight) + "px"); }
new ResizeObserver(stick).observe(root); addEventListener("resize", stick);
document.getElementById("hledat").append(finder("Najít firmu"));
addEventListener("hashchange", route); loadAccount().then(route);
root.addEventListener("focusin", e => { if (e.target.closest(".hero") && scrollY > 80 && e.target.matches(":focus-visible")) scrollTo({ top: 0 }); });
