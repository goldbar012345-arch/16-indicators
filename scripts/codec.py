"""Compact encoding for [[t,o,h,l,c,v],...] rows (about half the size of plain JSON)."""


def enc(rows):
    if not rows:
        return []
    vs = 100 if all(int(r[5]) % 100 == 0 for r in rows) else 1
    t, p, v = [], [], []
    pt = 0; pc = 0
    for r in rows:
        tt = int(r[0]) // 60
        t.append(tt - pt); pt = tt
        o, h, l, c = (int(round(x * 10)) for x in r[1:5])
        p += [c - pc, o - pc, h - max(o, c), min(o, c) - l]
        pc = c
        v.append(int(r[5]) // vs)
    return {"e": 1, "t": t, "p": p, "v": v, "vs": vs}
