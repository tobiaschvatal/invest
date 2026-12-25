"""Přehled změn u firem."""
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

import server
import sources
import zmeny
from test_app import person

TODAY = date(2026, 12, 25)
EMPTY = {"vysledky_kdy": None, "odhad": False, "ctvrtleti": [], "dividendy": [], "oznameni": []}


def quarters(now, before):
    return [{"do": "2026-09-30", "trzby": now[0], "zisk": now[1]}, {"do": "2026-06-30", "trzby": 1, "zisk": 1}, {"do": "2025-09-30", "trzby": before[0], "zisk": before[1]}]


@pytest.mark.parametrize("now, before, words, kind", [((110, 20), (100, 10), "tržby vzrostly o 10 % a zisk vzrostl víc než dvojnásobně", "info"), ((80, -5), (100, 10), "tržby klesly o 20 % a místo loňského zisku je ztráta", "pozor"),
                                                      ((101, 5), (100, -3), "tržby zhruba jako loni a po loňské ztrátě je zisk", "info"), ((None, -9), (None, -3), "ztráta se prohloubila", "pozor"),
                                                      ((120, None), (100, 10), "tržby vzrostly o 20 %", "info")])
def test_results_compared_with_same_quarter_last_year(now, before, words, kind):
    r = zmeny.results(quarters(now, before), [], TODAY)
    assert r["text"] == f"Výsledky za čtvrtletí do 30. 9. 2026: {words}." and r["druh"] == kind


def test_old_or_incomparable_results_stay_silent():
    assert zmeny.results(quarters((1, 1), (1, 1)), [], date(2027, 6, 1)) is None
    assert zmeny.results([{"do": "2026-09-30", "trzby": 5, "zisk": 5}], [], TODAY) is None and zmeny.results([], [], TODAY) is None


def test_dividend_is_compared_with_the_same_payment():
    pay = [("2025-06-10", 5.0), ("2025-12-10", 2.0), ("2026-06-10", 5.0)]
    assert zmeny.dividend([*pay, ("2026-12-09", 1.0)], TODAY)["text"] == "Dividenda je proti loňské nižší o 50 %."
    assert zmeny.dividend([*pay, ("2026-12-09", 2.0)], TODAY) is None and zmeny.dividend(pay, TODAY) is None


def test_only_announcements_that_matter():
    f = lambda i, t, *b, d="2026-12-01": {"id": i, "datum": d, "typ": t, "body": list(b), "url": None}
    got = zmeny.announcements([f("a", "8-K", "2.02", "9.01"), f("b", "8-K", "5.02", "4.02"), f("c", "NT 10-Q"), f("d", "4"), f("e", "8-K", "5.02", d="2026-01-01")], TODAY)
    assert [(x["klice"], x["druh"]) for x in got] == [(["oznameni:b"], "pozor"), (["oznameni:c"], "pozor")] and "vedení" in got[0]["text"] and "neodevzdala" in got[1]["text"]
    late = zmeny.announcements([f("c", "NT 10-Q"), f("q", "10-Q", d="2026-12-09")], TODAY)
    assert late[0]["text"].endswith("Odevzdala ji 9. 12. 2026.")
    twice = {**EMPTY, "oznameni": [f("1", "8-K", "5.02"), f("2", "8-K", "5.02", d="2026-12-10")]}
    none = pd.Series(dtype=float)
    r = zmeny.news_of(twice, none, set(), TODAY)
    assert len(r) == 1 and r[0]["datum"] == "2026-12-10" and "2×" in r[0]["text"]
    assert zmeny.news_of(twice, none, {"oznameni:1", "oznameni:2"}, TODAY) == [] and "×" not in zmeny.news_of(twice, none, {"oznameni:1"}, TODAY)[0]["text"]


def test_unusual_price_move_respects_how_wild_the_share_is():
    noise = np.random.default_rng(1).normal(0, 1, 300)
    days = pd.bdate_range(end="2026-12-24", periods=300)
    make = lambda daily, jump: pd.Series(100 * np.exp(np.cumsum(np.r_[noise[:-10] * daily, np.full(10, jump / 10)])), days)
    assert "−" in zmeny.price_move(make(.01, -.25), TODAY)["text"] and zmeny.price_move(make(.06, -.15), TODAY) is None


