"""Na čem peníze stojí: obory, země a měny. Popisuje, neradí."""
from __future__ import annotations

from jazyk import tx

ROWS = 5
UNKNOWN, FUNDS, REST = "Neznámé", "Široké fondy", "Ostatní"
SECTORS = {
    "Technology": "Technologie", "Financial Services": "Banky a finance", "Healthcare": "Zdravotnictví", "Consumer Cyclical": "Zboží a služby navíc",
    "Consumer Defensive": "Běžná spotřeba", "Industrials": "Průmysl", "Energy": "Ropa a plyn", "Utilities": "Elektřina, plyn a voda",
    "Basic Materials": "Suroviny a chemie", "Communication Services": "Média a komunikace", "Real Estate": "Nemovitosti",
}
COUNTRIES = {
    "United States": "Spojené státy", "Czech Republic": "Česko", "Czechia": "Česko", "Slovakia": "Slovensko", "Germany": "Německo", "Austria": "Rakousko", "Poland": "Polsko",
    "Hungary": "Maďarsko", "United Kingdom": "Británie", "France": "Francie", "Netherlands": "Nizozemsko", "Belgium": "Belgie", "Luxembourg": "Lucembursko",
    "Switzerland": "Švýcarsko", "Italy": "Itálie", "Spain": "Španělsko", "Portugal": "Portugalsko", "Ireland": "Irsko", "Denmark": "Dánsko", "Sweden": "Švédsko",
    "Norway": "Norsko", "Finland": "Finsko", "Greece": "Řecko", "Romania": "Rumunsko", "Turkey": "Turecko", "Israel": "Izrael", "Canada": "Kanada", "Mexico": "Mexiko",
    "Brazil": "Brazílie", "Argentina": "Argentina", "Uruguay": "Uruguay", "Chile": "Chile", "China": "Čína", "Hong Kong": "Hongkong", "Taiwan": "Tchaj-wan", "Japan": "Japonsko",
    "South Korea": "Jižní Korea", "India": "Indie", "Singapore": "Singapur", "Indonesia": "Indonésie", "Australia": "Austrálie", "New Zealand": "Nový Zéland",
    "South Africa": "Jihoafrická republika", "Kazakhstan": "Kazachstán", "Bermuda": "Bermudy", "Cayman Islands": "Kajmanské ostrovy",
}
CURRENCIES = {
    "USD": "Americký dolar", "EUR": "Euro", "CZK": "Česká koruna", "GBP": "Britská libra", "CHF": "Švýcarský frank", "PLN": "Polský zlotý", "HUF": "Maďarský forint",
    "DKK": "Dánská koruna", "SEK": "Švédská koruna", "NOK": "Norská koruna", "CAD": "Kanadský dolar", "AUD": "Australský dolar", "JPY": "Japonský jen", "CNY": "Čínský jüan",
    "HKD": "Hongkongský dolar", "TWD": "Tchajwanský dolar", "KRW": "Jihokorejský won", "INR": "Indická rupie", "BRL": "Brazilský real", "ILS": "Izraelský šekel",
}


def _shown(g: dict) -> dict:
    return {**g, "nazev": tx(g["nazev"]), "druh": {UNKNOWN: "nezname", FUNDS: "fondy", REST: "ostatni"}.get(g["nazev"], "")}


def _rows(shares: dict[str, float], names: dict[str, str], label, funds: float, world: dict[str, float] | None = None) -> list[dict]:
    groups: dict[str, dict] = {}
    add = lambda k: groups.setdefault(k, {"nazev": k, "podil": 0.0, "firmy": [], "svet": (world or {}).get(k)})
    for t, share in sorted(shares.items(), key=lambda x: -x[1]):
        g = add(label(t) or UNKNOWN)
        g["podil"] += share
        g["firmy"].append(names[t])
    if funds and world:  # fond je v oborech rozpuštěný, jinak by srovnání se světem neplatilo
        for k, w in world.items():
            add(k)["podil"] += funds * w
    elif funds:
        add(FUNDS)["podil"] = funds
    rows = sorted(groups.values(), key=lambda g: -g["podil"])
    unknown = [g for g in rows if g["nazev"] == UNKNOWN]
    rows = [g for g in rows if g["nazev"] != UNKNOWN]
    if len(rows) <= ROWS + 1:
        return [_shown(g) for g in rows + unknown]
    rest = rows[ROWS:]
    return [_shown(g) for g in [*rows[:ROWS], {"nazev": REST, "podil": sum(g["podil"] for g in rest), "firmy": [f for g in rest for f in g["firmy"]], "svet": None}, *unknown]]


def build(records: list[dict], funds_share: float, info: dict[str, dict], world: dict[str, float]) -> dict:
    """Podíly jsou ze všech peněz včetně fondů, stejně jako jinde na stránce Moje."""
    own = [r for r in records if r["typ"] == "mam"]
    shares = {r["ticker"]: r["podil"] for r in own if r["podil"]}
    names = {r["ticker"]: r["nazev"] for r in own}
    get = lambda t, k: (info.get(t) or {}).get(k)
    whole = sum(world.values())
    world = {SECTORS[k]: v / whole for k, v in world.items() if k in SECTORS} if whole else {}
    named = lambda table, key: lambda t: table.get(v, v) if (v := get(t, key)) else None
    sectors = _rows(shares, names, named(SECTORS, "sector"), funds_share, world)
    return {"obory": sectors, "zeme": _rows(shares, names, named(COUNTRIES, "country"), funds_share),
            "meny": _rows(shares, names, lambda t: CURRENCIES.get(v.upper(), v) if (v := get(t, "financialCurrency")) else None, funds_share),
            "hlavni": next((g for g in sectors if not g["druh"]), None), "fondy": funds_share, "rozpocteno": bool(funds_share and world),
            "chybi": sorted({names[t] for t in names if t not in shares})}
