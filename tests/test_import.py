"""Import od brokera. Tvary souborů odpovídají skutečným výpisům, čísla jsou vymyšlená."""
import io
import zipfile
from datetime import datetime

import openpyxl
import pandas as pd
import pytest

import importy
import portfolio
import server
import storage
from test_app import person

NEW = ["Type", "Ticker", "Instrument", "Time", "Amount", "ID", "Comment", "Product"]
OLD = ["ID", "Type", "Time", "Comment", "Symbol", "Amount"]
T212 = "Action,Time,ISIN,Ticker,Name,ID,No. of shares,Price / share,Currency (Price / share),Exchange rate,Total,Currency (Total)\n"


def book(rows, sheet="Cash Operations"):
    b = openpyxl.Workbook()
    b.active.title = sheet
    for r in rows:
        b.active.append(r)
    out = io.BytesIO()
    b.save(out)
    return out.getvalue()


def new_xtb(*rows):
    return book([["Account number", "1"], ["Cash Operations"], ["Date from (UTC)", None], ["Date to (UTC)", None], NEW, *rows, ["Total", None, None, None, 1.0]])


def buy(i="1", when=datetime(2025, 1, 2, 9), units="2", price="1000", amount=-2000.0, t="KOMB.CZ"):
    return ["Stock purchase", t, "Firma", when, amount, i, f"OPEN BUY {units} @ {price}", "My Trades"]


def sell(i="9", when=datetime(2025, 6, 2, 9), units="1", amount=1500.0, t="KOMB.CZ"):
    return ["Stock sell", t, "Firma", when, amount, i, f"CLOSE BUY {units} @ 1500", "My Trades"]


def test_new_xtb_file_in_zip():
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("CZK_1_2025.xlsx", new_xtb(buy(units="2/5"), sell(), ["Dividend", "KOMB.CZ", "", datetime(2025, 5, 1), 10.0, "3", "KOMB.CZ CZK 5/ SHR", ""],
                                              ["Close trade", "US500", "", datetime(2025, 5, 1), 10.0, "4", "CLOSE BUY 0.1 @ 5000", ""]))
    broker, ops, skipped = importy.read(out.getvalue(), "vypis.zip")
    assert broker == "XTB" and [(o["id"], o["druh"], o["kusy"], o["castka"], o["mena"]) for o in ops] == [("XTB:1", "nakup", 2, 2000, "CZK"), ("XTB:9", "prodej", 1, 1500, "CZK")]
    assert skipped == 1


def test_old_xtb_file_knows_its_currency_and_ids_match_the_new_one():
    raw = book([[None, "Name and surname", "Account", "Currency"], [None, "Jan", "1", "EUR"], ["CASH OPERATION HISTORY"], OLD,
                [1036, "Stock purchase", datetime(2025, 1, 2), "OPEN BUY 1.5 @ 100", "PFE.US", -140.0]], "CASH OPERATION HISTORY")
    ops = importy.read(raw)[1]
    assert ops[0]["id"] == "XTB:1036" and ops[0]["mena"] == "EUR" and ops[0]["kusy"] == 1.5


def test_xtb_csv_with_czech_numbers():
    text = "ID;Type;Time;Symbol;Comment;Amount\n5;Stock purchase;12.04.2024 13:01:45;CEZ.CZ;OPEN BUY 10 @ 900.00;-9 000,00\n"
    ops = importy.read(text.encode("cp1250"), "x.csv")[1]
    assert ops[0]["castka"] == 9000 and ops[0]["cas"].startswith("2024-04-12") and ops[0]["mena"] == "CZK"


def test_unknown_currency_is_asked_for_not_guessed():
    raw = new_xtb(buy(t="PFE.US", amount=-4700.0))
    with pytest.raises(importy.NeedCurrency):
        importy.read(raw, "vypis.xlsx")
    assert importy.read(raw, "vypis.xlsx", "CZK")[1][0]["mena"] == "CZK" and importy.read(raw, "EUR_123.xlsx")[1][0]["mena"] == "EUR"


