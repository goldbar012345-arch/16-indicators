#!/usr/bin/env python3
"""Build site/logo/<code>.png from each company's website favicon.
Company websites come from Wikidata (Tokyo Stock Exchange ticker -> official website).
Codes without a logo get an initial-letter circle on the page."""
import json, os, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "site", "logo")
UA = {"User-Agent": "t16-logo-builder/1.0 (GitHub Actions)"}
Q = """SELECT ?t ?w WHERE { ?c p:P414 ?s . ?s ps:P414 wd:Q217475 ; pq:P249 ?t . ?c wdt:P856 ?w . }"""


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
    print("websites found:", len(site), "of", len(codes))
    for c in ("8058", "8001", "8031", "7203", "9104"):
        print("  sample", c, site.get(c))
    os.makedirs(OUT, exist_ok=True)
    ok = {}; errs = {}
    EXT = {"image/png": "png", "image/x-icon": "ico", "image/vnd.microsoft.icon": "ico", "image/jpeg": "jpg", "image/gif": "gif", "image/svg+xml": "svg", "image/webp": "webp"}

    def job(item):
        code, host = item
        h = urllib.parse.quote(host)
        for url in (f"https://www.google.com/s2/favicons?domain={h}&sz=128", f"https://icons.duckduckgo.com/ip3/{h}.ico"):
            for attempt in range(3):
                try:
                    st, ct, data = get(url)
                    ext = EXT.get(ct.split(";")[0].strip())
                    if st == 200 and ext and len(data) > 200:
                        with open(os.path.join(OUT, f"{code}.{ext}"), "wb") as f:
                            f.write(data)
                        ok[code] = ext
                        return
                    errs[code] = f"{st} {ct} {len(data)}"
                    break
                except urllib.error.HTTPError as e:
                    errs[code] = f"HTTP {e.code}"
                    if e.code == 429:
                        time.sleep(5 * (attempt + 1)); continue
                    break
                except Exception as e:
                    errs[code] = str(e)[:60]
                    time.sleep(1)

    with ThreadPoolExecutor(4) as ex:
        list(ex.map(job, sorted(site.items())))
    for fn in os.listdir(OUT):
        c, _, e = fn.rpartition(".")
        if fn != "index.json" and ok.get(c) != e:
            os.remove(os.path.join(OUT, fn))
    with open(os.path.join(OUT, "index.json"), "w") as f:
        json.dump(ok, f, separators=(",", ":"), sort_keys=True)
    import collections
    print("logos saved:", len(ok), "failed:", collections.Counter(v.split(" ")[0] + " " + v.split(" ")[1] if v.startswith("HTTP") else v[:30] for c, v in errs.items() if c not in ok).most_common(5))
    for c in ("8058", "8001", "8031", "7203", "9104"):
        print("  result", c, ok.get(c), errs.get(c))


if __name__ == "__main__":
    main()
