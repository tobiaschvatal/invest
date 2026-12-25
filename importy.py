"""Načtení nákupů z brokera. XTB jen ze souboru (rozhraní pro cizí aplikace zrušilo v březnu 2025), Trading 212 ze souboru i napřímo."""
from __future__ import annotations

from jazyk import tx
import csv
import hashlib
import io
import re
import time
import uuid
import zipfile
from datetime import date, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import pandas as pd
import requests

import portfolio
import scoring as sc

MAX_FILE, MAX_UNPACKED, MAX_ROWS = 15_000_000, 150_000_000, 100_000
XTB, T212 = "XTB", "Trading 212"
LONG = list(sc.HORIZONS)[-1]
# Koncovka trhu u XTB a na Yahoo.
XTB_MARKETS = {"US": "", "CZ": ".PR", "UK": ".L", "DE": ".DE", "PL": ".WA", "FR": ".PA", "NL": ".AS", "ES": ".MC", "IT": ".MI", "CH": ".SW", "PT": ".LS", "BE": ".BR",
               "SE": ".ST", "DK": ".CO", "NO": ".OL", "FI": ".HE", "AT": ".VI"}
RENAMED = {"CZG.CZ": "COLT.PR", "AMZN.DE": "AMZ.DE", "TSLA.DE": "TL0.DE", "FB.US": "META"}
T212_MARKETS = {"GBX": [".L"], "GBP": [".L"], "CHF": [".SW"], "EUR": [".DE", ".PA", ".AS", ".MC", ".MI", ".BR", ".LS", ".VI", ".HE"], "SEK": [".ST"], "DKK": [".CO"], "NOK": [".OL"],
                "PLN": [".WA"], "CAD": [".TO"], "CZK": [".PR"]}
TRADE = re.compile(r"\b(OPEN|CLOSE) BUY (?:\S+ )?(\d+(?:[.,]\d+)?)(?:/\d+(?:[.,]\d+)?)? @ (\d+(?:[.,]\d+)?)", re.I)


class ImportFailed(Exception):
    """Text se ukazuje přímo člověku."""


class NeedCurrency(Exception):
    """Ze souboru nejde poznat měna účtu."""


# --- čtení souborů -----------------------------------------------------------

def number(v) -> float | None:
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v) if v == v else None
    t = re.sub(r"[\s\u00a0\u202f]", "", str(v))
    if "," in t and "." in t:  # poslední oddělovač je desetinný
        t = t.replace(",", "") if t.rfind(".") > t.rfind(",") else t.replace(".", "").replace(",", ".")
    try:
        return float(t.replace(",", "."))
    except ValueError:
        return None


def moment(v) -> datetime | None:
    if isinstance(v, datetime):
        return v.replace(tzinfo=None)
    if isinstance(v, (int, float)) and 20000 < v < 80000:  # den podle Excelu
        return datetime(1899, 12, 30) + timedelta(days=float(v))
    t = str(v or "").strip()
    try:
        return datetime.fromisoformat(t).replace(tzinfo=None)
    except ValueError:
        pass
    for f in ("%d.%m.%Y %H:%M:%S", "%d.%m.%Y %H:%M", "%d.%m.%Y", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(t, f)
        except ValueError:
            continue
    return None


def _norm(v) -> str:
    return re.sub(r"\s+", " ", str(v if v is not None else "")).strip().lower()


def _excel(raw: bytes) -> list[list[list]]:
    import openpyxl

    try:
        book = openpyxl.load_workbook(io.BytesIO(raw), data_only=True)
        return [[list(r) for r in s.iter_rows(values_only=True, max_row=min(s.max_row, MAX_ROWS))] for s in book.worksheets]
    except Exception as e:  # knihovna vyhazuje podle druhu poškození různé typy
        raise ImportFailed(tx("Excel se nepodařilo otevřít. Stáhni ho od brokera znovu a nahraj bez úprav.")) from e


def _text(raw: bytes) -> list[list]:
    for enc in ("utf-16",) if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1250"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ImportFailed(tx("Tenhle soubor neumím přečíst. Nahraj výpis od brokera ve formátu Excel nebo CSV."))
    top = text[:4000]
    sep = max(";,\t", key=top.count)
    try:
        return [r for r, _ in zip(csv.reader(io.StringIO(text), delimiter=sep), range(MAX_ROWS))]
    except csv.Error as e:
        raise ImportFailed(tx("Soubor je poškozený. Stáhni ho od brokera znovu a nahraj bez úprav.")) from e


def tables(raw: bytes, name: str = "") -> list[tuple[str, list[list]]]:
    """Všechny tabulky v souboru. XTB dává nový výpis zabalený v ZIPu."""
    if len(raw) > MAX_FILE:
        raise ImportFailed(tx("Soubor je moc velký. Výpis od brokera mívá nejvýš pár megabajtů."))
    if raw[:5] == b"%PDF-":
        raise ImportFailed(tx("PDF číst neumím. Stáhni u brokera výpis ve formátu Excel nebo CSV."))
    if raw[:4] != b"PK\x03\x04":
        return [(name, _text(raw))]
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if sum(i.file_size for i in z.infolist()) > MAX_UNPACKED:
                raise ImportFailed(tx("Soubor je po rozbalení moc velký."))
            if "[Content_Types].xml" in z.namelist():
                return [(name, t) for t in _excel(raw)]
            out = []
            for i in z.infolist():
                if i.filename.lower().endswith((".xlsx", ".csv")) and not i.filename.startswith("__MACOSX"):
                    inner = z.read(i)
                    short = i.filename.rsplit("/", 1)[-1]
                    out += [(short, t) for t in _excel(inner)] if inner[:4] == b"PK\x03\x04" else [(short, _text(inner))]
            return out
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError) as e:
        raise ImportFailed(tx("Soubor je poškozený nebo zaheslovaný. Stáhni ho od brokera znovu.")) from e