def test_trading212_file_old_and_new_headers():
    rows = 'Market buy,2024-01-02 10:00:00,US67066G1040,NVDA,"NVIDIA",EOF1,2,50,USD,1,92.5,EUR\nDeposit,2024-01-01 10:00:00,,,,x,,,,,100,EUR\nStop limit sell,2024-02-02 10:00:00,US67066G1040,NVDA,"NVIDIA",EOF2,1,60,USD,1,55,EUR\n'
    broker, ops, _ = importy.read((T212 + rows).encode())
    assert broker == "Trading 212" and [(o["druh"], o["castka"], o["mena"]) for o in ops] == [("nakup", 92.5, "EUR"), ("prodej", 55, "EUR")]
    old = "Action,Time,ISIN,Ticker,Name,No. of shares,Total (GBP)\n" + "Market buy,2021-01-02 10:00:00,GB00BH4HKS39,VOD,Vodafone,1,2\n" * 2
    ops = importy.read(old.encode())[1]
    assert len({o["id"] for o in ops}) == 2 and ops[0]["mena"] == "GBP"


@pytest.mark.parametrize("raw, word", [(b"%PDF-1.7", "PDF"), (b"a,b\n1,2\n", "nenašel"), (b"PK\x03\x04rozbite", "poškozený"), (new_xtb(), "žádný nákup"),
                                       (book([["Instrument", "Ticker", "Type", "Volume"], ["Pfizer", "PFE.US", "BUY", 1]]), "Peněžní operace"), (b"\x00" * 16_000_000, "velký")])
def test_wrong_files_get_a_readable_answer(raw, word):
    with pytest.raises(importy.ImportFailed, match=word):
        importy.read(raw)


def op(i, kind, units, kc=0.0, when="2024-01-02T10:00:00", **kw):
    return {"id": i, "broker": "XTB", "cas": when, "symbol": "NVDA.US", "isin": None, "nazev": "N", "druh": kind, "kusy": units, "castka": kc, "mena": "CZK", "mena_ceny": None, "cesta": "soubor",
            "kc": kc, **kw}


def test_sale_takes_oldest_purchase_first():
    parts, missing = importy.lots([op("a", "nakup", 2, 200), op("b", "nakup", 2, 400, "2024-02-02T10:00:00"), op("s", "prodej", 3, when="2024-03-02T10:00:00")])
    assert [(p["nakup"], p["prodej"], p["kusy"], p["castka"]) for p in parts] == [("b", None, 1, 200), ("a", "s", 2, 200), ("b", "s", 1, 200)] and not missing
    assert importy.lots([op("s", "prodej", 1)]) == ([], True)


def test_split_between_purchase_and_sale():
    splits = pd.Series([10.0], index=pd.to_datetime(["2024-06-10"]))
    ops = importy.adjusted([op("a", "nakup", 1, 1000), op("s", "prodej", 5, when="2024-07-01T10:00:00")], splits)
    parts, missing = importy.lots(ops)
    assert parts[0]["kusy"] == 5 and parts[0]["castka"] == 500 and not missing


def test_repeated_and_combined_import_adds_nothing_twice():
    a = op("Trading 212:EOF1", "nakup", 2, 100, broker="Trading 212", isin="US1")
    same = {**a, "id": "Trading 212:77", "cesta": "primo", "cas": "2024-01-02T09:00:00"}
    assert importy.merge([a], [a, same]) == [a]
    # Dva stejné nákupy v jednom souboru jsou opravdu dva.
    assert len(importy.merge([], [a, {**a, "id": "Trading 212:EOF2"}])) == 2 and len(importy.merge([a, {**a, "id": "Trading 212:EOF2"}], [same])) == 2


class Feed:
    """Burza, kde NVDA stojí 100 USD, dolar 20 Kč a VOD.L 100 pencí při 30 Kč za libru."""
    days = pd.bdate_range("2023-12-01", "2026-12-01")

    def listing(self, tickers, start):
        known = {"NVDA": (100.0, "USD", "EQUITY"), "WRONG": (3.0, "USD", "EQUITY"), "VOD.L": (100.0, "GBp", "EQUITY"), "VWRA.L": (150.0, "USD", "ETF")}
        return {t: {"ceny": pd.Series(known[t][0], self.days), "splity": pd.Series(dtype=float), "mena": known[t][1], "druh": known[t][2], "nazev": t} for t in tickers if t in known}

    def history(self, tickers, start):
        return pd.DataFrame({t: {"USDCZK=X": 20.0, "GBPCZK=X": 30.0, "EURCZK=X": 25.0}[t] for t in tickers}, index=self.days)

    def by_isin(self, isin):
        return ["VOD.L"] if isin == "GB1" else []


