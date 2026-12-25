"""Kolik z dividend opravdu zbyde. Odhad pro člověka, který daní v Česku, ne podklad pro přiznání."""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

import portfolio

CZECH_TAX = 0.15
# Země: (kolik srazí u zdroje, kolik z toho smlouva dovolí započítat na českou daň).
# Zdroj: PwC Worldwide Tax Summaries, sazby pro cizí drobné akcionáře a tabulka českých smluv, ověřeno 12/2026.
# USA počítají s formulářem W-8BEN, bez něj je srážka 30 %.
TAXES = {
    "Czech Republic": (0.15, 0.15), "United States": (0.15, 0.15), "Germany": (0.26375, 0.15), "France": (0.128, 0.10), "Netherlands": (0.15, 0.10),
    "Belgium": (0.30, 0.15), "Luxembourg": (0.15, 0.10), "Austria": (0.275, 0.10), "Switzerland": (0.35, 0.15), "Italy": (0.26, 0.15), "Spain": (0.19, 0.15),
    "Ireland": (0.25, 0.15), "Denmark": (0.27, 0.15), "Sweden": (0.30, 0.10), "Norway": (0.25, 0.15), "Finland": (0.30, 0.15), "Poland": (0.19, 0.05),
    "Hungary": (0.0, 0.15), "Greece": (0.05, 0.05), "Romania": (0.16, 0.10), "United Kingdom": (0.0, 0.15), "Canada": (0.25, 0.15), "Japan": (0.15315, 0.15),
    "China": (0.10, 0.10), "Hong Kong": (0.0, 0.05), "Taiwan": (0.21, 0.10), "South Korea": (0.20, 0.05), "Israel": (0.25, 0.15), "Brazil": (0.10, 0.15),
    "Singapore": (0.0, 0.05), "Mexico": (0.10, 0.10), "South Africa": (0.20, 0.15),
}


def tax(country: str | None) -> tuple[float, float, bool]:
    """Srážka u zdroje, doplatek v Česku a jestli zemi známe. Co cizina srazí nad smlouvu, si v Česku započítat nejde."""
    if not portfolio.czech_tax():
        return 0.0, 0.0, True
    if country not in TAXES:
        return CZECH_TAX, 0.0, False
    held, credit = TAXES[country]
    return held, max(0.0, CZECH_TAX - min(held, credit)), True


def shares(e: dict, close: pd.Series) -> float | None:
    """Počet kusů. Od brokera je přesný, jinak se dopočte z částky a ceny v den nákupu."""
    if e.get("kusy"):
        return e["kusy"]
    before = close.loc[: pd.Timestamp(e["datum"])]
    return e["castka"] / float(before.iloc[-1]) if e.get("castka") and len(before) and before.iloc[-1] > 0 else None


def expected(paid: list[tuple[date, float]], today: date) -> list[tuple[date, float]]:
    """Výplaty na příštích 12 měsíců podle posledních dvanácti: stejné termíny, stejné částky na akcii."""
    recent = [p for p in paid if 0 <= (today - p[0]).days <= 410]
    if not recent:
        return []
    gaps = sorted((b[0] - a[0]).days for a, b in zip(paid, paid[1:]))
    near = min(45, gaps[len(gaps) // 2] / 2) if gaps else 45
    year = lambda d: d + timedelta(days=365)
    # Loňská výplata, kterou už nahradila letošní, se nepočítá podruhé.
    slots = [p for p in recent if not any(abs((q[0] - year(p[0])).days) <= near for q in paid)]
    last = recent[-1][1]
    steady = len(recent) >= 3 and abs(recent[-2][1] / last - 1) < 0.02  # pravidelná výplata, která se během roku zvedla
    return sorted((max(year(d), today), max(a, last) if steady else a) for d, a in slots)


def build(records: list[dict], paid: dict[str, list[tuple[str, float]]], close: dict[str, pd.Series], rate, info: dict[str, dict], known: dict[str, str | None], today: date | None = None) -> dict:
    """`paid` jsou výplaty na akcii v měně burzy, `close` ceny v měně člověka bez dividend, `rate(ticker, den)` převod na ni."""
    today = today or date.today()
    firms, plan, silent, none, guess = [], [], set(), [], []
    got = this_year = 0.0
    names = {e["ticker"]: e["nazev"] for e in records if e["typ"] != "sleduji"}
    for t, name in names.items():
        own = [(e, shares(e, close[t]) if t in close else None) for e in records if e["ticker"] == t and e["typ"] != "sleduji"]
        if t not in paid or any(n is None for _, n in own):
            silent.add(name)
        if t not in paid:
            continue
        held, extra, sure = tax((info.get(t) or {}).get("country"))
        net = 1 - held - extra
        days = [(date.fromisoformat(d), a) for d, a in paid[t]]
        for e, n in own:
            for d, a in days:
                # Nárok má ten, kdo akcii koupil před rozhodným dnem a v ten den ji ještě měl.
                if n and e["datum"] < d.isoformat() <= min(e.get("prodano") or "9999", today.isoformat()) and (r := rate(t, d)):
                    got += (x := n * a * r * net)
                    this_year += x if d.year == today.year else 0
        now = sum(n for e, n in own if n and e["typ"] == "mam")
        if not now:
            continue
        ahead = [(d, now * a * r) for d, a in expected(days, today) if (r := rate(t, today))]
        if not ahead:
            none.append(name)
            continue
        soon = known.get(t)
        for i, (d, gross) in enumerate(ahead):
            fixed = i == 0 and bool(soon) and abs((date.fromisoformat(soon) - d).days) <= 45
            plan.append({"ticker": t, "nazev": name, "datum": soon if fixed else d.isoformat(), "jiste": fixed, "ciste": gross * net})
        gross = sum(g for _, g in ahead)
        firms.append({"ticker": t, "nazev": name, "hrube": gross, "ciste": gross * net, "doplatek": gross * extra, "srazka": held, "doma": extra})
        if not sure:
            guess.append(name)
    total = lambda k: sum(f[k] for f in firms)
    return {"zdaneno": portfolio.czech_tax(), "rok": {"hrube": total("hrube"), "ciste": total("ciste"), "doplatek": total("doplatek")}, "prislo": got, "letos": this_year,
            "firmy": sorted(firms, key=lambda f: -f["ciste"]), "prijde": sorted(plan, key=lambda p: p["datum"]), "nevyplaci": sorted(none), "bez_dat": sorted(silent), "odhad_dane": sorted(guess)}
