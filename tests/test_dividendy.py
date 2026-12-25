"""Dividendy po zdanění."""
from datetime import date, timedelta

import pandas as pd
import pytest

import dividendy as dv
import server
from test_app import person

TODAY = date(2026, 12, 25)
own = lambda t="A", **k: {"ticker": t, "nazev": "Firma " + t, "typ": "mam", "datum": "2026-01-05", "castka": 1000, **k}
flat = pd.Series(100.0, index=pd.bdate_range("2025-01-01", "2026-12-24"))


@pytest.mark.parametrize("country, held, extra", [("Czech Republic", .15, 0), ("United States", .15, 0), ("United Kingdom", 0, .15), ("Germany", .26375, 0), ("Netherlands", .15, .05), ("China", .10, .05), ("Poland", .19, .10)])
def test_tax_is_topped_up_only_to_what_the_treaty_allows(country, held, extra):
    assert dv.tax(country) == (held, pytest.approx(extra), True)


def test_unknown_country_is_admitted():
    assert dv.tax(None) == (.15, 0, False) and set(dv.TAXES) <= set(server.rozlozeni.COUNTRIES)


def test_year_ahead_counts_each_payment_once():
    d = lambda *x: [(date.fromisoformat(a), b) for a, b in x]
    # letošní výplata přišla o tři týdny dřív než loňská, nesmí se počítat dvakrát
    assert dv.expected(d(("2025-06-26", 47), ("2026-06-04", 42)), date(2026, 6, 10)) == [(date(2027, 6, 4), 42)]
    # letošní se opozdila, čeká se každým dnem
    assert dv.expected(d(("2024-06-27", 52), ("2025-06-26", 47)), date(2026, 7, 5)) == [(date(2026, 7, 5), 47)]
    quarterly = dv.expected(d(("2025-09-11", .01), ("2025-12-04", .01), ("2026-03-11", .01), ("2026-06-04", .25), ("2026-09-10", .25), ("2026-12-02", .25)), TODAY)
    assert [a for _, a in quarterly] == [.25] * 4
    uneven = dv.expected(d(("2025-08-14", 108), ("2026-03-05", 191), ("2026-08-13", 156)), TODAY)
    assert [a for _, a in uneven] == [191, 156]
    monthly = [(TODAY - timedelta(days=10 + 30 * i), 1.0) for i in range(24)][::-1]
    assert 11 <= len(dv.expected(monthly, TODAY)) <= 13
    assert dv.expected(d(("2024-01-01", 5)), TODAY) == []


def test_only_the_holder_on_the_day_gets_paid():
    paid = {"A": [("2026-01-05", 9.0), ("2026-06-01", 2.0), ("2026-11-02", 2.0)]}
    run = lambda *e: dv.build(list(e), paid, {"A": flat}, lambda t, d: 1.0, {"A": {"country": "Czech Republic"}}, {}, TODAY)
    v = run(own())  # koupeno v rozhodný den ledna, lednová už náleží prodávajícímu
    assert v["prislo"] == pytest.approx(10 * 4 * .85) and v["rok"]["ciste"] == pytest.approx(10 * 13 * .85)
    v = run(own(typ="prodano", prodano="2026-06-01"))
    assert v["prislo"] == pytest.approx(10 * 2 * .85) and v["firmy"] == []
    assert run(own(kusy=3))["prislo"] == pytest.approx(3 * 4 * .85)


def test_split_between_abroad_and_home_and_confirmed_day():
    paid = {"A": [("2026-01-20", 1.0)]}
    v = dv.build([own(kusy=100), own("B", kusy=1), own("C", kusy=1)], {**paid, "C": []}, {"A": flat, "C": flat}, lambda t, d: 20.0, {"A": {"country": "United Kingdom"}}, {"A": "2027-01-14"}, TODAY)
    assert v["rok"] == {"hrube": 2000, "ciste": pytest.approx(1700), "doplatek": pytest.approx(300)}
    assert v["prijde"][0]["datum"] == "2027-01-14" and v["prijde"][0]["jiste"] and v["bez_dat"] == ["Firma B"] and v["nevyplaci"] == ["Firma C"]


def test_through_the_web():
    a = person("Dividendy")
    assert a.get("/api/dividendy").json()["firmy"] == []
    a.post("/api/moje", json={"ticker": "NVDA", "typ": "mam", "castka": 10000, "horizont": list(server.sc.HORIZONS)[2], "datum": (date.today() - timedelta(days=200)).isoformat()})
    d = a.get("/api/dividendy").json()
    assert d["firmy"][0]["srazka"] == .15 and len(d["prijde"]) == 4 and d["rok"]["ciste"] == pytest.approx(d["rok"]["hrube"] * .85)
    assert d["prislo"] == pytest.approx(d["rok"]["ciste"] / 2, rel=.02)  # dvě ze čtyř výplat, kurz se mezitím trochu hnul