def test_plan_finds_the_right_listing_by_price():
    t = {"broker": "Trading 212", "castka": 80.0, "mena": "EUR"}
    ops = [op("a", "nakup", 1, 2000), op("b", "nakup", 1, 9000, symbol="WRONG.US"), op("c", "nakup", 66.0, symbol="VOD", isin="GB1", mena_ceny="GBX", **t),
           op("d", "nakup", 2, 6000, symbol="VWRA.UK")]
    r = {x["symbol"]: x for x in importy.plan(ops, {}, Feed())}
    assert r["NVDA.US"]["ticker"] == "NVDA" and r["WRONG.US"]["ticker"] is None and r["VOD"]["ticker"] == "VOD.L"
    assert r["VWRA.UK"]["druh"] == "fond" and r["VWRA.UK"]["hodnota"] == pytest.approx(6000)
    fixed = {x["symbol"]: x for x in importy.plan(ops, {"XTB:WRONG.US": "NVDA"}, Feed())}["WRONG.US"]
    assert fixed["ticker"] == "NVDA" and fixed["nesedi"]


def test_diary_keeps_what_the_person_wrote():
    part = {"nakup": "a", "prodej": None, "datum": "2024-01-02", "prodano": None, "kusy": 2, "castka": 1000.0}
    f = {"broker": "XTB", "ticker": "NVDA", "nazev": "NVIDIA", "casti": [part]}
    hand = {"id": "h", "ticker": "NVDA", "typ": "mam", "datum": "2024-01-04", "castka": 1050.0, "duvod": "čipy", "hranice": 25, "horizont": "x", "zaver": "z", "verze": "v"}
    other, watched = {**hand, "id": "o", "ticker": "CEZ.PR"}, {**hand, "id": "w", "typ": "sleduji"}
    j, added = importy.write_down([hand, other, watched], [f], [], lambda t: None)
    assert added == 0 and [e["id"] for e in j] == ["o", "h"] and j[1]["duvod"] == "čipy" and j[1]["castka"] == 1000
    half = [{**part, "kusy": 1, "castka": 500.0}, {**part, "kusy": 1, "castka": 500.0, "prodej": "s", "prodano": "2025-01-02"}]
    j, added = importy.write_down(j, [{**f, "casti": half}], [], lambda t: None)
    assert added == 0 and [(e["typ"], e["castka"], e["duvod"]) for e in j[1:]] == [("mam", 500, "čipy"), ("prodano", 500, "čipy")]
    assert importy.write_down([], [f], [["a", None]], lambda t: None) == ([], 0)


class Reply:
    def __init__(self, code=200, body=None, headers=None):
        self.status_code, self.body, self.headers = code, body, headers or {}

    def json(self):
        return self.body


def fill(i, units=1.0, kind="TRADE", side="BUY"):
    return {"order": {"id": i, "side": side, "ticker": "VODl_EQ", "instrument": {"isin": "GB1", "name": "Vodafone", "currency": "GBX"}},
            "fill": {"id": i, "type": kind, "quantity": units, "filledAt": "2024-01-02T10:00:00.000Z", "walletImpact": {"currency": "EUR", "netValue": -80.0}}}


def test_trading212_reads_all_pages_and_never_follows_the_link():
    calls, naps = [], []
    pages = [Reply(body={"items": [fill(1)], "nextPagePath": "https://zly.example/api?cursor=5"}), Reply(429), Reply(body={"items": [fill(2, -1.0, side="SELL"), fill(3, kind="SPIN_OFF"), {"order": {}}]})]

    def get(url, **kw):
        calls.append((url, kw))
        return pages.pop(0)

    ops, skipped = importy.trading212("k", "s", get, naps.append)
    assert [(o["druh"], o["symbol"], o["kusy"], o["castka"]) for o in ops] == [("nakup", "VOD", 1, 80), ("prodej", "VOD", 1, 80)] and skipped == 1 and naps == [15.0]
    assert {u for u, _ in calls} == {"https://live.trading212.com/api/v0/equity/history/orders"} and calls[-1][1]["params"]["cursor"] == "5"
    assert not any(kw["allow_redirects"] for _, kw in calls)
    for code, word in ((401, "nepřijal"), (403, "oprávnění"), (500, "500")):
        with pytest.raises(importy.ImportFailed, match=word):
            importy.trading212("k", "s", lambda *a, **k: Reply(code))


