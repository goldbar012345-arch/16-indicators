#!/usr/bin/env python3
"""During trading hours, fetch quotes for every stock about once a minute and
force-push them as live.json to the `live` branch (one commit, no history).
usage: python3 scripts/live.py END_HHMM   (JST; stops at that time)"""
import json, os, subprocess, sys, time, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch_all import ROOT
from sym import sym, code_of, is_us
import http.cookiejar, urllib.request, urllib.parse

JST = datetime.timezone(datetime.timedelta(hours=9))
FIELDS = "regularMarketTime,regularMarketOpen,regularMarketDayHigh,regularMarketDayLow,regularMarketPrice,regularMarketVolume"


def session():
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.addheaders = [("User-Agent", "Mozilla/5.0")]
    try:
        op.open("https://fc.yahoo.com", timeout=20)
    except Exception:
        pass
    crumb = op.open("https://query1.finance.yahoo.com/v1/test/getcrumb", timeout=20).read().decode().strip()
    return op, crumb


def r2(x):
    return round(x, 1) if abs(x - round(x)) > 1e-6 else int(round(x))


def quotes(op, crumb, codes):
    out = {}
    for i in range(0, len(codes), 150):
        syms = ",".join(sym(c) for c in codes[i:i + 150])
        url = f"https://query1.finance.yahoo.com/v7/finance/quote?fields={FIELDS}&symbols={syms}&crumb={urllib.parse.quote(crumb)}"
        res = json.load(op.open(url, timeout=30))["quoteResponse"]["result"]
        for x in res:
            try:
                v = [x["regularMarketTime"], x["regularMarketOpen"], x["regularMarketDayHigh"],
                     x["regularMarketDayLow"], x["regularMarketPrice"], x.get("regularMarketVolume") or 0]
            except KeyError:
                continue
            if None in v[:5] or not v[1]:
                continue
            out[code_of(x["symbol"])] = [int(v[0])] + [r2(float(a)) for a in v[1:5]] + [int(v[5])]
        time.sleep(0.3)
    return out


def git(*a, cwd):
    subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True)


def main():
    end = sys.argv[1] if len(sys.argv) > 1 else "1535"
    # 米国株は東京の取引時間と重ならないので、場中の速報は日本の銘柄だけ
    codes = [x[0] for x in json.load(open(os.path.join(ROOT, "site", "stocks.json"), encoding="utf-8"))]
    codes = [c for c in codes if not is_us(c)]
    wt = os.path.join(ROOT, "_live")
    os.makedirs(wt, exist_ok=True)
    git("init", "-q", "-b", "live", cwd=wt)
    git("config", "user.name", "github-actions[bot]", cwd=wt)
    git("config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com", cwd=wt)
    url = subprocess.run(["git", "remote", "get-url", "origin"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    git("remote", "add", "origin", url, cwd=wt)
    # reuse the checkout's auth header
    hdr = subprocess.run(["git", "config", "--get-regexp", r"http\..*\.extraheader"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    if hdr:
        k, v = hdr.split(" ", 1)
        git("config", k, v, cwd=wt)
    op, crumb = session()
    n = 0; fails = 0
    hist = {}  # code -> [[quote_time, price, cum_volume], ...] for today
    day = None; last_flush = 0
    os.makedirs(os.path.join(wt, "m"), exist_ok=True)
    while datetime.datetime.now(JST).strftime("%H%M") < end:
        t0 = time.time()
        try:
            q = quotes(op, crumb, codes)
            if len(q) < len(codes) * 0.3:
                raise RuntimeError(f"only {len(q)} quotes")
            today = datetime.datetime.now(JST).strftime("%Y-%m-%d")
            if today != day:
                hist = {}; day = today
            for c, v in q.items():
                if datetime.datetime.fromtimestamp(v[0], JST).strftime("%Y-%m-%d") != today:
                    continue
                h = hist.setdefault(c, [])
                if not h or h[-1][0] != v[0]:
                    h.append([v[0], v[4], v[5]])
            if time.time() - last_flush >= 300 or datetime.datetime.now(JST).strftime("%H%M") >= end:
                for c, h in hist.items():
                    with open(os.path.join(wt, "m", f"{c}.json"), "w") as f:
                        json.dump({"d": today, "s": h}, f, separators=(",", ":"))
                git("add", "m", cwd=wt)
                last_flush = time.time()
            with open(os.path.join(wt, "live.json"), "w") as f:
                json.dump({"t": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "q": q}, f, separators=(",", ":"))
            git("add", "live.json", cwd=wt)
            git("commit", "-q", *(["--amend"] if n else []), "-m", "live", cwd=wt)
            git("push", "-q", "-f", "origin", "HEAD:live", cwd=wt)
            n += 1; fails = 0
            print(datetime.datetime.now(JST).strftime("%H:%M:%S"), len(q), "quotes", f"{time.time() - t0:.0f}s", flush=True)
        except Exception as e:
            fails += 1
            print("error:", e, flush=True)
            if fails % 3 == 0:
                try:
                    op, crumb = session()
                except Exception as e2:
                    print("session error:", e2, flush=True)
            if fails > 30:
                raise SystemExit("too many errors")
        time.sleep(max(5, 60 - (time.time() - t0)))
    try:
        for c, h in hist.items():
            with open(os.path.join(wt, "m", f"{c}.json"), "w") as f:
                json.dump({"d": day, "s": h}, f, separators=(",", ":"))
        if hist:
            git("add", "m", cwd=wt)
            git("commit", "-q", "--amend", "-m", "live", cwd=wt)
            git("push", "-q", "-f", "origin", "HEAD:live", cwd=wt)
    except Exception as e:
        print("final flush error:", e)
    print("done", n, "pushes")


if __name__ == "__main__":
    main()
