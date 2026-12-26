"""Deník a uložené rešerše. Na vlastním počítači jsou v souborech ve složce data/, na serveru v databázi Postgres (DATABASE_URL)."""
from __future__ import annotations

import atexit
import json
import os
import shutil
import threading
import uuid
from datetime import date, datetime
from pathlib import Path


lock = threading.RLock()
_pools: dict = {}


def _pool():
    """Spojení s databází, nebo None, když se ukládá do souborů. Databáze se při nečinnosti uspává, proto se spojení před použitím ověří."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        return None
    with lock:
        if url not in _pools:
            from psycopg_pool import ConnectionPool

            pool = ConnectionPool(url, min_size=0, max_size=4, max_idle=120, timeout=30, check=ConnectionPool.check_connection, open=True,
                                  kwargs={"prepare_threshold": None})  # předpřipravené dotazy nesnese rozdělovač spojení, který Neon nabízí
            with pool.connection() as c:
                c.execute("CREATE TABLE IF NOT EXISTS ulozeno (nazev text PRIMARY KEY, hodnota text NOT NULL)")
            atexit.register(pool.close)
            _pools[url] = pool
        return _pools[url]


def _dir() -> Path:
    p = Path(os.environ.get("AKCIE_DATA", Path(__file__).parent / "data"))
    p.mkdir(parents=True, exist_ok=True)
    return p


def read(name: str, default):
    if pool := _pool():
        with pool.connection() as c:
            row = c.execute("SELECT hodnota FROM ulozeno WHERE nazev = %s", (name,)).fetchone()
        return json.loads(row[0]) if row else default
    path = _dir() / name
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text("utf-8"))
    except ValueError:
        # Poškozený soubor se odloží stranou, aby ho další uložení nepřepsalo.
        path.replace(path.with_suffix(f".poskozeny-{datetime.now():%Y%m%d%H%M%S}"))
        return default


def write_all(values: dict) -> None:
    """Uloží víc věcí naráz. V databázi platí buď všechny, nebo žádná."""
    if pool := _pool():
        with pool.connection() as c:
            for name, value in values.items():
                c.execute("INSERT INTO ulozeno VALUES (%s, %s) ON CONFLICT (nazev) DO UPDATE SET hodnota = excluded.hodnota", (name, json.dumps(value, ensure_ascii=False)))
        return
    for name, value in values.items():
        _write_file(name, value)


def write(name: str, value) -> None:
    write_all({name: value})


def remove_user(user: str) -> None:
    if not user.isalnum():
        raise ValueError(user)
    if pool := _pool():
        with pool.connection() as c:
            c.execute("DELETE FROM ulozeno WHERE starts_with(nazev, %s)", (_own(user, ""),))
    else:
        shutil.rmtree(_dir() / _own(user, ""), ignore_errors=True)


def export(user: str) -> dict:
    """Všechno, co je uložené k jednomu účtu."""
    names = {"nakupy": "denik.json", "od_brokera": "broker.json", "reserse": "reserse.json", "nastaveni": "nastaveni.json", "videno": "videno.json"}
    return {k: read(_own(user, n), None) for k, n in names.items()}


def everything() -> dict:
    """Záloha celé databáze kromě přihlášení, pozvánek a údajů, které se stáhnou znovu."""
    skip = ("prihlaseni.json", "pozvanky.json", "obnovy.json", "firmy.json", "zajem.json", "ceny.json")
    if pool := _pool():
        with pool.connection() as c:
            return {n: json.loads(v) for n, v in c.execute("SELECT nazev, hodnota FROM ulozeno ORDER BY nazev") if n not in skip}
    return {n: read(n, None) for p in sorted(_dir().rglob("*.json")) if (n := p.relative_to(_dir()).as_posix()) not in skip}


def _write_file(name: str, value) -> None:
    path = _dir() / name
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=1), "utf-8")
    tmp.replace(path)


def _own(user: str, name: str) -> str:
    return f"uzivatele/{user}/{name}"


def adopt_old(user: str) -> None:
    """Deník a rešerše z doby před účty převezme první založený účet."""
    for name in ("denik.json", "reserse.json"):
        if (_dir() / name).exists():
            write(_own(user, name), read(name, None))
            (_dir() / name).replace(_dir() / f"{name}.pred-ucty")


def journal(user: str) -> list[dict]:
    """Záznamy z první verze deníku neměly typ, byly to jen sledované nápady."""
    names = {"K prověření": "Stojí za úvahu", "Sledovat": "Zatím počkat", "Spíš vynechat": "Spíš ne"}
    return [{"typ": "sleduji", "castka": None, "hranice": None, "duvod": e.get("poznamka", ""), **e, "zaver": names.get(e.get("zaver"), e.get("zaver"))}
            for e in read(_own(user, "denik.json"), [])]


def add_entry(user: str, entry: dict) -> str:
    entry = {"id": uuid.uuid4().hex, **entry}
    with lock:
        write(_own(user, "denik.json"), [*journal(user), entry])
    return entry["id"]


def update_entry(user: str, entry_id: str, changes: dict) -> bool:
    with lock:
        rows = journal(user)
        found = [e for e in rows if e["id"] == entry_id]
        for e in found:
            e.update(changes)
        if found:
            write(_own(user, "denik.json"), rows)
    return bool(found)


def first_verdicts(user: str, found: dict[str, dict]) -> None:
    """Nákup od brokera dostane závěr při prvním zobrazení, aby se pak dalo hlídat zhoršení."""
    with lock:
        write(_own(user, "denik.json"), [{**e, **found[e["id"]]} if e["id"] in found and not e["zaver"] else e for e in journal(user)])


def delete_entry(user: str, entry_id: str) -> None:
    with lock:
        rows = journal(user)
        gone = [[e["zdroj"]["nakup"], e["zdroj"]["prodej"]] for e in rows if e["id"] == entry_id and e.get("zdroj")]
        if gone:  # další načtení od brokera smazaný nákup nesmí vrátit
            b = broker(user)
            gone = {_own(user, "broker.json"): {**b, "smazane": b["smazane"] + gone}}
        write_all({**(gone or {}), _own(user, "denik.json"): [e for e in rows if e["id"] != entry_id]})


def broker(user: str) -> dict:
    """Operace načtené od brokera a to, co k nim člověk sám určil."""
    return {"operace": [], "tickery": {}, "vynechane": [], "smazane": [], **read(_own(user, "broker.json"), {})}


def save_import(user: str, value: dict, new_journal) -> int:
    """Uloží operace i deník naráz. new_journal dostane aktuální deník, aby se nepřepsala změna z jiného okna."""
    with lock:
        rows, added = new_journal(journal(user), broker(user)["smazane"])
        write_all({_own(user, "broker.json"): {**value, "smazane": broker(user)["smazane"]}, _own(user, "denik.json"): rows})
    return added


def seen(user: str) -> dict[str, list[str]]:
    return read(_own(user, "videno.json"), {})


def mark_seen(user: str, ticker: str, keys: list[str]) -> None:
    """Co už člověk prošel, se znovu neukazuje. Starší klíče se zahodí, dávno vypadly z období, které se zobrazuje."""
    with lock:
        old = seen(user)
        write(_own(user, "videno.json"), {**old, ticker: [*dict.fromkeys([*old.get(ticker, []), *keys])][-100:]})


def settings(user: str) -> dict:
    return {"fondy": 0.0, "fondy_mena": "CZK", **read(_own(user, "nastaveni.json"), {})}


def save_settings(user: str, value: dict) -> None:
    with lock:
        write(_own(user, "nastaveni.json"), {**settings(user), **value})


def snapshots() -> list[dict]:
    return read("hodnoceni.json", [])


def snapshot_due(today: date | None = None) -> bool:
    old = snapshots()
    return not old or ((today or date.today()) - date.fromisoformat(old[-1]["den"])).days >= 7


def save_snapshot(version: str, verdicts: dict, today: date | None = None) -> bool:
    """Jednou týdně uloží všechny závěry, i ty odmítavé. Uložené se už nikdy nemění."""
    today = today or date.today()
    with lock:
        old = snapshots()
        if not snapshot_due(today):
            return False
        write("hodnoceni.json", [*old, {"den": today.isoformat(), "verze": version, "zavery": verdicts}])
    return True


def research(user: str | None, key: str) -> dict | None:
    return read(_own(user, "reserse.json"), {}).get(key) if user else None


def save_research(user: str, key: str, value: dict) -> None:
    with lock:
        write(_own(user, "reserse.json"), {**read(_own(user, "reserse.json"), {}), key: value})


if __name__ == "__main__":
    # Obnova ze zálohy: python storage.py zaloha.json. Databázi určí DATABASE_URL nebo .env.local.
    import sys

    import prostredi

    prostredi.load()
    backup = json.loads(Path(sys.argv[1]).read_text("utf-8"))
    if everything():
        raise SystemExit("Tady už nějaká data jsou. Zálohu nahraj do prázdné databáze.")
    write_all(backup)
    print(f"Obnoveno, položek: {len(backup)}")
