"""Şablon çeşitliliği ölçüsü (2026-12-05; sahibin isteği: "somut sonuç").

Aynı kalıptan çok satır gelirse model kalıbı ezberler: 1 Aralık sohbet modeli "yanlış bağlam" ailesinin üç sabit
cevabından birini ("Bu metinde böyle bir bilgi geçmiyor, o yüzden bilemem") bilgi satırı cevabı içerse bile söylüyordu.
Ölçü: son turun cevabında sayılar (#), tırnak içi (T) ve özel adlar (Ad) silinince kalan iskelet. Aile başına iskelet
sayısı ve en sık iskeletin payı kurgu.json'a ("cesitlilik") yazılır; en sık pay yüksekse aile ezber riskindedir.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict

NUM = re.compile(r"\d+(?:[.,:]\d+)*")
QUOTE = re.compile(r"[\"«][^\"»]*[\"»]")
CAP = re.compile(r"(?<![.!?]\s)(?<!^)\b[A-ZÇĞİÖŞÜ][a-zçğıöşüâ]+(?:\s[A-ZÇĞİÖŞÜ][a-zçğıöşüâ]+)*")


def skel(s: str) -> str:
    return CAP.sub("Ad", NUM.sub("#", QUOTE.sub("«T»", s or "")))


def report(rows) -> dict[str, dict]:
    by: dict[str, Counter] = defaultdict(Counter)
    for r in rows:
        turns = r.get("turns") or [[r.get("q", ""), r.get("a", "")]]
        by[r["kind"].split("-")[0]][skel(turns[-1][1])] += 1
    out = {}
    for f, c in sorted(by.items()):
        n = sum(c.values())
        out[f] = {"n": n, "kalip": len(c), "en_sik_pay": round(c.most_common(1)[0][1] / n, 3)}
    return out
