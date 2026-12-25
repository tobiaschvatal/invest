"""Hodnocení z číselných faktů. Čisté funkce bez sítě a bez UI."""
from __future__ import annotations

from jazyk import about, tx
import math

import numpy as np
import pandas as pd

VERSION = "2026-12"  # změň při každé úpravě vzorců, skóre se pak počítá zvlášť
HORIZONS = {"Krátce (měsíc)": 21, "Středně (půl roku)": 126, "Dlouze (rok a víc)": 252}
GRADES = {"zdravi": "Zdraví firmy", "oceneni": "Ocenění", "trend": "Trend ceny", "riziko": "Stabilita ceny"}
GO, WAIT, NO, UNKNOWN = "Stojí za úvahu", "Zatím počkat", "Spíš ne", "Málo údajů"
# Trend funguje v řádu měsíců, ocenění a zdraví v řádu let. Vazba na téma se nepočítá: není doklad, že zvyšuje výnos.
WEIGHTS = {
    "Krátce (měsíc)": {"trend": 0.5, "faze": 0.2, "riziko": 0.3},
    "Středně (půl roku)": {"trend": 0.3, "zdravi": 0.3, "oceneni": 0.2, "riziko": 0.2},
    "Dlouze (rok a víc)": {"zdravi": 0.4, "oceneni": 0.4, "riziko": 0.2},
}
LINK_SCORE = {"hlavni": 100, "vyznamna": 65, "vedlejsi": 30}
LINK_TEXT = {"hlavni": "hlavní byznys", "vyznamna": "významná část", "vedlejsi": "vedlejší část"}
PHASES = {
    "rozjizdi": ("Rozjíždí se", "Zájem roste, cena zatím neutekla.", 100),
    "pada": ("Padá", "Ceny výrazně padají. Nejdřív zjisti proč.", 15),
    "horke": ("Horké", "Roste zájem i cena. Pozor na předražení.", 60),
    "napred": ("Cena běží napřed", "Akcie rostou, zájem lidí ne.", 35),
    "klid": ("Klid", "Zájem ani cena výrazně nerostou.", 40),
}
ATT_LIMIT, PRICE_LIMIT, FALL_LIMIT = 0.15, 0.05, -0.10


