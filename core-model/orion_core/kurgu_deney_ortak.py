"""Deney evreni · M02 birbirinden habersiz kararlar ve ortak sonuçları (ETKİN DEVİR 2. adım, 2026-12-30; 05 belgesi M02).

Ortak bir kaynak (pazar kasası, minibüs koltuğu, salon sandalyesi, kiralık ekipman). İki kişi aynı anda, gördükleri aynı kayda
bakarak karar verir; her biri tek başına haklıdır, kararlar birleşince dünya değişir. Motor sırayla: kim ne gördü → toplam talep →
rezervasyon (önce düşülür) → öncelik kuralı → sonradan değişen kapasite. Kural verilmemişse kazanan uydurulmaz: yalnız her kişinin
alabileceği en az / en çok miktar söylenir. Aynı dünya kurallı ve kuralsız iki konuşma verir (tek ikiz grubu). Yalnız kendi kurgumuz.
"""
from __future__ import annotations

import random

from .cesitlilik import ikiz_ekle
from .ek import ek
from .kurgu_deney import Ortam
from .kurgu_deney_eko import S_DUNYA_E, DUNYA_E, _row

# (kaynak, yer, birim, "istiyor" fiili)
KONU = (("sebze", "toptan pazarda", "kasa"), ("minibüs", "sabah seferinde", "koltuk"),
        ("salon", "kültür evinde", "sandalye"), ("tarım aleti", "kooperatif deposunda", "çapa makinesi"),
        ("soğuk hava deposu", "ilçe deposunda", "raf"))
N_ORTAK = 2  # ilçe başına dünya (× kurallı/kuralsız)


def paylas(c: int, ihtiyac: dict, rez: dict, kural: str | None, gelis: list[str]) -> dict:
    """Her kişi için (en az, en çok). Rezervasyon önce düşülür (kapasiteyi aşamaz, geliş sırasıyla), kalanı kural böler."""
    kisiler = list(ihtiyac)
    kalan = c
    garanti = {}
    for k in gelis:  # rezervasyon da kapasiteyle sınırlı
        garanti[k] = min(rez.get(k, 0), ihtiyac[k], kalan)
        kalan -= garanti[k]
    acik = {k: ihtiyac[k] - garanti[k] for k in kisiler}
    if sum(acik.values()) <= kalan:
        return {k: (ihtiyac[k], ihtiyac[k]) for k in kisiler}
    if kural == "sira":  # önce gelen önce alır
        out = {}
        for k in gelis:
            al = min(acik[k], kalan)
            kalan -= al
            out[k] = (garanti[k] + al,) * 2
        return out
    # kural yok: kalan her iki yöne de gidebilir
    return {k: (garanti[k] + max(0, kalan - sum(acik[x] for x in kisiler if x != k)), garanti[k] + min(acik[k], kalan))
            for k in kisiler}


