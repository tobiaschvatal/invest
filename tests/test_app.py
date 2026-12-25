import os
import sys
import tempfile
import threading
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace as NS

os.environ["AKCIE_DEMO"] = "1"
os.environ["AKCIE_DATA"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).parents[1]))

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

import accounts
import portfolio
import quality
import research
import scoring as sc
import server
import sources
import storage

H = {"X-Kompas": "1"}
web = TestClient(server.app)


def test_phase_table():
    assert [sc.phase(a, p) for a, p in [(.3, 0), (.3, -.26), (.3, .2), (0, .2), (0, 0), (None, 0)]] == ["rozjizdi", "pada", "horke", "napred", "klid", None]


def test_attention_rise_is_measured():
    days = pd.date_range("2025-01-01", periods=370)
    v = pd.DataFrame({"a": np.r_[np.full(342, 100.0), np.full(28, 150.0)], "malo": 1.0}, index=days)
    att, weekly = sc.attention(v)
    assert att == pytest.approx(0.5) and weekly.iloc[-1] == pytest.approx(150)


def test_volume_attention_ignores_market_wide_surge():
    days = pd.bdate_range("2026-01-01", periods=200)
    v = pd.DataFrame(100.0, index=days, columns=list("abcdefg"))
    v.iloc[-21:] *= 3
    v.iloc[-21:, :2] *= 1.5
    idx = sc.volume_index(v)
    assert sc.attention_volume(idx, ["a", "b"])[0] == pytest.approx(0.5) and sc.attention_volume(idx, ["c", "d"])[0] == pytest.approx(0)


def test_pageviews_stop_after_limit_and_resume(monkeypatch):
    calls = []

    def views(a, start, end):
        calls.append(a)
        if len(calls) == 2:
            raise sources.requests.RequestException("429")
        return {end.isoformat(): 5}
    monkeypatch.setattr(sources, "_views", views)
    monkeypatch.setattr(sources.time, "sleep", lambda s: None)
    assert list(sources.pageviews(["a", "b", "c"])) == ["a"]
    assert list(sources.pageviews(["a", "b", "c"])) == ["a", "b", "c"] and calls == ["a", "b", "b", "c"]


def firm(**kw):
    """Vzorová firma: letos lepší než loni ve všem."""
    y = {"datum": ["2025-12-31"], "aktiva": [1000, 1000, 1000], "zisk": [100, 80], "provozni_hotovost": [150], "dlouhy_dluh": [100, 200], "obezna": [400, 300],
         "kratke_zavazky": [200, 200], "akcie": [100, 100], "hruby_zisk": [400, 300], "trzby": [1000, 900], "nerozdeleny_zisk": [300], "ebit": [150], "vlastni_kapital": [600]}
    return {"marketCap": 2000, "kurz": 1.0, "totalDebt": 200, "totalCash": 100, "ebitda": 210, "freeCashflow": 105, "roky": {**y, **kw}}


def test_published_formulas():
    m = quality.metrics(firm())
    assert (m["f_splneno"], m["f_znamo"]) == (9, 9)
    assert m["z"] == pytest.approx(6.56 * .2 + 3.26 * .3 + 6.72 * .15 + 1.05 * 1.5)
    assert m["ebitda_ev"] == pytest.approx(.1) and m["fcf_ev"] == pytest.approx(.05) and m["hruby_zisk_aktiva"] == .4


def test_f_score_unknowns_and_splits():
    t = quality.metrics(firm(akcie=[1000, 100], obezna=[]))["testy"]
    assert t["Nepřibývají nové akcie"] is None and t["Platební schopnost se zlepšuje"] is None
    assert quality.metrics(firm(akcie=[105, 100]))["testy"]["Nepřibývají nové akcie"] is False


def test_market_value_is_converted_to_accounting_currency():
    assert quality.metrics({**firm(), "marketCap": 100, "kurz": 20.0})["ebitda_ev"] == pytest.approx(.1)
    assert quality.metrics({**firm(), "kurz": None})["ebitda_ev"] is None


def test_banks_are_not_judged_by_industrial_formulas():
    m = quality.metrics({**firm(), "sector": "Financial Services"})
    assert m["f_znamo"] == 0 and m["z"] is None and m["ebitda_ev"] is None


