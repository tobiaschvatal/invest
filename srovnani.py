"""Vzorek velkých firem ze všech oborů, proti kterému se měří, co je levné. Obnova: python srovnani.py"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

FILE = Path(__file__).with_name("srovnani.json")
FIRMS = """AAPL MSFT GOOGL META ORCL CSCO IBM ACN ADBE CRM TXN QCOM INTC AMAT NVDA AVGO
AMZN HD LOW MCD NKE SBUX TJX BKNG F GM TSLA MAR WMT COST PG KO PEP PM MO MDLZ CL KMB GIS KR TGT DG
JNJ PFE MRK ABBV LLY BMY AMGN GILD UNH CVS CI ELV MDT ABT TMO DHR SYK BSX
XOM CVX COP SLB EOG PSX MPC LIN APD SHW NUE FCX DOW NEM CAT DE HON GE MMM UNP UPS FDX LMT RTX BA EMR ETN ITW WM CSX
NEE DUK SO D AEP EXC T VZ TMUS CMCSA DIS NFLX AMT PLD SPG O EQIX PSA
SAP.DE SIE.DE BAS.DE BMW.DE MBG.DE VOW3.DE DTE.DE DHL.DE MC.PA OR.PA SAN.PA TTE.PA AIR.PA SU.PA AI.PA BN.PA
NESN.SW NOVN.SW ABBN.SW ASML.AS HEIA.AS PHIA.AS SHEL.L AZN.L ULVR.L GSK.L BP.L RIO.L DGE.L
ENEL.MI ENI.MI IBE.MC ITX.MC TEF.MC VOLV-B.ST ATCO-A.ST ERIC-B.ST NOVO-B.CO EQNR.OL CEZ.PR""".split()


def load() -> dict:
    return json.loads(FILE.read_text("utf-8"))


if __name__ == "__main__":
    import quality
    import sources

    info = sources.fetch_info(FIRMS)
    rows = {t: quality.metrics(i) for t, i in info.items()}
    out = {"den": date.today().isoformat(), "firem": len(rows),
           **{k: sorted(round(m[k], 5) for m in rows.values() if m[k] is not None) for k in ("ebitda_ev", "fcf_ev")}}
    FILE.write_text(json.dumps(out), "utf-8")
    print(out["firem"], {k: (len(out[k]), out[k][len(out[k]) // 2]) for k in ("ebitda_ev", "fcf_ev")})