def _header(rows: list[list], need: set[str], any_of: set[str]) -> tuple[int, dict[str, int]] | None:
    for i, r in enumerate(rows[:60]):
        names: dict[str, int] = {}
        for k, c in enumerate(r):
            names.setdefault(_norm(c), k)
        if need <= names.keys() and any_of & names.keys():
            return i, names
    return None


def _op(broker, key, when, symbol, kind, units, amount, currency, isin=None, name=None, source="soubor", trade_currency=None) -> dict:
    return {"id": f"{broker}:{key}", "broker": broker, "cas": when.isoformat(timespec="seconds"), "symbol": symbol, "isin": isin or None, "nazev": name or None, "druh": kind, "kusy": units,
            "castka": abs(amount), "mena": currency, "mena_ceny": trade_currency, "cesta": source}


def _xtb(fname: str, rows: list[list], at: int, col: dict[str, int], currency: str | None) -> tuple[list[dict], int]:
    cell = lambda r, *n: next((r[col[x]] for x in n if x in col and col[x] < len(r)), None)
    found, skipped = [], 0
    for r in rows[at + 1:]:
        kind, comment, symbol = _norm(cell(r, "type")), str(cell(r, "comment") or ""), str(cell(r, "symbol", "ticker") or "").strip().upper()
        m = TRADE.search(comment)
        cfd = kind.startswith(("close trade", "profit", "swap", "rollover", "commission"))
        if not m or cfd or not re.fullmatch(r"[A-Z0-9][A-Z0-9.\-]*\.[A-Z]{2}", symbol):
            skipped += kind.startswith(("close trade", "spin", "stock split")) or bool(m)
            continue
        when, amount, units, price = moment(cell(r, "time")), number(cell(r, "amount")), number(m[2]), number(m[3])
        if not when or not amount or not units:
            skipped += 1
            continue
        found.append((cell(r, "id"), when, symbol, "nakup" if m[1].upper() == "OPEN" else "prodej", units, amount, price, cell(r, "instrument")))
    if not found:
        return [], skipped
    if not currency:
        head = _header(rows[:at], {"currency"}, {"currency"})
        below = rows[head[0] + 1][head[1]["currency"]] if head and head[0] + 1 < at else None
        currency = str(below) if below and re.fullmatch(r"[A-Z]{3}", str(below)) else None
    if not currency and (m := re.match(r"([A-Z]{3})_", fname)):
        currency = m[1]
    if not currency:
        # Když částka přesně sedí na kusy × cenu, je účet ve stejné měně jako burza.
        same = {portfolio.SUFFIX.get(XTB_MARKETS[s[-2:]].lstrip("."), "USD") for _, _, s, _, u, a, p, _ in found
                if s[-2:] in XTB_MARKETS and not s.endswith(".UK") and abs(abs(a) - u * p) <= max(0.02, 0.001 * abs(a))}
        currency = same.pop() if len(same) == 1 else None
    if not currency:
        raise NeedCurrency
    return [_op(XTB, i if i else _hash(w, s, k, u, a), w, s, k, u, a, currency, name=n) for i, w, s, k, u, a, _, n in found], skipped


