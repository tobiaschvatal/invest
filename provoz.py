"""Nastavení pro provoz na internetu: kdo smí dovnitř a kolik toho smí chtít. Na vlastním počítači se nic z toho nepoužije."""
from __future__ import annotations

import os
import threading
import time


def on() -> bool:
    return os.environ.get("KOMPAS_SERVER") == "1"


def owner_code() -> str:
    """Tajný kód, kterým si správce založí první účet a případně obnoví heslo."""
    return os.environ.get("KOMPAS_KOD", "").strip()


def hosts() -> list[str]:
    if not on():
        return ["localhost", "127.0.0.1", "testserver"]
    names = [os.environ.get("RENDER_EXTERNAL_HOSTNAME", ""), *os.environ.get("KOMPAS_ADRESA", "").split(",")]
    return [n.strip() for n in names if n.strip()]


def check() -> None:
    """Radši nenaběhnout, než běžet na internetu nezabezpečeně nebo bez trvalého úložiště."""
    if not on():
        return
    if len(owner_code()) < 20:
        raise SystemExit("Chybí KOMPAS_KOD, tajný kód správce o aspoň 20 znacích.")
    if not hosts():
        raise SystemExit("Chybí KOMPAS_ADRESA, adresa, na které Kompas poběží.")
    if not os.environ.get("DATABASE_URL"):
        raise SystemExit("Chybí DATABASE_URL. Bez databáze by se účty při každém uspání serveru smazaly.")


class Limiter:
    """Nejvýš n požadavků za dobu v sekundách na jeden klíč."""

    def __init__(self):
        self.hits: dict[tuple, list[float]] = {}
        self.guard = threading.Lock()

    def ok(self, key: tuple, n: int, seconds: float) -> bool:
        now = time.time()
        with self.guard:
            if len(self.hits) > 5000:
                self.hits = {k: v for k, v in self.hits.items() if v and now - v[-1] < 3600}
            recent = [t for t in self.hits.get(key, []) if now - t < seconds]
            allowed = len(recent) < n
            self.hits[key] = [*recent, now] if allowed else recent
        return allowed


limiter = Limiter()
