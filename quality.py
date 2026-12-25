"""Finanční zdraví a ocenění podle zveřejněných vzorců. Roční údaje jsou seřazené od nejnovějšího.

Piotroski (2000): devět testů zlepšování firmy
Novy-Marx (2013): hrubý zisk / celková aktiva
Altman (1995): Z'' pro nevýrobní firmy, hranice 1,1 a 2,6
Loughran a Wellman (2011), Gray a Vogel (2012): EBITDA a volná hotovost k hodnotě celé firmy (EV)
"""
from __future__ import annotations

import math

FINANCIAL = "Financial Services"  # u bank a pojišťoven tyto vzorce nedávají smysl


def _num(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _at(y: dict, key: str, i: int):
    row = y.get(key) or []
    return _num(row[i]) if i < len(row) else None


def _div(a, b):
    return a / b if a is not None and b not in (None, 0) else None


def _cmp(a, b, test):
    return None if a is None or b is None else test(a, b)


def f_score(y: dict) -> dict[str, bool | None]:
    """Devět testů. None = chybí údaj, takový test se nepočítá pro ani proti."""
    g = lambda k, i: _at(y, k, i)
    roa = [_div(g("zisk", i), g("aktiva", i + 1)) for i in (0, 1)]  # aktiva na začátku roku
    cfo = _div(g("provozni_hotovost", 0), g("aktiva", 1))
    avg = lambda i: None if g("aktiva", i) is None or g("aktiva", i + 1) is None else (g("aktiva", i) + g("aktiva", i + 1)) / 2
    lev = [_div(g("dlouhy_dluh", i), avg(i)) for i in (0, 1)]
    liq = [_div(g("obezna", i), g("kratke_zavazky", i)) for i in (0, 1)]
    margin = [_div(g("hruby_zisk", i), g("trzby", i)) for i in (0, 1)]
    turn = [_div(g("trzby", i), g("aktiva", i + 1)) for i in (0, 1)]
    shares = _div(g("akcie", 0), g("akcie", 1))
    if shares is not None and not 0.7 < shares < 1.4:
        shares = None  # nejspíš štěpení akcií, ne skutečná emise
    up, down = (lambda a, b: a > b), (lambda a, b: a < b)
    return {
        "Firma je v zisku": _cmp(roa[0], 0, up),
        "Z provozu přitéká hotovost": _cmp(cfo, 0, up),
        "Výnosnost aktiv roste": _cmp(roa[0], roa[1], up),
        "Hotovost je lepší než účetní výsledek": _cmp(cfo, roa[0], up),
        "Dlouhodobý dluh klesá": _cmp(lev[0], lev[1], lambda a, b: a < b or a == b == 0),
        "Platební schopnost se zlepšuje": _cmp(liq[0], liq[1], up),
        "Nepřibývají nové akcie": _cmp(shares, 1.005, down),
        "Hrubá marže roste": _cmp(margin[0], margin[1], up),
        "Aktiva vydělávají víc tržeb": _cmp(turn[0], turn[1], up),
    }


def z_score(y: dict) -> float | None:
    """Altman Z'' = 6,56 X1 + 3,26 X2 + 6,72 X3 + 1,05 X4"""
    a, eq = _at(y, "aktiva", 0), _at(y, "vlastni_kapital", 0)
    ca, cl, re, ebit = (_at(y, k, 0) for k in ("obezna", "kratke_zavazky", "nerozdeleny_zisk", "ebit"))
    if not a or None in (eq, ca, cl, re, ebit) or a - eq <= 0:
        return None
    return 6.56 * (ca - cl) / a + 3.26 * re / a + 6.72 * ebit / a + 1.05 * eq / (a - eq)


def metrics(info: dict) -> dict:
    """Vše potřebné pro hodnocení jedné firmy; co nejde spočítat, je None."""
    y = info.get("roky") or {}
    g = lambda k, i=0: _at(y, k, i)
    bank = info.get("sector") == FINANCIAL
    tests = {} if bank else f_score(y)
    known = [v for v in tests.values() if v is not None]
    profit, cash_in = g("zisk"), g("provozni_hotovost")
    out = {"banka": bank, "testy": tests, "f_splneno": sum(known), "f_znamo": len(known),
           "hruby_zisk_aktiva": None if bank else _div(g("hruby_zisk"), g("aktiva")),
           "z": None if bank else z_score(y), "rok": (y.get("datum") or [None])[0],
           # Čerstvě vybrané peníze od investorů umí ostatní ukazatele vylepšit, proto se to hlídá zvlášť.
           "pali_hotovost": not bank and profit is not None and cash_in is not None and profit < 0 and cash_in < 0,
           "ztrata": profit is not None and profit < 0, "nove_akcie": None}
    shares = _div(g("akcie", 0), g("akcie", 1))
    if shares is not None and 0.7 < shares < 1.4:
        out["nove_akcie"] = shares - 1
    # Hodnota firmy v měně účetnictví. Tržní hodnota bývá v jiné měně (třeba TSMC), proto kurz.
    cap, rate = _num(info.get("marketCap")), _num(info.get("kurz"))
    debt, cash = _num(info.get("totalDebt")), _num(info.get("totalCash"))
    value = cap * rate if cap and rate else None
    ev = None if bank or None in (value, debt, cash) else value + debt - cash
    if ev is not None and ev <= 0:
        ev = None
    out["ebitda_ev"] = _div(_num(info.get("ebitda")), ev)
    out["fcf_ev"] = _div(_num(info.get("freeCashflow")), ev)
    # Banky a pojišťovny: výnos na vlastní kapitál a majetek, cena proti zisku a účetní hodnotě.
    out["roe"] = _div(profit, g("vlastni_kapital")) if bank else None
    out["roa"] = _div(profit, g("aktiva")) if bank else None
    out["zisk_cena"] = _div(profit, value) if bank else None
    out["kapital_cena"] = _div(g("vlastni_kapital"), value) if bank else None
    return out
