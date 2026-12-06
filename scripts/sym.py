"""Map our stock codes to Yahoo Finance symbols by market (stocks.json column 3).
東証 = .T, 名証単独 = .N, 札証単独 = .S, 福証単独 = .F, 米国株 = ティッカーそのまま（BRK.B は BRK-B）."""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUF = {"N": ".N", "H": ".S", "F": ".F", "U": ""}
_MK = {}


def _load():
    if not _MK:
        try:
            for x in json.load(open(os.path.join(ROOT, "site", "stocks.json"), encoding="utf-8")):
                _MK[x[0]] = x[2]
        except Exception:
            pass
    return _MK


def market(code):
    return _load().get(code, "")


def is_us(code):
    return market(code) == "U"


def sym(code):
    m = market(code)
    if m == "U":
        return code.replace(".", "-")
    return code + SUF.get(m, ".T")


def code_of(symbol):
    """Yahoo symbol back to our code."""
    for s in (".T", ".N", ".S", ".F"):
        if symbol.endswith(s):
            return symbol[: -len(s)]
    c = symbol.replace("-", ".")
    return c if c in _load() else symbol


def rnd(code, x):
    """Prices: US stocks keep cents, Japanese prices keep one decimal."""
    if is_us(code):
        return round(x, 2) if abs(x * 10 - round(x * 10)) > 1e-6 else (round(x, 1) if abs(x - round(x)) > 1e-6 else int(round(x)))
    return round(x, 1) if abs(x - round(x)) > 1e-6 else int(round(x))
