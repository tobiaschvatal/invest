"use strict";
// Zvolí jazyk a měnu, stáhne jeden překlad a teprve pak spustí aplikaci. Napoprvé rozhoduje nastavení prohlížeče.
(async () => {
  const json = async u => { const r = await fetch(u); if (!r.ok) throw new Error(u); return r.json(); };
  try {
    const LANGS = await json("api/jazyky"), CURRENCIES = ["CZK", "EUR", "USD", "GBP", "PLN", "CHF", "CAD", "AUD"];
    const device = (navigator.language || "en").toLowerCase(), saved = (key, ok) => { const v = localStorage.getItem(key); return ok.includes(v) ? v : null; };
    const LANG = saved("jazyk", LANGS.map(l => l.kod)) || (LANGS.find(l => l.prohlizec.includes(device.split("-")[0])) || { kod: "en" }).kod;
    const COUNTRY = { cs: "CZK", pl: "PLN", "en-gb": "GBP", "en-ca": "CAD", "fr-ca": "CAD", "en-au": "AUD", "de-ch": "CHF", "fr-ch": "CHF", "it-ch": "CHF", "de-li": "CHF", "en-ie": "EUR", "pt-br": "USD" };
    const euro = /^(sk|de|fr|it|nl|pt|fi|el|sl|hr|et|lv|lt|ga|bg)\b/.test(device) || ["es", "es-es"].includes(device);
    const CUR = saved("mena", CURRENCIES) || COUNTRY[device] || COUNTRY[device.split("-")[0]] || (euro ? "EUR" : "USD");
    const [mine, en] = await Promise.all([json(`jazyky/${LANG}.json`), LANG === "cs" || LANG === "en" ? null : json("jazyky/en.json")]), words = { ...en?.stranka };
    for (const k in mine.stranka) if (mine.stranka[k]) words[k] = mine.stranka[k];
    window.NAYSAY = { LANG, LANGS, CUR, CURRENCIES, LOCALE: device.startsWith(LANG + "-") ? device : mine.jazyk.locale, about: mine.jazyk, words };
    const e = document.createElement("script"); e.src = "app.js"; document.body.append(e);
  } catch {
    document.body.classList.remove("start");
    const p = document.createElement("p"); p.style.padding = "60px 24px";
    p.textContent = "Naysay isn't responding. Try again in a moment. / Naysay teď neodpovídá, zkus to za chvíli."; document.getElementById("app").append(p);
  }
})();