def test_momentum_skips_last_month():
    a = np.r_[np.linspace(100, 150, 280), np.full(21, 50.0)]
    px = pd.DataFrame({"X": a, "B": 100.0}, index=pd.bdate_range("2025-01-01", periods=301))
    assert sc.momentum(px, "X", "B") > .3


def test_volatility_returns_to_long_run():
    r = np.random.default_rng(0)
    s = pd.Series(100 * np.exp(np.cumsum(np.r_[r.normal(0, .01, 480), r.normal(0, .04, 24)])))
    assert sc.volatility(s, 5) > 1.5 * sc.volatility(s, 252)


def test_missing_data_is_not_average():
    g = sc.grades("X", pd.DataFrame(), "B", quality.metrics({}), {"ebitda_ev": [], "fcf_ev": []})
    assert all(v is None for v in g.values()) and sc.verdict(g, None, "Dlouze (rok a víc)") == ("Málo údajů", None)


def test_weak_grade_cannot_hide():
    g = {"zdravi": 100, "oceneni": 5, "trend": 100, "riziko": 100}
    assert sc.verdict(g, "rozjizdi", "Dlouze (rok a víc)")[0] == "Zatím počkat"


def test_search_finds_local_and_other_firms():
    got = web.get("/api/hledat?q=nvid").json()["firmy"]
    assert got[0]["ticker"] == "NVDA" and len(got) == 2 and web.get("/api/hledat?q=a").json()["firmy"] == []


def test_bad_numbers_from_yahoo():
    assert sc.num("Infinity") is None and sc.num(float("nan")) is None and sc.num(None) is None


def test_price_range_covers_random_walk():
    r = np.random.default_rng(0)
    s = pd.Series(100 * np.exp(np.cumsum(r.normal(0, .02, 300))))
    lo, hi = sc.price_range(s, 21)
    end = np.exp(r.normal(0, .02, (5000, 21)).sum(1)) - 1
    assert .7 < ((end > lo) & (end < hi)).mean() < .9


def test_news_parsing():
    xml = b"""<rss><channel><item><title>A &amp; B - Reuters</title><link>https://x.y/1</link><source>Reuters</source><pubDate>Fri, 25 Dec 2026 10:00:00 GMT</pubDate></item>
    <item><title>A &amp; B - Reuters</title><link>https://x.y/2</link><source>Reuters</source></item><item><title>Zlo</title><link>javascript:alert(1)</link></item></channel></rss>"""
    got = sources.parse_news(xml)
    assert len(got) == 1 and got[0]["titulek"] == "A & B" and got[0]["datum"] == date(2026, 12, 25)


def test_cache_keeps_old_data_when_source_fails():
    c = server.Cache()
    c.get("k", 10, lambda: 1)
    c.expire()

    def fail():
        raise sources.SourceError("x")
    assert c.get("k", 10, fail)[0] == 1
    with pytest.raises(sources.SourceError):
        c.get("jiny", 10, fail)


def test_pages_and_journal():
    for p in ("/", "/app.js", "/api/prehled", "/api/firmy", "/api/tema/jadro", "/api/firma/NVDA", "/api/firma/AAPL"):
        assert web.get(p).status_code == 200, p
    assert web.get("/api/firma/<x>").status_code == 400 and web.get("/api/tema/nic").status_code == 404
    entry = {"ticker": "NVDA", "horizont": "Krátce (měsíc)"}
    assert web.post("/api/moje", json=entry).status_code == 403
    assert web.post("/api/moje", json=entry, headers=H).status_code == 401
    web.post("/api/registrace", json={"jmeno": "Test", "heslo": "dlouhe heslo"}, headers=H)
    assert web.post("/api/moje", json=entry, headers=H).status_code == 200
    row = web.get("/api/moje").json()["zaznamy"][0]
    assert row["ticker"] == "NVDA" and web.delete("/api/moje/" + row["id"], headers=H).status_code == 200
    assert web.get("/api/moje").json()["zaznamy"] == []


def fake_client(replies):
    calls = []

    class Stream:
        def __init__(self, r): self.r = r
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def get_final_message(self): return self.r

    def stream(**kw):
        calls.append({**kw, "messages": list(kw["messages"])})
        return Stream(replies[len(calls) - 1])
    return NS(beta=NS(messages=NS(stream=stream))), calls


