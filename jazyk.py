"""Jazyk a měna návštěvníka. Platí po dobu jednoho požadavku.

Věty jsou v kódu česky. Každý další jazyk je jeden soubor ve web/jazyky a aplikace si ho najde sama:
    python jazyk.py novy fr Français   založí soubor se všemi větami k překladu
    python jazyk.py                    vypíše, co v kterém jazyce chybí
Co není přeložené, ukáže se anglicky.
"""
from __future__ import annotations

import json
import re
import sys
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

FOLDER = Path(__file__).parent / "web" / "jazyky"
FILES = {p.stem: json.loads(p.read_text("utf-8")) for p in sorted(FOLDER.glob("*.json"))}
CURRENCIES = ("CZK", "EUR", "USD", "GBP", "PLN", "CHF", "CAD", "AUD")
_lang: ContextVar[str] = ContextVar("jazyk", default="cs")
_base: ContextVar[str] = ContextVar("mena", default="CZK")


def lang() -> str:
    return _lang.get()


def about(key: str):
    """Vlastnost jazyka návštěvníka, třeba zápis data nebo která vydání zpráv číst."""
    return FILES[lang()]["jazyk"][key]


def listing() -> list[dict]:
    return [{"kod": k, **{x: f["jazyk"][x] for x in ("nazev", "prohlizec")}} for k, f in FILES.items()]


def base() -> str:
    """Měna, ve které člověk vidí všechny částky i výnosy."""
    return _base.get()


def choose(new_lang: str | None, new_base: str | None) -> None:
    _lang.set(new_lang if new_lang in FILES else "cs")
    _base.set(new_base if new_base in CURRENCIES else "CZK")


@contextmanager
def using(currency: str):
    token = _base.set(currency)
    try:
        yield
    finally:
        _base.reset(token)


def tx(text: str | None, *values) -> str | None:
    """Věta v jazyce návštěvníka. Proměnné části se dosazují až po překladu, aby mohly mít jiné pořadí."""
    if text and lang() != "cs":
        text = FILES[lang()]["server"].get(text) or FILES["en"]["server"].get(text) or text
    return text.format(*values) if values else text


def date_text(d) -> str:
    return about("datum").format(den=d.day, mesic=about("mesice")[d.month - 1], rok=d.year)


def slots(text: str) -> list[str]:
    return sorted(re.findall(r"\{\d[^}]*\}", text))


def problems(code: str) -> list[str]:
    """Co v jazyce nesedí proti angličtině: chybějící, přebývající a rozbité věty."""
    mine, out = FILES[code], [f"chybí vlastnost {k}" for k in FILES["en"]["jazyk"] if k not in FILES[code]["jazyk"]]
    for part in ("stranka", "server"):
        for k in FILES["en"][part]:
            if not mine[part].get(k):
                out.append(f"chybí: {k}")
            elif [k[:1] == c for c in ",."] != [mine[part][k][:1] == c for c in ",."]:
                out.append(f"jiný začátek (čárka nebo tečka): {k!r}")
            elif slots(k) != slots(mine[part][k]):
                out.append(f"nesedí proměnné části: {k}")
        out += [f"navíc: {k}" for k in mine[part] if k not in FILES["en"][part]]
    return out


def main(args: list[str]) -> None:
    if args[:1] == ["novy"] and len(args) == 3 and re.fullmatch("[a-z]{2}", args[1]):
        path = FOLDER / f"{args[1]}.json"
        if path.exists():
            raise SystemExit(f"{path} už existuje.")
        en = FILES["en"]
        new = {"jazyk": {**en["jazyk"], "nazev": args[2], "locale": args[1], "prohlizec": [args[1]]}, **{p: dict.fromkeys(en[p], "") for p in ("stranka", "server")}}
        path.write_text(json.dumps(new, ensure_ascii=False, indent=2) + "\n", "utf-8")
        print(f"Založeno: {path}. Uprav oddíl „jazyk“ a doplň překlady, prázdné se zatím ukážou anglicky.")
    elif args:
        raise SystemExit("Použití: python jazyk.py [novy KÓD NÁZEV], třeba python jazyk.py novy fr Français")
    else:
        wrong = False
        for code in FILES:
            bad = [] if code == "cs" else problems(code)
            wrong = wrong or bool(bad)
            print(f"{code}: {'v pořádku' if not bad else len(bad)}", *bad[:20], sep="\n  ")
        raise SystemExit(1 if wrong else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
