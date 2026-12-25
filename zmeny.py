"""Co se u firmy stalo a co ji čeká. Jen fakta s datem, žádný pokyn k obchodu."""
from __future__ import annotations

from jazyk import date_text, tx
from datetime import date

import pandas as pd

import scoring as sc

NEWS_DAYS, QUARTER_DAYS, AHEAD_DAYS = 45, 130, 45
# Body amerického hlášení 8-K, které stojí za pozornost. Běžné (výsledky, hlasování, tiskové zprávy) se vynechávají.
ITEMS = {
    "1.03": ("pozor", "Firma oznámila úpadek nebo jeho hrozbu."),
    "4.02": ("pozor", "Firma přiznala, že na její starší účetní výkazy není spoleh."),
    "3.01": ("pozor", "Firma nesplňuje pravidla burzy nebo z ní odchází."),
    "2.04": ("pozor", "Nastala událost, kvůli které může firma muset splatit dluh dřív."),
    "4.01": ("pozor", "Firma mění auditora."),
    "2.06": ("pozor", "Firma odepsala část majetku, protože ztratil hodnotu."),
    "2.05": ("pozor", "Firma ruší část provozu nebo propouští."),
    "5.01": ("info", "Firma má nového vlastníka s rozhodujícím vlivem."),
    "2.01": ("info", "Firma dokončila větší nákup nebo prodej majetku."),
    "1.02": ("info", "Skončila důležitá smlouva."),
    "1.01": ("info", "Firma uzavřela důležitou smlouvu."),
    "5.02": ("info", "Mění se lidé ve vedení nebo jejich odměny."),
}


def day(d: date | str) -> str:
    d = date.fromisoformat(d) if isinstance(d, str) else d
    return date_text(d)


def _compare(name: str, now: float | None, before: float | None) -> tuple[str, bool] | None:
    """Věta o změně proti loňsku a jestli je to zhoršení."""
    if now is None or before is None or not before:
        return None
    if name == "zisk" and (now < 0 or before < 0):
        if now < 0 and before < 0:
            return (tx("ztráta se prohloubila"), True) if now < before else (tx("ztráta se zmenšila"), False)
        return (tx("místo loňského zisku je ztráta"), True) if now < 0 else (tx("po loňské ztrátě je zisk"), False)
    x = now / before - 1
    if abs(x) < 0.02:
        return tx("{0} zhruba jako loni", tx(name)), False
    size = tx("o {0:.0f} %", abs(x) * 100) if x < 1 else tx("víc než dvojnásobně")
    verb = {"zisk": ("zisk vzrostl {0}", "zisk klesl {0}"), "tržby": ("tržby vzrostly {0}", "tržby klesly {0}")}[name][x < 0]
    return tx(verb, size), x < -0.1


def results(quarters: list[dict], filings: list[dict], today: date) -> dict | None:
    if not quarters:
        return None
    q = max(quarters, key=lambda x: x["do"])
    end = date.fromisoformat(q["do"])
    if not 0 <= (today - end).days <= QUARTER_DAYS:
        return None
    old = next((x for x in quarters if abs((end - date.fromisoformat(x["do"])).days - 365) <= 20), None)
    parts = [p for k, n in (("trzby", "tržby"), ("zisk", "zisk")) if old and (p := _compare(n, q.get(k), old.get(k)))]
    if not parts:
        return None
    text = tx(" a ").join(p[0] for p in parts)
    report = next((f for f in filings if f["typ"] in ("10-Q", "10-K") and f["datum"] > q["do"]), None)
    return {"klice": [f"vysledky:{q['do']}"], "druh": "pozor" if any(p[1] for p in parts) else "info", "datum": report["datum"] if report else None, "url": report["url"] if report else None,
            "text": tx("Výsledky za čtvrtletí do {0}: {1}.", day(end), text)}


def dividend(paid: list[tuple[str, float]], today: date) -> dict | None:
    if not paid:
        return None
    when, amount = paid[-1]
    d = date.fromisoformat(when)
    if not 0 <= (today - d).days <= NEWS_DAYS:
        return None
    # Porovnává se se stejnou výplatou před rokem, protože během roku bývají různě velké.
    old = next((a for w, a in reversed(paid[:-1]) if abs((d - date.fromisoformat(w)).days - 365) <= 45), None)
    if not old or abs(amount / old - 1) < 0.05:
        return None
    x = amount / old - 1
    size = tx("o {0:.0f} %", abs(x) * 100) if x < 1 else tx("víc než dvojnásobně")
    return {"klice": [f"dividenda:{when}"], "druh": "pozor" if x < 0 else "info", "datum": when, "url": None, "text": tx("Dividenda je proti loňské {0} {1}.", tx("nižší") if x < 0 else tx("vyšší"), size)}


