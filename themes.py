"""Sledovaná témata. Vlastní téma přidáš zkopírováním jednoho bloku.

vazba firmy na téma je ruční zařazení: hlavni / vyznamna / vedlejsi
wiki = názvy článků anglické Wikipedie, na kterých se měří zájem
"""

THEMES = {
    "ai_cipy": {
        "zkratka": "AI čipy",
        "nazev": "Čipy pro umělou inteligenci",
        "popis": "Výpočetní čipy, paměti a stroje na jejich výrobu.",
        "wiki": ["Neural processing unit", "High Bandwidth Memory", "Graphics processing unit"],
        "dotaz": "AI chips demand",
        "firmy": [("NVDA", "Nvidia", "hlavni"), ("AMD", "AMD", "vyznamna"), ("AVGO", "Broadcom", "vyznamna"),
                  ("TSM", "TSMC", "hlavni"), ("ASML", "ASML", "hlavni"), ("MU", "Micron", "hlavni")],
    },
    "datacentra": {
        "zkratka": "Datacentra",
        "nazev": "Datová centra a elektřina",
        "popis": "Napájení, chlazení a sítě pro rostoucí spotřebu datových center.",
        "wiki": ["Data center", "Electrical grid", "Data center cooling"],
        "dotaz": "data center power demand",
        "firmy": [("VRT", "Vertiv", "hlavni"), ("ETN", "Eaton", "vyznamna"), ("ANET", "Arista Networks", "hlavni"),
                  ("GEV", "GE Vernova", "vyznamna"), ("EQIX", "Equinix", "hlavni"), ("PWR", "Quanta Services", "vyznamna")],
    },
    "jadro": {
        "zkratka": "Jádro",
        "nazev": "Jaderná energie",
        "popis": "Uran, provoz elektráren a malé modulární reaktory.",
        "wiki": ["Small modular reactor", "Nuclear power", "Uranium mining"],
        "dotaz": "nuclear energy reactor deal",
        "firmy": [("CCJ", "Cameco", "hlavni"), ("CEG", "Constellation Energy", "hlavni"), ("BWXT", "BWX Technologies", "hlavni"),
                  ("VST", "Vistra", "vyznamna"), ("OKLO", "Oklo", "hlavni"), ("CEZ.PR", "ČEZ", "vyznamna")],
    },
    "obrana": {
        "zkratka": "Obrana",
        "nazev": "Obrana a drony",
        "popis": "Zbrojní výroba, protivzdušná obrana a bezpilotní systémy.",
        "wiki": ["Unmanned combat aerial vehicle", "Arms industry", "Counter-drone system"],
        "dotaz": "defense spending contract drones",
        "firmy": [("RHM.DE", "Rheinmetall", "hlavni"), ("LMT", "Lockheed Martin", "hlavni"), ("RTX", "RTX", "vyznamna"),
                  ("NOC", "Northrop Grumman", "hlavni"), ("AVAV", "AeroVironment", "hlavni"), ("SAAB-B.ST", "Saab", "hlavni")],
    },
    "hubnuti": {
        "zkratka": "Hubnutí",
        "nazev": "Léky na hubnutí",
        "popis": "Léky GLP-1 proti obezitě a cukrovce.",
        "wiki": ["GLP-1 receptor agonist", "Semaglutide", "Tirzepatide"],
        "dotaz": "GLP-1 obesity drug",
        "firmy": [("LLY", "Eli Lilly", "hlavni"), ("NVO", "Novo Nordisk", "hlavni"), ("AMGN", "Amgen", "vedlejsi"),
                  ("VKTX", "Viking Therapeutics", "hlavni"), ("PFE", "Pfizer", "vedlejsi")],
    },
    "robotika": {
        "zkratka": "Roboti",
        "nazev": "Roboti a automatizace",
        "popis": "Průmysloví, chirurgičtí a humanoidní roboti.",
        "wiki": ["Humanoid robot", "Industrial robot", "Robotics"],
        "dotaz": "humanoid robots industrial automation",
        "firmy": [("ISRG", "Intuitive Surgical", "hlavni"), ("ROK", "Rockwell Automation", "hlavni"), ("TSLA", "Tesla", "vedlejsi"),
                  ("ABBN.SW", "ABB", "vyznamna"), ("SYM", "Symbotic", "hlavni"), ("TER", "Teradyne", "vedlejsi")],
    },
    "kyber": {
        "zkratka": "Kyberbezpečnost",
        "nazev": "Kybernetická bezpečnost",
        "popis": "Ochrana firem a států před útoky.",
        "wiki": ["Ransomware", "Computer security", "Zero trust architecture"],
        "dotaz": "cybersecurity attack spending",
        "firmy": [("CRWD", "CrowdStrike", "hlavni"), ("PANW", "Palo Alto Networks", "hlavni"), ("FTNT", "Fortinet", "hlavni"),
                  ("ZS", "Zscaler", "hlavni"), ("NET", "Cloudflare", "vyznamna")],
    },
    "kvanta": {
        "zkratka": "Kvanta",
        "nazev": "Kvantové počítače",
        "popis": "Raný obor s velkými sliby a zatím malými tržbami.",
        "wiki": ["Quantum computing", "Quantum supremacy", "Superconducting quantum computing"],
        "dotaz": "quantum computing breakthrough",
        "firmy": [("IONQ", "IonQ", "hlavni"), ("RGTI", "Rigetti", "hlavni"), ("QBTS", "D-Wave Quantum", "hlavni"),
                  ("IBM", "IBM", "vedlejsi"), ("GOOGL", "Alphabet", "vedlejsi")],
    },
    "vesmir": {
        "zkratka": "Vesmír",
        "nazev": "Vesmír a satelity",
        "popis": "Rakety, satelitní internet a snímkování Země.",
        "wiki": ["Satellite internet constellation", "Reusable launch vehicle", "Private spaceflight"],
        "dotaz": "space satellite launch contract",
        "firmy": [("RKLB", "Rocket Lab", "hlavni"), ("ASTS", "AST SpaceMobile", "hlavni"), ("PL", "Planet Labs", "hlavni"),
                  ("IRDM", "Iridium", "hlavni"), ("AIR.PA", "Airbus", "vedlejsi")],
    },
    "baterie": {
        "zkratka": "Baterie",
        "nazev": "Baterie a ukládání energie",
        "popis": "Lithium, bateriová úložiště a jejich řízení.",
        "wiki": ["Battery energy storage system", "Solid-state battery", "Lithium-ion battery"],
        "dotaz": "battery energy storage",
        "firmy": [("ALB", "Albemarle", "hlavni"), ("FLNC", "Fluence Energy", "hlavni"), ("ENPH", "Enphase", "vyznamna"),
                  ("TSLA", "Tesla", "vyznamna"), ("QS", "QuantumScape", "hlavni")],
    },
}

BENCHMARK = "ACWI"  # fond kopírující akcie z celého světa


def all_tickers() -> list[str]:
    return sorted({t for th in THEMES.values() for t, _, _ in th["firmy"]})


def themes_of(ticker: str) -> list[str]:
    return [k for k, th in THEMES.items() if any(t == ticker for t, _, _ in th["firmy"])]


def firm_name(ticker: str) -> str:
    return next((n for th in THEMES.values() for t, n, _ in th["firmy"] if t == ticker), ticker)


def link_of(ticker: str, theme: str | None) -> str | None:
    if theme not in THEMES:
        return None
    return next((v for t, _, v in THEMES[theme]["firmy"] if t == ticker), None)