def test_overview_uses_the_reason_and_hides_what_was_seen():
    e = lambda i, typ, **k: {"id": i, "ticker": "X", "nazev": "X", "typ": typ, "datum": "2025-01-01", "duvod": "", **k}
    entries = [e("1", "mam", duvod="levná"), e("2", "mam", datum="2026-01-01"), e("3", "prodano", ticker="Y"), e("4", "sleduji", ticker="Z", nazev="Zet")]
    data = {**EMPTY, "ctvrtleti": quarters((110, 1), (100, 1)), "vysledky_kdy": "2027-01-20"}
    v = zmeny.build(entries, {"X": data}, {}, {}, TODAY)
    assert [f["ticker"] for f in v["firmy"]] == ["X"] and v["firmy"][0]["duvod"] == "levná" and v["firmy"][0]["zaznam"] == "2"
    assert v["prijde"][0]["za"] == 26 and v["bez_dat"] == ["Zet"] and v["celkem"] == 2
    assert zmeny.build(entries, {"X": data}, {}, {"X": ["vysledky:2026-09-30"]}, TODAY)["firmy"] == []


def test_sec_details_and_fallback_without_them(monkeypatch):
    yahoo = [{"date": date(2026, 11, 23), "type": "8-K", "exhibits": {"8-K": "https://cdn.yahoofinance.com/prod/sec-filings/0000000042/1/a.htm"}}]

    class R:
        raise_for_status = staticmethod(lambda: None)
        json = staticmethod(lambda: {"filings": {"recent": {"accessionNumber": ["0000-26-1"], "filingDate": ["2026-11-23"], "form": ["8-K"], "items": ["5.02,9.01"], "primaryDocument": ["a.htm"]}}})

    monkeypatch.setattr(sources.requests, "get", lambda *a, **k: R)
    f = sources._filings(yahoo)[0]
    assert f["body"] == ["5.02", "9.01"] and f["url"] == "https://www.sec.gov/Archives/edgar/data/42/0000261/a.htm"

    def fail(*a, **k):
        raise sources.requests.ConnectionError

    monkeypatch.setattr(sources.requests, "get", fail)
    assert sources._filings(yahoo)[0] | {"url": ""} == {"id": "2026-11-23:8-K", "datum": "2026-11-23", "typ": "8-K", "body": [], "url": ""}


def test_changes_through_the_web():
    a, b = person("Změny A"), person("Změny B")
    assert a.get("/api/zmeny").json()["celkem"] == 0
    a.post("/api/moje", json={"ticker": "NVDA", "typ": "mam", "castka": 1000, "horizont": list(server.sc.HORIZONS)[2], "datum": (date.today() - timedelta(days=400)).isoformat()})
    f = a.get("/api/zmeny").json()["firmy"][0]
    keys = [k for z in f["zpravy"] for k in z["klice"]]
    assert "oznameni:ukazka" in keys
    assert b.post("/api/zmeny/videno", json={"ticker": "NVDA", "klice": keys}).status_code == 404
    assert a.post("/api/zmeny/videno", json={"ticker": "NVDA", "klice": keys}).json() == {"ok": True}
    assert a.get("/api/zmeny").json()["firmy"] == []


def test_empty_calendar_is_asked_again_and_not_trusted(monkeypatch):
    import yfinance

    answers = [{}, {"Earnings Date": [date.today() + timedelta(days=9)]}, {}, {}]

    class T:
        quarterly_income_stmt, dividends, sec_filings = pd.DataFrame(), pd.Series(dtype=float), []
        calendar = property(lambda self: answers.pop(0))

    monkeypatch.setattr(yfinance, "Ticker", lambda t: T())
    e = sources.events("X")
    assert e["vysledky_kdy"] == (date.today() + timedelta(days=9)).isoformat() and e["uplne"]
    assert not sources.events("X")["uplne"]