def reply(stop, urls=(), parsed=None):
    content = [NS(type="web_search_tool_result", content=[NS(type="web_search_result", url=u) for u in urls]), NS(type="web_search_tool_result", content=NS(error_code="x"))]
    use = NS(input_tokens=1000, output_tokens=1000, cache_creation_input_tokens=0, server_tool_use=NS(web_search_requests=1))
    return NS(content=content, usage=use, stop_reason=stop, container=None, parsed_output=parsed)


def test_research_resumes_and_drops_invented_links():
    fact = lambda u: research.Fakt(tvrzeni="t", datum="", url=u, smer="pro")
    out = research.Tema(shrnuti="s", fakta=[fact("https://a.cz/1#x"), fact("https://vymysleno.cz")], vyhled="", pravdepodobnost=140, co_by_to_zastavilo=[], firmy=[])
    client, calls = fake_client([reply("pause_turn", ["https://a.cz/1/"]), reply("end_turn", [], out)])
    r = research.run("p", research.Tema, None, client=client)
    assert [f["url"] for f in r["vysledek"]["fakta"]] == ["https://a.cz/1#x"] and r["zahozeno"] == 1
    assert r["vysledek"]["pravdepodobnost"] == 100 and len(calls[1]["messages"]) == 2


def test_research_refusal_is_explained():
    client, _ = fake_client([reply("refusal")])
    with pytest.raises(research.ResearchError, match="odmítla"):
        research.run("p", research.Tema, None, client=client)


def person(name):
    c = TestClient(server.app, headers=H)
    assert c.post("/api/registrace", json={"jmeno": name, "heslo": "dlouhe heslo"}).status_code == 200
    return c


def test_accounts_are_separate(monkeypatch):
    monkeypatch.setattr(research, "check_key", lambda k: True)
    a, b = person("Alena"), person("Bořek")
    a.post("/api/moje", json={"ticker": "NVDA", "horizont": list(sc.HORIZONS)[0]})
    entry = a.get("/api/moje").json()["zaznamy"][0]["id"]
    b.delete("/api/moje/" + entry)
    assert len(a.get("/api/moje").json()["zaznamy"]) == 1 and b.get("/api/moje").json()["zaznamy"] == []
    a.post("/api/klic", json={"klic": "sk-ant-tajny-klic"})
    assert a.get("/api/ucet").json() == {"jmeno": "Alena", "claude": True, "trading212": False} and b.get("/api/ucet").json()["claude"] is False
    saved = "".join(p.read_text("utf-8") for p in Path(os.environ["AKCIE_DATA"]).rglob("*.json"))
    assert "tajny-klic" not in saved and "dlouhe heslo" not in saved


def test_login_logout_and_limits():
    a = person("Cyril")
    token = a.cookies["kompas"]
    assert a.post("/api/registrace", json={"jmeno": "cyril", "heslo": "jine heslo"}).status_code == 400
    a.post("/api/odhlaseni")
    assert TestClient(server.app, cookies={"kompas": token}).get("/api/moje").status_code == 401
    assert a.post("/api/prihlaseni", json={"jmeno": "Cyril", "heslo": "dlouhe heslo"}).status_code == 200 and a.get("/api/moje").status_code == 200
    for _ in range(10):
        a.post("/api/prihlaseni", json={"jmeno": "Cyril", "heslo": "spatne"})
    assert "Příliš mnoho" in a.post("/api/prihlaseni", json={"jmeno": "Cyril", "heslo": "dlouhe heslo"}).json()["detail"]


def test_research_uses_only_own_key(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "cizi-klic")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "cizi-prihlaseni")
    with pytest.raises(research.ResearchError):
        research.run("p", research.Tema, None)
    monkeypatch.setattr(server, "DEMO", False)
    assert person("Dana").post("/api/reserse", json={"typ": "objevy"}).status_code == 402
    seen = {}

    class Reply(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.update({k.lower(): v for k, v in self.headers.items()})
            self.send_response(401)
            self.end_headers()

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), Reply)
    threading.Thread(target=srv.handle_request, daemon=True).start()
    monkeypatch.setenv("ANTHROPIC_BASE_URL", f"http://127.0.0.1:{srv.server_port}")
    with pytest.raises(research.ResearchError):
        research.check_key("sk-ant-muj-klic")
    sent = " ".join(seen.values())
    assert "sk-ant-muj-klic" in sent and "cizi" not in sent


