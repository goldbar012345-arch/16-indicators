#!/usr/bin/env python3
"""Build site/logo/<code>.png from each company's website favicon.
Company websites come from Wikidata (TSE / NYSE / NASDAQ ticker -> official website), then Yahoo company profiles.
Codes without a logo get an initial-letter circle on the page."""
import json, os, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "site", "logo")
UA = {"User-Agent": "t16-logo-builder/1.0 (GitHub Actions)"}
# 東証・NYSE・NASDAQ のティッカー -> 公式サイト（日本のコードは数字始まりなので米国のティッカーと重ならない）
Q = """SELECT ?t ?w WHERE { VALUES ?ex { wd:Q217475 wd:Q13677 wd:Q82059 } ?c p:P414 ?s . ?s ps:P414 ?ex ; pq:P249 ?t . ?c wdt:P856 ?w . }"""


def get(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.headers.get("Content-Type", ""), r.read()


def main():
    codes = {x[0] for x in json.load(open(os.path.join(ROOT, "site", "stocks.json"), encoding="utf-8"))}
    _, _, body = get("https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(Q), 120)
    site = {}
    for b in json.loads(body)["results"]["bindings"]:
        t = b["t"]["value"].strip().upper()
        if t in codes and t not in site:
            host = urllib.parse.urlparse(b["w"]["value"]).hostname or ""
            if host:
                site[t] = host[4:] if host.startswith("www.") else host
    print("websites from Wikidata:", len(site))
    # fill the rest from Yahoo's company profile (needs a session crumb)
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from live import session
        op, crumb = session()
        miss = sorted(codes - set(site))

        def prof(code):
            for attempt in range(3):
                try:
                    url = f"https://query2.finance.yahoo.com/v10/finance/quoteSummary/{__import__("sym").sym(code)}?modules=assetProfile&crumb={urllib.parse.quote(crumb)}"
                    j = json.load(op.open(url, timeout=20))
                    w = (((j.get("quoteSummary") or {}).get("result") or [{}])[0].get("assetProfile") or {}).get("website") or ""
                    host = urllib.parse.urlparse(w if "://" in w else "https://" + w).hostname or "" if w else ""
                    return code, host
                except Exception:
                    time.sleep(2 * (attempt + 1))
            return code, ""

        with ThreadPoolExecutor(6) as ex:
            for code, host in ex.map(prof, miss):
                if host:
                    site[code] = host[4:] if host.startswith("www.") else host
        print("websites after Yahoo profiles:", len(site))
    except Exception as e:
        print("yahoo profile step failed:", e)
    print("websites found:", len(site), "of", len(codes))
    for c in ("8058", "8001", "8031", "7203", "9104"):
        print("  sample", c, site.get(c))
    os.makedirs(OUT, exist_ok=True)
    ok = {}; errs = {}
    EXT = {"image/png": "png", "image/x-icon": "ico", "image/vnd.microsoft.icon": "ico", "image/jpeg": "jpg", "image/gif": "gif", "image/svg+xml": "svg", "image/webp": "webp"}

    import re
    from html.parser import HTMLParser

    class Icons(HTMLParser):
        def __init__(self):
            super().__init__(); self.found = []
        def handle_starttag(self, tag, a):
            if tag != "link":
                return
            a = dict(a); rel = (a.get("rel") or "").lower(); href = a.get("href")
            if href and "icon" in rel:
                m = re.match(r"(\d+)x(\d+)", a.get("sizes") or "")
                size = int(m.group(1)) if m else (180 if "apple" in rel else 32)
                self.found.append((size, href))

    def fetch_img(url):
        st, ct, data = get(url, 20)
        ext = EXT.get(ct.split(";")[0].strip())
        if not ext and url.lower().endswith(".ico") and data[:4] == b"\x00\x00\x01\x00":
            ext = "ico"
        if st == 200 and ext and len(data) > 200:
            return ext, data
        return None

    def job(item):
        code, host = item
        cands = []
        for base in (f"https://www.{host}", f"https://{host}"):
            try:
                st, ct, html = get(base + "/", 20)
                p = Icons(); p.feed(html[:300000].decode("utf-8", "ignore"))
                cands += [urllib.parse.urljoin(base + "/", h) for _, h in sorted(p.found, reverse=True)]
                cands += [base + "/apple-touch-icon.png", base + "/favicon.ico"]
                break
            except Exception as e:
                errs[code] = "site " + str(e)[:40]
        h = urllib.parse.quote(host)
        cands += [f"https://www.google.com/s2/favicons?domain=www.{h}&sz=128", f"https://www.google.com/s2/favicons?domain={h}&sz=128"]
        for url in cands:
            try:
                r = fetch_img(url)
                if r:
                    ext, data = r
                    if ext == "svg" and b"<script" in data.lower():
                        continue
                    with open(os.path.join(OUT, f"{code}.{ext}"), "wb") as f:
                        f.write(data)
                    ok[code] = ext
                    return
            except Exception as e:
                errs[code] = str(e)[:60]

    with ThreadPoolExecutor(16) as ex:
        list(ex.map(job, sorted(site.items())))
    for fn in os.listdir(OUT):
        c, _, e = fn.rpartition(".")
        if fn != "index.json" and ok.get(c) != e:
            os.remove(os.path.join(OUT, fn))
    with open(os.path.join(OUT, "index.json"), "w") as f:
        json.dump(ok, f, separators=(",", ":"), sort_keys=True)
    import collections
    print("logos saved:", len(ok), "failed:", collections.Counter(v.split(" ")[0] + " " + v.split(" ")[1] if v.startswith("HTTP") else v[:30] for c, v in errs.items() if c not in ok).most_common(5))
    for c in ("8058", "8001", "8031", "7203", "9104", "AAPL", "NVDA", "1449", "1771"):
        print("  result", c, ok.get(c), errs.get(c))


if __name__ == "__main__":
    main()
