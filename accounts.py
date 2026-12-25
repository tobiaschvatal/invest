"""Účty na tomto počítači. Heslo se ukládá jen jako otisk (scrypt), přihlášení jen jako otisk náhodného kódu."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import time
import uuid

import storage

MONTH = 30 * 86400
keys: dict[str, str] = {}  # API klíče uživatelů, jen v paměti
t212: dict[str, tuple[str, str]] = {}  # totéž pro Trading 212
_failures: dict[str, list[float]] = {}


class AccountError(Exception):
    pass


def _hash(password: str, salt: str) -> str:
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**15, r=8, p=1, maxmem=2**26).hex()


def _token_id(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def register(name: str, password: str) -> dict:
    name = " ".join(name.split())
    if not 2 <= len(name) <= 40:
        raise AccountError("Jméno musí mít 2 až 40 znaků.")
    if len(password) < 8:
        raise AccountError("Heslo musí mít aspoň 8 znaků.")
    salt = secrets.token_hex(16)
    user = {"id": uuid.uuid4().hex, "jmeno": name, "sul": salt, "heslo": _hash(password, salt)}
    with storage.lock:
        users = storage.read("ucty.json", [])
        if any(u["jmeno"].casefold() == name.casefold() for u in users):
            raise AccountError("Toto jméno už tu někdo má.")
        storage.write("ucty.json", [*users, user])
        if not users:
            storage.adopt_old(user["id"])
    return user


def login(name: str, password: str) -> dict:
    name = " ".join(name.split()).casefold()
    now = time.time()
    tries = _failures[name] = [t for t in _failures.get(name, []) if now - t < 900]
    if len(tries) >= 10:
        raise AccountError("Příliš mnoho pokusů. Zkus to za čtvrt hodiny.")
    user = next((u for u in storage.read("ucty.json", []) if u["jmeno"].casefold() == name), None)
    # I pro neznámé jméno se počítá otisk, aby rychlost odpovědi neprozradila, kdo tu účet má.
    ok = hmac.compare_digest(_hash(password, user["sul"] if user else "00" * 16), user["heslo"] if user else "")
    if not ok:
        tries.append(now)
        raise AccountError("Jméno nebo heslo nesedí.")
    _failures.pop(name, None)
    return user


def open_session(user_id: str) -> str:
    token = secrets.token_urlsafe(32)
    with storage.lock:
        live = {k: v for k, v in storage.read("prihlaseni.json", {}).items() if v["do"] > time.time()}
        storage.write("prihlaseni.json", {**live, _token_id(token): {"id": user_id, "do": time.time() + MONTH}})
    return token


def close_session(token: str) -> None:
    with storage.lock:
        storage.write("prihlaseni.json", {k: v for k, v in storage.read("prihlaseni.json", {}).items() if k != _token_id(token)})


def current(token: str | None) -> dict | None:
    s = storage.read("prihlaseni.json", {}).get(_token_id(token)) if token else None
    if not s or s["do"] < time.time():
        return None
    return next((u for u in storage.read("ucty.json", []) if u["id"] == s["id"]), None)