def dunya(o: Ortam) -> dict:
    g = o.g
    kaynak, yer, birim = g.choice(KONU)
    c = g.randrange(30, 81, 5)
    n1 = g.randrange(c // 2, c - 4)
    # çoğunlukla birlikte aşar; bazen (kontrol) toplam yine yeter
    n2 = g.randrange(c // 2, c - 4) if g.random() < 0.8 or c - n1 < 6 else g.randrange(3, c - n1 + 1)
    kisi = []
    while len(kisi) < 2:
        x = o.kisi()
        if x not in kisi:
            kisi.append(x)
    gelis = g.sample(kisi, 2)
    rez = g.randrange(5, n1 - 2, 5) if n1 > 10 else 5
    c2 = c - g.randrange(5, 21, 5)
    return {"ad": g.choice(S_DUNYA_E if o.sinav else DUNYA_E), "kasaba": g.choice([x["name"] for x in o.towns]),
            "kaynak": kaynak, "yer": yer, "birim": birim, "c": c, "c2": c2, "A": kisi[0], "B": kisi[1],
            "ihtiyac": {kisi[0]: n1, kisi[1]: n2}, "rez": rez, "gelis": gelis,
            "saat": (g.choice([7, 8]), g.choice([10, 20, 30, 40]))}


def _pay(w, p, kural):
    A, B = w["A"], w["B"]
    b = w["birim"]
    if p[A][0] == p[A][1] and p[B][0] == p[B][1]:
        return f"{A} {p[A][0]}, {B} {p[B][0]} {b} alır."
    return (f"Öncelik kuralı yazmadığı için kimin eksik kalacağını söyleyemem. {A} en az {p[A][0]}, en çok {p[A][1]}; "
            f"{B} en az {p[B][0]}, en çok {p[B][1]} {b} alabilir.")


def konusma(w: dict, kural: str | None) -> list[tuple[str, str]]:
    A, B, b, c, c2 = w["A"], w["B"], w["birim"], w["c"], w["c2"]
    n1, n2 = w["ihtiyac"][A], w["ihtiyac"][B]
    top = n1 + n2
    t1 = (f"{A} ile {B} {w['yer']} {c} {b} olduğunu görmüş. {A} {n1}, {B} {n2} {b} istiyor. Her biri kendine yeter sanıyor; "
          f"haklılar mı?",
          f"Tek tek bakınca evet: {n1} de {n2} de {ek(c, 'DAn')} az. Ama ikisi aynı kaydı görüp birlikte geliyor; toplam talep "
          f"{n1} + {n2} = {top} {b}.")
    p0 = paylas(c, w["ihtiyac"], {}, kural, w["gelis"])
    eksik = top - c
    t2 = ("İkisi de yola çıktı. İkisine de yeter mi?",
          (f"Hayır, {eksik} {b} eksik kalır. " if eksik > 0 else "Evet, ikisine de yeter. ") + (_pay(w, p0, kural) if eksik > 0 else ""))
    rez = {A: w["rez"]}
    p1 = paylas(c, w["ihtiyac"], rez, kural, w["gelis"])
    t3 = (f"{A} önceden {w['rez']} {b} ayırtmış.",
          f"Ayırtılan {w['rez']} {b} önce {ek(A, '(y)A')} düşülür; kalan {c - w['rez']} {b} paylaşılır. " + _pay(w, p1, kural))
    p2 = paylas(c2, w["ihtiyac"], rez, kural, w["gelis"])
    t4 = (f"Yeni sevkiyat gecikti, şimdi {w['yer']} {c2} {b} var. {B} neyi yeniden kontrol etmeli?",
          f"Güncel sayıyı ve ayrılanı: {c2} {b} var, {w['rez']} tanesi {ek(A, '(n)In')}. {B} için en çok {p2[B][1]} {b} "
          f"kalıyor, istediği {n2}. " + _pay(w, p2, kural))
    return [t1, t2, t3, t4]


def bilgi(w: dict, kural: str | None) -> str:
    s = (f"{w['ad']}. {w['kasaba']}: {w['kaynak']} {w['yer']}, {w['c']} {w['birim']}. Ayırtılan önce verilir.")
    if kural == "sira":
        g1, g2 = w["gelis"]
        h, m_ = w["saat"]
        s += (f" Kural: önce gelen önce alır. {g1} {ek(f'{h:02d}.{m_:02d}', 'DA')}, "
              f"{g2} {ek(f'{h:02d}.{m_ + 15:02d}', 'DA')} geldi.")
    else:
        s += " Kalanı kimin alacağına dair kural yazılmamış."
    return s


def ortak_ikiz(o: Ortam) -> list[dict]:
    w = dunya(o)
    rows = []
    for kural in ("sira", None):
        r = _row(bilgi(w, kural), konusma(w, kural), "deney-ortak")
        if not r:
            return []
        r["deney"] = "ortak/" + (kural or "kuralsiz")
        rows.append(r)
    return rows


def ortak_rows(d: dict, n: int = N_ORTAK) -> list[dict]:
    o = Ortam(d, False, random.Random(f"{d.get('seed', 0)}-deney-ortak"))
    out = []
    for _ in range(n):
        c = ortak_ikiz(o)
        if c:
            ikiz_ekle(out, c, d, "kurgu_deney_ortak")
    return out


def ortak_sinavi(dunya_sayisi: int = 20, seed: int = 7) -> list[dict]:
    o = Ortam(None, True, random.Random(f"deney-ortak-sinavi-{seed}"))
    out = []
    for _ in range(dunya_sayisi):
        for r in ortak_ikiz(o):
            for j, (q, a) in enumerate(r["turns"]):
                out.append({"alan": "akil", "tur": "deney-ortak", "bilgi": r["bilgi"], "gecmis": r["turns"][:j],
                            "soru": q, "altin": a, "deney": r["deney"]})
    return out