def num(x) -> float | None:
    """Číslo, nebo None. Yahoo občas vrací text 'Infinity' nebo NaN."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def scale(x, worst: float, best: float) -> float | None:
    x = num(x)
    return None if x is None else float(np.clip((x - worst) / (best - worst), 0, 1) * 100)


def mean_known(values, need: int = 1) -> float | None:
    known = [v for v in values if v is not None]
    return sum(known) / len(known) if len(known) >= need else None


def attention(views: pd.DataFrame) -> tuple[float | None, pd.Series]:
    """Změna zájmu: posledních 28 dní proti předchozím 6 měsícům, a týdenní řada (100 = běžný stav)."""
    v = views.asfreq("D").iloc[-364:]
    if len(v) < 210:
        return None, pd.Series(dtype=float)
    base = v.iloc[-210:-28].mean()
    v = v.loc[:, base >= 20]  # málo čtené články jen šumí
    if v.empty:
        return None, pd.Series(dtype=float)
    index = v.div(base[v.columns]).mean(axis=1) * 100
    now = index.iloc[-28:].mean()
    weekly = index[::-1].rolling(7).mean()[::-1].iloc[len(index) % 7 :: 7].dropna()
    return (float(now / 100 - 1) if np.isfinite(now) else None), weekly


def volume_index(volume: pd.DataFrame) -> pd.DataFrame:
    """Objem obchodů proti předchozímu půlroku a proti ostatním firmám (vyruší svátky a rušné dny celého trhu)."""
    v = volume.iloc[:-1].iloc[-252:]  # poslední den nemusí být uzavřený
    if len(v) < 146:
        return pd.DataFrame()
    base = v.iloc[-146:-20].mean()
    index = v.div(base.where(base > 0)).dropna(axis=1, how="all")
    return index.div(index.median(axis=1), axis=0) * 100


def attention_volume(index: pd.DataFrame, tickers: list[str]) -> tuple[float | None, pd.Series]:
    cols = [t for t in tickers if t in index]
    if len(cols) < 2:
        return None, pd.Series(dtype=float)
    now = index[cols].iloc[-20:].mean().median()
    weekly = index[cols].median(axis=1)[::-1].rolling(5).mean()[::-1].iloc[len(index) % 5 :: 5].dropna()
    return (float(now / 100 - 1) if np.isfinite(now) else None), weekly


def change(s: pd.Series, days: int) -> float | None:
    s = s.dropna()
    return float(s.iloc[-1] / s.iloc[-1 - days] - 1) if len(s) > days else None


def relative(px: pd.DataFrame, ticker: str, bench: str, days: int) -> float | None:
    """O kolik procentních bodů si akcie vedla lépe než světový trh."""
    if ticker not in px or bench not in px:
        return None
    both = px[[ticker, bench]].dropna()
    a, b = change(both[ticker], days), change(both[bench], days)
    return None if a is None or b is None else a - b


def basket_relative(px, tickers, bench, days=63) -> float | None:
    """Medián, aby téma netáhla jediná akcie."""
    vals = [v for t in tickers if (v := relative(px, t, bench, days)) is not None]
    return float(np.median(vals)) if len(vals) >= 2 else None


def phase(att: float | None, price: float | None) -> str | None:
    if att is None or price is None:
        return None
    if price <= FALL_LIMIT:
        return "pada"
    if att >= ATT_LIMIT:
        return "horke" if price >= PRICE_LIMIT else "rozjizdi"
    return "napred" if price >= PRICE_LIMIT else "klid"


def volatility(s: pd.Series, days: int = 63) -> float | None:
    """Očekávaná roční kolísavost na dané období. Nedávná (EWMA, lambda 0,94) se vrací k dvouleté s poločasem 21 dní."""
    r = np.log(s.dropna()).diff().dropna().iloc[-504:]
    if len(r) < 126:
        return None
    long = r.var()
    now = (r**2).ewm(alpha=0.06).mean().iloc[-1]
    a = math.log(2) / 21
    return float(math.sqrt((long + (now - long) * (1 - math.exp(-a * days)) / (a * days)) * 252))


def drawdown(s: pd.Series) -> float | None:
    s = s.dropna().iloc[-252:]
    return float((s / s.cummax() - 1).min()) if len(s) >= 40 else None


def price_range(s: pd.Series, days: int) -> tuple[float, float] | None:
    """Rozpětí, kam by se cena měla vejít v 8 případech z 10. Směr nepředpovídá."""
    vol = volatility(s, days)
    if vol is None:
        return None
    w = 1.2816 * vol * math.sqrt(days / 252)
    return math.exp(-w) - 1, math.exp(w) - 1


def momentum(px: pd.DataFrame, ticker: str, bench: str) -> float | None:
    """Vývoj proti trhu za 12 měsíců bez posledního měsíce, kde se pohyb často vrací."""
    if ticker not in px or bench not in px:
        return None
    return relative(px.iloc[:-21], ticker, bench, 231)


def _rank(x: float | None, sample: list) -> float | None:
    """Kolik procent firem ve vzorku je dražších. Záporný výnos znamená drahá, ne neznámá."""
    if x is None or len(sample) < 10:
        return None
    return 100 * (sum(v < x for v in sample) + 0.5 * sum(v == x for v in sample)) / len(sample)


def traded(s: pd.Series) -> bool:
    """Firma s krátkou nebo stojící cenou se nejspíš přestala obchodovat, nebo je na burze příliš krátce."""
    s = s.dropna()
    return len(s) >= 126 and s.iloc[-8:].nunique() > 1


def grades(ticker, px, bench, m: dict, sample: dict) -> dict[str, float | None]:
    """Ceny musí být všechny v jedné měně, jinak by trend měřil i pohyb kurzu."""
    s = px[ticker] if ticker in px else pd.Series(dtype=float)
    f = m["f_splneno"] / m["f_znamo"] if m["f_znamo"] >= 6 else None
    if m["banka"]:
        health = mean_known([scale(m["roe"], 0.04, 0.16), scale(m["roa"], 0.002, 0.013)], need=2)
        value = mean_known([scale(m["zisk_cena"], 0.04, 0.13), scale(m["kapital_cena"], 0.35, 1.2)], need=2)
    else:
        health = None if f is None else mean_known([scale(f, 0.2, 0.9), scale(m["hruby_zisk_aktiva"], 0.05, 0.5), scale(m["z"], 1.1, 2.6)], need=2)
        value = mean_known([_rank(m[k], sample[k]) for k in ("ebitda_ev", "fcf_ev")])
    if m["pali_hotovost"] and health is not None:
        health = min(health, 15.0)
    ok = traded(s)
    return {"zdravi": health, "oceneni": value, "trend": scale(momentum(px, ticker, bench), -0.3, 0.3) if ok else None,
            "riziko": mean_known([scale(volatility(s), 0.70, 0.15), scale(drawdown(s), -0.60, -0.10)], need=2) if ok else None}


WORDS = {"oceneni": ("levné", "střední", "drahé"), "riziko": ("vysoká", "střední", "nízká"), "trend": ("silný", "průměrný", "slabý")}


def word(score: float | None, grade: str = "") -> str:
    if score is None:
        return tx("neznámé")
    good, middle, bad = WORDS.get(grade, ("silné", "průměrné", "slabé"))
    return tx(good if score >= 65 else middle if score >= 35 else bad)


def _parts(g: dict, ph: str | None, horizon: str, in_theme: bool) -> tuple[dict, dict, float]:
    vals = {**g, "faze": PHASES[ph][2] if ph else None}
    # Firma mimo sledovaná témata se hodnotí jen podle toho, co u ní dává smysl.
    weights = {k: w for k, w in WEIGHTS[horizon].items() if in_theme or k != "faze"}
    known = {k: w for k, w in weights.items() if vals.get(k) is not None}
    return vals, known, sum(known.values()) / sum(weights.values())


def verdict(g: dict, ph: str | None, horizon: str, in_theme: bool = True) -> tuple[str, float | None]:
    vals, known, covered = _parts(g, ph, horizon, in_theme)
    if covered < 0.6 or "riziko" not in known:
        return UNKNOWN, None
    score = sum(vals[k] * w for k, w in known.items()) / sum(known.values())
    # Jedna opravdu slabá důležitá známka se nesmí schovat za průměr.
    weak = any(vals[k] < 20 for k in known if k != "faze")
    if score >= 60 and not weak:
        return GO, score
    return (WAIT if score >= 42 else NO), score


SAY = {"zdravi": ("zdravé hospodaření", "slabé hospodaření"), "oceneni": ("rozumná cena", "vysoká cena"), "trend": ("silný trend", "slabý trend"),
       "riziko": ("stabilní kurz", "prudké výkyvy"), "faze": ("rozjíždějící se téma", "stav celého tématu")}


def explain(g: dict, ph: str | None, horizon: str, in_theme: bool = True) -> str:
    """Jedna věta, proč závěr vyšel takhle."""
    v, score = verdict(g, ph, horizon, in_theme)
    if v == UNKNOWN:
        return tx("Chybí důležité údaje, tak radši nic netvrdím.")
    vals, known, _ = _parts(g, ph, horizon, in_theme)
    by = sorted(known, key=lambda k: known[k] * (vals[k] - 50))
    plus, minus = [tx(SAY[k][0]) for k in reversed(by) if vals[k] >= 60][:2], [tx(SAY[k][1]) for k in by if vals[k] < 40][:2]
    if v == WAIT and score >= 60:
        worst = min((k for k in known if k != "faze"), key=lambda k: vals[k])
        return tx("Celkově vychází dobře, ale {0} je tak velké mínus, že radši počkat.", tx(SAY[worst][1])) if worst != "riziko" else tx("Celkově vychází dobře, ale prudké výkyvy jsou tak velké mínus, že radši počkat.")
    text = " ".join(x for x in (tx("Pomáhá {0}.", tx(" a ").join(plus)) if plus else "", tx("Brzdí {0}.", tx(" a ").join(minus)) if minus else "") if x)
    return text or tx("Nic výrazně nevyčnívá, ani dobře, ani špatně.")


def pct(x, sign=True) -> str:
    x = num(x)
    if x is None:
        return tx("neznámé")
    return f"{x * 100:{'+' if sign else ''}.0f} %".replace("-", "−").replace(" %", about("procento"))


def reasons(ticker, px, bench, m, g, ph) -> tuple[list[str], list[str]]:
    pro, con = [], []
    if m["f_znamo"] >= 6:
        share, text = m["f_splneno"] / m["f_znamo"], tx("V pořádku má {0} z {1} kontrol hospodaření.", m['f_splneno'], m['f_znamo'])
        if share >= 0.75:
            pro.append(text)
        elif share <= 0.4:
            con.append(text)
    if m["ztrata"]:
        con.append(tx("Za poslední účetní rok byla ve ztrátě."))
    if m["pali_hotovost"]:
        con.append(tx("Peníze jí z provozu odtékají, takže žije z toho, co vybrala od investorů."))
    elif m["testy"].get("Hotovost je lepší než účetní výsledek") is False and not m["ztrata"]:
        con.append(tx("Vykázaný zisk není krytý hotovostí z provozu."))
    if (m["nove_akcie"] or 0) > 0.02:
        con.append(tx("Za rok přibylo {0} nových akcií, takže podíl současných vlastníků se ředí.", pct(m['nove_akcie'], False)))
    if (m["hruby_zisk_aktiva"] or 0) >= 0.4:
        pro.append(tx("Ze svého majetku dokáže vytěžit hodně."))
    if m["z"] is not None and m["z"] < 1.1:
        con.append(tx("Podle účetnictví má zvýšené riziko finančních potíží. U energetik a nemovitostí to bývá časté."))
    if g["oceneni"] is not None and g["oceneni"] >= 65:
        pro.append(tx("Na to, kolik vydělává, je levnější než většina velkých firem."))
    if g["oceneni"] is not None and g["oceneni"] < 35:
        con.append(tx("Na to, kolik vydělává, je dražší než většina velkých firem."))
    mom = momentum(px, ticker, bench)
    if mom is not None and abs(mom) >= 0.1:
        (pro if mom > 0 else con).append(tx("Dlouhodobější trend je {0} než u světového trhu.", tx("lepší") if mom > 0 else tx("horší")))
    s = px[ticker] if ticker in px else pd.Series(dtype=float)
    vol, dd = volatility(s), drawdown(s)
    if vol is not None and vol > 0.5:
        con.append(tx("Cena velmi kolísá."))
    if dd is not None and dd < -0.35:
        con.append(tx("Za poslední rok zažila propad o {0} z vrcholu.", pct(-dd, False)))
    if (g["riziko"] or 0) >= 65:
        pro.append(tx("Kurz je na akcii klidný."))
    if ph == "pada":
        con.append(tx("Ceny firem v celém tématu výrazně padají."))
    if len(s.dropna()) and not traded(s):
        con.append(tx("Yahoo má jen pár cen nebo se cena nehýbe. Firma je na burze krátce, nebo se přestala obchodovat."))
    if ph == "horke":
        con.append(tx("Téma je horké, nadšení už může být v ceně."))
    return pro, con