def announcements(filings: list[dict], today: date) -> list[dict]:
    out = []
    for f in sorted(filings, key=lambda f: f["datum"], reverse=True):
        if not 0 <= (today - date.fromisoformat(f["datum"])).days <= NEWS_DAYS:
            continue
        if f["typ"].startswith("NT 10"):
            later = min((x["datum"] for x in filings if x["typ"] == f["typ"].removeprefix("NT ") and x["datum"] >= f["datum"]), default=None)
            found = [("pozor", tx("Firma nestihla odevzdat účetní zprávu včas.") + (tx(" Odevzdala ji {0}.", day(later)) if later else tx(" Zatím ji neodevzdala.")))]
        else:
            found = [(ITEMS[i][0], tx(ITEMS[i][1])) for i in ITEMS if i in f["body"]] if f["typ"].startswith("8-K") else []
        text = " ".join(x[1] for x in found[:3])
        if same := next((o for o in out if o["text"] == text), None):  # opakovaná zpráva se ukáže jednou, s nejnovějším datem
            same["klice"].append(f"oznameni:{f['id']}")
        elif found:
            out.append({"klice": [f"oznameni:{f['id']}"], "druh": "pozor" if any(x[0] == "pozor" for x in found) else "info", "datum": f["datum"], "url": f["url"], "text": text})
    return out


def price_move(own: pd.Series, today: date) -> dict | None:
    """Pohyb za měsíc, který je i na tuhle akcii neobvyklý."""
    x, vol = sc.change(own, 21), sc.volatility(own) if len(own) > 60 else None
    if x is None or vol is None or not sc.traded(own) or abs(x) < max(0.12, 1.65 * vol * (21 / 252) ** 0.5):
        return None
    return {"klice": [f"cena:{today:%Y-%m}:{'dolu' if x < 0 else 'nahoru'}"], "druh": "pozor" if x < 0 else "info", "datum": own.dropna().index[-1].date().isoformat(), "url": None,
            "text": tx("Cena se za měsíc pohnula o {0}, to je i na tuhle akcii hodně. Stalo se něco s firmou, nebo se jen změnila nálada?", sc.pct(x))}


def news_of(data: dict, own: pd.Series, seen: set[str], today: date) -> list[dict]:
    rows = [results(data["ctvrtleti"], data["oznameni"], today), dividend(data["dividendy"], today), price_move(own, today), *announcements(data["oznameni"], today)]
    rows = [r for r in rows if r and not set(r["klice"]) <= seen]
    for r in rows:
        if (n := len([k for k in r["klice"] if k not in seen])) > 1:
            r["text"] += tx(" Za poslední týdny {0}×.", n)
    return sorted(rows, key=lambda r: (r["druh"] != "pozor", -(date.fromisoformat(r["datum"]).toordinal() if r["datum"] else 0)))


def ahead(data: dict, today: date) -> dict | None:
    if not data["vysledky_kdy"]:
        return None
    left = (date.fromisoformat(data["vysledky_kdy"]) - today).days
    return {"datum": data["vysledky_kdy"], "za": left, "odhad": data["odhad"]} if 0 <= left <= AHEAD_DAYS else None


def build(entries: list[dict], found: dict[str, dict], series: dict[str, pd.Series], seen: dict[str, list[str]], today: date | None = None) -> dict:
    today = today or date.today()
    firms: dict[str, dict] = {}
    for e in sorted(entries, key=lambda e: e["datum"], reverse=True):
        if e["typ"] == "prodano":
            continue
        f = firms.setdefault(e["ticker"], {"ticker": e["ticker"], "nazev": e["nazev"], "mam": False, "duvod": "", "zaznam": e["id"]})
        if e["typ"] == "mam" and not f["mam"]:
            f |= {"mam": True, "zaznam": e["id"]}
        f["duvod"] = f["duvod"] or e.get("duvod", "")
    rows, plan, silent = [], [], []
    for t, f in firms.items():
        if t not in found:
            silent.append(f["nazev"])
            continue
        news = news_of(found[t], series.get(t, pd.Series(dtype=float)), set(seen.get(t, [])), today)
        if news:
            rows.append({**f, "zpravy": news})
        if a := ahead(found[t], today):
            plan.append({"ticker": t, "nazev": f["nazev"], **a})
    rows.sort(key=lambda r: (not r["mam"], r["zpravy"][0]["druh"] != "pozor", r["nazev"]))
    return {"firmy": rows, "prijde": sorted(plan, key=lambda p: p["datum"]), "bez_dat": silent, "celkem": len(firms)}
