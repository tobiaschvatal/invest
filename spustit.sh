#!/bin/sh
# macOS a Linux: poprvé nainstaluje potřebné knihovny, pak otevře Naysay v prohlížeči.
cd "$(dirname "$0")" || exit 1
[ -d .venv ] || python3 -m venv .venv || exit 1
.venv/bin/pip install -q -r requirements.txt && exec .venv/bin/python server.py
