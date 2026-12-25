"""Deník a uložené rešerše. Každý účet má vlastní složku v data/uzivatele/ v počítači."""
from __future__ import annotations

import json
import os
import threading
import uuid
from datetime import date, datetime
from pathlib import Path


lock = threading.RLock()


def _dir() -> Path:
    p = Path(os.environ.get("AKCIE_DATA", Path(__file__).parent / "data"))
    p.mkdir(parents=True, exist_ok=True)
    return p


def read(name: str, default):
    path = _dir() / name
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text("utf-8"))
    except ValueError:
        # Poškozený soubor se odloží stranou, aby ho další uložení nepřepsalo.
        path.replace(path.with_suffix(f".poskozeny-{datetime.now():%Y%m%d%H%M%S}"))
        return default


def write(name: str, value) -> None:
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


def delete_entry(user: str, entry_id: str) -> None:
    with lock:
        write(_own(user, "denik.json"), [e for e in journal(user) if e["id"] != entry_id])


def settings(user: str) -> dict:
    return {"fondy": 0.0, **read(_own(user, "nastaveni.json"), {})}


def save_settings(user: str, value: dict) -> None:
    with lock:
        write(_own(user, "nastaveni.json"), {**settings(user), **value})


def snapshots() -> list[dict]:
    return read("hodnoceni.json", [])


def save_snapshot(version: str, verdicts: dict, today: date | None = None) -> bool:
    """Jednou týdně uloží všechny závěry, i ty odmítavé. Uložené se už nikdy nemění."""
    today = today or date.today()
    with lock:
        old = snapshots()
        if old and (today - date.fromisoformat(old[-1]["den"])).days < 7:
            return False
        write("hodnoceni.json", [*old, {"den": today.isoformat(), "verze": version, "zavery": verdicts}])
    return True


def research(user: str | None, key: str) -> dict | None:
    return read(_own(user, "reserse.json"), {}).get(key) if user else None


def save_research(user: str, key: str, value: dict) -> None:
    with lock:
        write(_own(user, "reserse.json"), {**read(_own(user, "reserse.json"), {}), key: value})
