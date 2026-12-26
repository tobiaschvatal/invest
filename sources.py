"""Stahování faktů. Co se nepodaří získat, se vrací jako chybějící, nikdy se nedomýšlí."""
from __future__ import annotations

from jazyk import about, tx
import html
import re
import unicodedata
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import quote

import pandas as pd
import requests

import storage
from themes import BENCHMARK

HEADERS = {"User-Agent": "akcie-trendy/1.0 (personal research tool)"}
INFO_KEYS = ["currency", "financialCurrency", "marketCap", "forwardPE", "revenueGrowth", "operatingMargins", "totalCash", "totalDebt",
             "ebitda", "freeCashflow", "sector", "country", "longName", "shortName"]
STATEMENTS = {
    "income_stmt": {"trzby": ["Total Revenue", "Operating Revenue"], "hruby_zisk": ["Gross Profit"], "zisk": ["Net Income", "Net Income Common Stockholders", "Net Income Including Noncontrolling Interests"], "ebit": ["EBIT", "Operating Income"]},
    "balance_sheet": {"aktiva": ["Total Assets"], "obezna": ["Current Assets"], "kratke_zavazky": ["Current Liabilities"],
                      "dlouhy_dluh": ["Long Term Debt"], "akcie": ["Ordinary Shares Number"], "nerozdeleny_zisk": ["Retained Earnings"],
                      "vlastni_kapital": ["Total Equity Gross Minority Interest", "Stockholders Equity"]},
    "cashflow": {"provozni_hotovost": ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"]},
}


class SourceError(Exception):
    """Zdroj neodpověděl. Výjimka se neukládá do mezipaměti, další pokus proběhne znovu."""


def clean_prices(close: pd.DataFrame) -> pd.DataFrame:
    close = close.dropna(axis=1, how="all").sort_index()
    if close.empty:
        return close
    idx = pd.DatetimeIndex(close.index)
    close.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
    # Burzy mají různé svátky; krátkou mezeru doplní poslední známá cena.
    return close.groupby(level=0).last().ffill(limit=5)


def prices(tickers: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Denní zavírací ceny a objemy obchodů za dva roky."""
    import yfinance as yf

    try:
        raw = yf.download(list(tickers), period="2y", progress=False, auto_adjust=True)
    except Exception as e:  # yfinance vyhazuje mnoho různých typů
        raise SourceError(tx("Yahoo Finance neodpovídá.")) from e
    if raw is None or raw.empty or "Close" not in raw:
        raise SourceError(tx("Yahoo Finance nevrátilo žádné ceny."))
    out = clean_prices(raw["Close"])
    if out.empty:
        raise SourceError(tx("Yahoo Finance nevrátilo žádné ceny."))
    volume = raw["Volume"].reindex(columns=out.columns)
    volume.index = pd.DatetimeIndex(volume.index).tz_localize(None).normalize()
    return out, volume.sort_index()


def history(tickers: list[str], start: str) -> pd.DataFrame:
    """Delší historie cen a kurzů pro vyhodnocení nákupů."""
    import yfinance as yf

    try:
        raw = yf.download(list(tickers), start=start, progress=False, auto_adjust=True)
    except Exception as e:
        raise SourceError(tx("Yahoo Finance neodpovídá.")) from e
    if raw is None or raw.empty or "Close" not in raw:
        raise SourceError(tx("Yahoo Finance nevrátilo žádné ceny."))
    out = clean_prices(raw["Close"])
    # Některé kurzy Yahoo nevede vůbec nebo jen krátce (třeba hongkongský dolar ke koruně), dopočítají se přes americký dolar.
    late = pd.Timestamp(start) + pd.Timedelta(days=15)
    missing = [t for t in tickers if re.fullmatch(r"[A-Z]{6}=X", t) and not t.startswith("USD") and (t not in out or out[t].first_valid_index() > late)]
    if missing:
        usd = yf.download(sorted({c + "=X" for t in missing for c in (t[:3], t[3:6]) if c != "USD"}), start=start, progress=False)["Close"]  # kolik měny je za jeden dolar
        for t in missing:
            if t[:3] + "=X" in usd and (t[3:6] == "USD" or t[3:6] + "=X" in usd):
                target = 1.0 if t[3:6] == "USD" else usd[t[3:6] + "=X"].reindex(out.index).ffill()
                rate = target / usd[t[:3] + "=X"].reindex(out.index).ffill()
                out[t] = out[t].combine_first(rate) if t in out else rate
    return out


def _listing(ticker: str, start: str) -> dict | None:
    import yfinance as yf

    try:
        t = yf.Ticker(ticker)
        h = t.history(start=start, auto_adjust=True)
        meta = t.history_metadata or {}
    except Exception:  # yfinance vyhazuje mnoho různých typů
        return None
    if h is None or h.empty or not meta.get("currency"):
        return None
    h.index = pd.DatetimeIndex(h.index).tz_localize(None).normalize()
    name = CZECH.get(ticker) or " ".join((meta.get("longName") or meta.get("shortName") or "").split())
    return {"ceny": h["Close"].dropna(), "splity": h["Stock Splits"][h["Stock Splits"] > 0], "mena": meta["currency"], "druh": meta.get("instrumentType"), "nazev": name}


def listing(tickers: list[str], start: str) -> dict[str, dict]:
    """Ceny, rozdělení akcií, měna a druh titulu. Co na burze není, ve výsledku chybí."""
    if not tickers:
        return {}
    with ThreadPoolExecutor(6) as pool:
        return {t: v for t, v in zip(tickers, pool.map(lambda t: _listing(t, start), tickers)) if v}


def _filings(yahoo: list[dict]) -> list[dict]:
    """Úřední oznámení amerických firem. Yahoo zná jen druh, o co v nich jde, doplní americký úřad SEC."""
    plain_list = [{"id": f"{f['date']}:{f.get('type')}", "datum": f"{f['date']:%Y-%m-%d}", "typ": f.get("type") or "", "body": [], "url": next(iter((f.get("exhibits") or {}).values()), None)}
                  for f in yahoo if f.get("date")]
    cik = next((m[1] for f in plain_list if (m := re.search(r"/sec-filings/(\d{10})/", f["url"] or ""))), None)
    if not cik:
        return plain_list
    try:
        r = requests.get(f"https://data.sec.gov/submissions/CIK{cik}.json", headers=HEADERS, timeout=15)
        r.raise_for_status()
        x = r.json()["filings"]["recent"]
        return [{"id": a, "datum": d, "typ": t, "body": i.split(","), "url": f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{a.replace('-', '')}/{doc}"}
                for a, d, t, i, doc in list(zip(x["accessionNumber"], x["filingDate"], x["form"], x["items"], x["primaryDocument"]))[:120]]
    except (requests.RequestException, ValueError, KeyError, AttributeError):
        return plain_list


def world_sectors() -> dict[str, float]:
    """Kolik má světový fond v jednotlivých oborech. Klíče jsou stejné jako u firem."""
    import yfinance as yf

    try:
        raw = yf.Ticker(BENCHMARK).funds_data.sector_weightings
    except Exception as e:  # yfinance vyhazuje mnoho různých typů
        raise SourceError(tx("Yahoo Finance nevrátilo složení světového fondu.")) from e
    if not raw:
        raise SourceError(tx("Yahoo Finance nevrátilo složení světového fondu."))
    return {{"realestate": "Real Estate"}.get(k, k.replace("_", " ").title()): float(v) for k, v in raw.items()}


def payouts(ticker: str, start: str) -> dict:
    """Vyplacené dividendy na akcii a ceny bez dividend. Obojí Yahoo přepočítává na dnešní počet akcií."""
    import yfinance as yf

    try:
        h = yf.Ticker(ticker).history(start=start, auto_adjust=False, actions=True)
    except Exception as e:  # yfinance vyhazuje mnoho různých typů
        raise SourceError(tx("Yahoo Finance neodpovídá.")) from e
    if h is None or h.empty or "Dividends" not in h:
        raise SourceError(tx("Yahoo Finance nevrátilo dividendy."))
    h.index = pd.DatetimeIndex(h.index.date)
    return {"vyplaty": [(f"{d:%Y-%m-%d}", float(v)) for d, v in h["Dividends"].items() if v > 0], "ceny": h["Close"].dropna()}


def events(ticker: str) -> dict:
    """Čtvrtletní výsledky, jejich další termín, dividendy a oznámení. Co zdroj neví, zůstane prázdné."""
    import yfinance as yf

    t = yf.Ticker(ticker)

    def part(fn, empty):
        try:
            return fn(), True
        except Exception:  # yfinance vyhazuje mnoho různých typů
            return empty, False

    calendar, ok1 = part(lambda: t.calendar or {}, {})
    if not calendar:  # při souběhu se Yahoo občas vrátí s prázdnou, aniž by ohlásilo chybu
        calendar, ok1 = part(lambda: yf.Ticker(ticker).calendar or {}, {})
    quarters, ok2 = part(lambda: t.quarterly_income_stmt, pd.DataFrame())
    paid, ok3 = part(lambda: [(f"{d:%Y-%m-%d}", float(v)) for d, v in t.dividends.tail(30).items()], [])
    filings, ok4 = part(lambda: _filings(t.sec_filings or []), [])
    if not (ok1 or ok2 or ok3):
        raise SourceError(tx("Yahoo Finance neodpovídá."))
    value = lambda labels, c: next((float(quarters.loc[x, c]) for x in labels if x in quarters.index and pd.notna(quarters.loc[x, c])), None)
    when = [d for d in calendar.get("Earnings Date") or [] if d >= date.today()]
    ex = calendar.get("Ex-Dividend Date")
    return {"dividenda_kdy": ex.isoformat() if ex and ex >= date.today() else None, "vysledky_kdy": min(when).isoformat() if when else None, "odhad": len(when) > 1 or bool(calendar.get("Is Earnings Date Estimate")), "dividendy": paid, "oznameni": filings, "uplne": bool(calendar) and ok2 and ok3 and ok4,
            "ctvrtleti": [{"do": f"{c:%Y-%m-%d}", "trzby": value(STATEMENTS["income_stmt"]["trzby"], c), "zisk": value(STATEMENTS["income_stmt"]["zisk"], c)} for c in quarters.columns]}


def by_isin(isin: str) -> list[str]:
    import yfinance as yf

    try:
        return [q["symbol"] for q in yf.Search(isin, max_results=5, news_count=0).quotes if q.get("symbol") and q.get("quoteType") in ("EQUITY", "ETF")]
    except Exception:
        return []


YAHOO = "https://query1.finance.yahoo.com"
# Souhrnný dotaz Yahoo sdíleným serverům často odmítá. Pak se na čtvrt hodiny přeskočí a použije se náhradní cesta.
_summary = {"od": 0.0, "chyba": None}


def _ask(url: str, **params) -> dict:
    from yfinance.data import YfData

    r = YfData().get(url, params=params, timeout=20)
    r.raise_for_status()
    return r.json()


def _statements(ticker: str) -> dict:
    """Výkazy za čtyři roky jedním dotazem. Vrací i měnu výkazů a poslední čtvrtletní stav dluhu, hotovosti a počtu akcií."""
    wanted = {f"annual{x.replace(' ', '')}" for rows in STATEMENTS.values() for labels in rows.values() for x in labels}
    extra = ["quarterlyNormalizedEBITDA", "annualEBITDA", "annualNormalizedEBITDA", "quarterlyTotalDebt", "annualTotalDebt",
             "quarterlyCashCashEquivalentsAndShortTermInvestments", "annualCashCashEquivalentsAndShortTermInvestments", "quarterlyOrdinarySharesNumber"]
    got = _ask(f"{YAHOO}/ws/fundamentals-timeseries/v1/finance/timeseries/{quote(ticker)}", symbol=ticker, type=",".join(sorted(wanted) + extra), period1=int(time.time()) - 6 * 365 * 86400, period2=int(time.time()))
    rows, currency = {}, None
    for x in got["timeseries"]["result"] or []:
        name = x["meta"]["type"][0]
        values = {v["asOfDate"]: float(v["reportedValue"]["raw"]) for v in x.get(name) or [] if v and v.get("reportedValue", {}).get("raw") is not None}
        if values:
            rows[name] = values
            currency = currency or next((v.get("currencyCode") for v in x[name] if v and v.get("currencyCode")), None)
    find = lambda x: rows.get("annual" + x.replace(" ", ""))
    dates = sorted({d for labels in STATEMENTS["balance_sheet"].values() for x in labels for d in find(x) or ()}, reverse=True)[:4]
    years: dict = {"datum": dates}
    for part in STATEMENTS.values():
        for key, labels in part.items():
            row = next((v for x in labels if (v := find(x))), None)
            years[key] = [] if row is None else [row.get(d) for d in dates]
    last = lambda *names: next((v[max(v)] for n in names if (v := rows.get(n))), None)
    return {"roky": years if dates else None, "mena": currency, "akcie": last("quarterlyOrdinarySharesNumber", "annualOrdinarySharesNumber"), "ebitda": year if (year := _last_year(rows.get("quarterlyNormalizedEBITDA"))) is not None else last("annualEBITDA", "annualNormalizedEBITDA"),
            "totalDebt": last("quarterlyTotalDebt", "annualTotalDebt"),
            "totalCash": last("quarterlyCashCashEquivalentsAndShortTermInvestments", "annualCashCashEquivalentsAndShortTermInvestments")}


def _last_year(quarters: dict[str, float] | None) -> float | None:
    """Součet posledních čtyř čtvrtletí, jen když na sebe navazují."""
    days = sorted(quarters or {})[-4:]
    if len(days) < 4 or (date.fromisoformat(days[-1]) - date.fromisoformat(days[0])).days > 290:
        return None
    return sum(quarters[d] for d in days)


def _spare(ticker: str, books: dict) -> dict:
    """Základní údaje bez souhrnného dotazu: měna a cena z grafu, obor z hledání, zbytek z výkazů."""
    import yfinance as yf

    meta = _ask(f"{YAHOO}/v8/finance/chart/{quote(ticker)}", range="5d", interval="1d")["chart"]["result"][0]["meta"]
    out = {"currency": meta.get("currency"), "longName": meta.get("longName"), "shortName": meta.get("shortName"), "financialCurrency": books.get("mena")}
    try:
        out["sector"] = next((x.get("sector") for x in yf.Search(ticker, max_results=5, news_count=0).quotes if x.get("symbol") == ticker), None)
    except Exception:  # yfinance vyhazuje mnoho různých typů
        pass
    out |= {k: books.get(k) for k in ("ebitda", "totalDebt", "totalCash")}  # volnou hotovost počítá Yahoo jinak než výkazy, radši chybí
    years = books.get("roky") or {}
    sales, profit = years.get("trzby") or [None], years.get("ebit") or [None]
    if len(sales) > 1 and sales[0] and sales[1]:
        out["revenueGrowth"] = sales[0] / sales[1] - 1
    if sales[0] and profit[0] is not None:
        out["operatingMargins"] = profit[0] / sales[0]
    # Tržní hodnotu jde spočítat jen u běžných akcií. Zahraniční zastupuje na burze certifikát, který má jiný počet kusů.
    pence = {"GBp": "GBP", "ILA": "ILS", "ZAc": "ZAR"}
    price, unit = meta.get("regularMarketPrice"), pence.get(meta.get("currency"), meta.get("currency"))
    if price and books.get("akcie") and unit == books.get("mena") and "-" not in ticker:
        out["marketCap"] = price / (100 if meta.get("currency") in pence else 1) * books["akcie"]
    return {k: v for k, v in out.items() if v is not None}


def _info(ticker: str) -> dict:
    import yfinance as yf

    info: dict = {}
    if time.time() > _summary["od"]:
        try:
            info = yf.Ticker(ticker).info or {}
        except Exception as e:  # yfinance vyhazuje mnoho různých typů
            _summary["chyba"] = type(e).__name__
            if "RateLimit" in type(e).__name__ or "401" in str(e) or "429" in str(e):
                _summary["od"] = time.time() + 900
    out = {k: info[k] for k in INFO_KEYS if info.get(k) is not None}
    if out.get("marketCap") is None and info.get("quoteType") in ("ETF", "MUTUALFUND", "INDEX", "CURRENCY", "CRYPTOCURRENCY"):
        return out
    try:
        books = _statements(ticker)
    except Exception as e:  # síť i nečekaný tvar odpovědi
        _summary["chyba"] = f"výkazy {type(e).__name__}"
        books = {}
    if not (out.get("marketCap") and out.get("currency") and out.get("sector")):
        try:
            out = {**_spare(ticker, books), **out}
        except Exception as e:
            _summary["chyba"] = f"náhrada {type(e).__name__}"
    return {**out, "roky": books["roky"]} if books.get("roky") and out.get("currency") else out


def _rates(pairs: set[tuple[str, str]]) -> dict[tuple[str, str], float]:
    import yfinance as yf

    if not pairs:
        return {}
    names = {f"{a}{b}=X": (a, b) for a, b in pairs}
    try:
        close = yf.download(list(names), period="10d", progress=False, auto_adjust=True)["Close"].ffill().iloc[-1]
    except Exception:
        return {}
    return {names[n]: float(v) for n, v in close.items() if n in names and pd.notna(v)}


def _pair(info: dict) -> tuple[str, str] | None:
    # Londýn uvádí cenu v pencích, tržní hodnotu ale v librách.
    a = {"GBp": "GBP", "ILA": "ILS", "ZAc": "ZAR"}.get(info.get("currency"), info.get("currency"))
    return (a, info["financialCurrency"]) if a and info.get("financialCurrency") else None


def fetch_info(tickers: list[str]) -> dict[str, dict]:
    with ThreadPoolExecutor(6) as pool:
        new = dict(zip(tickers, pool.map(_info, tickers)))
    # Yahoo při souběhu občas některý dotaz odmítne. Podruhé se ptá po jednom.
    if len(failed := [t for t in tickers if not (new[t].get("currency") and new[t].get("sector"))]) < len(tickers) or len(tickers) < 4:
        for t in failed[:12]:
            new[t] = _info(t) or new[t]
    new = {t: i for t, i in new.items() if i.get("currency")}
    rates = _rates({p for i in new.values() if (p := _pair(i)) and p[0] != p[1]})
    for i in new.values():
        p = _pair(i)
        i["kurz"] = None if p is None else 1.0 if p[0] == p[1] else rates.get(p)
    return new


def fundamentals(tickers: list[str]) -> dict[str, dict]:
    """Údaje z účetnictví se mění zřídka, proto stačí stáhnout jednou denně."""
    today = date.today().isoformat()
    stored = storage.read("firmy.json", {})
    saved = {t: v for t, v in stored.items() if v.get("den") == today and v.get("sada") == INFO_KEYS and v.get("sector")}
    missing = [t for t in tickers if t not in saved]
    new, partial = {}, {}
    for i in range(0, len(missing), 9):  # po částech, ať se při výpadku nebo uspání serveru neztratí všechno
        got = {t: {**v, "den": today, "sada": INFO_KEYS} for t, v in fetch_info(missing[i:i + 9]).items()}
        partial |= {t: {**got.pop(t), "starsi": True} for t in [t for t, v in got.items() if not v.get("sector")]}  # bez oboru by se banka počítala jako běžná firma
        if got:
            new |= got
            with storage.lock:
                stored = {**storage.read("firmy.json", {}), **got}
                storage.write("firmy.json", stored)
    # Když se dnešní údaje nepodaří stáhnout, poslouží poslední známé, nejvýš týden staré.
    week = (date.today() - timedelta(days=7)).isoformat()
    older = {t: {**v, "starsi": True} for t, v in stored.items() if v.get("den", "") >= week}
    out = {t: saved.get(t) or new.get(t) or older.get(t) or partial.get(t, {}) for t in tickers}
    if not any(out.values()):
        raise SourceError(tx("Yahoo Finance nevrátilo údaje o firmách."))
    return out


def plain(text: str) -> str:
    """Bez háčků a čárek a malými písmeny."""
    return "".join(x for x in unicodedata.normalize("NFKD", text) if not unicodedata.combining(x)).lower()


# Yahoo vede české firmy bez diakritiky.
CZECH = {"KOMB.PR": "Komerční banka", "TABAK.PR": "Philip Morris ČR", "DSPW.PR": "Doosan Škoda Power", "KOFOL.PR": "Kofola ČeskoSlovensko",
         "MONET.PR": "Moneta Money Bank", "ERBAG.PR": "Erste Group Bank", "PRIUA.PR": "Primoco UAV", "COLT.PR": "Colt CZ Group"}


def search(query: str) -> dict:
    """Firmy podle názvu nebo zkratky, z celého světa. Fondy jen spočítá, aplikace je nehodnotí."""
    import yfinance as yf

    q = plain(query)
    out = [{"ticker": t, "nazev": n, "burza": tx("Praha")} for t, n in CZECH.items() if q in plain(n)]
    funds = 0
    for attempt in dict.fromkeys([q, q.split()[0]]):
        try:
            quotes = yf.Search(attempt, max_results=10, news_count=0).quotes
        except Exception as e:
            if out:
                break
            raise SourceError(tx("Hledání na Yahoo Finance neodpovídá.")) from e
        funds += sum(x.get("quoteType") == "ETF" for x in quotes)
        out += [{"ticker": x["symbol"], "nazev": CZECH.get(x["symbol"]) or " ".join((x.get("longname") or x.get("shortname") or x["symbol"]).split()),
                 "burza": x.get("exchDisp", "")} for x in quotes if x.get("quoteType") == "EQUITY" and x.get("symbol")]
        if out or funds:
            break
    seen = set()
    out = [f for f in out if not (f["ticker"] in seen or seen.add(f["ticker"]))]
    # Tatáž firma bývá i na malých burzách, kde se s ní skoro neobchoduje. Ukážou se, jen když jiná možnost není.
    small = lambda f: f["ticker"].rpartition(".")[2] in SMALL_MARKETS and "." in f["ticker"]
    return {"firmy": [f for f in out if not small(f)] or out, "fond": funds > 0 and not out}


SMALL_MARKETS = {"F", "MU", "SG", "DU", "BE", "HM", "HA", "XD", "XC"}


def last_moves(close: pd.DataFrame, volume: pd.DataFrame | None = None) -> dict[str, dict]:
    """Poslední cena a změna proti předchozímu obchodnímu dni. Svátek na jedné burze se nesmí tvářit jako nulový pohyb."""
    out = {}
    for t in close:
        s = close[t].dropna()
        if volume is not None and t in volume:
            days = volume.index[volume[t].fillna(0) > 0]
            s = s[s.index.isin(days)] if len(s.index.intersection(days)) > 1 else s
        if len(s):
            out[t] = {"cena": float(s.iloc[-1]), "zmena_1d": float(s.iloc[-1] / s.iloc[-2] - 1) if len(s) > 1 and s.iloc[-2] > 0 else None, "cena_k": f"{s.index[-1]:%Y-%m-%d}"}
    return out


def quotes(tickers: list[str]) -> dict[str, dict]:
    """Rychlý dotaz na poslední ceny pro našeptávač."""
    import yfinance as yf

    try:
        raw = yf.download(list(tickers), period="10d", progress=False, auto_adjust=True)
    except Exception as e:  # yfinance vyhazuje mnoho různých typů
        raise SourceError(tx("Yahoo Finance neodpovídá.")) from e
    if raw is None or raw.empty or "Close" not in raw:
        raise SourceError(tx("Yahoo Finance nevrátilo žádné ceny."))
    close = raw["Close"].dropna(axis=1, how="all")
    close.index = pd.DatetimeIndex(close.index).tz_localize(None).normalize()
    return last_moves(close)


def _views(article: str, start: date, end: date) -> dict[str, float]:
    url = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/"
           f"{quote(article.replace(' ', '_'), safe='')}/daily/{start:%Y%m%d}/{end:%Y%m%d}")
    r = requests.get(url, headers=HEADERS, timeout=15)
    if r.status_code == 404:
        return {}
    r.raise_for_status()
    return {f"{pd.to_datetime(i['timestamp'][:8]):%Y-%m-%d}": i["views"] for i in r.json()["items"]}


def pageviews(articles: list[str]) -> pd.DataFrame:
    """Šetrně k Wikipedii: jeden dotaz po druhém, na disk se ukládá a dotahují se jen chybějící dny."""
    saved = storage.read("zajem.json", {})
    end = date.today() - timedelta(days=1)
    first = end - timedelta(days=370)
    for a in articles:
        have = saved.get(a, {"den": "", "data": {}})
        if have["den"] == date.today().isoformat():
            continue
        start = max(first, date.fromisoformat(max(have["data"])) + timedelta(days=1)) if have["data"] else first
        try:
            new = _views(a, start, end) if start <= end else {}
        except (requests.RequestException, ValueError, KeyError):
            break  # limit nebo výpadek: dál nenaléhat, zbytek dotáhne další pokus
        data = {d: v for d, v in {**have["data"], **new}.items() if d >= first.isoformat()}
        saved[a] = {"den": date.today().isoformat(), "data": data}
        storage.write("zajem.json", saved)
        time.sleep(0.3)
    got = {a: pd.Series(saved[a]["data"], dtype=float) for a in articles if saved.get(a, {}).get("data")}
    if not got:
        raise SourceError(tx("Wikipedie teď neodpovídá."))
    out = pd.DataFrame(got)
    out.index = pd.to_datetime(out.index)
    return out.sort_index()


def parse_news(xml: bytes, limit: int = 8) -> list[dict]:
    out, seen = [], set()
    for item in ET.fromstring(xml).iter("item"):
        source = (item.findtext("source") or "").strip()
        title = html.unescape(item.findtext("title") or "").strip()
        if source and title.endswith(f" - {source}"):
            title = title[: -len(source) - 3]
        link = (item.findtext("link") or "").strip()
        key = re.sub(r"\W+", "", title.lower())
        if not key or key in seen or not link.startswith(("https://", "http://")):
            continue
        seen.add(key)
        try:
            when = parsedate_to_datetime(item.findtext("pubDate") or "").date()
        except (TypeError, ValueError):
            when = None
        out.append({"titulek": title, "zdroj": source, "url": link, "datum": when})
    out.sort(key=lambda n: n["datum"] or date.min, reverse=True)
    return out[:limit]


def news(query: str) -> list[dict]:
    """Zprávy v jazyce návštěvníka, chybějící doplní další vydání podle souboru jazyka."""
    out, failed = [], None
    for edition in about("zpravy"):
        try:
            r = requests.get(f"https://news.google.com/rss/search?q={quote(query + ' when:30d')}&{edition}", headers=HEADERS, timeout=15)
            r.raise_for_status()
            have = {n["titulek"] for n in out}
            out += [n for n in parse_news(r.content) if n["titulek"] not in have][: 6 - len(out)]
        except (requests.RequestException, ET.ParseError) as e:
            failed = e
        if len(out) >= 6:
            break
    if failed and not out:
        raise SourceError(tx("Google News neodpovídá.")) from failed
    return out
