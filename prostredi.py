"""Načte adresu databáze a další nastavení z .env, nebo z .env.local, který zapisuje `neon deploy`.

Volá se jen při skutečném spuštění, ne při importu, aby testy nikdy nesáhly na ostrou databázi.
Proměnné nastavené v systému nebo na Renderu mají přednost.
"""
from __future__ import annotations

import os
import re
from pathlib import Path


def load(folder: Path = Path(__file__).parent) -> None:
    path = next((p for n in (".env", ".env.local") if (p := folder / n).is_file()), None)
    if not path or os.environ.get("NAYSAY_BEZ_ENV") == "1":
        return
    for line in path.read_text("utf-8").splitlines():
        if m := re.fullmatch(r"\s*(?:export\s+)?([A-Za-z_]\w*)\s*=\s*(\"[^\"]*\"|'[^']*'|[^#]*?)\s*(?:#.*)?", line):
            value = m[2][1:-1] if m[2][:1] in ("'", '"') else m[2]
            os.environ.setdefault(m[1], value)
