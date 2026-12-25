"""Účty. Heslo se ukládá jen jako otisk (scrypt), přihlášení, pozvánky a obnovy jen jako otisk náhodného kódu."""
from __future__ import annotations

from jazyk import tx
import hashlib
import hmac
import secrets
import threading
import time
import uuid

import provoz
import storage

DAY = 86400
MONTH = 30 * DAY
INVITE_DAYS, RESET_DAYS = 14, 2
keys: dict[str, str] = {}  # API klíče uživatelů, jen v paměti
t212: dict[str, tuple[str, str]] = {}  # totéž pro Trading 212
_failures: dict[tuple, list[float]] = {}
_slow = threading.Semaphore(2)  # jeden otisk zabere 32 MB, víc naráz by malý server neunesl


class AccountError(Exception):
    pass


def _hash(password: str, salt: str) -> str:
    with _slow:
        return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**15, r=8, p=1, maxmem=2**26).hex()


def _token_id(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _new_password(password: str) -> dict:
    if len(password) < 8:
        raise AccountError(tx("Heslo musí mít aspoň 8 znaků."))
    salt = secrets.token_hex(16)
    return {"sul": salt, "heslo": _hash(password, salt)}


def _matches(user: dict | None, password: str) -> bool:
    # I pro neznámé jméno se počítá otisk, aby rychlost odpovědi neprozradila, kdo tu účet má.
    return hmac.compare_digest(_hash(password, user["sul"] if user else "00" * 16), user["heslo"] if user else "")


def _is_owner_code(code: str) -> bool:
    return bool(provoz.on() and provoz.owner_code()) and hmac.compare_digest(code.strip().encode(), provoz.owner_code().encode())


def everyone() -> list[dict]:
    return storage.read("ucty.json", [])


def _live(name: str) -> dict:
    return {k: v for k, v in storage.read(name, {}).items() if v["do"] > time.time()}


def register(name: str, password: str, code: str = "") -> dict:
    name, code = " ".join(name.split()), code.strip()
    if not 2 <= len(name) <= 40:
        raise AccountError(tx("Jméno musí mít 2 až 40 znaků."))
    if provoz.on() and not (_is_owner_code(code) or _token_id(code) in _live("pozvanky.json")):
        raise AccountError(tx("Tahle pozvánka neplatí. Řekni si o novou."))
    user = {"id": uuid.uuid4().hex, "jmeno": name, "od": time.time(), **_new_password(password)}
    with storage.lock:
        users = everyone()
        if any(u["jmeno"].casefold() == name.casefold() for u in users):
            raise AccountError(tx("Toto jméno už tu někdo má."))
        changes = {}
        if provoz.on():
            invites = _live("pozvanky.json")
            if _is_owner_code(code):
                if any(u.get("spravce") for u in users):
                    raise AccountError(tx("Správce už účet má. Ostatní potřebují pozvánku."))
                user["spravce"] = True
            elif invites.pop(_token_id(code), None):
                changes["pozvanky.json"] = invites
            else:  # mezitím ji použil někdo jiný
                raise AccountError(tx("Tahle pozvánka neplatí. Řekni si o novou."))
        storage.write_all({**changes, "ucty.json": [*users, user]})
        if not users and not provoz.on():
            storage.adopt_old(user["id"])
    return user


def login(name: str, password: str, ip: str = "") -> dict:
    name = " ".join(name.split()).casefold()
    now = time.time()
    if len(_failures) > 5000:
        _failures.clear()
    # Z jedné adresy deset pokusů, ze všech dohromady padesát. Cizí člověk tak majitele účtu snadno nezamkne.
    counted = [((name, ip), 10), ((name, None), 50)]
    for key, most in counted:
        _failures[key] = [t for t in _failures.get(key, []) if now - t < 900]
        if len(_failures[key]) >= most:
            raise AccountError(tx("Příliš mnoho pokusů. Zkus to za čtvrt hodiny."))
    user = next((u for u in everyone() if u["jmeno"].casefold() == name), None)
    if not _matches(user, password):
        for key, _ in counted:
            _failures.setdefault(key, []).append(now)
        raise AccountError(tx("Jméno nebo heslo nesedí."))
    for key, _ in counted:
        _failures.pop(key, None)
    return user


def confirm(user: dict, password: str) -> None:
    """Znovu ověří heslo před nevratnou nebo citlivou akcí."""
    login(user["jmeno"], password, "potvrzeni")


def open_session(user_id: str) -> str:
    token = secrets.token_urlsafe(32)
    with storage.lock:
        storage.write("prihlaseni.json", {**_live("prihlaseni.json"), _token_id(token): {"id": user_id, "do": time.time() + MONTH}})
    return token


def close_session(token: str) -> None:
    with storage.lock:
        storage.write("prihlaseni.json", {k: v for k, v in _live("prihlaseni.json").items() if k != _token_id(token)})


def current(token: str | None) -> dict | None:
    s = storage.read("prihlaseni.json", {}).get(_token_id(token)) if token else None
    if not s or s["do"] < time.time():
        return None
    return next((u for u in everyone() if u["id"] == s["id"]), None)


def set_password(user_id: str, password: str) -> None:
    """Nové heslo odhlásí všechna zařízení a zruší rozeslané odkazy na obnovu."""
    new = _new_password(password)
    with storage.lock:
        storage.write_all({"ucty.json": [{**u, **new} if u["id"] == user_id else u for u in everyone()],
                           "prihlaseni.json": {k: v for k, v in _live("prihlaseni.json").items() if v["id"] != user_id},
                           "obnovy.json": {k: v for k, v in _live("obnovy.json").items() if v["id"] != user_id}})


def reset(code: str, password: str) -> dict:
    """Nové heslo přes jednorázový odkaz od správce. Správce sám použije svůj tajný kód."""
    found = _live("obnovy.json").get(_token_id(code.strip()))
    user = next((u for u in everyone() if (u.get("spravce") if _is_owner_code(code) else found and u["id"] == found["id"])), None)
    if not user:
        raise AccountError(tx("Tenhle odkaz neplatí nebo už byl použitý. Řekni si o nový."))
    set_password(user["id"], password)
    for key in [k for k in _failures if k[0] == user["jmeno"].casefold()]:
        _failures.pop(key, None)
    return user


def remove(user_id: str) -> None:
    """Smaže účet i všechno, co k němu patří."""
    with storage.lock:
        without = lambda name: {k: v for k, v in _live(name).items() if v.get("id") != user_id}
        storage.write_all({"ucty.json": [u for u in everyone() if u["id"] != user_id], "prihlaseni.json": without("prihlaseni.json"), "obnovy.json": without("obnovy.json")})
        storage.remove_user(user_id)
    keys.pop(user_id, None)
    t212.pop(user_id, None)


def invite(note: str) -> str:
    token = secrets.token_urlsafe(24)
    with storage.lock:
        storage.write("pozvanky.json", {**_live("pozvanky.json"), _token_id(token): {"pro": " ".join(note.split())[:60], "do": time.time() + INVITE_DAYS * DAY}})
    return token


def invites() -> list[dict]:
    return [{"id": k, **v} for k, v in _live("pozvanky.json").items()]


def cancel_invite(invite_id: str) -> None:
    with storage.lock:
        storage.write("pozvanky.json", {k: v for k, v in _live("pozvanky.json").items() if k != invite_id})


def reset_link(user_id: str) -> str:
    token = secrets.token_urlsafe(24)
    with storage.lock:
        others = {k: v for k, v in _live("obnovy.json").items() if v["id"] != user_id}
        storage.write("obnovy.json", {**others, _token_id(token): {"id": user_id, "do": time.time() + RESET_DAYS * DAY}})
    return token