def _hash(*parts) -> str:
    return hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:20]


def _t212(rows: list[list], at: int, col: dict[str, int]) -> tuple[list[dict], int]:
    cell = lambda r, n: r[col[n]] if n in col and col[n] < len(r) else None
    total = next((c for c in col if re.fullmatch(r"total( \([a-z]{3}\))?", c)), None)
    if total is None:
        raise ImportFailed(tx("Ve výpisu chybí sloupec Total s celkovou částkou. Stáhni ho z Trading 212 znovu a nahraj bez úprav."))
    out, skipped, seen = [], 0, {}
    for r in rows[at + 1:]:
        action = _norm(cell(r, "action"))
        if not re.fullmatch(r"(market|limit|stop|stop limit) (buy|sell)", action):
            skipped += action.startswith("stock")
            continue
        when, units, amount = moment(cell(r, "time")), number(cell(r, "no. of shares")), number(cell(r, total))
        currency = total[7:10].upper() if "(" in total else str(cell(r, "currency (total)") or "").upper()
        if not when or not units or not amount or not currency:
            skipped += 1
            continue
        key = str(cell(r, "id") or "").strip()
        if not key:  # starší výpisy ID nemají; dva stejné řádky rozliší pořadí
            base = _hash(when, cell(r, "isin"), action, units, amount)
            seen[base] = seen.get(base, 0) + 1
            key = f"{base}-{seen[base]}"
        out.append(_op(T212, key, when, str(cell(r, "ticker") or "").strip().upper(), "nakup" if action.endswith("buy") else "prodej", units, amount, currency,
                       str(cell(r, "isin") or "").strip(), str(cell(r, "name") or "").strip(), trade_currency=str(cell(r, "currency (price / share)") or "").upper() or None))
    return out, skipped


def read(raw: bytes, name: str = "", currency: str | None = None) -> tuple[str, list[dict], int]:
    """Vrátí brokera, nákupy a prodeje a počet řádků, kterým nerozumím."""
    found, skipped, broker, other = [], 0, None, False
    for fname, rows in tables(raw, name.replace("\\", "/").rsplit("/", 1)[-1]):
        if h := _header(rows, {"type", "time", "comment", "amount"}, {"symbol", "ticker"}):
            got, s = _xtb(fname, rows, *h, currency)
            broker = XTB
        elif h := _header(rows, {"action", "time", "no. of shares"}, {"ticker", "isin"}):
            got, s = _t212(rows, *h)
            broker = T212
        else:
            other = other or bool(_header(rows, {"type", "volume"}, {"symbol", "ticker"}))
            continue
        found, skipped = found + got, skipped + s
    if not broker:
        raise ImportFailed(tx("Ve výpisu chybí hotovostní operace (Cash Operations). V XTB otevři Historii účtu, záložku Peněžní operace, a vyexportuj ji.") if other else
                           tx("V souboru jsem nenašel výpis z XTB ani z Trading 212. Nahraj ho tak, jak ho broker stáhl, bez úprav."))
    if not found:
        raise ImportFailed(tx("Ve výpisu není žádný nákup ani prodej akcií. Zkontroluj, že je v něm celé období."))
    return broker, found, skipped


# --- Trading 212 napřímo -------------------------------------------------------

