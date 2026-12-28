"""Şablon çeşitliliği ölçüsü (2026-12-05; sahibin isteği: "somut sonuç").

Aynı kalıptan çok satır gelirse model kalıbı ezberler: 1 Aralık sohbet modeli "yanlış bağlam" ailesinin üç sabit
cevabından birini ("Bu metinde böyle bir bilgi geçmiyor, o yüzden bilemem") bilgi satırı cevabı içerse bile söylüyordu.
Ölçü: her turun cevabında sayılar (#), tırnak içi (T) ve özel adlar (Ad) silinince kalan iskelet. Aile başına iskelet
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


def turns(r):
    return r.get("turns") or [(r.get("q", ""), r.get("a", ""))]


def desen(r):
    return tuple((skel(q), skel(a)) for q, a in turns(r))


def report(rows):
    by = defaultdict(Counter)
    chains = defaultdict(set)
    for r in rows:
        f = r["kind"].split("-")[0]
        d = desen(r)
        chains[f].add(d)
        by[f].update(a for _, a in d)
    return {f: {"n": sum(c.values()), "kalip": len(c), "zincir_kalip": len(chains[f]),
                "en_sik_pay": round(c.most_common(1)[0][1] / sum(c.values()), 3)}
            for f, c in sorted(by.items())}


def karar(a):
    """Yalnız açık kararları eşle. Olumsuzluk ve gerekçe metnini eş anlamlı sayma."""
    text = " ".join(a.casefold().split())
    if re.match(r"^(evet|hayır)(?:[,.! ]|$)", text):
        return re.split(r"[,.! ]", text)[0]
    if re.search(r"\b(bilmiyorum|bilemem|belirlenemez|anlaşılamaz)\b", text):
        return "belirsiz"
    return None


def baglam(rows, en_az=30, bilgi_cesit=5):
    """Aynı soruda değişen kanıt ve değişmeyen cevap yalnız inceleme işaretidir."""
    grp = defaultdict(list)
    for r in rows:
        b = r.get("bilgi") or ""
        for i, (q, a) in enumerate(turns(r), 1):
            grp[r["kind"], i, skel(q)].append((b, q, a))
            b += "\n" + q + "\n" + a
    sayi, metin, kararlar = {}, {}, {}
    farkli = sabit = celiski = 0
    for (kind, i, sq), xs in grp.items():
        exact = defaultdict(dict)
        for b, q, a in xs:
            if b in exact[q] and exact[q][b] != a:
                celiski += 1
            exact[q][b] = a
        for answers in exact.values():
            if len(answers) > 1:
                if len(set(answers.values())) > 1:
                    farkli += 1
                else:
                    sabit += 1
        if len(xs) < en_az or len({b for b, _, _ in xs}) < bilgi_cesit:
            continue
        key = f"{kind} | {i} | {sq}"
        labels = {karar(a) for _, _, a in xs}
        if len(labels) == 1 and None not in labels:
            kararlar[key] = {"n": len(xs), "karar": next(iter(labels))}
        nums = {tuple(n for n in NUM.findall(a) if n not in NUM.findall(q)) for _, q, a in xs}
        if len({tuple(NUM.findall(b)) for b, _, _ in xs}) >= bilgi_cesit and len(nums) == 1 and next(iter(nums)):
            sayi[key] = {"n": len(xs), "cevap_sayilari": list(next(iter(nums)))}
        elif len({" ".join(a.casefold().split()) for _, _, a in xs}) == 1:
            metin[key] = len(xs)
    return {"sabit_karar_incele": kararlar, "ezber_suphesi": sayi, "sabit_metin_incele": metin, "ayni_soru_farkli_yanit": farkli,
            "ayni_soru_sabit_yanit": sabit, "ayni_girdi_farkli_ifade": celiski}


def ezber_suphesi(rows, en_az=30, bilgi_cesit=5):
    return baglam(rows, en_az, bilgi_cesit)["ezber_suphesi"]


def ikiz_ekle(out, c, d, kaynak):
    """Üreticinin döndürdüğü grubu koru. Bazı olaylarda üçüncü dal da var."""
    if len(c) >= 2:
        for r in c:
            r["ikiz_id"] = f"{kaynak}:{d.get('seed', 0)}:{len(out)}"
            r["ikiz_adet"] = len(c)
    out.extend(c)
