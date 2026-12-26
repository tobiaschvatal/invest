"""Všechny testy běží na ukázkových datech a v dočasné složce, i když se pustí jen jeden soubor."""
import os
import tempfile

os.environ["AKCIE_DEMO"] = "1"
os.environ["AKCIE_DATA"] = tempfile.mkdtemp()
os.environ["NAYSAY_BEZ_ENV"] = "1"  # testy nesmí sáhnout na ostrou databázi z .env.local
os.environ.pop("DATABASE_URL", None)