def trading212(key: str, secret: str, get=None, sleep=time.sleep, patience: float = 420) -> tuple[list[dict], int]:
    """Jen čte historii pokynů. Limit je šest dotazů za minutu po padesáti pokynech."""
    get = get or requests.get
    out, skipped, params, seen, waited = [], 0, {"limit": 50}, set(), 0.0
    while True:
        try:
            r = get("https://live.trading212.com/api/v0/equity/history/orders", params=params, auth=(key, secret), timeout=30, allow_redirects=False)
        except requests.RequestException as e:
            raise ImportFailed(tx("Trading 212 neodpovídá. Zkontroluj připojení a zkus to za chvíli.")) from e
        if r.status_code == 429:
            reset = r.headers.get("x-ratelimit-reset", "")
            pause = min(65.0, max(2.0, float(reset) - time.time() + 1)) if reset.isdigit() else 15.0
            waited += pause
            if waited > patience:
                raise ImportFailed(tx("Trading 212 mě brzdí a historie je dlouhá. Nahraj ji radši jako soubor CSV."))
            sleep(pause)
            continue
        if r.status_code == 401:
            raise ImportFailed(tx("Trading 212 klíč nepřijal. Zkontroluj, že jsi vložil klíč i tajnou část a že jsou z ostrého účtu, ne z cvičného."))
        if r.status_code == 403:
            raise ImportFailed(tx("Klíči chybí oprávnění ke čtení historie. V Trading 212 vytvoř nový a zaškrtni History a History – Orders."))
        if r.status_code != 200:
            raise ImportFailed(tx("Trading 212 vrátil chybu {0}. Zkus to později.", r.status_code))
        try:
            page = r.json()
            for item in page.get("items") or []:
                op = _t212_item(item)
                if op:
                    out.append(op)
                else:
                    skipped += (item.get("fill") or {}).get("type") not in (None, "TRADE", "STOCK_SPLIT")
            # Z odkazu na další stránku beru jen značku, adresu nikdy, aby klíč nemohl odejít jinam.
            cursor = (parse_qs(urlsplit(page.get("nextPagePath") or "").query).get("cursor") or [None])[0]
        except (ValueError, AttributeError, KeyError, TypeError) as e:
            raise ImportFailed(tx("Trading 212 poslal odpověď, které nerozumím. Nahraj historii jako soubor CSV.")) from e
        if not cursor or cursor in seen:
            return out, skipped
        seen.add(cursor)
        params = {"limit": 50, "cursor": cursor}


def _t212_item(item: dict) -> dict | None:
    order, fill = item.get("order") or {}, item.get("fill") or {}
    inst, wallet = order.get("instrument") or {}, fill.get("walletImpact") or {}
    when, units, amount = moment(fill.get("filledAt")), number(fill.get("quantity")), number(wallet.get("netValue"))
    if fill.get("type") != "TRADE" or not when or not units or not amount or not wallet.get("currency"):
        return None
    side = order.get("side") or ("SELL" if units < 0 else "BUY")
    symbol = re.sub(r"(_[A-Z]{2})?_EQ$", "", order.get("ticker") or inst.get("ticker") or "")
    symbol = re.sub(r"[a-z]\d*$", "", symbol).upper()  # malé písmeno na konci značí burzu
    return _op(T212, fill.get("id") or order["id"], when, symbol, "nakup" if side == "BUY" else "prodej", abs(units), amount, wallet["currency"], inst.get("isin"), inst.get("name"),
               "primo", inst.get("currency"))


# --- skládání dohromady ----------------------------------------------------------

def group(op: dict) -> str:
    return f"{op['broker']}:{op['isin'] or op['symbol']}"


def merge(old: list[dict], new: list[dict]) -> list[dict]:
    """Opakované nahrání nic nezdvojí. Soubor a přímé napojení Trading 212 mají různá ID, proto se páruje i podle obsahu."""
    ids = {o["id"] for o in old}
    free = list(old)
    out = list(old)
    for n in new:
        if n["id"] in ids:
            continue
        t = datetime.fromisoformat(n["cas"])
        twin = next((o for o in free if o["cesta"] != n["cesta"] and group(o) == group(n) and o["druh"] == n["druh"] and abs(o["kusy"] - n["kusy"]) < 1e-6
                     and abs(o["castka"] - n["castka"]) < 0.02 and abs(datetime.fromisoformat(o["cas"]) - t) <= timedelta(hours=14)), None)
        if twin:
            free.remove(twin)
            continue
        ids.add(n["id"])
        out.append(n)
    return sorted(out, key=lambda o: o["cas"])


def candidates(op: dict, search) -> list[str]:
    if op["broker"] == XTB:
        base, market = op["symbol"].rsplit(".", 1)
        base = base.replace(".", "-")
        return [RENAMED[op["symbol"]]] if op["symbol"] in RENAMED else [base + XTB_MARKETS[market]] if market in XTB_MARKETS else []
    base, cur = op["symbol"].replace(".", "-").replace("/", "-"), op.get("mena_ceny")
    direct = [base] if cur in ("USD", None) and base else []
    return [*dict.fromkeys(direct + (search(op["isin"]) if op["isin"] else []) + ([base + s for s in T212_MARKETS.get(cur, [])] if base else []))][:12]


def adjusted(ops: list[dict], splits: pd.Series) -> list[dict]:
    """Kusy před rozdělením akcií přepočte na dnešní, jinak by prodej neseděl na nákup."""
    out = []
    for o in ops:
        k = 1.0
        for d, ratio in splits.items():
            if o["cas"][:10] < f"{d:%Y-%m-%d}":
                k *= float(ratio)
        out.append({**o, "kusy": o["kusy"] * k})
    return out


