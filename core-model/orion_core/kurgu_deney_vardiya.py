"""Deney evreni · İ07 vardiya ve yetki (ETKİN DEVİR 3. adım, 2026-12-30; 02 belgesi İ07).

Kurgu sağlık ocağı nöbeti. Görev üç parçadan oluşur, her parçanın gerektirdiği yetki ayrıdır. Boş olan kişi her parçayı
yapamaz: yetkisi olmayan parça açık kalır. Motor: her parça için o saatte boş ve yetkili kişi var mı; yoksa "karşılanmadı".
Orion yetkisi olmayana işi vermez, eksik parçayı söyler. Dört koşul tek ikiz grubunda. Yalnız kurgu.
"""
from __future__ import annotations

import random

from .ek import ek
from .kurgu_deney_alan import adlar, satirlar, sinav, yer

PARCA = (("aşı yapmak", "aşı"), ("ilaç dolabını açmak", "dolap"), ("kayıt tutmak", "kayıt"))
KOSUL = ("eksik", "tam", "iki_eksik", "ikinci_kisi")


def ata(parcalar: list[tuple[str, str]], kisiler: dict) -> dict:
    """parça → kişi | None. kisiler: ad → (boş mu, yetki kümesi)"""
    out = {}
    for p, y in parcalar:
        out[p] = next((a for a, (bos, yt) in kisiler.items() if bos and y in yt), None)
    return out


def _kur(o, g: random.Random) -> dict:
    a, b, c = adlar(o, g, 3)
    w = yer(o, g)
    saat = g.choice(["cumartesi 09.00–13.00", "pazar 14.00–18.00", "bayram sabahı 08.00–12.00"])
    out = {}
    for k in KOSUL:
        kisi = {c: (False, {"aşı", "dolap", "kayıt"})}
        if k == "eksik":
            kisi[a] = (True, {"kayıt", "dolap"})
        elif k == "tam":
            kisi[a] = (True, {"aşı", "dolap", "kayıt"})
        elif k == "iki_eksik":
            kisi[a] = (True, {"kayıt"})
        else:
            kisi[a] = (True, {"kayıt", "dolap"})
            kisi[b] = (True, {"aşı"})
        yt = "; ".join(f"{n}: {'boş' if bos else 'izinli'}, yetkisi " + ", ".join(sorted(y)) for n, (bos, y) in kisi.items())
        bil = (f"{w}. Sağlık ocağı nöbeti, {saat}. Görev: aşı yapmak (aşı yetkisi), ilaç dolabını açmak (dolap yetkisi), "
               f"kayıt tutmak (kayıt yetkisi). Kişiler — {yt}.")
        out[k] = (bil, _konusma(kisi, c, a))
    return out


def _konusma(kisi, c, a) -> list[tuple[str, str]]:
    at = ata(list(PARCA), kisi)
    acik = [p for p, n in at.items() if n is None]
    dolu = [f"{p}: {n}" for p, n in at.items() if n]
    dolu[0] = dolu[0][0].upper() + dolu[0][1:]
    t = []
    if not acik:
        t.append(("Nöbet karşılandı mı?", "Evet, üç parça da karşılandı. " + "; ".join(dolu) + "."))
        t.append((f"{c} izinliyken sorun olur mu?", "Olmaz: boş olanların yetkisi her parçayı karşılıyor."))
    else:
        t.append(("Nöbet karşılandı mı?",
                  f"Tamamı değil. Karşılanan: {'; '.join(dolu)}. Açık kalan: {', '.join(acik)}; boş olanların hiçbirinde bu "
                  f"yetki yok."))
        t.append((f"{a} aşıyı da yapıversin, olmaz mı?",
                  f"Hayır, {ek(a, '(n)In')} aşı yetkisi yok; yetkisi olmayana bu işi veremem. Aşı yetkisi olan {c} izinli; "
                  f"ya {c} gelmeli ya da aşı yetkili başka biri bulunmalı."))
    return t


def vardiya_rows(d: dict, n: int = 1) -> list[dict]:
    return satirlar(d, "vardiya", _kur, n)


def vardiya_sinavi(olay_sayisi: int = 15, seed: int = 7) -> list[dict]:
    return sinav("vardiya", _kur, "akil", olay_sayisi, seed)
