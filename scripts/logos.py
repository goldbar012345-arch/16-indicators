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
    os.makedirs(OUT, exist_ok=True)
    ok = []

    def job(item):
        code, host = item
        try:
            st, ct, data = get(f"https://www.google.com/s2/favicons?domain={urllib.parse.quote(host)}&sz=128")
            if st == 200 and ct.startswith("image/") and len(data) > 200:
                with open(os.path.join(OUT, f"{code}.png"), "wb") as f:
                    f.write(data)
                ok.append(code)
        except Exception:
            pass

    with ThreadPoolExecutor(8) as ex:
        list(ex.map(job, sorted(site.items())))
    for fn in os.listdir(OUT):
        if fn.endswith(".png") and fn[:-4] not in ok:
            os.remove(os.path.join(OUT, fn))
    with open(os.path.join(OUT, "index.json"), "w") as f:
        json.dump(sorted(ok), f, separators=(",", ":"))
    print("logos saved:", len(ok))


if __name__ == "__main__":
    main()
