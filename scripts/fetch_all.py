#!/usr/bin/env python3
"""Fetch daily (2y) and intraday (1m 5d, 5m 1mo, 60m 6mo) bars for every stock in site/stocks.json into cache/all/.
usage: python3 scripts/fetch_all.py [LIMIT]"""
import json, os, sys, time, datetime, threading, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build import fix
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "cache", "all")
JST = 9 * 3600
lock = threading.Lock()
pause = [0.0]


def r2(x):
    return round(x, 1) if abs(x - round(x)) > 1e-6 else int(round(x))


SETS = [("1d", "2y"), ("1m", "5d"), ("5m", "1mo"), ("60m", "6mo")]


def fetch(code, iv="1d", rg="2y"):
    for attempt in range(5):
        with lock:
            wait = pause[0] - time.time()
        if wait > 0:
            time.sleep(wait)
        h = "query1" if attempt % 2 == 0 else "query2"
        url = f"https://{h}.finance.yahoo.com/v8/finance/chart/{code}.T?range={rg}&interval={iv}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                res = json.load(r)["chart"]["result"][0]
            q = res["indicators"]["quote"][0]; rows = []
            for i, t in enumerate(res.get("timestamp") or []):
                v = [q[k][i] for k in ("open", "high", "low", "close", "volume")]
                if None in v[:4]:
                    continue
                if not (v[1] >= max(v[0], v[3]) - 1e-6 and v[2] <= min(v[0], v[3]) + 1e-6):
                    continue
                rows.append([t, r2(v[0]), r2(v[1]), r2(v[2]), r2(v[3]), int(v[4] or 0)])
            return rows
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code == 429:
                with lock:
                    pause[0] = max(pause[0], time.time() + 20 * (attempt + 1))
            time.sleep(2 * (attempt + 1))
        except Exception:
            time.sleep(2 * (attempt + 1))
    return None


def main():
    codes = [x[0] for x in json.load(open(os.path.join(ROOT, "site", "stocks.json"), encoding="utf-8"))]
    if len(sys.argv) > 1:
        codes = codes[: int(sys.argv[1])]
    os.makedirs(DIR, exist_ok=True)
    miss = []; last = [0]; t0 = time.time()

    def job(code):
        o = {}
        for iv, rg in SETS:
            o[iv] = fetch(code, iv, rg) or []
            if iv == "1d" and not o[iv]:
                miss.append(code); return
        fix(o)
        with open(os.path.join(DIR, f"{code}.json"), "w") as f:
            json.dump(o, f, separators=(",", ":"))
        last[0] = max(last[0], o["1d"][-1][0])

    with ThreadPoolExecutor(8) as ex:
        for i, _ in enumerate(ex.map(job, codes)):
            if i % 500 == 0:
                print(i, len(codes), f"{time.time() - t0:.0f}s", flush=True)
    d = datetime.datetime.fromtimestamp(last[0] + JST, datetime.timezone.utc)
    meta = {"u": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "asof": f"{d.month}/{d.day} 終値", "n": len(codes) - len(miss), "miss": sorted(miss)}
    with open(os.path.join(DIR, "_meta.json"), "w") as f:
        json.dump(meta, f, separators=(",", ":"))
    print("done", meta["n"], "ok,", len(miss), "missing", f"{time.time() - t0:.0f}s")
    if meta["n"] < len(codes) * 0.5:
        raise SystemExit("too many failures")


if __name__ == "__main__":
    main()