def test_first_account_adopts_old_journal(tmp_path, monkeypatch):
    monkeypatch.setenv("AKCIE_DATA", str(tmp_path))
    storage.write("denik.json", [{"id": "x"}])
    a, b = accounts.register("Eva", "dlouhe heslo"), accounts.register("Filip", "dlouhe heslo")
    assert [e["id"] for e in storage.journal(a["id"])] == ["x"] and storage.journal(b["id"]) == []


DAYS = pd.bdate_range("2024-01-01", periods=600)


def line(start, end):
    return pd.Series(np.linspace(start, end, 600), index=DAYS)


def test_value_in_crowns_includes_currency():
    hist = pd.DataFrame({"X": line(100, 200), "USDCZK=X": line(20, 10), "L": line(1000, 1100), "GBPCZK=X": 30.0})
    s = portfolio.in_czk(hist, "X", "USD")
    assert portfolio.growth(s, "2024-01-01") == pytest.approx(1.0)  # akcie se zdvojnásobila, dolar zlevnil na půl
    assert portfolio.growth(portfolio.in_czk(hist, "L", "GBp"), "2024-01-01") == pytest.approx(1.1)
    assert portfolio.in_czk(hist, "X", "JPY").empty


def entry(**kw):
    return {"id": "1", "ticker": "X", "nazev": "X", "typ": "mam", "datum": "2024-01-01", "castka": 1000.0, "zaver": "Stojí za úvahu", "horizont": "h", "hranice": 20, "duvod": "", "verze": sc.VERSION, **kw}


def test_portfolio_against_world_fund():
    v = portfolio.build([entry()], {"X": line(100, 150)}, line(100, 120), 1500.0, {}, {"X": "Čipy"}, date(2026, 4, 1))
    s, r = v["souhrn"], v["zaznamy"][0]
    assert s["akcie"] == pytest.approx(1500) and s["rozdil_kc"] == pytest.approx(300) and r["podil"] == pytest.approx(.5) and s["tema"] == "Čipy"
    assert r["bez_dane_od"] == "2027-01-02" and any("%" in u["text"] for u in r["upozorneni"])


def test_watch_reports_only_what_happened():
    today = date(2026, 12, 1)
    e = entry(datum="2024-01-01")
    texts = " ".join(u["text"] for u in portfolio.watch(e, -.25, "Zatím počkat", .05, today))
    assert "25 %" in texts and "zhoršilo" in texts and "daňový" in texts
    assert portfolio.watch(entry(datum="2026-06-01"), .1, "Stojí za úvahu", .05, today) == []


def test_buy_limit_keeps_share():
    r = portfolio.before_buy("X", 50_000, {"X": line(100, 150)}, line(100, 120), {}, 90_000)
    assert r["podil"] > .1 and r["strop"] / (90_000 + r["strop"]) == pytest.approx(portfolio.MAX_SHARE)


def test_plan_simulation():
    p = portfolio.simulate(100_000, 0, 20, 100_000 * 1.05**20, .05, .174)
    assert p["sance"] == pytest.approx(.5, abs=.02) and p["roky"][-1][1] == pytest.approx(100_000 * 1.05**20, rel=.03)
    r = web.post("/api/plan", json={"ted": 0, "mesicne": 5000, "roky": 20, "cil": 2e6, "poplatek": 1.5}, headers=H).json()
    assert r["stoji_poplatek"] > 100_000 and r["opatrne"]["sance"] < r["sance"]


def test_scoreboard_counts_only_finished_and_never_rewrites(tmp_path, monkeypatch):
    monkeypatch.setenv("AKCIE_DATA", str(tmp_path))
    assert storage.save_snapshot("v", {"X": {"h": "Zatím počkat"}}, date(2026, 1, 1)) and not storage.save_snapshot("v", {}, date(2026, 1, 5))
    snaps = [{"den": "2024-01-01", "zavery": {"X": {"h": "Zatím počkat"}}}, {"den": "2026-04-10", "zavery": {"X": {"h": "Zatím počkat"}}}]
    s = portfolio.score(snaps, {"X": line(100, 200)}, line(100, 100), {"h": 100})["h"]
    assert s["tydnu"] == 1 and s["skupiny"]["Zatím počkat"]["n"] == 1 and s["skupiny"]["Zatím počkat"]["proti_fondu"] == pytest.approx(100 / 599, abs=.002)


