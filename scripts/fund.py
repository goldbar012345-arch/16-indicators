#!/usr/bin/env python3
"""Fundamentals for every stock -> site/fund/<code>.json
 q: per-share numbers from Yahoo's quote API (EPS actual/forecast, BPS, dividend per share actual/forecast, shares)
 a: last 4 fiscal years, k: last 5 quarters (revenue, operating income, net income, equity, assets, operating CF, FCF)
Values are in yen; the page computes PER/PBR/yield from the live price."""
import json, os, sys, time, datetime, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch_all import ROOT
from live import session
from sym import sym, code_of

OUT = os.path.join(ROOT, "site", "fund")
A = {"rev": "TotalRevenue", "oi": "OperatingIncome", "ni": "NetIncome", "eq": "StockholdersEquity",
     "ta": "TotalAssets", "ocf": "OperatingCashFlow", "fcf": "FreeCashFlow"}
K = {"rev": "TotalRevenue", "oi": "OperatingIncome", "ni": "NetIncome"}
QF = "epsTrailingTwelveMonths,epsForward,bookValue,trailingAnnualDividendRate,dividendRate,sharesOutstanding,financialCurrency"
UA = {"User-Agent": "Mozilla/5.0"}


def per_share(codes):
    out = {}
    try:
        op, crumb = session()
    except Exception as e:
        print("crumb failed:", e); return out
    for i in range(0, len(codes), 150):
        syms = ",".join(sym(c) for c in codes[i:i + 150])
        url = f"https://query1.finance.yahoo.com/v7/finance/quote?fields={QF}&symbols={syms}&crumb={urllib.parse.quote(crumb)}"
        for t in range(3):
            try:
                for x in json.load(op.open(url, timeout=30))["quoteResponse"]["result"]:
                    g = lambda k: (round(float(x[k]), 2) if isinstance(x.get(k), (int, float)) else None)
                    out[code_of(x["symbol"])] = {"eps": g("epsTrailingTwelveMonths"), "epsf": g("epsForward"), "bps": g("bookValue"),
                                             "dps": g("trailingAnnualDividendRate"), "dpsf": g("dividendRate"),
                                             "sh": int(x["sharesOutstanding"]) if x.get("sharesOutstanding") else None}
                break
            except Exception as e:
                print("  quote retry", i, e); time.sleep(3 * (t + 1))
        time.sleep(0.4)
    return out


def series(code):
    types = [f"annual{v}" for v in A.values()] + [f"quarterly{v}" for v in K.values()]
    url = (f"https://query2.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/{sym(code)}?"
           f"type={','.join(types)}&period1=1420070400&period2={int(time.time())}")
    for t in range(3):
        try:
            res = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30))["timeseries"]["result"]
            break
        except Exception as e:
            if t == 2: return None
            time.sleep(2 * (t + 1))
    raw = {}
    for r in res:
        ty = r["meta"]["type"][0]
        raw[ty] = {x["asOfDate"]: x["reportedValue"]["raw"] for x in (r.get(ty) or []) if x and x.get("reportedValue")}

    def table(prefix, m, n):
        ds = sorted({d for k in m.values() for d in raw.get(prefix + k, {})})[-n:]
        if not ds: return None
        return {"d": ds, **{s: [(lambda v: None if v is None else int(v))(raw.get(prefix + k, {}).get(d)) for d in ds] for s, k in m.items()}}
    return {"a": table("annual", A, 4), "k": table("quarterly", K, 5)}


def main():
    codes = [x[0] for x in json.load(open(os.path.join(ROOT, "site", "stocks.json"), encoding="utf-8"))]
    if len(sys.argv) > 1: codes = codes[: int(sys.argv[1])]
    os.makedirs(OUT, exist_ok=True)
    q = per_share(codes); print("per-share:", len(q))
    ok = [0]; t0 = time.time()

    def job(code):
        s = series(code) or {}
        o = {"q": q.get(code), "a": s.get("a"), "k": s.get("k")}
        if not (o["q"] or o["a"] or o["k"]): return
        old = os.path.join(OUT, f"{code}.json")
        with open(old, "w") as f:
            json.dump(o, f, separators=(",", ":"))
        ok[0] += 1

    with ThreadPoolExecutor(6) as ex:
        for i, _ in enumerate(ex.map(job, codes)):
            if i % 500 == 0: print(i, len(codes), f"{time.time() - t0:.0f}s", flush=True)
    with open(os.path.join(OUT, "_u.json"), "w") as f:
        json.dump({"u": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "n": ok[0]}, f)
    print("saved", ok[0], "of", len(codes), f"{time.time() - t0:.0f}s")
    if ok[0] < len(codes) * 0.5: raise SystemExit("too many failures")


if __name__ == "__main__":
    main()
