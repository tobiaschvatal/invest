import ast
import re
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

import jazyk
import portfolio
import server

EN = jazyk.FILES["en"]["server"]
EN_ABOUT = jazyk.FILES["en"]["jazyk"]
OTHERS = [k for k in jazyk.FILES if k != "cs"]
ROOT = Path(__file__).parent.parent
H = {"X-Naysay": "1"}


@pytest.fixture(autouse=True)
def default():
    jazyk.choose("cs", "CZK")
    yield
    jazyk.choose("cs", "CZK")


def templates(src: str) -> set[str]:
    """Věty označené L`…`, včetně vnořených. Proměnná část je {0}, {1}…"""
    found = set()

    def read(i: int, tagged: bool) -> int:  # i ukazuje za úvodní `
        text, n = "", 0
        while src[i] != "`":
            if src[i] == "\\":
                text, i = text + src[i + 1], i + 2
            elif src.startswith("${", i):
                text, n, i = text + f"{{{n}}}", n + 1, code(i + 2)
            else:
                text, i = text + src[i], i + 1
        if tagged:
            found.add(text)
        return i + 1

    def code(i: int) -> int:  # až za uzavírací }
        depth = 0
        while True:
            c = src[i]
            if c in "\"'":
                i += 1
                while src[i] != c:
                    i += 2 if src[i] == "\\" else 1
            elif c == "`":
                i = read(i + 1, src[i - 1] == "L")
                continue
            elif c == "{":
                depth += 1
            elif c == "}":
                if not depth:
                    return i + 1
                depth -= 1
            i += 1

    for m in re.finditer(r"(?<![\w`])L`", src):
        read(m.end(), True)
    return found


def test_every_sentence_on_the_page_has_english():
    keys = templates((ROOT / "web/app.js").read_text("utf-8"))
    words = jazyk.FILES["en"]["stranka"]
    assert len(keys) > 500 and not keys - set(words)


@pytest.mark.parametrize("code", OTHERS)
def test_language_is_complete(code):
    assert not jazyk.problems(code)
    for part in ("stranka", "server"):
        left = [v for v in jazyk.FILES[code][part].values() if re.search("[ěščřžýůďťň]", v.replace("Španělsko", ""))]
        assert not left


def test_unfinished_language_falls_back_to_english(monkeypatch):
    monkeypatch.setitem(jazyk.FILES, "xx", {"jazyk": EN_ABOUT, "stranka": {}, "server": {"Praha": ""}})
    jazyk.choose("xx", "EUR")
    assert jazyk.tx("Praha") == "Prague"


def test_every_server_sentence_has_english():
    used = set()
    for p in ROOT.glob("*.py"):
        for n in ast.walk(ast.parse(p.read_text("utf-8"))):
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "tx" and isinstance(n.args[0], ast.Constant):
                used.add(n.args[0].value)
    assert len(used) > 100 and not used - set(EN)


@pytest.mark.parametrize("code", OTHERS)
def test_answers_follow_the_visitor(code):
    c = TestClient(server.app)
    en = {"X-Jazyk": code, "X-Mena": "USD"}
    ticker = c.get("/api/firmy").json()["firmy"][0]["ticker"]
    cs, english = c.get(f"/api/firma/{ticker}").json(), c.get(f"/api/firma/{ticker}", headers=en).json()
    assert [z["nazev"] for z in cs["znamky"]][0] == "Zdraví firmy" and [z["nazev"] for z in english["znamky"]][0] == jazyk.FILES[code]["server"]["Zdraví firmy"]
    for path in ("trendy", "firmy", f"firma/{ticker}", "hledat?q=abc", "firma/!!", "moje"):
        text = c.get("/api/" + path, headers=en).text
        for known in ("Stojí za úvahu", "Zatím počkat", "Spíš ne", "Málo údajů", "Krátce (měsíc)", "Středně (půl roku)", "Dlouze (rok a víc)", "neznámé"):
            text = text.replace(known, "")  # pevná označení překládá až stránka
        assert not re.search("[ěščřžýůďťň]", text), path + re.search(".{40}[ěščřžýůďťň].{40}", text).group()
    assert c.get("/api/moje", headers={"X-Jazyk": "klingon", "X-Mena": "XXX"}).json()["detail"] == "Nejdřív se přihlas."


def test_old_purchases_are_converted_by_the_rate_of_their_day():
    fx = pd.DataFrame({"CZKUSD=X": [0.05, 0.04]}, index=pd.to_datetime(["2026-01-05", "2026-02-02"]))
    jazyk.choose("en", "USD")
    old, new, dollars = portfolio.converted([{"datum": "2026-01-06", "castka": 1000}, {"datum": "2026-03-01", "castka": 1000, "mena": "CZK"}, {"datum": "2026-01-06", "castka": 70, "mena": "USD"}], fx)
    assert (old["castka"], new["castka"], dollars["castka"]) == (50, 40, 70)
    with pytest.raises(ValueError):
        portfolio.converted([{"datum": "2026-01-06", "castka": 1000}], pd.DataFrame())


def test_currency_of_the_account_can_change():
    c = TestClient(server.app)
    c.post("/api/registrace", json={"jmeno": "Mena", "heslo": "dlouhe heslo"}, headers=H)
    ticker = c.get("/api/firmy").json()["firmy"][0]["ticker"]
    horizon = next(iter(server.sc.HORIZONS))
    day = c.get(f"/api/firma/{ticker}").json()["rada"]["datumy"][-60] if isinstance(c.get(f"/api/firma/{ticker}").json()["rada"], dict) else "2026-09-01"
    body = {"ticker": ticker, "typ": "mam", "datum": day, "castka": 1000, "horizont": horizon, "duvod": ""}
    assert c.post("/api/moje", json=body, headers={**H, "X-Mena": "EUR"}).status_code == 200
    c.post("/api/nastaveni", json={"fondy": 500}, headers={**H, "X-Mena": "EUR"})
    eur, usd = (c.get("/api/moje", headers={"X-Mena": m}).json() for m in ("EUR", "USD"))
    assert eur["zaznamy"][0]["castka"] == 1000 and eur["souhrn"]["fondy"] == 500
    assert usd["zaznamy"][0]["castka"] != 1000 and usd["zaznamy"][0]["mena"] == "USD" and usd["souhrn"]["fondy"] != 500
    assert eur["zaznamy"][0]["bez_dane_od"] is None and c.get("/api/moje").json()["zaznamy"][0]["bez_dane_od"]
    assert c.get("/api/dividendy", headers={"X-Mena": "USD"}).json()["zdaneno"] is False


def test_saved_verdicts_do_not_depend_on_the_visitor(monkeypatch):
    saved = []
    monkeypatch.setattr(server, "DEMO", False)
    monkeypatch.setattr(server.storage, "snapshot_due", lambda: True)
    monkeypatch.setattr(server.storage, "save_snapshot", lambda v, z: saved.append(z))
    c = TestClient(server.app)
    for money in ("CZK", "GBP"):
        c.get("/api/firmy", headers={"X-Mena": money, "X-Jazyk": "en"})
    assert len(saved) == 2 and saved[0] == saved[1]
