"""Deney evreni · D05 kanıtla olasılık güncelleme (Simülasyon V6, 5B.3; 10 belgesi D05).

G06 (`kurgu_deney_olasilik`) tek bir olasılıkla karar verir. Burada olasılık yeni alâmetle değişir: geçmiş işlerin kaydı
alâmete göre bölünmüş sayılarla verilir (doğal sıklık), oran kayıttan okunur; uydurma sayı yok. Aynı kökten gelen iki
haber (iki kişi aynı şoförden duydu) iki ayrı delil sayılmaz. İki BAĞIMSIZ alâmet varsa ikisinin birlikte görüldüğü işlerin
satırı okunur, iki oran çarpılmaz. Dört kol tek ikiz grubunda: alâmet yok (genel oran), bir alâmet, aynı kökten iki haber
(tek alâmetle aynı oran), iki bağımsız alâmet. Kayıt motorla üretilir: her geçmiş iş için alâmetler ve sonuç tek tek
örneklenir, sayılar o listeden sayılır. Az iş varsa oranın kaba olduğu söylenir. Kişiler ve işler kurgudur.
"""
from __future__ import annotations

import random

from .ek import ek
from .kurgu_deney_alan import adlar, satirlar, sinav, yer

KOSUL = ("yok", "isaret", "ayni_kok", "iki")
IS = [("köprü onarımı", "malzeme kamyonu geç geldi", "gece yağmur yağdı"),
      ("okul çatısı", "kiremit siparişi eksik geldi", "rüzgâr uyarısı var"),
      ("çeşme hattı", "boru kamyonu geç geldi", "zemin donmuş"),
      ("pazar yeri tentesi", "demirci hasta", "fırtına uyarısı var")]


def kayit(g: random.Random, n: int) -> list[tuple[bool, bool, bool]]:
    """(alâmet1, alâmet2, gecikti) geçmiş işler; gecikme olasılığı alâmetlere bağlı"""
    out = []
    for _ in range(n):
        a1, a2 = g.random() < 0.35, g.random() < 0.4
        p = 0.15 + 0.45 * a1 + 0.25 * a2
        out.append((a1, a2, g.random() < p))
    return out


def say(k: list, a1: bool | None = None, a2: bool | None = None) -> tuple[int, int]:
    """Koşula uyan iş sayısı ve gecikenleri"""
    s = [x for x in k if (a1 is None or x[0] == a1) and (a2 is None or x[1] == a2)]
    return len(s), sum(x[2] for x in s)


def oran(k: list, kosul: str) -> tuple[int, int]:
    if kosul == "yok":
        return say(k)
    if kosul in ("isaret", "ayni_kok"):
        return say(k, True)
    return say(k, True, True)


def _kur(o, g: random.Random) -> dict:
    w = yer(o, g)
    is_, al1, al2 = g.choice(IS)
    for _ in range(50):
        k = kayit(g, g.randrange(18, 41))
        if say(k, True, True)[0] >= 2 and say(k, True)[0] >= 4:
            break
    else:
        return {}
    n, gec = say(k)
    n1, g1 = say(k, True)
    n0, g0 = say(k, False)
    n12, g12 = say(k, True, True)
    ad = adlar(o, g, 3)
    kayit_metni = (f"Kayıt: geçmiş {n} işin {_i(gec)} gecikti. '{_cap(al1)}' olan {n1} işin {_i(g1)}, olmayan {n0} işin "
                   f"{_i(g0)} gecikti; bunlardan '{al2}' olan {n12} işin {_i(g12)} gecikti.")
    out = {}
    for kos in KOSUL:
        bugun = {"yok": "Bugün için bir alâmet bildirilmedi.",
                 "isaret": f"Bugün: {al1}.",
                 "ayni_kok": f"Bugün {ad[0]} ve {ad[1]} aynı haberi {ek_ad(ad[2])} duydu: {al1}.",
                 "iki": f"Bugün: {al1}; ayrıca hava kaydı: {al2}."}[kos]
        bilgi = f"{w}. {_cap(is_)}. {kayit_metni} {bugun}"
        soru = g.choice([f"{_cap(is_)} bugün gecikir mi, ihtimal ne?", "Gecikme ihtimali ne kadar?",
                         f"{_cap(is_)} için gecikme olasılığını kayda göre söyler misin?"])
        out[kos] = (bilgi, [(soru, _cevap(k, kos, al1, al2, ad))])
    return out


def ek_ad(ad: str) -> str:
    return ek(ad, "DAn")


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def _i(n: int) -> str:
    return ek(str(n), "(s)I")


def _yuzde(a: int, b: int) -> str:
    return f"%{round(100 * a / b)}"


def _cevap(k, kos, al1, al2, ad) -> str:
    n, g_ = oran(k, kos)
    genel_n, genel_g = say(k)
    kaba = f" Yalnız {n} iş var; bu oran kaba bir tahmin, kesin değil." if n < 5 else ""
    if kos == "yok":
        return (f"Bugün için bir alâmet yok, o yüzden genel orana bakarım: {n} işin {_i(g_)} gecikmiş, yaklaşık "
                f"{_yuzde(g_, n)}. Kesin gecikir diyemem.{kaba}")
    if kos == "iki":
        return (f"İki ayrı alâmet var ve birbirinden bağımsız kaynaktan geliyor. Kayıtta ikisinin birlikte görüldüğü {n} işin "
                f"{_i(g_)} gecikmiş, yaklaşık {_yuzde(g_, n)}; genel oran {_yuzde(genel_g, genel_n)}. İki oranı çarpmıyorum, "
                f"ikisinin birlikte olduğu satırı okuyorum.{kaba}")
    ayni = (f" {ad[0]} ile {ek(ad[1], '(n)In')} haberi aynı kaynaktan, {ek_ad(ad[2])} geliyor; iki ayrı delil değil, bir kez sayıyorum."
            if kos == "ayni_kok" else "")
    return (f"Alâmet var: {al1}. Kayıtta bu alâmetin olduğu {n} işin {_i(g_)} gecikmiş, yaklaşık {_yuzde(g_, n)}; genel oran "
            f"{_yuzde(genel_g, genel_n)}.{ayni}{kaba}")


def kanit_rows(d: dict, n: int = 2) -> list[dict]:
    return satirlar(d, "kanit", _kur, n)


def kanit_sinavi(olay: int = 15, seed: int = 7) -> list[dict]:
    return sinav("kanit", _kur, "akil", olay, seed)
