"""Deney evreni · D06 kesilen iş: kaldığı yerden mi, baştan mı (Simülasyon V6, 5B.3; 10 belgesi D06).

Kurgu atölyede aşamalı bir iş sürerken elektrik kesilir. Kalan süre makinenin KAYIT kuralına bağlıdır, aynı kesinti dört
dünyada dört sonuç verir (tek ikiz grubu):
- anlık: makine kaldığı yeri saklar, iş kaldığı dakikadan sürer;
- aşama: kayıt yalnız aşama bitince alınır, yarım aşama baştan yapılır, biten aşamalar korunur;
- kayıtsız: iş baştan başlar;
- bozulan: yarım aşama bozulur; önce temizlik, sonra o aşama baştan.
Motor `kalan` kesinti dakikasından biten aşamaları sayar; test bağımsız yeniden hesaplar. İşler ve makineler kurgudur.
"""
from __future__ import annotations

import random

from .ek import ek
from .kurgu_deney_alan import saat, satirlar, sinav, yer

KOSUL = ("anlik", "asama", "kayitsiz", "bozulan")
IS = [("seramik fırını", ["kurutma", "ön pişirme", "sırlama", "son pişirme"]),
      ("ekmek fırını", ["yoğurma", "mayalanma", "şekil", "pişirme"]),
      ("dokuma tezgâhı", ["çözgü", "atkı", "desen", "bitim"]),
      ("reçel kazanı", ["yıkama", "kaynatma", "koyulaştırma", "kavanozlama"])]
KURAL = {"anlik": "Makine kaldığı yeri aküyle saklar.",
         "asama": "Makine kaydı yalnız aşama bitince alır; yarım kalan aşama baştan yapılır.",
         "kayitsiz": "Makinede kayıt yok; kesintide iş baştan başlar.",
         "bozulan": "Yarım kalan aşama bozulur: önce {t} dakika temizlik, sonra o aşama baştan."}


def kalan(sureler: list[int], kesik: int, kural: str, temizlik: int = 0) -> dict:
    """kesik: işin başından kesintiye kadar geçen dakika. Döner: biten aşama sayısı, yarım dakika, kalan süre"""
    top, biten = 0, 0
    while biten < len(sureler) and top + sureler[biten] <= kesik:
        top += sureler[biten]
        biten += 1
    yarim = kesik - top
    toplam = sum(sureler)
    k = {"anlik": toplam - kesik, "asama": toplam - top, "kayitsiz": toplam,
         "bozulan": toplam - top + temizlik}[kural]
    return {"biten": biten, "yarim": yarim, "kalan": k}


def _kur(o, g: random.Random) -> dict:
    w = yer(o, g)
    is_, asamalar = g.choice(IS)
    sureler = [g.randrange(2, 9) * 10 for _ in asamalar]
    bas = g.randrange(8 * 60, 11 * 60, 15)
    for _ in range(50):
        kesik = g.randrange(20, sum(sureler) - 10, 5)
        r = kalan(sureler, kesik, "asama")
        if r["yarim"] > 0 and r["biten"] >= 1:
            break
    else:
        return {}
    donus = bas + kesik + g.randrange(20, 121, 10)
    temizlik = g.randrange(1, 5) * 10
    plan = ", ".join(f"{a} {s} dk" for a, s in zip(asamalar, sureler))
    out = {}
    for k in KOSUL:
        bilgi = (f"{w}. Atölyede {is_}, iş {ek(saat(bas), 'DA')} başladı. Aşamalar sırayla: {plan}. "
                 f"Elektrik {ek(saat(bas + kesik), 'DA')} kesildi, {ek(saat(donus), 'DA')} geldi. "
                 + KURAL[k].format(t=temizlik))
        soru = g.choice(["İş ne zaman biter?", "Elektrik geldi; iş kaçta biter, ne kadar kaldı?",
                         "Kesintiden sonra iş kaçta tamamlanır?"])
        out[k] = (bilgi, [(soru, _cevap(asamalar, sureler, kesik, k, temizlik, donus))])
    return out


def _cevap(asamalar, sureler, kesik, kural, temizlik, donus) -> str:
    r = kalan(sureler, kesik, kural, temizlik)
    durum = (f"Kesinti anında {r['biten']} aşama bitmişti, {asamalar[r['biten']]} aşamasının {r['yarim']} dakikası "
             "yapılmıştı.")
    neden = {"anlik": "Makine kaldığı yeri sakladığı için iş o dakikadan sürer",
             "asama": f"Biten aşamalar korunur ama yarım kalan {asamalar[r['biten']]} baştan yapılır",
             "kayitsiz": "Kayıt olmadığı için iş baştan başlar",
             "bozulan": f"Yarım aşama bozuldu; {temizlik} dakika temizlik ve {asamalar[r['biten']]} baştan"}[kural]
    return (f"{durum} {neden}: kalan {r['kalan']} dakika. Elektrik {ek(saat(donus), 'DA')} geldiğine göre iş "
            f"{ek(saat(donus + r['kalan']), 'DA')} biter.")


def kesinti_rows(d: dict, n: int = 2) -> list[dict]:
    return satirlar(d, "kesinti", _kur, n)


def kesinti_sinavi(olay: int = 15, seed: int = 7) -> list[dict]:
    return sinav("kesinti", _kur, "akil", olay, seed)
