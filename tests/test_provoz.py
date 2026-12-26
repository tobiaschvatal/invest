"""Provoz na internetu. S proměnnou NAYSAY_TEST_DB běží stejné testy i proti skutečnému Postgresu."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import accounts
import provoz
import server
import storage

CODE = "tajny-kod-spravce-1234567890"
H = {"X-Naysay": "1"}
DB = os.environ.get("NAYSAY_TEST_DB")


@pytest.fixture(params=["soubory", *(["postgres"] if DB else [])])
def net(request, tmp_path, monkeypatch):
    monkeypatch.setenv("AKCIE_DATA", str(tmp_path))
    monkeypatch.setenv("NAYSAY_SERVER", "1")
    monkeypatch.setenv("NAYSAY_KOD", CODE)
    if request.param == "postgres":
        monkeypatch.setenv("DATABASE_URL", DB)
        with storage._pool().connection() as c:
            c.execute("DELETE FROM ulozeno")
    accounts._failures.clear()
    monkeypatch.setattr(provoz, "limiter", provoz.Limiter())
    return lambda: TestClient(server.app, headers=H, base_url="https://testserver")


def enter(c, name, code, password="dlouhe heslo"):
    return c.post("/api/registrace", json={"jmeno": name, "heslo": password, "pozvanka": code})


def crew(net):
    boss, friend = net(), net()
    assert enter(boss, "Šéf", CODE).status_code == 200
    code = boss.post("/api/sprava/pozvanka", json={"pro": "Petr"}).json()["kod"]
    assert enter(friend, "Petr", code).status_code == 200
    return boss, friend, code


def buy(c):
    r = c.post("/api/moje", json={"ticker": "AAPL", "horizont": next(iter(server.sc.HORIZONS)), "tema": None, "typ": "mam", "castka": 1000, "datum": None, "duvod": "proč\u0000 ne", "hranice": None})
    assert r.status_code == 200, r.text


def test_nothing_without_login(net):
    c = net()
    for path in ("prehled", "firmy", "moje", "skore", "sprava", "ucet/data", "cokoli"):
        assert c.get("/api/" + path).status_code == 401, path
    assert c.post("/api/obnovit").status_code == 401
    assert c.get("/api/zdravi").json() == {"ok": True} and c.get("/api/ucet").json()["server"] is True
    assert c.get("/").status_code == 200 and "Strict-Transport-Security" in c.get("/").headers


def test_invite_works_once(net):
    boss, friend, code = crew(net)
    assert enter(net(), "Cizí", "").status_code == 400 and enter(net(), "Cizí", "vymyšlený kód").status_code == 400
    assert enter(net(), "Druhý", code).status_code == 400
    assert enter(net(), "Falešný šéf", CODE).status_code == 400
    for c in (boss, friend):
        assert c.get("/api/moje").status_code == 200
    late = boss.post("/api/sprava/pozvanka", json={}).json()["kod"]
    assert enter(net(), "petr", late).status_code == 400  # obsazené jméno pozvánku nespotřebuje
    boss.delete("/api/sprava/pozvanka/" + boss.get("/api/sprava").json()["pozvanky"][0]["id"])
    assert enter(net(), "Pozdní", late).status_code == 400


def test_old_invite_expires(net, monkeypatch):
    boss, _, _ = crew(net)
    code = boss.post("/api/sprava/pozvanka", json={}).json()["kod"]
    now = time.time()
    monkeypatch.setattr(accounts.time, "time", lambda: now + 15 * 86400)
    with pytest.raises(accounts.AccountError):
        accounts.register("Pozdní", "dlouhe heslo", code)


def test_only_owner_manages(net):
    boss, friend, _ = crew(net)
    ids = {u["jmeno"]: u["id"] for u in boss.get("/api/sprava").json()["ucty"]}
    assert "heslo" not in json.dumps(boss.get("/api/sprava").json()) and "sul" not in json.dumps(boss.get("/api/sprava").json())
    assert friend.get("/api/sprava").status_code == 403 and friend.post("/api/sprava/pozvanka", json={}).status_code == 403
    assert friend.delete("/api/sprava/ucet/" + ids["Šéf"]).status_code == 403 and friend.post("/api/sprava/zaloha", json={"heslo": "dlouhe heslo"}).status_code == 403
    assert boss.delete("/api/sprava/ucet/" + ids["Šéf"]).status_code == 404
    assert boss.post("/api/sprava/zaloha", json={"heslo": "špatné"}).status_code == 400


def test_reset_logs_out_and_works_once(net):
    boss, friend, _ = crew(net)
    pid = next(u["id"] for u in boss.get("/api/sprava").json()["ucty"] if u["jmeno"] == "Petr")
    code, c = boss.post("/api/sprava/obnova/" + pid).json()["kod"], net()
    assert c.post("/api/obnova", json={"kod": code, "heslo": "krátké"}).status_code == 400
    assert c.post("/api/obnova", json={"kod": code, "heslo": "uplne nove heslo"}).status_code == 200 and c.get("/api/ucet").json()["jmeno"] == "Petr"
    assert friend.get("/api/moje").status_code == 401
    assert net().post("/api/obnova", json={"kod": code, "heslo": "jeste jine heslo"}).status_code == 400
    assert net().post("/api/obnova", json={"kod": CODE, "heslo": "nove heslo sefa"}).status_code == 200
    assert boss.get("/api/moje").status_code == 401


def test_change_password_export_and_delete(net):
    boss, friend, _ = crew(net)
    buy(boss)
    buy(friend)
    other = net()
    assert other.post("/api/prihlaseni", json={"jmeno": "Petr", "heslo": "dlouhe heslo"}).status_code == 200
    assert friend.post("/api/ucet/heslo", json={"heslo": "spatne", "nove": "uplne nove heslo"}).status_code == 400
    assert friend.post("/api/ucet/heslo", json={"heslo": "dlouhe heslo", "nove": "uplne nove heslo"}).status_code == 200
    assert friend.get("/api/moje").status_code == 200 and other.get("/api/moje").status_code == 401
    assert [e["ticker"] for e in friend.get("/api/ucet/data").json()["nakupy"]] == ["AAPL"]
    pid = next(u["id"] for u in accounts.everyone() if u["jmeno"] == "Petr")
    assert friend.post("/api/ucet/smazat", json={"heslo": "spatne"}).status_code == 400
    assert friend.post("/api/ucet/smazat", json={"heslo": "uplne nove heslo"}).status_code == 200
    assert friend.get("/api/moje").status_code == 401 and pid not in json.dumps(storage.everything())
    assert len(boss.get("/api/moje").json()["zaznamy"]) == 1
    assert boss.post("/api/ucet/smazat", json={"heslo": "dlouhe heslo"}).status_code == 400


def test_backup_has_no_logins(net):
    boss, friend, _ = crew(net)
    buy(friend)
    b = boss.post("/api/sprava/zaloha", json={"heslo": "dlouhe heslo"}).json()
    assert "ucty.json" in b and any(k.endswith("/denik.json") for k in b) and "prihlaseni.json" not in b


def test_cookie_and_limits(net):
    c = net()
    r = enter(c, "Šéf", CODE)
    cookie = r.headers["set-cookie"].lower()
    # Jméno sušenky se určuje při startu, tady stačí příznaky.
    assert all(x in cookie for x in ("secure", "httponly", "samesite=strict"))
    assert net().post("/api/prihlaseni", content=b"x" * 300_000).status_code == 413
    for _ in range(10):
        net().post("/api/prihlaseni", json={"jmeno": "Šéf", "heslo": "spatne"}, headers={"X-Forwarded-For": "1.1.1.1"})
    ok = {"jmeno": "Šéf", "heslo": "dlouhe heslo"}
    assert "Příliš" in net().post("/api/prihlaseni", json=ok, headers={"X-Forwarded-For": "1.1.1.1"}).json()["detail"]
    assert net().post("/api/prihlaseni", json=ok, headers={"X-Forwarded-For": "2.2.2.2"}).status_code == 200
    codes = [net().post("/api/obnova", json={"kod": "x", "heslo": "y"}, headers={"X-Forwarded-For": "3.3.3.3"}).status_code for _ in range(31)]
    assert codes[-1] == 429 and codes[0] == 400


@pytest.mark.parametrize("missing", ["NAYSAY_KOD", "NAYSAY_ADRESA", "DATABASE_URL"])
def test_server_refuses_unsafe_start(missing):
    env = {**os.environ, "NAYSAY_SERVER": "1", "NAYSAY_KOD": CODE, "NAYSAY_ADRESA": "naysay.example", "DATABASE_URL": "postgresql://nikdo", "AKCIE_DEMO": "1"}
    env.pop(missing)
    env.pop("RENDER_EXTERNAL_HOSTNAME", None)
    r = subprocess.run([sys.executable, "-c", "import provoz; provoz.check()"], env=env, capture_output=True, text=True, cwd=Path(__file__).parent.parent)
    assert r.returncode == 1 and missing in r.stderr


def test_env_file_fills_only_what_is_missing(tmp_path, monkeypatch):
    import prostredi
    monkeypatch.setenv("NAYSAY_BEZ_ENV", "0")
    monkeypatch.setenv("ZKOUSKA_A", "ze systému")
    monkeypatch.delenv("ZKOUSKA_B", raising=False)
    monkeypatch.delenv("ZKOUSKA_C", raising=False)
    (tmp_path / ".env.local").write_text('# poznámka\nZKOUSKA_A=ze souboru\nZKOUSKA_B="postgresql://a:b@c/d?x=1&y=2#z"\nexport ZKOUSKA_C=hodnota # komentář\n', "utf-8")
    prostredi.load(tmp_path)
    assert [os.environ[f"ZKOUSKA_{x}"] for x in "ABC"] == ["ze systému", "postgresql://a:b@c/d?x=1&y=2#z", "hodnota"]
    monkeypatch.delenv("ZKOUSKA_B")
    monkeypatch.delenv("ZKOUSKA_C")
    monkeypatch.setenv("NAYSAY_BEZ_ENV", "1")
    prostredi.load(tmp_path)
    assert "ZKOUSKA_B" not in os.environ
