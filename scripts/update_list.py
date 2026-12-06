#!/usr/bin/env python3
"""Refresh site/stocks.json from JPX's monthly list of listed issues (TSE Prime/Standard/Growth, TOKYO PRO Market, ETF/ETN and REIT/infrastructure funds).
Rows: [code, name, P|S|G|T|E|R, sector33]."""
import io, json, os, re, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = "https://www.jpx.co.jp/markets/statistics-equities/misc/01.html"
MK = {"プライム": "P", "スタンダード": "S", "グロース": "G"}


def main():
    ua = {"User-Agent": "Mozilla/5.0"}
    html = urllib.request.urlopen(urllib.request.Request(PAGE, headers=ua), timeout=60).read().decode("utf-8", "ignore")
    links = re.findall(r'href=["\']([^"\']+\.xlsx?)["\']', html, re.I)
    print("links:", links[:10])
    if not links:
        print(html[:3000])
        raise SystemExit("xls link not found on JPX page")
    link = next((x for x in links if "data_j" in x), links[0])
    url = urllib.parse.urljoin(PAGE, link); print("source:", url)
    data = urllib.request.urlopen(urllib.request.Request(url, headers=ua), timeout=60).read()
    if data[:2] == b"PK":
        import openpyxl
        ws = openpyxl.load_workbook(io.BytesIO(data), read_only=True).worksheets[0]
        table = [list(r) for r in ws.iter_rows(values_only=True)]
    else:
        import xlrd
        sh = xlrd.open_workbook(file_contents=data).sheet_by_index(0)
        table = [sh.row_values(r) for r in range(sh.nrows)]
    table = [[("" if c is None else c) for c in r] for r in table]
    head = [str(c).strip() for c in table[0]]
    ci = {k: head.index(k) for k in ("コード", "銘柄名", "市場・商品区分", "33業種区分")}
    rows, mk = [], {}
    for v in table[1:]:
        mkt = str(v[ci["市場・商品区分"]])
        mk[mkt] = mk.get(mkt, 0) + 1
        if "PRO" in mkt.upper():
            m = "T"
        elif mkt.startswith("ETF"):
            m = "E"
        elif mkt.startswith("REIT"):
            m = "R"
        else:
            m = next((MK[k] for k in MK if mkt.startswith(k)), None)
            if not m or "株式" not in mkt:
                continue
        code = v[ci["コード"]]
        code = str(int(code)) if isinstance(code, (int, float)) else str(code).strip().upper()
        sec = str(v[ci["33業種区分"]]).strip()
        rows.append([code, str(v[ci["銘柄名"]]).strip(), m, "" if sec in ("-", "") else sec])
    if len(rows) < 3000:
        raise SystemExit(f"too few rows: {len(rows)}")
    print("markets:", mk)
    rows.sort(key=lambda x: x[0])
    p = os.path.join(ROOT, "site", "stocks.json")
    old = {x[0] for x in json.load(open(p, encoding="utf-8"))}
    new = {x[0] for x in rows}
    print("stocks:", len(rows), "added:", len(new - old), "removed:", len(old - new))
    with open(p, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
