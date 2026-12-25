"""Rozložení peněz podle oborů, zemí a měn."""
from datetime import date, timedelta

import pytest

import rozlozeni
import server
import sources
import storage
from test_app import person

INFO = {"A": {"sector": "Technology", "country": "United States", "financialCurrency": "USD"}, "R": {"sector": "Basic Materials", "country": "United Kingdom", "financialCurrency": "USD"}, "Z": {"sector": None}}
row = lambda t, share, typ="mam": {"ticker": t, "nazev": "Firma " + t, "typ": typ, "podil": share}
shares = lambda rows: {g["nazev"]: pytest.approx(g["podil"]) for g in rows}


def test_groups_count_each_firm_once_and_keep_unknown_visible():
    # dva nákupy téže firmy nesou stejný podíl celé firmy
    d = rozlozeni.build([row("A", .5), row("A", .5), row("R", .2), row("Z", .3), row("S", None, "sleduji"), row("N", None)], 0, INFO, {})
    assert shares(d["obory"]) == {"Technologie": .5, "Neznámé": .3, "Suroviny a chemie": .2} and shares(d["zeme"]) == {"Spojené státy": .5, "Neznámé": .3, "Británie": .2}
    assert shares(d["meny"]) == {"Americký dolar": .7, "Neznámé": .3}
    assert d["hlavni"]["nazev"] == "Technologie" and d["chybi"] == ["Firma N"] and not d["rozpocteno"]


def test_funds_are_spread_over_sectors_but_stay_whole_elsewhere():
    d = rozlozeni.build([row("A", .1)], .9, INFO, {"Technology": .3, "Financial Services": .69})
    assert shares(d["obory"]) == {"Technologie": .1 + .9 * .3 / .99, "Banky a finance": .9 * .69 / .99} and d["hlavni"]["nazev"] == "Banky a finance"
    assert shares(d["zeme"]) == {"Široké fondy": .9, "Spojené státy": .1}
    assert shares(rozlozeni.build([row("A", .1)], .9, INFO, {})["obory"]) == {"Široké fondy": .9, "Technologie": .1}


def test_long_tail_is_folded_and_nothing_is_lost():
    info = {str(i): {"country": f"C{i}"} for i in range(9)}
    rows = rozlozeni.build([row(str(i), (i + 1) / 45) for i in range(9)], 0, info, {})["zeme"]
    assert len(rows) == 6 and rows[-1]["nazev"] == "Ostatní" and sum(g["podil"] for g in rows) == pytest.approx(1)


def test_through_the_web_matches_my_shares():
    a = person("Rozložení")
    assert a.get("/api/rozlozeni").json()["obory"] == []
    a.post("/api/moje", json={"ticker": "NVDA", "typ": "mam", "castka": 1000, "horizont": list(server.sc.HORIZONS)[2], "datum": (date.today() - timedelta(days=400)).isoformat()})
    a.post("/api/nastaveni", json={"fondy": 1000})
    d, mine = a.get("/api/rozlozeni").json(), a.get("/api/moje").json()
    assert next(g for g in d["zeme"] if g["nazev"] == "Spojené státy")["podil"] == pytest.approx(mine["zaznamy"][0]["podil"])
    assert d["rozpocteno"] and sum(g["podil"] for g in d["obory"]) == pytest.approx(1)


def test_real_source_speaks_the_same_names_as_firms(monkeypatch):
    import yfinance

    class Fund:
        funds_data = type("D", (), {"sector_weightings": {"realestate": .1, "financial_services": .4, "technology": .5}})

    monkeypatch.setattr(yfinance, "Ticker", lambda t: Fund)
    assert sources.world_sectors() == {"Real Estate": .1, "Financial Services": .4, "Technology": .5} and set(sources.world_sectors()) <= set(rozlozeni.SECTORS)


def test_firm_without_country_is_downloaded_once_a_day(monkeypatch):
    saved, calls = {}, []
    monkeypatch.setattr(storage, "read", lambda *a: dict(saved))
    monkeypatch.setattr(storage, "write", lambda n, v: saved.update(v))
    monkeypatch.setattr(sources, "fetch_info", lambda t: calls.append(t) or {x: {"currency": "USD", "sector": "Energy"} for x in t})
    sources.fundamentals(["X"]), sources.fundamentals(["X"])
    assert calls == [["X"]]
    saved["X"].pop("sada")  # záznam ze starší verze, bez nových údajů
    sources.fundamentals(["X"])
    assert len(calls) == 2


def test_refused_answer_is_asked_again_and_not_remembered(monkeypatch):
    calls = []

    def info(t):
        calls.append(t)
        return {"currency": "USD", "sector": "Energy"} if t != "B" or calls.count("B") > 1 else {}

    monkeypatch.setattr(sources, "_info", info)
    assert set(sources.fetch_info(["A", "B", "C"])) == {"A", "B", "C"} and calls.count("B") == 2 and calls.count("A") == 1
    c, n = server.Cache(), []
    get = lambda full: c.get_full("k", 9999, lambda: n.append(1) or {"ok": full}, lambda d: d["ok"])
    get(False), get(False)
    assert len(n) == 1
    c.data["k"] = (c.data["k"][0], c.data["k"][1] - 400)
    get(True)
    c.data["k"] = (c.data["k"][0], c.data["k"][1] - 400)
    get(True)
    assert len(n) == 2


def test_firm_details_fall_back_to_the_last_known(monkeypatch):
    day = lambda n: (date.today() - timedelta(days=n)).isoformat()
    saved = {"A": {"den": day(2), "currency": "GBp"}, "B": {"den": day(30), "currency": "USD"}}
    monkeypatch.setattr(storage, "read", lambda *a: dict(saved))
    monkeypatch.setattr(sources, "fetch_info", lambda t: {})
    out = sources.fundamentals(["A", "B"])
    monkeypatch.setattr(sources, "fetch_info", lambda t: {"C": {"currency": "CZK"}})
    monkeypatch.setattr(storage, "write", lambda n, v: saved.update(v))
    assert sources.fundamentals(["C"])["C"]["starsi"] and "C" not in saved  # bez oboru se neukládá na celý den
    assert out["A"]["currency"] == "GBp" and out["A"]["starsi"] and out["B"] == {}
    assert server.portfolio.currency_of("RIO.L") == "GBp" and "GBPCZK=X" in server.portfolio.fx_pairs() and "GBpCZK=X" not in server.portfolio.fx_pairs()