def test_buy_sell_cycle():
    c = person("Gita")
    assert c.post("/api/moje", json={"ticker": "NVDA", "typ": "mam", "horizont": list(sc.HORIZONS)[1]}).status_code == 400
    old = (date.today() - timedelta(days=200)).isoformat()
    assert c.post("/api/moje", json={"ticker": "NVDA", "typ": "mam", "horizont": list(sc.HORIZONS)[1], "castka": 5000, "datum": old, "hranice": 25}).status_code == 200
    c.post("/api/nastaveni", json={"fondy": 20000})
    v = c.get("/api/moje").json()
    assert v["souhrn"]["firem"] == 1 and v["souhrn"]["fondy"] == 20000 and v["souhrn"]["kolisavost"] > 0
    assert c.post("/api/nakup", json={"ticker": "NVDA", "castka": 10000}).json()["podil"] > .3
    row = v["zaznamy"][0]["id"]
    assert c.patch("/api/moje/" + row, json={"typ": "prodano", "prodano": "2020-01-01"}).status_code == 400
    assert c.patch("/api/moje/" + row, json={"typ": "prodano"}).status_code == 200
    assert c.get("/api/moje").json()["souhrn"]["firem"] == 0 and web.get("/api/skore").status_code == 200


def test_stock_that_stopped_trading_gets_no_verdict():
    px = pd.DataFrame({"X": np.r_[np.linspace(50, 90, 580), np.full(20, 90.0)], "B": 100.0}, index=DAYS)
    g = sc.grades("X", px, "B", quality.metrics(firm()), server.SAMPLE)
    assert g["trend"] is None and all(sc.verdict(g, None, h, False)[0] == sc.UNKNOWN for h in sc.HORIZONS)


def test_cash_burner_is_not_healthy():
    m = quality.metrics(firm(zisk=[-100, -120], provozni_hotovost=[-50], obezna=[900, 300]))
    g = sc.grades("X", pd.DataFrame(), "B", m, server.SAMPLE)
    assert m["pali_hotovost"] and g["zdravi"] <= 15


def test_trend_ignores_exchange_rate():
    px = pd.DataFrame({"X.PR": 100.0 + np.sin(np.arange(600)) * .01, "ACWI": 100.0}, index=DAYS)
    fx = pd.DataFrame({"USDCZK=X": line(25, 18)})
    both = px.join(fx)
    kc = pd.DataFrame({t: portfolio.in_czk(both, t, portfolio.currency_of(t)) for t in px})
    assert sc.momentum(px, "X.PR", "ACWI") == pytest.approx(0, abs=.001) and sc.momentum(kc, "X.PR", "ACWI") > .1


def test_banks_have_their_own_yardstick():
    m = quality.metrics({**firm(zisk=[90, 80]), "sector": "Financial Services", "marketCap": 700})
    g = sc.grades("X", pd.DataFrame(), "B", m, server.SAMPLE)
    assert m["roe"] == pytest.approx(.15) and g["zdravi"] > 80 and g["oceneni"] > 60


def test_verdict_is_explained():
    h = list(sc.HORIZONS)[2]
    assert "výkyvy" in sc.explain({"zdravi": 100, "oceneni": 90, "trend": 100, "riziko": 9}, None, h)
    assert "slabé hospodaření" in sc.explain({"zdravi": 10, "oceneni": 30, "trend": 10, "riziko": 50}, None, h)


def test_search_ignores_diacritics():
    assert sources.plain("Komerční") == "komercni"


def test_old_journal_verdicts_are_translated(tmp_path, monkeypatch):
    monkeypatch.setenv("AKCIE_DATA", str(tmp_path))
    storage.write("uzivatele/u/denik.json", [{"id": "1", "zaver": "Sledovat", "poznamka": "proč"}])
    e = storage.journal("u")[0]
    assert (e["zaver"], e["typ"], e["duvod"]) == ("Zatím počkat", "sleduji", "proč")


def test_formula_change_is_not_reported_as_worse_firm():
    old = entry(datum="2026-06-01", verze="starší")
    assert portfolio.watch(old, .1, "Spíš ne", .05, date(2026, 12, 1)) == []


def test_following_twice_keeps_one_entry():
    c = person("Hana")
    for typ in ({"typ": "sleduji"}, {"typ": "sleduji"}, {"typ": "mam", "castka": 100}):
        assert c.post("/api/moje", json={"ticker": "NVDA", "horizont": list(sc.HORIZONS)[2], **typ}).status_code == 200
    assert [r["typ"] for r in c.get("/api/moje").json()["zaznamy"]] == ["mam"]
