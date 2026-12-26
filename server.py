"""Webový server aplikace. Spuštění: python server.py"""
from __future__ import annotations

import jazyk
from jazyk import tx
import json
import logging
import contextlib
import contextvars
import math
import os
import re
import secrets
import threading
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Annotated, Literal

import pandas as pd
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

import accounts
import importy
import dividendy
import portfolio
import provoz
import quality
import research
import scoring as sc
import sources
import srovnani
import storage
import rozlozeni
import zmeny
from themes import BENCHMARK, THEMES, all_tickers, firm_name, link_of, themes_of

DEMO = os.environ.get("AKCIE_DEMO") == "1"
if DEMO:
    import demo as feed
else:
    feed = sources

WEB = Path(__file__).parent / "web"
SAMPLE = srovnani.load()
TICKER = re.compile(r"^[A-Z0-9][A-Z0-9.\-]{0,14}$")
log = logging.getLogger("akcie")


class Cache:
    """Čerstvá data; když zdroj vypadne, vrátí poslední známá i s časem stažení."""

    def __init__(self, background: bool = False):
        self.background, self.running = background, set()
        self.worker = ThreadPoolExecutor(1)
        self.data: dict = {}
        self.locks: dict = {}
        self.guard = threading.Lock()

    def get(self, key, ttl, fn):
        with self.guard:
            lock = self.locks.setdefault(key, threading.Lock())
        with lock:
            old = self.data.get(key)
            if old and time.time() - old[1] < ttl:
                return old
            if old and old[1] and self.background and time.time() - old[1] < self.OLDEST:
                self.later(key, fn)  # starší data hned, nová na pozadí
                return old
            try:
                self.data[key] = (fn(), time.time())
                self.trim()
            except sources.SourceError:
                if not old:
                    raise
                log.warning("Zdroj %s neodpovídá, používám starší data.", key)
            return self.data.get(key) or old

    OLDEST = 4 * 86400  # starší než čtyři dny už se neukazují, radši se počká

    def later(self, key, fn):
        """Obnova na pozadí, jedna po druhé, aby slabý server mezitím stíhal odpovídat."""
        with self.guard:
            if key in self.running:
                return
            self.running.add(key)
        context = contextvars.copy_context()  # jazyk a měna patří k požadavku, ne k vláknu

        def work():
            try:
                self.data[key] = (context.run(fn), time.time())
                self.trim()
            except Exception as e:  # výpadek zdroje nesmí shodit vlákno, zkusí se to při dalším dotazu
                log.warning("Obnova %s se nepovedla: %s", key, type(e).__name__)
            finally:
                with self.guard:
                    self.running.discard(key)

        self.worker.submit(work)

    def trim(self, most: int = 300):
        """Paměť malého serveru není nafukovací, nejstarší údaje se zahodí."""
        if len(self.data) > most:
            with self.guard:
                for k, _ in sorted(self.data.items(), key=lambda x: x[1][1])[: len(self.data) - most * 2 // 3]:
                    self.data.pop(k, None)

    def get_full(self, key, ttl, fn, full):
        """Neúplnou odpověď si pamatuje jen chvíli, aby výpadek zdroje neschoval údaje na půl dne."""
        old = self.data.get(key)
        return self.get(key, ttl if not old or full(old[0]) else min(ttl, 300 if len(key) > 2 else 45), fn)

    def expire(self):
        with self.guard:
            self.data = {k: (v, 0) for k, (v, _) in self.data.items()}




@contextlib.asynccontextmanager
async def lifespan(_):
    if not DEMO and provoz.on():
        threading.Thread(target=wake_up, daemon=True).start()
    yield


cache = Cache(background=not DEMO)
app = FastAPI(title="Naysay", docs_url=None, redoc_url=None, lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=provoz.hosts())
COOKIE = "__Host-naysay" if provoz.on() else "naysay"  # předponu prohlížeč přijme jen přes šifrované spojení
OPEN = {"/api/ucet", "/api/registrace", "/api/prihlaseni", "/api/odhlaseni", "/api/obnova", "/api/zdravi", "/api/jazyky"}  # na serveru jde bez přihlášení jen tohle
MAX_JSON = 200_000


def maybe_user(request: Request) -> dict | None:
    if not hasattr(request.state, "user"):
        request.state.user = accounts.current(request.cookies.get(COOKIE))
    return request.state.user


def need_user(request: Request) -> dict:
    user = maybe_user(request)
    if not user:
        raise HTTPException(401, tx("Nejdřív se přihlas."))
    return user


Visitor = Annotated[dict | None, Depends(maybe_user)]
User = Annotated[dict, Depends(need_user)]


def uid(user: dict | None) -> str | None:
    return user["id"] if user else None


@app.middleware("http")
async def guard(request: Request, call_next):
    jazyk.choose(request.headers.get("x-jazyk"), request.headers.get("x-mena"))
    # Vlastní hlavičku cizí web bez povolení nepošle, takže nemůže utrácet AI kredit ani měnit deník.
    if request.method not in ("GET", "HEAD") and request.headers.get("x-naysay") != "1":
        return JSONResponse({"detail": tx("Neplatný požadavek.")}, 403)
    refused = await server_guard(request) if provoz.on() else None
    response = refused or await call_next(request)
    response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if provoz.on():
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    # Písma a obrázky se nemění, ostatní se pokaždé ověří. Bezplatný server má omezený přenos dat.
    static = request.url.path.startswith("/fonts/") or request.url.path.endswith(".png")
    response.headers["Cache-Control"] = "public, max-age=2592000" if static else "no-store" if request.url.path.startswith("/api/") else "no-cache"
    return response


def address(request: Request) -> str:
    """Adresa návštěvníka. Před serverem stojí Render, který ji předává v hlavičce."""
    if provoz.on() and (forwarded := request.headers.get("x-forwarded-for")):
        return forwarded.split(",")[0].strip()[:60]
    return request.client.host if request.client else ""


async def server_guard(request: Request) -> JSONResponse | None:
    """Na internetu: bez přihlášení se nedostaneš k datům, a kdo toho chce moc, chvíli počká."""
    path = request.url.path
    if not path.startswith("/api/") or path in ("/api/zdravi", "/api/jazyky"):
        return None
    wait = JSONResponse({"detail": tx("Moc požadavků najednou. Zkus to za chvíli.")}, 429)
    if not provoz.limiter.ok(("adresa", address(request)), 300, 60):
        return wait
    if path in ("/api/registrace", "/api/prihlaseni", "/api/obnova") and not provoz.limiter.ok(("vstup", address(request)), 30, 900):
        return wait
    if request.method not in ("GET", "HEAD") and path != "/api/import/soubor":
        size = request.headers.get("content-length", "")
        if request.headers.get("transfer-encoding") or size and (not size.isdigit() or int(size) > MAX_JSON):
            return JSONResponse({"detail": tx("Požadavek je moc velký.")}, 413)
    user = await run_in_threadpool(maybe_user, request)
    if path in OPEN:
        return None
    if not user:
        return JSONResponse({"detail": tx("Nejdřív se přihlas.")}, 401)
    if not provoz.limiter.ok(("ucet", user["id"]), 200, 60) or path.startswith("/api/import/") and not provoz.limiter.ok(("import", user["id"]), 60, 3600):
        return wait
    return None


@app.exception_handler(sources.SourceError)
def source_failed(_, e):
    return JSONResponse({"detail": tx("{0} Zkontroluj připojení a zkus to znovu.", e)}, 503)


@app.exception_handler(research.ResearchError)
def research_failed(_, e):
    return JSONResponse({"detail": str(e)}, 502)


# --- data ---------------------------------------------------------------

def main_prices():
    """Ceny sledovaných firem. Poslední se ukládají, aby je server měl hned po probuzení."""
    got = feed.prices([*all_tickers(), BENCHMARK])
    if not DEMO and time.time() - main_prices.saved > 7200:
        main_prices.saved = time.time()
        pack = lambda df: {t: [None if pd.isna(v) else float(f"{v:.6g}") for v in df[t]] for t in df}
        try:
            storage.write("ceny.json", {"kdy": time.time(), "dny": [f"{d:%Y-%m-%d}" for d in got[0].index], "ceny": pack(got[0]), "dny_objem": [f"{d:%Y-%m-%d}" for d in got[1].index], "objem": pack(got[1])})
        except Exception as e:  # bez uložení se jen příště čeká déle
            log.warning("Ceny se nepodařilo uložit: %s", type(e).__name__)
    return got


main_prices.saved = 0.0


def wake_up():
    """Po startu vrátí do paměti poslední známá data a nová dotáhne na pozadí."""
    try:
        old = storage.read("ceny.json", None)
        if old and "ceny" not in cache.data:
            cache.data["ceny"] = ((pd.DataFrame(old["ceny"], index=pd.to_datetime(old["dny"]), dtype=float), pd.DataFrame(old["objem"], index=pd.to_datetime(old["dny_objem"]), dtype=float)), old["kdy"])
        firms_key, stored = ("info", *sorted(all_tickers())), storage.read("firmy.json", {})
        week, today = (date.today() - timedelta(days=7)).isoformat(), date.today().isoformat()
        known = {t: v for t in all_tickers() if (v := stored.get(t)) and v.get("den", "") >= week and v.get("sector")}
        if len(known) > len(all_tickers()) * .8 and firms_key not in cache.data:
            fresh = all(v["den"] == today for v in known.values()) and len(known) == len(all_tickers())
            cache.data[firms_key] = ({t: known.get(t, {}) for t in sorted(all_tickers())}, time.time() if fresh else time.time() - 43201)
        load_prices()
        load_info(all_tickers())
        with jazyk.using("CZK"):
            in_own_currency(load_prices()[0])
        load_attention()
    except Exception as e:  # zahřátí je jen navíc
        log.warning("Příprava dat po startu se nepovedla: %s", type(e).__name__)


def load_prices(extra: str | None = None):
    if extra and extra not in all_tickers():
        (px, _), at = cache.get(("cena", extra), 1800, lambda: feed.prices([extra, BENCHMARK]))
        if extra not in px:
            raise HTTPException(404, tx("Ticker {0} jsem na Yahoo Finance nenašel.", extra))
        return px, at
    (px, _), at = cache.get("ceny", 1800, main_prices)
    if extra and extra not in px:
        (px, _), at = cache.get(("cena", extra), 1800, lambda: feed.prices([extra, BENCHMARK]))
        if extra not in px:
            raise HTTPException(404, tx("Ticker {0} jsem na Yahoo Finance nenašel.", extra))
    return px, at


def last_price(ticker: str, info: dict | None = None) -> dict:
    """Poslední cena v měně burzy a pohyb za poslední obchodní den, z už stažených dat."""
    for key in ("ceny", ("cena", ticker)):
        old = cache.data.get(key)
        if old and ticker in old[0][0]:
            px, volume = old[0]
            return {**sources.last_moves(px[[ticker]], volume).get(ticker, {}), "mena": portfolio.currency_of(ticker, info)}
    return {}


def in_own_currency(px, info=None):
    """Všechny ceny v měně člověka, aby se daly porovnat mezi sebou i se světovým trhem."""
    start = (px.index[0] - pd.Timedelta(days=10)).date().isoformat()
    fx, _ = cache.get(("kurzy", jazyk.base()), 21600, lambda: feed.history(portfolio.fx_pairs(), start))
    both = px.join(fx[[x for x in fx if x not in px]], how="left")
    both[list(fx)] = both[list(fx)].ffill()
    return pd.DataFrame({t: portfolio.in_base(both, t, portfolio.currency_of(t, (info or {}).get(t))) for t in px}).reindex(px.index)


def load_info(tickers):
    try:
        return cache.get_full(("info", *sorted(tickers)), 43200, lambda: feed.fundamentals(sorted(tickers)), lambda d: all(v and not v.get("starsi") for v in d.values()))
    except sources.SourceError:
        return {}, None


def load_attention():
    articles = sorted({a for t in THEMES.values() for a in t["wiki"]})
    if time.time() < load_attention.wait:
        return pd.DataFrame(), None
    try:
        return cache.get("zajem", 900, lambda: feed.pageviews(articles))
    except sources.SourceError:
        load_attention.wait = time.time() + 600  # nenaléhat, objem obchodů zatím poslouží
        return pd.DataFrame(), None


load_attention.wait = 0.0


def load_news(query):
    try:
        items, at = cache.get(("zpravy", jazyk.lang(), query), 1800, lambda: feed.news(query))
        return {"zpravy": items, "stazeno": iso(at)}
    except sources.SourceError as e:
        return {"zpravy": [], "stazeno": None, "chyba": str(e)}


def iso(ts):
    return datetime.fromtimestamp(ts).isoformat(timespec="minutes") if ts else None


def series(s: pd.Series, digits=2):
    return [[d.strftime("%Y-%m-%d"), round(float(v), digits)] for d, v in s.dropna().items()]


def clean(x):
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    return None if isinstance(x, float) and not math.isfinite(x) else x


def in_lang(key: str) -> str:
    """Rešerše se ukládá v jazyce, ve kterém vznikla."""
    return key if jazyk.lang() == "cs" else f"{key}:{jazyk.lang()}"


def research_of(user: dict | None, key: str) -> dict | None:
    return storage.research(uid(user), in_lang(key))


def ready(name: str, make):
    """Hotový výpočet platí, dokud se nezmění data pod ním. Na slabém serveru je přepočítávání při každém otevření znát."""
    when = tuple(cache.data[k][1] if k in cache.data else None for k in ("ceny", ("info", *sorted(all_tickers())), "zajem", ("kurzy", jazyk.base())))
    key = (name, jazyk.lang(), jazyk.base())
    old = ready.done.get(key)
    if old and old[0] == when and None not in when[:2]:
        return old[1]
    value = make()
    after = tuple(cache.data[k][1] if k in cache.data else None for k in ("ceny", ("info", *sorted(all_tickers())), "zajem", ("kurzy", jazyk.base())))
    ready.done[key] = (after, value)
    return value


ready.done = {}


def theme_states() -> tuple[dict[str, dict], dict]:
    return ready("temata", _theme_states)


def _theme_states() -> tuple[dict[str, dict], dict]:
    """Stav všech témat. Zájem se u všech měří stejně, aby se dala na mapě srovnat."""
    (px, volume), _ = cache.get("ceny", 1800, main_prices)
    kc = in_own_currency(px)
    views, _ = load_attention()
    measured = {k: sc.attention(views[cols]) if (cols := [a for a in th["wiki"] if a in views]) else (None, None) for k, th in THEMES.items()}
    source = {"zdroj": "wikipedie", "k": views.index[-1].date().isoformat() if len(views) else None}
    if any(a is None for a, _ in measured.values()):
        index = sc.volume_index(volume.drop(columns=BENCHMARK, errors="ignore"))
        measured = {k: sc.attention_volume(index, [t for t, _, _ in th["firmy"]]) for k, th in THEMES.items()}
        source = {"zdroj": "objem", "k": index.index[-1].date().isoformat() if len(index) else None}
    out = {}
    for key, th in THEMES.items():
        att, weekly = measured[key]
        price = sc.basket_relative(kc, [t for t, _, _ in th["firmy"]], BENCHMARK)
        ph = sc.phase(att, price)
        out[key] = {"id": key, "nazev": tx(th["nazev"]), "zkratka": tx(th["zkratka"]), "popis": tx(th["popis"]), "zajem": att, "cena": price, "faze": ph,
                    "faze_nazev": tx(sc.PHASES[ph][0] if ph else "Málo údajů"),
                    "faze_popis": tx(sc.PHASES[ph][1] if ph else "Chybí data o zájmu nebo cenách."), "rada": series(weekly, 0)}
    return out, source


def main_theme(ticker):
    ts = themes_of(ticker)
    return max(ts, key=lambda t: sc.LINK_SCORE[link_of(ticker, t)]) if ts else None


def firm_row(ticker, theme, px, info, ph):
    link = link_of(ticker, theme)
    m = quality.metrics(info.get(ticker, {}))
    g = sc.grades(ticker, px, BENCHMARK, m, SAMPLE)
    i = info.get(ticker, {})
    return {
        "ticker": ticker, "nazev": firm_name(ticker) if theme else sources.CZECH.get(ticker) or " ".join(i.get("longName", i.get("shortName", ticker)).split()),
        "tema": theme, "tema_nazev": tx(THEMES[theme]["nazev"]) if theme else None, "vazba": tx(sc.LINK_TEXT.get(link)),
        "znamky": [{"id": k, "nazev": tx(n), "body": g[k], "slovo": sc.word(g[k], k)} for k, n in sc.GRADES.items()],
        "zavery": {h: dict(zip(("zaver", "body"), sc.verdict(g, ph, h, bool(theme)))) | {"proc": sc.explain(g, ph, h, bool(theme))} for h in sc.HORIZONS},
        "zmena_3m": sc.change(px[ticker], 63) if ticker in px else None,
        **{"cena": None, "zmena_1d": None, "cena_k": None, "mena": None, **last_price(ticker, i)},
    }, g, m


def price_meta(px, at):
    last = px.index[-1].date()
    return {"ceny_k": last.isoformat(), "stazeno": iso(at), "zastarale": (date.today() - last).days > 5, "demo": DEMO}


# --- API ----------------------------------------------------------------

@app.get("/api/prehled")
def overview(user: Visitor):
    px, at = load_prices()
    states, source = theme_states()
    order = {"rozjizdi": 0, "horke": 1, "pada": 4, "napred": 2, "klid": 3, None: 5}
    rows = sorted(states.values(), key=lambda r: (order[r["faze"]], -(r["zajem"] or 0)))
    return clean({"temata": rows, "meta": {**price_meta(px, at), "zajem": source},
                  "objevy": research_of(user, "objevy"), "hranice": {"zajem": sc.ATT_LIMIT, "cena": sc.PRICE_LIMIT, "pad": sc.FALL_LIMIT}})


@app.get("/api/firmy")
def firms():
    load_prices(), load_attention(), load_info(all_tickers())  # ať se pozná, že jsou novější data
    return ready("firmy", _firms)


def _firms():
    px, at = load_prices()
    states, _ = theme_states()
    info, iat = load_info(all_tickers())
    phases = {k: v["faze"] for k, v in states.items()}
    kc = in_own_currency(px, info)
    rows = [firm_row(t, th := main_theme(t), kc, info, phases[th])[0] for t in all_tickers() if t in px]
    if not DEMO and storage.snapshot_due():
        with jazyk.using("CZK"):  # ukládá se vždy ve stejné měně, ať přijde kdokoli
            same = in_own_currency(px, info)
            kept = {t: firm_row(t, th := main_theme(t), same, info, phases[th])[0]["zavery"] for t in all_tickers() if t in px}
        storage.save_snapshot(sc.VERSION, {t: {h: z["zaver"] for h, z in v.items()} for t, v in kept.items()})
    return clean({"firmy": rows, "horizonty": list(sc.HORIZONS), "chybi": [t for t in all_tickers() if t not in px],
                  "meta": {**price_meta(px, at), "firmy_stazeno": iso(iat)}})


@app.get("/api/tema/{key}")
def theme(key: str, user: Visitor):
    if key not in THEMES:
        raise HTTPException(404, tx("Takové téma neznám."))
    px, at = load_prices()
    states, source = theme_states()
    info, _ = load_info(all_tickers())
    st, kc = states[key], in_own_currency(px, info)
    tickers = [t for t, _, _ in THEMES[key]["firmy"] if t in px]
    basket = pd.Series(dtype=float)
    if tickers and st["rada"]:
        p = px[tickers].loc[st["rada"][0][0]:].dropna(axis=1, how="any")
        if len(p) and p.shape[1]:
            basket = (p / p.iloc[0]).mean(axis=1).iloc[::5] * 100
    return clean({**st, "rada_cena": series(basket, 0), "firmy": [firm_row(t, key, kc, info, st["faze"])[0] for t in tickers],
                  "horizonty": list(sc.HORIZONS), **load_news(THEMES[key]["dotaz"]), "meta": {**price_meta(px, at), "zajem": source},
                  "reserse": research_of(user, f"tema:{key}")})


@app.get("/api/kurzy")
def quotes(t: str):
    """Ceny k firmám z našeptávače, které nejsou mezi sledovanými."""
    tickers = sorted({x for x in t.upper().split(",") if TICKER.match(x)})[:8]
    if not tickers:
        return {}
    got, _ = cache.get(("kurz", *tickers), 900, lambda: feed.quotes(tickers))
    return clean({k: {**v, "mena": portfolio.currency_of(k)} for k, v in got.items()})


SPANS = {"1m": 31, "6m": 183, "1r": 366, "5r": 1827}


@app.get("/api/graf/{ticker}")
def graph(ticker: str, obdobi: Literal["1m", "6m", "1r", "5r"] = "1r", proti: str | None = None):
    """Vývoj ceny. Proti jiné firmě nebo světovému trhu (proti=svet) se obojí převede na měnu člověka a začne na stovce."""
    names = [x.upper() for x in (ticker, proti) if x and x != "svet"]
    if not all(TICKER.match(x) for x in names):
        raise HTTPException(400, tx("Ticker obsahuje nepovolené znaky."))
    since = date.today() - timedelta(days=SPANS[obdobi])
    hist, cur = price_history(sorted(set(names)), since.isoformat())
    if names[0] not in hist or len(hist[names[0]].dropna()) < 2:
        raise HTTPException(404, tx("Ticker {0} jsem na Yahoo Finance nenašel.", names[0]))
    thin = lambda s: s if len(s) < 400 else pd.concat([s.iloc[:-1:5], s.iloc[-1:]])
    if not proti:
        s = hist[names[0]].dropna().loc[pd.Timestamp(since):]
        return clean({"rada": series(thin(s)), "mena": cur[names[0]], "zmena": float(s.iloc[-1] / s.iloc[0] - 1) if len(s) > 1 else None})
    a = portfolio.in_base(hist, names[0], cur[names[0]])
    b = portfolio.in_base(hist, BENCHMARK, "USD") if proti == "svet" else portfolio.in_base(hist, names[1], cur[names[1]])
    both = pd.DataFrame({"a": a, "b": b}).ffill().dropna().loc[pd.Timestamp(since):]
    if len(both) < 2:
        raise HTTPException(404, tx("Pro srovnání chybí ceny."))
    both = both / both.iloc[0] * 100
    return clean({"rady": [series(thin(both["a"]), 1), series(thin(both["b"]), 1)], "zmeny": [float(both[c].iloc[-1] / 100 - 1) for c in both], "od": f"{both.index[0]:%Y-%m-%d}"})


@app.get("/api/cena/{ticker}")
def price_on(ticker: str, den: date):
    """Kolik stála jedna akcie v den nákupu, bez dividend a přepočtená na dnešní počet akcií."""
    ticker = ticker.upper()
    if not TICKER.match(ticker):
        raise HTTPException(400, tx("Ticker obsahuje nepovolené znaky."))
    past(den)
    start = (den - timedelta(days=12)).isoformat()
    close = cache.get(("cenydne", ticker, start), 21600, lambda: feed.payouts(ticker, start))[0]["ceny"].loc[: pd.Timestamp(den)]
    if not len(close):
        raise HTTPException(404, tx("Pro tenhle den cenu neznám. Napiš ji podle výpisu."))
    hist, cur = price_history([ticker], den.isoformat())
    own = portfolio.in_base(hist.drop(columns=ticker, errors="ignore").join(close.rename(ticker), how="outer").ffill(), ticker, cur[ticker]).loc[: pd.Timestamp(den)]
    return clean({"cena": float(close.iloc[-1]), "mena": cur[ticker], "den": f"{close.index[-1]:%Y-%m-%d}", "cena_kc": float(own.iloc[-1]) if len(own) else None})


@app.get("/api/hledat")
def search(q: str):
    q = q.strip()[:60]
    if len(q) < 2:
        return {"firmy": []}
    local = [{"ticker": t, "nazev": firm_name(t), "burza": tx(THEMES[main_theme(t)]["nazev"])} for t in all_tickers()
             if sources.plain(q) in sources.plain(firm_name(t)) or t.lower().startswith(q.lower())]
    try:
        found, _ = cache.get(("hledat", jazyk.lang(), q.lower()), 86400, lambda: feed.search(q))
    except sources.SourceError:
        if not local:
            raise
        found = {"firmy": [], "fond": False}
    have = {x["ticker"] for x in local}
    return {"firmy": (local + [x for x in found["firmy"] if x["ticker"] not in have and TICKER.match(x["ticker"])])[:7], "fond": found["fond"] and not local}


def firm_data(ticker, theme_key):
    ticker = ticker.upper()
    if not TICKER.match(ticker):
        raise HTTPException(400, tx("Ticker obsahuje nepovolené znaky."))
    px, at = load_prices(ticker)
    theme_key = theme_key if link_of(ticker, theme_key) else main_theme(ticker)
    ph = None
    if theme_key:
        ph = theme_states()[0][theme_key]["faze"]
    every = cache.data.get(("info", *sorted(all_tickers())))
    # Kvůli jedné firmě se nečeká na účetnictví všech ostatních.
    info, iat = load_info(all_tickers()) if ticker in all_tickers() and every and every[0].get(ticker) else load_info([ticker])
    kc = in_own_currency(px[[ticker, BENCHMARK]] if BENCHMARK in px else px, info)
    row, g, m = firm_row(ticker, theme_key, kc, info, ph)
    return ticker, px, at, info.get(ticker, {}), iat, row, g, ph, m, kc


@app.get("/api/firma/{ticker}")
def firm(ticker: str, user: Visitor, tema: str | None = None):
    ticker, px, at, info, iat, row, g, ph, m, kc = firm_data(ticker, tema)
    s = px[ticker].dropna()
    pro, con = sc.reasons(ticker, kc, BENCHMARK, m, g, ph)
    return clean({
        **row, "bez_ucetnictvi": not info.get("roky"), "pro": pro, "proti": con, "cena": float(s.iloc[-1]), "mena": info.get("currency") or row["mena"],
        "faze_nazev": tx(sc.PHASES[ph][0]) if ph else None,
        "rada": series(s.iloc[-252:]),
        "rozpeti": {h: sc.price_range(s, d) for h, d in sc.HORIZONS.items()},
        "rozpeti_kc": {h: sc.price_range(kc[ticker], d) if sc.traded(s) else None for h, d in sc.HORIZONS.items()},
        "vzorek": {"firem": SAMPLE["firem"], "den": SAMPLE["den"]},
        "horizonty": list(sc.HORIZONS), "vahy": sc.WEIGHTS, "kolisavost": sc.volatility(kc[ticker]) if sc.traded(s) else None,
        "propad": sc.drawdown(kc[ticker]) if sc.traded(s) else None, "zmena_1r": sc.change(s, 252),
        "cisla": {k: sc.num(info.get(k)) for k in ("marketCap", "forwardPE", "revenueGrowth", "operatingMargins")}, "metriky": {**m, "testy": {tx(k): v for k, v in m["testy"].items()}},
        "momentum": sc.momentum(kc, ticker, BENCHMARK),
        **load_news(f'"{row["nazev"]}" ' + jazyk.about("akcie")),
        "meta": {**price_meta(s.to_frame(), at), "firmy_stazeno": iso(iat)}, "reserse": research_of(user, f"firma:{ticker}")})


class ResearchIn(BaseModel):
    typ: Literal["tema", "firma", "objevy"]
    id: str = ""
    tema: str | None = None


@app.post("/api/reserse")
def do_research(body: ResearchIn, user: User):
    if DEMO:
        raise HTTPException(400, tx("V ukázkovém režimu je AI rešerše vypnutá, aby nehodnotila simulovaná data."))
    if user["id"] not in accounts.keys:
        raise HTTPException(402, tx("Nejdřív si připoj svého Clauda."))
    if body.typ == "objevy":
        key, schema, n = "objevy", research.NovaTemata, 12
        prompt = research.discover_prompt([tx(t["nazev"]) for t in THEMES.values()])
    elif body.typ == "tema":
        if body.id not in THEMES:
            raise HTTPException(404, tx("Takové téma neznám."))
        states, source = theme_states()
        st = states[body.id]
        key, schema, n = f"tema:{body.id}", research.Tema, 8
        prompt = research.theme_prompt(st["nazev"], st["popis"], clean({
            "zmena_zajmu_28_dni_proti_6_mesicum": st["zajem"], "zajem_meren_podle": source["zdroj"], "firmy_proti_svetovemu_trhu_3_mesice": st["cena"], "faze": st["faze_nazev"],
            "firmy": [{"nazev": x[1], "ticker": x[0]} for x in THEMES[body.id]["firmy"]]}))
    else:
        t, px, _, info, _, row, g, _, m, kc = firm_data(body.id, body.tema)
        key, schema, n = f"firma:{t}", research.RozborFirmy, 8
        prompt = research.firm_prompt(row["nazev"], t, row["tema_nazev"], clean({
            "cisla": {k: v for k, v in info.items() if k not in ("roky", "den", "sada", "starsi", "kurz")}, "vypoctene_ukazatele": m, "zmena_ceny_3_mesice": row["zmena_3m"], "kolisavost_rocne": sc.volatility(px[t]),
            "ceny_k": px.index[-1].date().isoformat()}))
    result = research.run(prompt, schema, accounts.keys[user["id"]], n)
    storage.save_research(user["id"], in_lang(key), result)
    return result


class AccountIn(BaseModel):
    jmeno: str = Field(max_length=80)
    heslo: str = Field(max_length=200)
    pozvanka: str = Field("", max_length=200)


class PasswordIn(BaseModel):
    heslo: str = Field(max_length=200)


class NewPasswordIn(PasswordIn):
    nove: str = Field(max_length=200)


class ResetIn(PasswordIn):
    kod: str = Field(max_length=200)


class InviteIn(BaseModel):
    pro: str = Field("", max_length=60)


class KeyIn(BaseModel):
    klic: str = Field(min_length=10, max_length=300)


def account_view(user: dict | None) -> dict:
    return {"jmeno": user["jmeno"] if user else None, "claude": bool(user and user["id"] in accounts.keys), "trading212": bool(user and user["id"] in accounts.t212),
            "server": provoz.on(), "databaze": bool(os.environ.get("DATABASE_URL")), "spravce": bool(user and user.get("spravce")), "kontakt": os.environ.get("NAYSAY_KONTAKT", "") if provoz.on() else ""}


def signed(user: dict) -> JSONResponse:
    response = JSONResponse(account_view(user))
    response.set_cookie(COOKIE, accounts.open_session(user["id"]), max_age=accounts.MONTH, httponly=True, samesite="strict", secure=provoz.on(), path="/")
    return response


@app.exception_handler(accounts.AccountError)
def account_failed(_, e):
    return JSONResponse({"detail": str(e)}, 400)


@app.get("/api/ucet")
def get_account(user: Visitor):
    return account_view(user)


@app.post("/api/registrace")
def register(body: AccountIn):
    return signed(accounts.register(body.jmeno, body.heslo, body.pozvanka))


@app.post("/api/prihlaseni")
def login(body: AccountIn, request: Request):
    return signed(accounts.login(body.jmeno, body.heslo, address(request)))


@app.post("/api/obnova")
def reset_password(body: ResetIn):
    return signed(accounts.reset(body.kod, body.heslo))


@app.post("/api/ucet/heslo")
def change_password(body: NewPasswordIn, user: User):
    accounts.confirm(user, body.heslo)
    accounts.set_password(user["id"], body.nove)
    return signed(user)


@app.get("/api/ucet/data")
def my_data(user: User):
    return download({"jmeno": user["jmeno"], **storage.export(user["id"])}, "naysay-moje-data")


@app.post("/api/ucet/smazat")
def delete_account(body: PasswordIn, user: User):
    if user.get("spravce"):
        raise HTTPException(400, tx("Účet správce smazat nejde, ostatní by zůstali bez správy."))
    accounts.confirm(user, body.heslo)
    accounts.remove(user["id"])
    pending.pop(user["id"], None)
    return no_cookie()


def download(value: dict, name: str) -> Response:
    return Response(json.dumps(value, ensure_ascii=False, indent=1), media_type="application/json", headers={"Content-Disposition": f'attachment; filename="{name}-{date.today()}.json"'})


def no_cookie() -> JSONResponse:
    response = JSONResponse({"ok": True})
    response.delete_cookie(COOKIE, path="/", secure=provoz.on(), httponly=True, samesite="strict")
    return response


@app.get("/api/zdravi")
def health():
    firms_info = cache.data.get(("info", *sorted(all_tickers())))
    return {"ok": True, "ucetnictvi": sum(bool(v.get("roky")) for v in firms_info[0].values()) if firms_info else None, "ceny": iso(cache.data["ceny"][1]) if "ceny" in cache.data else None,
            "posledni_chyba": sources._summary["chyba"]}  # databázi záměrně nebudí


# --- správa pozvaných ----------------------------------------------------

def need_owner(user: User) -> dict:
    if not provoz.on() or not user.get("spravce"):
        raise HTTPException(403, tx("Tohle může jen správce."))
    return user


Owner = Annotated[dict, Depends(need_owner)]


@app.get("/api/sprava")
def overview(user: Owner):
    return {"ucty": [{"id": u["id"], "jmeno": u["jmeno"], "spravce": bool(u.get("spravce")), "od": iso(u["od"]) if u.get("od") else None} for u in accounts.everyone()],
            "pozvanky": [{**i, "do": iso(i["do"])} for i in accounts.invites()]}


@app.post("/api/sprava/pozvanka")
def new_invite(body: InviteIn, user: Owner):
    return {"kod": accounts.invite(body.pro)}


@app.delete("/api/sprava/pozvanka/{invite_id}")
def cancel_invite(invite_id: str, user: Owner):
    accounts.cancel_invite(invite_id)
    return {"ok": True}


def someone(user_id: str) -> dict:
    found = next((u for u in accounts.everyone() if u["id"] == user_id and not u.get("spravce")), None)
    if not found:
        raise HTTPException(404, tx("Takový účet tu není."))
    return found


@app.post("/api/sprava/obnova/{user_id}")
def new_reset(user_id: str, user: Owner):
    return {"kod": accounts.reset_link(someone(user_id)["id"])}


@app.delete("/api/sprava/ucet/{user_id}")
def remove_account(user_id: str, user: Owner):
    accounts.remove(someone(user_id)["id"])
    pending.pop(user_id, None)
    return {"ok": True}


@app.post("/api/sprava/zaloha")
def backup(body: PasswordIn, user: Owner):
    accounts.confirm(user, body.heslo)
    return download(storage.everything(), "naysay-zaloha")


@app.post("/api/odhlaseni")
def logout(request: Request):
    accounts.close_session(request.cookies.get(COOKIE, ""))
    return no_cookie()


@app.post("/api/klic")
def set_key(body: KeyIn, user: User):
    key = body.klic.strip()
    verified = research.check_key(key)
    accounts.keys[user["id"]] = key
    return {"overeno": verified}


@app.delete("/api/klic")
def del_key(user: User):
    accounts.keys.pop(user["id"], None)
    return {"ok": True}


@app.post("/api/obnovit")
def refresh():
    if not provoz.on() or provoz.limiter.ok(("obnovit",), 1, 300):
        cache.expire()
    return {"ok": True}


# --- moje akcie ---------------------------------------------------------

class BuyIn(BaseModel):
    ticker: str = Field(max_length=15)
    castka: float = Field(gt=0, le=1e9)


class EntryIn(BaseModel):
    ticker: str = Field(max_length=15)
    typ: Literal["sleduji", "mam"] = "sleduji"
    horizont: str
    tema: str | None = None
    castka: float | None = Field(None, gt=0, le=1e9)
    datum: date | None = None
    duvod: str = Field("", max_length=1000)
    hranice: int | None = Field(None, ge=5, le=90)


class EntryChange(BaseModel):
    typ: Literal["mam", "prodano"] | None = None
    castka: float | None = Field(None, gt=0, le=1e9)
    datum: date | None = None
    prodano: date | None = None
    duvod: str | None = Field(None, max_length=1000)
    hranice: int | None = Field(None, ge=5, le=90)


class SettingsIn(BaseModel):
    fondy: float = Field(ge=0, le=1e10)


class PlanIn(BaseModel):
    ted: float = Field(ge=0, le=1e10)
    mesicne: float = Field(ge=0, le=1e8)
    roky: int = Field(ge=1, le=50)
    cil: float | None = Field(None, gt=0, le=1e12)
    poplatek: float = Field(0.2, ge=0, le=5)  # procent ročně


def past(d: date | None) -> date:
    d = d or date.today()
    if d > date.today() or d.year < 1990:
        raise HTTPException(400, tx("Datum musí být v minulosti."))
    return d


def price_history(tickers: list[str], since: str) -> tuple[pd.DataFrame, dict[str, str | None]]:
    """Ceny a kurzy v původních měnách. Začíná o dva roky dřív, aby šlo spočítat riziko."""
    start = min(pd.Timestamp(since) - pd.Timedelta(days=10), pd.Timestamp.today() - pd.DateOffset(years=2)).date().isoformat()
    others = sorted(set(tickers) - set(all_tickers()))
    info = load_info(all_tickers())[0] if len(others) < len(tickers) else {}
    if others:  # po jedné sdílí paměť se stránkou firmy, víc najednou je rychlejší jedním dotazem
        info = {**info, **(load_info(others)[0] if len(others) > 2 else {k: v for t in others for k, v in load_info([t])[0].items()})}
    cur = {t: portfolio.currency_of(t, info.get(t)) for t in tickers}
    need = sorted({*tickers, BENCHMARK, *filter(None, map(portfolio.pair, ["USD", *cur.values()]))})
    hist, _ = cache.get(("historie", start, *need), 1800, lambda: feed.history(need, start))
    return hist, cur


def own_series(tickers: list[str], since: str) -> tuple[dict[str, pd.Series], pd.Series]:
    """Ceny v měně člověka pro firmy i světový fond."""
    hist, cur = price_history(tickers, since)
    return {t: portfolio.in_base(hist, t, cur[t]) for t in tickers}, portfolio.in_base(hist, BENCHMARK, "USD")


def journal(user: dict) -> list[dict]:
    """Deník s částkami v měně, kterou má člověk právě zvolenou."""
    entries = storage.journal(user["id"])
    pairs = sorted({p for e in entries if e.get("castka") and (p := portfolio.pair(e.get("mena") or "CZK"))})
    if not pairs:
        return entries
    start = (date.fromisoformat(min(e["datum"] for e in entries)) - timedelta(days=12)).isoformat()
    fx, _ = cache.get(("historie", start, *pairs), 21600, lambda: feed.history(pairs, start))
    try:
        return portfolio.converted(entries, fx)
    except ValueError as e:
        raise sources.SourceError(tx("Yahoo Finance nevrátilo kurzy měn.")) from e


def funds_of(user: dict) -> float:
    saved = storage.settings(user["id"])
    p = portfolio.pair(saved["fondy_mena"])
    if not p or not saved["fondy"]:
        return saved["fondy"]
    start = (date.today() - timedelta(days=15)).isoformat()
    fx, _ = cache.get(("historie", start, p), 21600, lambda: feed.history([p], start))
    if p not in fx:
        raise sources.SourceError(tx("Yahoo Finance nevrátilo kurzy měn."))
    return saved["fondy"] * float(fx[p].dropna().iloc[-1])


def current_verdict(ticker: str, horizon: str, theme: str | None) -> str | None:
    try:
        row = firm_data(ticker, theme)[5]
        return row["zavery"][horizon]["zaver"]
    except (HTTPException, sources.SourceError, KeyError):
        return None


def warm_prices(tickers: list[str]) -> None:
    """Ceny více firem mimo výběr stáhne jedním dotazem místo jednoho na každou."""
    known = set(all_tickers()) | {t for t in tickers if (old := cache.data.get(("cena", t))) and time.time() - old[1] < 1800}
    if len(missing := [t for t in tickers if t not in known]) < 2:
        return
    try:
        px, vol = feed.prices([*missing, BENCHMARK])
    except sources.SourceError:
        return
    for t in missing:
        if t in px and BENCHMARK in px:
            both = [t, BENCHMARK]
            cache.get(("cena", t), 1800, lambda: (px[both], vol[both]))


def my_view(user: dict) -> dict:
    entries, funds = journal(user), funds_of(user)
    if not entries:
        return portfolio.build([], {}, pd.Series(dtype=float), funds, {}, {})
    tickers = sorted({e["ticker"] for e in entries})
    series, world = own_series(tickers, min(e["datum"] for e in entries))
    view = portfolio.build(entries, series, world, funds, {}, {t: tx(THEMES[th]["nazev"]) if (th := main_theme(t)) else None for t in tickers})
    # Závěr se porovnává na stejnou dobu, na jakou byl uložen.
    warm_prices(sorted({r["ticker"] for r in view["zaznamy"] if r["typ"] != "prodano"}))
    verdicts, new = {}, {}
    for r in view["zaznamy"]:
        if r["typ"] != "prodano":
            k = (r["ticker"], r["horizont"], r.get("tema"))
            if k not in verdicts:
                verdicts[k] = current_verdict(*k)
            r["zaver_ted"] = verdicts[k]
            if not r["zaver"] and r["zaver_ted"]:
                r |= new.setdefault(r["id"], {"zaver": r["zaver_ted"], "verze": sc.VERSION})
            r["upozorneni"] = portfolio.watch(r, r["zisk"], r["zaver_ted"], r["podil"], date.today())
    if new:
        storage.first_verdicts(user["id"], new)
    return view


@app.get("/api/moje")
def get_mine(user: User):
    view = my_view(user)
    order = {"mam": 0, "sleduji": 1, "prodano": 2}
    view["zaznamy"].sort(key=lambda r: (order[r["typ"]], -len(r["upozorneni"]), -(r["hodnota"] or 0)))
    return clean(view)


@app.get("/api/vyvoj")
def growth_in_time(user: User):
    """Hodnota dnešních akcií den po dni a co by za stejné peníze udělal světový fond."""
    entries = [e for e in journal(user) if e["typ"] == "mam" and e.get("castka")]
    if not entries:
        return {"dny": []}
    held, world = own_series(sorted({e["ticker"] for e in entries}), min(e["datum"] for e in entries))
    return clean(portfolio.timeline(entries, held, world))


@app.get("/api/rozlozeni")
def allocation(user: User):
    entries, funds = journal(user), funds_of(user)
    held = sorted({e["ticker"] for e in entries if e["typ"] == "mam"})
    if not held:
        return {"obory": [], "zeme": [], "meny": [], "hlavni": None, "fondy": 0, "rozpocteno": False, "chybi": []}
    series, world = own_series(sorted({e["ticker"] for e in entries}), min(e["datum"] for e in entries))
    view = portfolio.build(entries, series, world, funds, {}, {})
    info, _ = load_info(held)
    if not info:
        raise HTTPException(503, tx("Yahoo Finance teď neodpovídá, rozložení ukážu příště."))
    try:
        sectors = cache.get("obory_sveta", 86400, feed.world_sectors)[0]
    except sources.SourceError:
        sectors = {}
    total = view["souhrn"]["celkem"]
    return clean(rozlozeni.build(view["zaznamy"], funds / total if total else 0, info, sectors))


def load_events(t):
    return cache.get_full(("udalosti", t), 21600, lambda: feed.events(t), lambda d: d.get("uplne", True))[0]


def many(fn, tickers: list[str]) -> dict:
    """Zeptá se na více firem najednou. Které zdroj nevrátí, ty ve výsledku chybí."""
    def one(t):
        try:
            return fn(t)
        except sources.SourceError:
            return None

    with ThreadPoolExecutor(5) as pool:
        return {t: d for t, d in zip(tickers, pool.map(one, tickers)) if d}


@app.get("/api/jazyky")
def languages():
    return jazyk.listing()


@app.get("/api/dividendy")
def dividends(user: User):
    entries = [e for e in journal(user) if e["typ"] != "sleduji"]
    if not entries:
        return dividendy.build([], {}, {}, None, {}, {})
    tickers, since = sorted({e["ticker"] for e in entries}), min(e["datum"] for e in entries)
    held = sorted({e["ticker"] for e in entries if e["typ"] == "mam"})
    hist, cur = price_history(tickers, since)
    # Dva roky zpět, aby byl vidět celý loňský rok, a pár dní před nákupem kvůli ceně v den nákupu.
    start = min(pd.Timestamp(since) - pd.Timedelta(days=10), pd.Timestamp.today() - pd.DateOffset(years=2)).date().isoformat()
    paid = many(lambda t: cache.get(("dividendy", t, start), 21600, lambda: feed.payouts(t, start))[0], tickers)
    known = {t: d.get("dividenda_kdy") for t, d in many(load_events, [t for t in held if paid.get(t, {}).get("vyplaty")]).items()}
    convert = lambda t, s: portfolio.in_base(hist.drop(columns=t, errors="ignore").join(s.rename(t), how="outer").ffill(), t, cur[t])
    units = {t: convert(t, pd.Series(1.0, index=hist.index)) for t in paid}

    def rate(t, d):
        s = units[t].loc[: pd.Timestamp(d)]
        return float(s.iloc[-1]) if len(s) else None

    info, _ = load_info(held)
    return clean(dividendy.build(entries, {t: p["vyplaty"] for t, p in paid.items()}, {t: convert(t, p["ceny"]) for t, p in paid.items()}, rate, info, known))


class SeenIn(BaseModel):
    ticker: str = Field(max_length=15)
    klice: list[Annotated[str, Field(max_length=80)]] = Field(max_length=50)


@app.get("/api/zmeny")
def changes(user: User):
    entries = storage.journal(user["id"])
    active = sorted({e["ticker"] for e in entries if e["typ"] != "prodano"})
    if not active:
        return {"firmy": [], "prijde": [], "bez_dat": [], "celkem": 0}
    series, _ = own_series(sorted({e["ticker"] for e in entries}), min(e["datum"] for e in entries))

    found = many(load_events, active)
    return clean(zmeny.build(entries, found, series, storage.seen(user["id"])))


@app.post("/api/zmeny/videno")
def changes_seen(body: SeenIn, user: User):
    if body.ticker not in {e["ticker"] for e in storage.journal(user["id"])}:
        raise HTTPException(404, tx("Takovou firmu u sebe nemáš."))
    storage.mark_seen(user["id"], body.ticker, body.klice)
    return {"ok": True}


@app.post("/api/moje")
def add_mine(body: EntryIn, user: User):
    if body.horizont not in sc.HORIZONS:
        raise HTTPException(400, tx("Neznámý horizont."))
    if body.typ == "mam" and not body.castka:
        raise HTTPException(400, tx("Doplň, kolik to stálo."))
    when = past(body.datum)
    found = firm_data(body.ticker, body.tema)
    t, row = found[0], found[5]
    for old in storage.journal(user["id"]):
        if old["typ"] == "sleduji" and old["ticker"] == t:  # koupená nebo znovu uložená firma nahradí sledování
            storage.delete_entry(user["id"], old["id"])
    storage.add_entry(user["id"], {"verze": sc.VERSION, "ticker": t, "nazev": row["nazev"], "tema": row["tema"], "typ": body.typ, "datum": when.isoformat(), "horizont": body.horizont,
                                   "zaver": row["zavery"][body.horizont]["zaver"], "castka": body.castka, "mena": jazyk.base(), "duvod": body.duvod.strip(), "hranice": body.hranice})
    return {"ok": True}


@app.patch("/api/moje/{entry_id}")
def change_mine(entry_id: str, body: EntryChange, user: User):
    entry = next((e for e in storage.journal(user["id"]) if e["id"] == entry_id), None)
    if not entry:
        raise HTTPException(404, tx("Tenhle záznam už neexistuje."))
    changes = body.model_dump(exclude_unset=True, exclude_none=True, mode="json")
    if body.castka:
        changes["mena"] = jazyk.base()
    if body.typ == "mam":
        if not (body.castka or entry["castka"]):
            raise HTTPException(400, tx("Doplň, kolik to stálo."))
        changes["datum"] = past(body.datum).isoformat()
    elif body.datum:
        past(body.datum)
    if body.typ == "prodano":
        end = past(body.prodano)
        if entry["typ"] != "mam" or end.isoformat() < entry["datum"]:
            raise HTTPException(400, tx("Prodej nemůže být dřív než nákup."))
        changes["prodano"] = end.isoformat()
    storage.update_entry(user["id"], entry_id, changes)
    return {"ok": True}


@app.delete("/api/moje/{entry_id}")
def del_mine(entry_id: str, user: User):
    storage.delete_entry(user["id"], entry_id)
    return {"ok": True}


# --- nákupy od brokera ----------------------------------------------------

pending: dict[str, dict] = {}  # rozpracované náhledy, jeden na účet, jen v paměti


class T212In(BaseModel):
    klic: str = Field("", max_length=300)
    tajne: str = Field("", max_length=300)


class FixIn(BaseModel):
    nahled: str = Field(max_length=40)
    klic: str = Field(max_length=100)
    ticker: str = Field(max_length=15)


class SaveIn(BaseModel):
    nahled: str = Field(max_length=40)
    vynechat: list[str] = Field(max_length=5000)
    fondy: bool = False


@app.exception_handler(importy.ImportFailed)
def import_failed(_, e):
    return JSONResponse({"detail": str(e)}, 400)


def import_preview(user: dict) -> dict:
    p = pending[user["id"]]
    b = p["broker"]
    p["firmy"] = importy.plan(p["operace"], b["tickery"], feed, check=not DEMO)
    p["mena"], entries = jazyk.base(), journal(user)
    p["castky"] = {e["id"]: e["castka"] for e in entries if e.get("castka")}
    known = {(e["zdroj"]["nakup"]) for e in entries if e.get("zdroj")}
    gone = {d[0] for d in b["smazane"]}
    rows, funds = [], []
    for f in p["firmy"]:
        held = [x for x in f["casti"] if not x["prodej"]]
        if f["druh"] == "fond":
            if held:
                funds.append({"nazev": f["nazev"], "hodnota": f["hodnota"]})
            continue
        ids = {x["nakup"] for x in f["casti"]}
        rows.append({k: f[k] for k in ("klic", "symbol", "nazev", "ticker", "nakupu", "prodeju", "chybi_nakup", "nesedi")}
                    | {"vlozeno": sum(x["castka"] for x in held), "prodano": not held, "novych": len(ids - known - gone), "vynechat": f["klic"] in b["vynechane"],
                       "zapsane": bool(f["ticker"]) and any(importy.twin(x, f["ticker"], entries, p["castky"]) for x in f["casti"])})
    return clean({"nahled": p["id"], "broker": p["zdroj"], "nove": p["nove"], "preskoceno": p["preskoceno"], "firmy": rows, "fondy": funds,
                  "fondy_celkem": sum(f["hodnota"] or 0 for f in funds), "fondy_ted": funds_of(user)})


def start_import(user: dict, broker: str, found: list[dict], skipped: int) -> dict:
    b = storage.broker(user["id"])
    ops = importy.merge(b["operace"], found)
    pending[user["id"]] = {"id": secrets.token_hex(12), "zdroj": broker, "broker": b, "operace": ops, "nove": len(ops) - len(b["operace"]), "preskoceno": skipped}
    return import_preview(user)


def current_import(user: dict, token: str) -> dict:
    p = pending.get(user["id"])
    if not p or p["id"] != token:
        raise HTTPException(409, tx("Náhled už neplatí. Nahraj soubor znovu."))
    return p


async def small_body(request: Request) -> bytes:
    data = bytearray()
    async for part in request.stream():
        data += part
        if len(data) > importy.MAX_FILE:
            raise HTTPException(413, tx("Soubor je moc velký. Výpis od brokera mívá nejvýš pár megabajtů."))
    return bytes(data)


@app.post("/api/import/soubor")
def import_file(user: User, raw: Annotated[bytes, Depends(small_body)], jmeno: str = "", mena: str | None = None):
    if mena and mena not in jazyk.CURRENCIES:
        raise HTTPException(400, tx("Takovou měnu účtu neznám."))
    try:
        return start_import(user, *importy.read(raw, jmeno[:200], mena))
    except importy.NeedCurrency:
        return {"chybi_mena": True}


@app.post("/api/import/trading212")
def import_t212(body: T212In, user: User):
    """Klíč zůstává jen v paměti, stejně jako u Clauda."""
    pair = (body.klic.strip(), body.tajne.strip()) if body.klic.strip() else accounts.t212.get(user["id"])
    if not pair or not all(pair):
        raise HTTPException(400, tx("Vlož klíč i jeho tajnou část."))
    if not all(x.isascii() and x.isprintable() for x in pair):
        raise HTTPException(400, tx("Klíč obsahuje znaky, které do něj nepatří. Zkopíruj ho znovu."))
    found, skipped = importy.trading212(*pair)
    accounts.t212[user["id"]] = pair
    if not found:
        raise HTTPException(400, tx("Na účtu Trading 212 není žádný uskutečněný nákup."))
    return start_import(user, importy.T212, found, skipped)


@app.delete("/api/import/trading212")
def forget_t212(user: User):
    accounts.t212.pop(user["id"], None)
    return {"ok": True}


@app.post("/api/import/oprava")
def import_fix(body: FixIn, user: User):
    p, t = current_import(user, body.nahled), body.ticker.upper()
    if not TICKER.match(t) or body.klic not in {f["klic"] for f in p["firmy"]}:
        raise HTTPException(400, tx("Takovou firmu neznám."))
    p["broker"]["tickery"][body.klic] = t
    return import_preview(user)


@app.post("/api/import/ulozit")
def import_save(body: SaveIn, user: User):
    p = current_import(user, body.nahled)
    skip = set(body.vynechat)
    firms = [f for f in p["firmy"] if f["druh"] == "firma" and f["klic"] not in skip]
    added = storage.save_import(user["id"], {**p["broker"], "operace": p["operace"], "vynechane": sorted(skip)}, lambda j, gone: importy.write_down(j, firms, gone, main_theme, p["mena"], p["castky"]))
    if body.fondy:
        total = sum(f["hodnota"] or 0 for f in p["firmy"] if f["druh"] == "fond")
        storage.save_settings(user["id"], {"fondy": round(total), "fondy_mena": p["mena"]})
    pending.pop(user["id"], None)
    return {"pridano": added}


@app.post("/api/nastaveni")
def set_settings(body: SettingsIn, user: User):
    storage.save_settings(user["id"], {"fondy": body.fondy, "fondy_mena": jazyk.base()})
    return {"ok": True}


@app.post("/api/nakup")
def before_buy(body: BuyIn, user: Visitor):
    """Kontrola před nákupem. Bez účtu ukáže jen riziko samotné firmy."""
    ticker = body.ticker.upper()
    if not TICKER.match(ticker):
        raise HTTPException(400, tx("Ticker obsahuje nepovolené znaky."))
    owned = [e for e in journal(user) if e["typ"] == "mam"] if user else []
    funds = funds_of(user) if user else 0.0
    tickers = sorted({ticker, *(e["ticker"] for e in owned)})
    series, world = own_series(tickers, min([e["datum"] for e in owned], default=date.today().isoformat()))
    values: dict[str, float] = {}
    for e in owned:
        if g := portfolio.growth(series[e["ticker"]], e["datum"]):
            values[e["ticker"]] = values.get(e["ticker"], 0) + e["castka"] * g
    return clean(portfolio.before_buy(ticker, body.castka, series, world, values, funds))


@app.post("/api/plan")
def plan(body: PlanIn):
    def run(mean, fee=body.poplatek):
        return portfolio.simulate(body.ted, body.mesicne, body.roky, body.cil, (1 + mean) * (1 - fee / 100) - 1, portfolio.WORLD_SD)

    main = run(portfolio.REAL_RETURN)
    return main | {
        "opatrne": run(portfolio.CAUTIOUS_RETURN), "stoji_poplatek": run(portfolio.REAL_RETURN, 0)["roky"][-1][1] - main["roky"][-1][1],
        "vynos": portfolio.REAL_RETURN, "vynos_opatrny": portfolio.CAUTIOUS_RETURN, "kolisavost": portfolio.WORLD_SD}


@app.get("/api/skore")
def scoreboard():
    snaps = [s for s in storage.snapshots() if s["verze"] == sc.VERSION]
    if not snaps:
        return {"od": None, "tydnu": 0, "zaveru": 0, "horizonty": {}}
    series, world = own_series(sorted({t for s in snaps for t in s["zavery"]}), snaps[0]["den"])
    return clean({"od": snaps[0]["den"], "tydnu": len(snaps), "zaveru": sum(len(s["zavery"]) for s in snaps),
                  "horizonty": portfolio.score(snaps, series, world, sc.HORIZONS)})


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


app.mount("/", StaticFiles(directory=WEB))

if __name__ == "__main__":
    import uvicorn

    import prostredi

    prostredi.load()
    provoz.check()
    port = int(os.environ.get("PORT", 8000))
    if not provoz.on() and os.environ.get("AKCIE_NO_BROWSER") != "1":
        threading.Timer(1.5, webbrowser.open, [f"http://localhost:{port}"]).start()
    uvicorn.run(app, host="0.0.0.0" if provoz.on() else "127.0.0.1", port=port, log_level="warning", server_header=False)