def test_value_from_units_when_price_history_starts_late():
    e = {"id": "1", "ticker": "X", "typ": "mam", "datum": "2024-01-02", "castka": 1000.0, "kusy": 4, "zaver": None, "horizont": "h", "hranice": None}
    s = pd.Series([200.0, 300.0], pd.to_datetime(["2025-01-02", "2025-01-03"]))
    world = pd.Series(1.0, pd.to_datetime(["2024-01-02", "2025-01-03"]))
    assert portfolio.build([e], {"X": s}, world, 0.0, {}, {})["zaznamy"][0]["hodnota"] == 1200


def test_import_through_the_web(monkeypatch):
    monkeypatch.setattr(server.feed, "by_isin", lambda i: [])
    a, b = person("Import A"), person("Import B")
    raw = new_xtb(buy("1", t="NVDA.US", amount=-2500.0), buy("2", t="VWRA.UK", amount=-3000.0), buy("3", t="CEZ.CZ", amount=-1000.0))
    assert a.post("/api/import/soubor?jmeno=x.xlsx", content=raw).json() == {"chybi_mena": True}
    p = a.post("/api/import/soubor?jmeno=CZK_1.xlsx", content=raw).json()
    assert {f["ticker"] for f in p["firmy"]} == {"NVDA", "CEZ.PR"} and p["nove"] == 3 and len(p["fondy"]) == 1 and p["fondy_celkem"] > 0
    assert a.get("/api/moje").json()["zaznamy"] == []  # náhled nic nezapisuje
    body = {"nahled": p["nahled"], "vynechat": ["XTB:CEZ.CZ"], "fondy": True}
    assert b.post("/api/import/ulozit", json=body).status_code == 409
    assert a.post("/api/import/ulozit", json=body).json() == {"pridano": 1}
    mine = a.get("/api/moje").json()
    assert [z["ticker"] for z in mine["zaznamy"]] == ["NVDA"] and mine["zaznamy"][0]["zaver"] and mine["souhrn"]["fondy"] > 0
    a.delete("/api/moje/" + mine["zaznamy"][0]["id"])
    p = a.post("/api/import/soubor?jmeno=CZK_1.xlsx", content=raw).json()
    assert p["nove"] == 0 and {f["klic"]: f["vynechat"] for f in p["firmy"]} == {"XTB:NVDA.US": False, "XTB:CEZ.CZ": True}
    p = a.post("/api/import/oprava", json={"nahled": p["nahled"], "klic": "XTB:CEZ.CZ", "ticker": "msft"}).json()
    assert "MSFT" in {f["ticker"] for f in p["firmy"]}
    assert a.post("/api/import/ulozit", json={"nahled": p["nahled"], "vynechat": []}).json() == {"pridano": 1}
    assert [z["ticker"] for z in a.get("/api/moje").json()["zaznamy"]] == ["MSFT"]  # smazaná NVDA se nevrátila


def test_trading212_key_stays_in_memory(monkeypatch):
    a = person("Klíčník")
    seen = []
    monkeypatch.setattr(importy, "trading212", lambda k, s: seen.append((k, s)) or ([op("Trading 212:1", "nakup", 1, 100, broker="Trading 212", symbol="NVDA", isin="US1", mena_ceny="USD")], 0))
    assert a.post("/api/import/trading212", json={}).status_code == 400
    assert a.post("/api/import/trading212", json={"klic": "verejny", "tajne": "tajna-cast"}).json()["broker"] == "Trading 212"
    assert a.post("/api/import/trading212", json={}).status_code == 200 and seen == [("verejny", "tajna-cast")] * 2
    assert a.get("/api/ucet").json()["trading212"] is True
    assert "tajna-cast" not in "".join(p.read_text("utf-8") for p in storage._dir().rglob("*.json"))
    a.delete("/api/import/trading212")
    assert a.post("/api/import/trading212", json={}).status_code == 400