def lots(ops: list[dict]) -> tuple[list[dict], bool]:
    """Prodej ubírá z nejstarších nákupů. Druhá hodnota říká, že k prodeji chybí nákup."""
    held, done, missing = [], [], False
    for o in sorted(ops, key=lambda o: (o["cas"], o["druh"])):
        if o["druh"] == "nakup":
            held.append({"nakup": o["id"], "datum": o["cas"][:10], "kusy": o["kusy"], "zbyva": o["kusy"], "kc": o["kc"]})
            continue
        left = o["kusy"]
        for b in held:
            take = min(left, b["zbyva"])
            if take <= b["kusy"] * 1e-4:
                continue
            done.append({"nakup": b["nakup"], "prodej": o["id"], "datum": b["datum"], "prodano": o["cas"][:10], "kusy": take, "castka": b["kc"] * take / b["kusy"]})
            b["zbyva"] -= take
            left -= take
        missing = missing or left > o["kusy"] * 1e-3
    now = [{"nakup": b["nakup"], "prodej": None, "datum": b["datum"], "prodano": None, "kusy": b["zbyva"], "castka": b["kc"] * b["zbyva"] / b["kusy"]}
           for b in held if b["zbyva"] > b["kusy"] * 1e-3]
    return now + done, missing


def price_fits(ops: list[dict], own: pd.Series) -> bool | None:
    """Pojistka proti záměně firem: zaplacená cena za kus musí zhruba sedět s cenou na burze. Starší ceny jsou nižší o dividendy."""
    ratios = []
    for o in ops:
        s = own.loc[: pd.Timestamp(o["cas"][:10])]
        if len(s) and s.iloc[-1] > 0 and o["kc"]:
            ratios.append(s.iloc[-1] / (o["kc"] / o["kusy"]))
    return 0.5 < float(pd.Series(ratios).median()) < 1.3 if ratios else None


def plan(ops: list[dict], chosen: dict[str, str], feed, check: bool = True) -> list[dict]:
    """Ke každé firmě z výpisu najde titul na burze a rozdělí nákupy na držené a prodané."""
    if not ops:
        return []
    start = (date.fromisoformat(min(o["cas"] for o in ops)[:10]) - timedelta(days=12)).isoformat()
    groups: dict[str, list[dict]] = {}
    for o in ops:
        groups.setdefault(group(o), []).append(o)
    options = {g: [chosen[g]] if g in chosen else candidates(x[-1], feed.by_isin) for g, x in groups.items()}
    # Nejdřív jen první možnost, další až když nesedí. Šetří to dotazy.
    listed: dict[str, dict] = feed.listing(sorted({o[0] for o in options.values() if o}), start)
    pairs = lambda: sorted({p for p in (portfolio.pair(c) for c in {*(o["mena"] for o in ops), *(v["mena"] for v in listed.values())}) if p} | set(filter(None, [portfolio.pair("USD")])))
    fx = feed.history(pairs(), start) if pairs() else pd.DataFrame()

    def try_one(g: str, t: str):
        nonlocal fx
        if t not in listed:
            return None
        need = portfolio.pair(listed[t]["mena"])
        if need and need not in fx:
            fx = fx.join(feed.history([need], start)[[need]], how="outer") if need not in tried_fx else fx
            tried_fx.add(need)
        own = portfolio.in_base(pd.concat([listed[t]["ceny"].rename(t), fx], axis=1).sort_index(), t, listed[t]["mena"])
        mine = adjusted(paid[g], listed[t]["splity"])
        return mine, own, price_fits(mine, own)

    tried_fx: set[str] = set()
    paid = {}
    for g, x in groups.items():
        rows = []
        for o in x:
            pair = portfolio.pair(o["mena"])
            rate = 1.0 if pair is None else None if pair not in fx else fx[pair].dropna().loc[: pd.Timestamp(o["cas"][:10])]
            rate = rate if rate is None or isinstance(rate, float) else float(rate.iloc[-1]) if len(rate) else None
            if rate is None:
                raise ImportFailed(tx("Pro měnu {0} nemám kurz.", o['mena']))
            rows.append({**o, "kc": o["castka"] * rate})
        paid[g] = rows
    out = []
    for g, x in groups.items():
        best = None
        for i, t in enumerate(options[g]):
            if i == 1:
                listed.update(feed.listing([y for y in options[g][1:] if y not in listed], start))
            got = try_one(g, t)
            # Bez ceny ke dni nákupu nejde nic ověřit; u XTB je značka jednoznačná, jinde se ptám dál.
            if got and (got[2] or g in chosen or not check or got[2] is None and x[-1]["broker"] == XTB):
                best = (t, *got)
                break
        last = x[-1]
        base = {"klic": g, "broker": last["broker"], "symbol": last["symbol"], "nazev": last["nazev"] or last["symbol"], "nakupu": sum(o["druh"] == "nakup" for o in x),
                "prodeju": sum(o["druh"] == "prodej" for o in x)}
        if not best:
            parts, missing = lots(paid[g])
            out.append({**base, "ticker": None, "druh": None, "casti": parts, "chybi_nakup": missing, "nesedi": False, "hodnota": None})
            continue
        t, mine, own, fits = best
        parts, missing = lots(mine)
        units = sum(p["kusy"] for p in parts if not p["prodej"])
        out.append({**base, "ticker": t, "nazev": listed[t]["nazev"] or base["nazev"], "druh": "fond" if listed[t]["druh"] in ("ETF", "MUTUALFUND") else "firma", "casti": parts, "chybi_nakup": missing,
                    "nesedi": check and fits is False, "hodnota": units * float(own.iloc[-1]) if len(own) else None})
    return sorted(out, key=lambda r: -sum(p["castka"] for p in r["casti"] if not p["prodej"]))


