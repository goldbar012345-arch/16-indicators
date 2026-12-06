#!/usr/bin/env python3
"""EDINET (金融庁) の提出書類一覧 -> site/news/<code>.json
公式API (api.edinet-fsa.go.jp/api/v2) を使い、直近 DAYS 日分の書類の見出し・提出者・日時・書類IDだけを保存する。
本文は保存しない。リンクは EDINET の閲覧サイトへ飛ばす。APIキーは環境変数 EDINET_API_KEY。"""
import io, json, os, sys, time, csv, zipfile, datetime, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch_all import ROOT

KEY = os.environ.get("EDINET_API_KEY", "").strip()
DAYS = int(os.environ.get("NEWS_DAYS", "120"))
MAXN = 30
OUT = os.path.join(ROOT, "site", "news")
API = "https://api.edinet-fsa.go.jp/api/v2/documents.json"
CODELIST = "https://disclosure2dl.edinet-fsa.go.jp/searchdocument/codelist/Edinetcode.zip"
UA = {"User-Agent": "sterling_indicators (GitHub Actions)"}


def get(url, tries=4):
    for t in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except Exception as e:
            err = e; time.sleep(3 * (t + 1))
    raise err


def edinet_to_code():
    """EDINETコード -> 4桁の証券コード（公式のコードリストから）"""
    m = {}
    try:
        z = zipfile.ZipFile(io.BytesIO(get(CODELIST)))
        name = [n for n in z.namelist() if n.lower().endswith(".csv")][0]
        rows = list(csv.reader(io.TextIOWrapper(z.open(name), encoding="cp932", errors="replace")))
        head = next(i for i, r in enumerate(rows) if any("証券コード" in c for c in r))
        cols = rows[head]
        ie = 0
        isc = next(i for i, c in enumerate(cols) if "証券コード" in c)
        for r in rows[head + 1:]:
            if len(r) > isc and r[ie] and r[isc].strip():
                m[r[ie].strip()] = r[isc].strip()[:4]
    except Exception as e:
        print("code list failed:", e)
    return m


def main():
    if not KEY:
        print("EDINET_API_KEY がないのでスキップ"); return
    codes = {s[0] for s in json.load(open(os.path.join(ROOT, "site", "stocks.json"), encoding="utf-8"))}
    emap = edinet_to_code()
    print("edinet codes:", len(emap))
    docs = []
    today = datetime.datetime.utcnow() + datetime.timedelta(hours=9)
    for d in range(DAYS):
        day = (today - datetime.timedelta(days=d)).strftime("%Y-%m-%d")
        try:
            j = json.loads(get(f"{API}?date={day}&type=2&Subscription-Key={KEY}"))
        except Exception as e:
            print(day, "failed:", e); continue
        if str(j.get("metadata", {}).get("status")) != "200":
            print(day, j.get("metadata", {}).get("message") or j.get("message")); 
            if d == 0 and str(j.get("statusCode", "")) == "401": sys.exit("APIキーが無効です")
            continue
        for r in j.get("results") or []:
            if r.get("fundCode") or r.get("withdrawalStatus") not in (None, "0") or r.get("disclosureStatus") not in (None, "0"):
                continue
            if r.get("secCode") and r.get("edinetCode"):
                emap.setdefault(r["edinetCode"], r["secCode"][:4])
            docs.append(r)
        time.sleep(0.4)
    print("docs:", len(docs))
    per = {}
    for r in docs:
        targets = set()
        for k in ("edinetCode", "issuerEdinetCode", "subjectEdinetCode"):
            c = emap.get(r.get(k) or "")
            if c in codes: targets.add(c)
        own = emap.get(r.get("edinetCode") or "")
        for c in targets:
            it = {"id": r["docID"], "t": (r.get("submitDateTime") or "")[:16], "d": r.get("docDescription") or ""}
            if own != c and r.get("filerName"): it["f"] = r["filerName"]
            per.setdefault(c, {})[r["docID"]] = it
    os.makedirs(OUT, exist_ok=True)
    keep = set()
    for c, m in per.items():
        items = sorted(m.values(), key=lambda x: (x["t"], x["id"]), reverse=True)[:MAXN]
        p = os.path.join(OUT, c + ".json"); keep.add(c + ".json")
        s = json.dumps({"n": items}, ensure_ascii=False, separators=(",", ":"))
        if not os.path.exists(p) or open(p, encoding="utf-8").read() != s:
            open(p, "w", encoding="utf-8").write(s)
    for f in os.listdir(OUT):
        if f.endswith(".json") and f not in keep: os.remove(os.path.join(OUT, f))
    print("files:", len(keep))


if __name__ == "__main__":
    main()
