"""Všechny testy běží na ukázkových datech a v dočasné složce, i když se pustí jen jeden soubor."""
import os
import tempfile

os.environ["AKCIE_DEMO"] = "1"
os.environ["AKCIE_DATA"] = tempfile.mkdtemp()