# --- zápis do deníku --------------------------------------------------------------

def _key(link: dict) -> tuple:
    return link["nakup"], link.get("prodej")


def twin(part: dict, ticker: str, journal: list[dict], amounts: dict[str, float]) -> dict | None:
    """Nákup, který už má člověk zapsaný ručně: stejná firma, skoro stejný den a částka.
    `amounts` jsou částky deníku převedené do měny, ve které se právě počítá."""
    for e in journal:
        if e.get("zdroj") or e["ticker"] != ticker or e["typ"] not in ("mam", "prodano") or not e.get("castka"):
            continue
        if abs((date.fromisoformat(e["datum"]) - date.fromisoformat(part["datum"])).days) <= 5 and abs(amounts.get(e["id"], e["castka"]) / part["castka"] - 1) <= 0.1:
            return e
    return None


def write_down(journal: list[dict], firms: list[dict], deleted: list, theme_of, currency: str = "CZK", amounts: dict[str, float] | None = None) -> tuple[list[dict], int]:
    """Nový deník a počet přidaných nákupů. Důvody, hranice i ruční zápisy zůstávají, smazané se nevrací."""
    gone = {tuple(d) for d in deleted}
    touched = {p["nakup"] for f in firms for p in f["casti"]}
    mine = {_key(e["zdroj"]): e for e in journal if e.get("zdroj") and e["zdroj"]["nakup"] in touched}
    rest, added, made = [e for e in journal if id(e) not in {id(x) for x in mine.values()}], 0, []
    for f in firms:
        for p in f["casti"]:
            link = {"broker": f["broker"], "nakup": p["nakup"], "prodej": p["prodej"]}
            if _key(link) in gone:
                continue
            old = mine.get(_key(link))
            if not old and (old := twin(p, f["ticker"], rest, amounts or {})):
                rest = [e for e in rest if e is not old]
            parent = old or next((e for e in mine.values() if e["zdroj"]["nakup"] == p["nakup"]), None)
            added += parent is None
            keep = {k: parent[k] for k in ("horizont", "zaver", "verze", "duvod", "hranice") if parent and k in parent}
            sold = p["prodano"] or (old.get("prodano") if old and old["typ"] == "prodano" else None)
            made.append({"id": old["id"] if old else uuid.uuid4().hex, "horizont": LONG, "zaver": None, "verze": None, "duvod": "", "hranice": None, **keep, "ticker": f["ticker"],
                         "nazev": f["nazev"], "tema": theme_of(f["ticker"]), "typ": "prodano" if sold else "mam", "datum": p["datum"], "castka": round(p["castka"], 2), "mena": currency, "kusy": p["kusy"], "zdroj": link,
                         **({"prodano": sold} if sold else {})})
    held = {e["ticker"] for e in made if e["typ"] == "mam"}
    return [e for e in rest if not (e["typ"] == "sleduji" and e["ticker"] in held)] + made, added
