"""Co mám, co hrozí a jestli to má cenu. Všechno v korunách a proti světovému fondu, protože ten je skutečná alternativa."""
from __future__ import annotations

import math
from datetime import date, timedelta

import numpy as np
import pandas as pd

import scoring as sc

TAX_YEARS = 3          # časový test: prodej po třech letech od nákupu je bez daně
MAX_SHARE = 0.10       # upozornění na velkou sázku na jednu firmu (naše hranice, ne zákon)
MAX_THEME = 0.40
# Světové akcie po inflaci (Dimson, Marsh, Staunton): průměrný složený výnos a kolísavost 1900-2022, opatrně výnos od roku 2000.
REAL_RETURN, CAUTIOUS_RETURN, WORLD_SD = 0.05, 0.035, 0.174
UNITS = {"GBp": "GBP", "ILA": "ILS", "ZAc": "ZAR"}


def unit(currency: str | None) -> str | None:
    return UNITS.get(currency, currency)


def pair(currency: str | None) -> str | None:
    c = unit(currency)
    return f"{c}CZK=X" if c and c != "CZK" else None


SUFFIX = {"PR": "CZK", "DE": "EUR", "F": "EUR", "PA": "EUR", "AS": "EUR", "MI": "EUR", "MC": "EUR", "BR": "EUR", "HE": "EUR", "VI": "EUR", "SG": "EUR", "MU": "EUR",
          "DU": "EUR", "LS": "EUR", "L": "GBp", "SW": "CHF", "ST": "SEK", "CO": "DKK", "OL": "NOK", "WA": "PLN", "T": "JPY", "HK": "HKD", "TO": "CAD", "AX": "AUD"}
FX = sorted(f"{x}CZK=X" for x in {*map(unit, SUFFIX.values()), "USD"} - {"CZK"})


def currency_of(ticker: str, info: dict | None = None) -> str | None:
    return (info or {}).get("currency") or (SUFFIX.get(ticker.rsplit(".", 1)[1]) if "." in ticker else "USD")


def in_czk(hist: pd.DataFrame, ticker: str, currency: str | None) -> pd.Series:
    """Cena včetně dividend převedená na koruny. Kurz chybějící v daný den se bere z předchozího."""
    if ticker not in hist or not currency:
        return pd.Series(dtype=float)
    s = hist[ticker].dropna() / (100 if currency in UNITS else 1)  # Londýn uvádí ceny v pencích
    fx = pair(currency)
    if fx is None:
        return s
    if fx not in hist:
        return pd.Series(dtype=float)
    return (s * hist[fx].ffill().reindex(s.index)).dropna()


def growth(s: pd.Series, start: str, end: str | None = None) -> float | None:
    """Kolikrát se vložená koruna znásobila od nákupu."""
    s = s.loc[: pd.Timestamp(end)] if end else s
    before = s.loc[: pd.Timestamp(start)]
    return float(s.iloc[-1] / before.iloc[-1]) if len(before) and before.iloc[-1] > 0 else None


def tax_free(bought: str) -> date:
    d = date.fromisoformat(bought)
    try:
        end = d.replace(year=d.year + TAX_YEARS)
    except ValueError:  # 29. února
        end = date(d.year + TAX_YEARS, 3, 1)
    return end + timedelta(days=1)


def risk(series: dict[str, pd.Series], values: dict[str, float]) -> float | None:
    """Roční kolísavost celku z týdenních výnosů za poslední dva roky, včetně toho, jak se firmy hýbou spolu."""
    values = {k: v for k, v in values.items() if v > 0}
    if not values or any(len(series.get(k, ())) < 200 for k in values):
        return None
    r = np.log(pd.DataFrame({k: series[k] for k in values}).ffill(limit=5).iloc[-504:].iloc[::5]).diff().dropna()
    if len(r) < 40:
        return None
    w = np.array([values[k] for k in r.columns]) / sum(values.values())
    return float(math.sqrt(max(0.0, w @ np.atleast_2d(np.cov(r.T.values)) @ w) * 252 / 5))


def bad_year(vol: float | None) -> float | None:
    """Ztráta, kterou překoná zhruba jeden rok z deseti. Krize umí být horší."""
    return None if vol is None else math.exp(-1.2816 * vol) - 1


def watch(e: dict, gain: float | None, verdict_now: str | None, share: float | None, today: date) -> list[dict]:
    """Důvody, proč se k firmě vrátit. Nikdy neříká prodej, jen připomene, co sis určil."""
    out = []
    limit = e.get("hranice")
    if gain is not None and limit and gain <= -limit / 100:
        out.append({"klic": "hranice", "druh": "pozor", "text": f"Je {-gain * 100:.0f} % pod nákupem a tvoje hranice byla {limit} %. Platí ještě tvůj důvod ke koupi?"})
    order = {sc.GO: 2, sc.WAIT: 1, sc.NO: 0}
    # Po změně vzorců se závěry porovnávat nedají, rozdíl by nebyl změna firmy.
    if e.get("verze") == sc.VERSION and verdict_now in order and order[verdict_now] < order.get(e.get("zaver"), -1):
        out.append({"klic": "zhorseni", "druh": "pozor", "text": f"Hodnocení se zhoršilo: „{e['zaver']}“ → „{verdict_now}“."})
    if share is not None and share > MAX_SHARE:
        out.append({"klic": "podil", "druh": "pozor", "text": f"Tvoří {share * 100:.0f} % všeho, co máš v akciích. Jedna špatná zpráva se na tobě pozná."})
    if e["typ"] == "mam":
        left = (tax_free(e["datum"]) - today).days
        if 0 < left <= 120:
            d = date.fromisoformat(e["datum"])
            out.append({"klic": "dan", "druh": "info", "text": f"Za {left} dní splní nákup z {d.day}. {d.month}. {d.year} tříletý daňový test. Prodej potom je bez daně."})
    return out


