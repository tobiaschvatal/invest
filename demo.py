"""Simulovaná data pro vyzkoušení bez internetu. S realitou nemají nic společného."""
from jazyk import tx
import zlib
from datetime import date

import numpy as np
import pandas as pd


def _rng(name):
    return np.random.default_rng(zlib.crc32(name.encode()))


def prices(tickers):
    days = pd.bdate_range(end=date.today(), periods=504)
    market = np.random.default_rng(1).normal(0.0004, 0.008, 504)
    px = pd.DataFrame({t: 100 * np.exp(np.cumsum(market + _rng(t).normal(_rng(t).normal(0, 0.0012), _rng(t + "v").uniform(0.006, 0.035), 504)))
                         for t in tickers}, index=days)
    vol = pd.DataFrame({t: 1e6 * np.exp(_rng(t + "o").normal(0, 0.3, 504)) for t in tickers}, index=days)
    return px, vol


def history(tickers, start):
    days = pd.bdate_range(start, date.today())
    px = {t: ((23 if t.endswith("CZK=X") else 1) * (1 + np.cumsum(_rng(t).normal(0, 0.0009, len(days))))) if t.endswith("=X") else
          100 * np.exp(np.cumsum(_rng(t).normal(0.0003, 0.012, len(days)))) for t in tickers}
    return pd.DataFrame(px, index=days)


def fundamentals(tickers):
    out = {}
    for t in tickers:
        r = _rng(t + "f")
        cap = float(10 ** r.uniform(9.3, 12))
        a = [cap * 0.5 * 1.08**-i for i in range(4)]
        row = lambda lo, hi: [x * float(r.uniform(lo, hi)) for x in a]
        years = {"datum": [f"{date.today().year - 1 - i}-12-31" for i in range(4)], "aktiva": a, "trzby": row(0.4, 1), "hruby_zisk": row(0.05, 0.4),
                 "zisk": row(-0.05, 0.15), "ebit": row(-0.03, 0.2), "provozni_hotovost": row(-0.02, 0.2), "obezna": row(0.2, 0.5),
                 "kratke_zavazky": row(0.1, 0.35), "dlouhy_dluh": row(0, 0.4), "akcie": [1e9, 1e9, 1e9, 1e9], "nerozdeleny_zisk": row(-0.1, 0.4),
                 "vlastni_kapital": row(0.3, 0.7)}
        out[t] = {"currency": "USD", "financialCurrency": "USD", "sector": "Technology", "country": "United States", "kurz": 1.0, "marketCap": cap, "forwardPE": float(r.uniform(9, 60)),
                  "revenueGrowth": float(r.normal(0.12, 0.15)), "operatingMargins": float(r.normal(0.15, 0.13)), "totalDebt": cap * 0.1,
                  "totalCash": cap * 0.05, "ebitda": cap * float(r.uniform(-0.01, 0.12)), "freeCashflow": cap * float(r.uniform(-0.02, 0.07)), "roky": years}
    return out


def pageviews(articles):
    days = pd.date_range(end=date.today(), periods=370)
    out = {}
    for a in articles:
        r = _rng(a)
        out[a] = 1500 * np.exp(r.normal(0, 0.12, 370) + np.r_[np.zeros(320), np.linspace(0, r.normal(0.15, 0.35), 50)])
    return pd.DataFrame(out, index=days)


def quotes(tickers):
    from sources import last_moves
    return last_moves(prices(tickers)[0])


def news(query):
    return [{"titulek": tx("Ukázková zpráva {0} k dotazu {1}", i, query), "zdroj": tx("Simulace"), "url": "https://example.com", "datum": date.today()} for i in (1, 2, 3)]


def search(query):
    return {"firmy": [{"ticker": query.upper()[:10], "nazev": tx("Ukázková firma {0}", query), "burza": tx("Simulace")}], "fond": False}


def listing(tickers, start):
    px = history(tickers, start)
    return {t: {"ceny": px[t], "splity": pd.Series(dtype=float), "mena": "USD", "druh": "ETF" if t == "VWRA.L" else "EQUITY", "nazev": ""} for t in tickers}


def by_isin(isin):
    return []


def payouts(ticker, start):
    days = pd.bdate_range(start, date.today())
    close = pd.Series(100.0, index=days)
    return {"vyplaty": [((date.today() - pd.Timedelta(days=30 + 91 * i)).isoformat(), 1.0) for i in reversed(range(4))], "ceny": close}


def world_sectors():
    return {"Technology": 0.3, "Financial Services": 0.2, "Industrials": 0.5}


def events(ticker):
    today, r = date.today(), _rng(ticker + "e")
    ago = lambda n: (today - pd.Timedelta(days=n)).isoformat()
    return {"vysledky_kdy": (today + pd.Timedelta(days=int(r.integers(3, 80)))).isoformat(), "odhad": bool(r.random() < 0.5),
            "ctvrtleti": [{"do": ago(60 + 91 * i), "trzby": float(r.uniform(80, 120)), "zisk": float(r.uniform(-5, 20))} for i in range(6)],
            "dividendy": [], "oznameni": [{"id": "ukazka", "datum": ago(5), "typ": "8-K", "body": ["5.02"], "url": None}]}
