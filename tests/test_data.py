"""Funkce napojené na živá data: našeptávač, grafy, cena ke dni, vývoj portfolia a náhradní cesta k účetnictví. Bez sítě."""
import time
from datetime import date, timedelta

import pandas as pd
import pytest
from fastapi.testclient import TestClient

import portfolio
import server
import sources
import storage

web = TestClient(server.app)


def test_last_move_skips_a_holiday():
    days = pd.to_datetime(["2026-12-22", "2026-12-23", "2026-12-24"])
    close = pd.DataFrame({"A": [100.0, 110.0, 110.0], "B": [10.0, None, 9.0]}, index=days)
    volume = pd.DataFrame({"A": [5, 5, 0], "B": [5, 0, 5]}, index=days)
    got = sources.last_moves(close, volume)
    assert got["A"]["cena_k"] == "2026-12-23" and got["A"]["zmena_1d"] == pytest.approx(.1)
    assert got["B"]["cena"] == 9 and got["B"]["zmena_1d"] == pytest.approx(-.1)


def test_timeline_adds_purchases_on_their_day():
    days = pd.bdate_range("2026-01-01", periods=60)
    own, world = pd.Series(range(100, 160), index=days, dtype=float), pd.Series(100.0, index=days)
    late = f"{days[30]:%Y-%m-%d}"
    out = portfolio.timeline([{"ticker": "A", "datum": f"{days[0]:%Y-%m-%d}", "castka": 1000}, {"ticker": "A", "datum": late, "castka": 1300}, {"ticker": "X", "datum": late, "castka": 5}], {"A": own}, world)
    assert out["chybi"] == 1 and out["dny"][0][1:] == [1000, 1000, 1000]
    assert out["dny"][-1][1:] == [pytest.approx(1590 + 1590), 2300, 2300]
    assert portfolio.timeline([], {}, world) == {"dny": [], "chybi": 0}


def _series(name, points):
    return {"meta": {"type": [name]}, name: [{"asOfDate": d, "currencyCode": "USD", "reportedValue": {"raw": v}} for d, v in points]}


def test_numbers_survive_a_refused_summary(monkeypatch):
    """Sdílenému serveru Yahoo souhrnný dotaz odmítne. Firma pak nesmí zůstat bez účetnictví."""
    import yfinance as yf

    class Refused:
        def __init__(self, t): pass

        @property
        def info(self):
            raise yf.exceptions.YFRateLimitError()

    years = ["2025-12-31", "2024-12-31"]
    rows = [_series("annualTotalRevenue", zip(years, (120, 100))), _series("annualOperatingIncome", zip(years, (30, 20))), _series("annualEBIT", zip(years, (30, 20))), _series("annualTotalAssets", zip(years, (500, 400))),
            _series("quarterlyOrdinarySharesNumber", [("2026-09-30", 10)]), _series("quarterlyNormalizedEBITDA", [("2025-12-31", 5), ("2026-03-31", 6), ("2026-06-30", 7), ("2026-09-30", 8)])]
    monkeypatch.setattr(yf, "Ticker", Refused)
    monkeypatch.setattr(yf, "Search", lambda *a, **k: type("S", (), {"quotes": [{"symbol": "ABC", "sector": "Technology"}]}))
    monkeypatch.setattr(sources, "_ask", lambda url, **k: {"timeseries": {"result": rows}} if "timeseries" in url else {"chart": {"result": [{"meta": {"currency": "USD", "longName": "Abc Inc.", "regularMarketPrice": 7.0}}]}})
    monkeypatch.setitem(sources._summary, "od", 0.0)
    got = sources._info("ABC")
    assert got["marketCap"] == 70 and got["sector"] == "Technology" and got["ebitda"] == 26 and got["revenueGrowth"] == pytest.approx(.2)
    assert got["roky"]["datum"] == years and got["roky"]["trzby"] == [120, 100]
    assert sources._summary["od"] > time.time() + 600  # příště už se odmítaný dotaz nezkouší
    assert "freeCashflow" not in got


def test_foreign_certificate_gets_no_invented_value(monkeypatch):
    monkeypatch.setattr(sources, "_ask", lambda url, **k: {"chart": {"result": [{"meta": {"currency": "USD", "regularMarketPrice": 7.0}}]}})
    import yfinance as yf
    monkeypatch.setattr(yf, "Search", lambda *a, **k: type("S", (), {"quotes": []}))
    assert "marketCap" not in sources._spare("TSM", {"akcie": 10, "mena": "TWD"})


def test_year_needs_four_following_quarters():
    assert sources._last_year({"2025-12-31": 1, "2026-03-31": 1, "2026-06-30": 1}) is None
    assert sources._last_year({"2024-03-31": 1, "2025-12-31": 1, "2026-03-31": 1, "2026-06-30": 1}) is None


def test_old_data_comes_at_once_and_new_in_background():
    c = server.Cache(background=True)
    c.data["k"] = ("staré", time.time() - 100)
    assert c.get("k", 10, lambda: "nové")[0] == "staré"
    c.worker.shutdown(wait=True)
    assert c.data["k"][0] == "nové"
    c = server.Cache(background=True)
    c.data["k"] = ("staré", time.time() - 9 * 86400)
    assert c.get("k", 10, lambda: "nové")[0] == "nové"


def test_wake_up_uses_saved_prices(monkeypatch):
    days = [f"{d:%Y-%m-%d}" for d in pd.bdate_range(end=date.today() - timedelta(days=1), periods=3)]
    storage.write("ceny.json", {"kdy": time.time() - 60, "dny": days, "ceny": {"NVDA": [1, None, 3]}, "dny_objem": days, "objem": {"NVDA": [1, 1, 1]}})
    fresh = server.Cache()
    monkeypatch.setattr(server, "cache", fresh)
    monkeypatch.setattr(server, "load_info", lambda *_: None)
    monkeypatch.setattr(server, "in_own_currency", lambda *_: None)
    monkeypatch.setattr(server, "load_attention", lambda: None)
    server.wake_up()
    (px, _), at = fresh.data["ceny"]
    assert px["NVDA"].iloc[-1] == 3 and pd.isna(px["NVDA"].iloc[1]) and time.time() - at < 120


def test_inputs_are_checked():
    assert web.get("/api/kurzy?t=../x").json() == {}
    assert web.get("/api/cena/NVDA?den=neni").status_code == 422
    assert web.get("/api/graf/NVDA?obdobi=100r").status_code == 422