def build(entries: list[dict], series: dict[str, pd.Series], world: pd.Series, funds: float, verdicts: dict[str, str], themes: dict[str, str | None],
          today: date | None = None) -> dict:
    today = today or date.today()
    rows, values, paid, alt = [], {}, 0.0, 0.0
    for e in entries:
        s = series.get(e["ticker"], pd.Series(dtype=float))
        end = e.get("prodano")
        g, w = growth(s, e["datum"], end), growth(world, e["datum"], end)
        if g is None and not end and e.get("kusy") and e.get("castka") and len(s):
            g = e["kusy"] * float(s.iloc[-1]) / e["castka"]  # historie cen začíná až po nákupu, ale od brokera znám počet kusů
        rows.append({**e, "zisk": g - 1 if g else None, "trh": w - 1 if w else None, "hodnota": e["castka"] * g if g and e.get("castka") else None})
        if e["typ"] == "mam" and rows[-1]["hodnota"] and w:
            values[e["ticker"]] = values.get(e["ticker"], 0) + rows[-1]["hodnota"]
            paid += e["castka"]
            alt += e["castka"] * w
    stocks, total = sum(values.values()), sum(values.values()) + funds
    for r in rows:
        share = values.get(r["ticker"], 0) / total if total and r["typ"] == "mam" else None
        r["podil"] = share
        r["zaver_ted"] = verdicts.get(r["ticker"])
        r["upozorneni"] = [] if r["typ"] == "prodano" else watch(r, r["zisk"], r["zaver_ted"], share, today)
        r["bez_dane_od"] = tax_free(r["datum"]).isoformat() if r["typ"] == "mam" else None
    vol = risk({**series, "_svet": world}, {**values, "_svet": funds})
    by_theme: dict[str, float] = {}
    for t, v in values.items():
        if themes.get(t):
            by_theme[themes[t]] = by_theme.get(themes[t], 0) + v / total
    top = max(by_theme.items(), key=lambda x: x[1], default=(None, 0))
    return {"zaznamy": rows, "souhrn": {
        "akcie": stocks, "fondy": funds, "celkem": total, "vlozeno": paid, "zisk": stocks / paid - 1 if paid else None,
        "misto_toho_fond": alt / paid - 1 if paid else None, "rozdil_kc": stocks - alt if paid else None, "firem": len(values),
        "kolisavost": vol, "spatny_rok": bad_year(vol), "tema": top[0] if top[1] > MAX_THEME else None, "tema_podil": top[1] or None}}


def before_buy(ticker: str, amount: float, series: dict[str, pd.Series], world: pd.Series, values: dict[str, float], funds: float) -> dict:
    """Co nákup udělá s celkem, ještě než se stane."""
    total = sum(values.values()) + funds
    after = {**values, ticker: values.get(ticker, 0) + amount}
    pool = {**series, "_svet": world}
    own, now, then = risk(pool, {ticker: 1}), risk(pool, {**values, "_svet": funds}), risk(pool, {**after, "_svet": funds})
    share = after[ticker] / (total + amount)
    cap = None
    if total and share > MAX_SHARE:  # kolik by šlo koupit, aby podíl nepřekročil hranici
        cap = max(0.0, (MAX_SHARE * total - values.get(ticker, 0)) / (1 - MAX_SHARE))
    return {"podil": share if total else None, "strop": cap, "ztrata_spatny_rok": amount * bad_year(own) if own else None,
            "ztrata_fond": amount * b if (b := bad_year(risk(pool, {"_svet": 1}))) else None,
            "kolisavost_pred": now if total else None, "kolisavost_po": then if total else None}


def simulate(start: float, monthly: float, years: int, goal: float | None, mean: float, sd: float, n: int = 20000) -> dict:
    """Vývoj v dnešních korunách (po inflaci). mean je průměrný roční složený výnos, sd roční kolísavost."""
    rng = np.random.default_rng(7)
    months = years * 12
    step = np.exp(rng.normal(math.log(1 + mean) / 12, sd / math.sqrt(12), (n, months)))
    v = np.full(n, float(start))
    path = [[start] * 3]
    for m in range(months):
        v = (v + monthly) * step[:, m]
        if m % 12 == 11:
            path.append([float(x) for x in np.percentile(v, [10, 50, 90])])
    put = start + monthly * months
    return {"vlozeno": put, "roky": path, "sance": float((v >= goal).mean()) if goal else None, "ztrata": float((v < put).mean())}


def score(snaps: list[dict], series: dict[str, pd.Series], world: pd.Series, horizons: dict[str, int]) -> dict:
    """Jak dopadly uložené závěry proti světovému fondu. Počítá se jen to, čemu už uplynula doba."""
    out = {}
    for h, days in horizons.items():
        groups: dict[str, list[float]] = {}
        dates = set()
        for snap in snaps:
            w = world.loc[pd.Timestamp(snap["den"]):]
            if len(w) <= days:
                continue
            end = w.index[days].date().isoformat()
            fund = growth(world, snap["den"], end)
            for t, v in snap["zavery"].items():
                g = growth(series.get(t, pd.Series(dtype=float)), snap["den"], end)
                if g and fund and v.get(h):
                    groups.setdefault(v[h], []).append(g / fund - 1)
                    dates.add(snap["den"])
        out[h] = {"tydnu": len(dates), "skupiny": {k: {"n": len(v), "proti_fondu": float(np.mean(v)), "lepsi": float(np.mean(np.array(v) > 0))} for k, v in groups.items()}}
    return out
