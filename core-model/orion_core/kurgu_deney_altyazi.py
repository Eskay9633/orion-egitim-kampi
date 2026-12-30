"""Deney evreni · İ16 film ve altyazı zamanlaması (ETKİN DEVİR 3. adım, 2026-12-30; 02 belgesi İ16).

Kurgu kasaba tanıtım filmi. Sahneler sırayla oynar; altyazılar sahnenin içindeki saniyeye bağlıdır. Bir sahne kısalınca
sonraki bütün sahnelerin başlangıcı kayar, kısalan sahnenin dışında kalan altyazı o sahneden düşer (zorunlu bilgi ise başka
yere taşınmalı). Bilgi değişince (giriş kapısı) yalnız o altyazının metni değişir, zamanlar değişmez. Motor saniye saniye
hesaplar. Dört koşul tek ikiz grubunda. Yalnız kurgu.
"""
from __future__ import annotations

import random

from .kurgu_deney_alan import satirlar, sinav, yer

KOSUL = ("kisalt_ic", "kisalt_tasar", "kapi", "degismez")
KAPI = ("Doğu kapısı", "Batı kapısı", "Çarşı kapısı", "Okul kapısı")


def baslangiclar(sure: list[int]) -> list[int]:
    out, t = [], 0
    for s in sure:
        out.append(t)
        t += s
    return out


def _kur(o, g: random.Random) -> dict:
    w = yer(o, g)
    sure = [g.randrange(8, 13), g.randrange(10, 16), g.randrange(9, 14)]
    k1, k2 = g.sample(KAPI, 2)
    out = {}
    for k in KOSUL:
        # altyazılar: (sahne, sahne içindeki saniye, metin, zorunlu mu)
        son1 = sure[0] - 1 if k == "kisalt_tasar" else g.randrange(2, sure[0] - 3)
        alt = [(1, son1, "Giriş ücretsiz", True), (2, g.randrange(1, 5), f"Giriş {k1}", True),
               (3, g.randrange(1, 5), "Saat 10.00'da başlar", True)]
        kisa = 2 if k in ("kisalt_ic", "kisalt_tasar") else 0
        sat = "; ".join(f"Sahne {i + 1} {s} sn" for i, s in enumerate(sure))
        at = "; ".join(f"“{m}” sahne {s}, {sn}. saniye" for s, sn, m, _ in alt)
        istek = (f" İstek: sahne 1'i {kisa} saniye kısalt (sondan kırp)." if kisa else
                 f" Yeni bilgi: giriş artık {k2}." if k == "kapi" else " İstek: yalnız sahne sürelerini söyle.")
        b = f"{w}. Tanıtım filmi. {sat}. Altyazılar: {at}.{istek}"
        out[k] = (b, _konusma(k, sure, alt, kisa, k1, k2))
    return out


def _konusma(k, sure, alt, kisa, k1, k2) -> list[tuple[str, str]]:
    yeni = [sure[0] - kisa] + sure[1:]
    b0, b1 = baslangiclar(sure), baslangiclar(yeni)
    t = []
    if kisa:
        t.append(("Sahneler şimdi kaçıncı saniyede başlıyor?",
                  f"Sahne 1 yine baştan başlar. Ondan sonraki her sahne {kisa} saniye öne kayar: sahne 2 artık {b1[1]}. "
                  f"saniyede (önceden {b0[1]}), sahne 3 de {b1[2]}. saniyede (önceden {b0[2]}). Film {sum(sure)} saniyeden "
                  f"{sum(yeni)} saniyeye iner."))
        s, sn, m, _ = alt[0]
        if sn >= yeni[0]:
            t.append((f"“{m}” altyazısı ne olur?",
                      f"Sahne 1 artık {yeni[0]} saniye; {sn}. saniyedeki altyazı kırpılan parçaya düşüyor. Bu zorunlu bilgi, "
                      f"silinmemeli: sahne 1'in içinde daha erkene, örneğin {yeni[0] - 3}. saniyeye taşınmalı."))
        else:
            t.append((f"“{m}” altyazısı ne olur?",
                      f"Yerinde kalır: {sn}. saniye, kısalan sahne 1'in ({yeni[0]} saniye) içinde. Öbür altyazılar da sahne "
                      f"içi saniyeleriyle aynı kalır, yalnız filmdeki mutlak zamanları {kisa} saniye öne kayar."))
    elif k == "kapi":
        t.append(("Hangi altyazıları değiştirmeliyim?",
                  f"Yalnız sahne 2'deki “Giriş {k1}” altyazısını “Giriş {k2}” yap. Zamanı ve öbür altyazılar aynı kalır."))
        t.append(("Sahne süreleri değişir mi?", "Hayır; yalnız metin değişti, hiçbir sahnenin süresi değişmedi."))
    else:
        t.append(("Sahneler kaçıncı saniyede başlıyor?",
                  f"Sahne 1 en baştan başlar, sahne 2 {b0[1]}. saniyede, sahne 3 de {b0[2]}. saniyede; filmin "
                  f"tamamı {sum(sure)} saniye."))
        t.append(("Bir şeyi değiştirmem gerekiyor mu?", "Hayır, ne kısaltma ne bilgi değişikliği istendi; altyazılar yerinde "
                                                       "kalır."))
    return t


def altyazi_rows(d: dict, n: int = 1) -> list[dict]:
    return satirlar(d, "altyazi", _kur, n)


def altyazi_sinavi(olay_sayisi: int = 15, seed: int = 7) -> list[dict]:
    return sinav("altyazi", _kur, "akil", olay_sayisi, seed)
