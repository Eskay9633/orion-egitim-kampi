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


def ezber_suphesi(rows, en_az: int = 30, bilgi_cesit: int = 5) -> dict[str, dict]:
    """Sabit sayı (2026-12-26 paket ölçümü; "kaç kez geçiyor" 640 satırın hepsinde "3" diyordu): aynı tür ve aynı soru
    iskeletinde en az `en_az` satır, Bilgi'lerin sayıları en az `bilgi_cesit` farklı biçimde değişiyor ama cevaptaki
    (soruda geçmeyen) sayılar HİÇ değişmiyorsa cevap ezberlenebilir demektir. Satırlar yayın öncesi bu ölçüyle taranır."""
    grp: dict[tuple, list] = defaultdict(list)
    for r in rows:
        turns = r.get("turns") or [[r.get("q", ""), r.get("a", "")]]
        q, a = turns[0]
        grp[(r["kind"], skel(q))].append((r.get("bilgi", ""), q, a))
    out = {}
    for (kind, sq), xs in grp.items():
        if len(xs) < en_az:
            continue
        bilgi = {tuple(NUM.findall(b)) for b, _, _ in xs}
        cevap = {tuple(n for n in NUM.findall(a) if n not in set(NUM.findall(q))) for _, q, a in xs}
        if len(bilgi) >= bilgi_cesit and len(cevap) == 1 and next(iter(cevap)):
            out[f"{kind} | {sq[:80]}"] = {"n": len(xs), "cevap_sayilari": list(next(iter(cevap)))}
    return out
