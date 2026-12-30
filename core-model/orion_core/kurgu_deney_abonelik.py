"""Deney evreni · İ06 abonelik: hak devri, devir tavanı, dondurmanın devre etkisi (ETKİN DEVİR 3. adım, 2026-12-30; 02 belgesi İ06).

Kurgu spor salonu üyeliği. Her ay HAK ders; kullanılmayan hak bir sonraki aya en çok TAVAN kadar geçer. Dondurulan ayda yeni hak
doğmaz; devreden hakkın ne olacağı salonun kuralıdır ve dünyadan dünyaya değişir (korunur ya da silinir). Kural soruda/Bilgi'de
verilir; Orion başka salonun kuralını getirmez. Motor ay ay yürür. Dört koşul tek ikiz grubunda.
"""
from __future__ import annotations

import random

from .kurgu_deney_alan import satirlar, sinav, yer

# Y01 (2026-12-30): "kural_yok" dondurma kuralının devreden hakla ilgili yarısı silinir → Mart kesin söylenmez;
# "normal_kuralsiz" kontrol ikizi: aynı yarı silinir ama dondurma yok, "normal" ile aynı kullanım → cevap birebir aynı.
KOSUL = ("normal", "korur", "siler", "tavan", "kural_yok", "normal_kuralsiz")
AY = ("Ocak", "Şubat", "Mart")


def aylar(hak: int, tavan: int, kullanim: dict, dondur: str | None, korur: bool) -> dict:
    """ay → (devreden, toplam). kullanim: ay → kullanılan; dondurulan ayda kullanım yok"""
    out, devir = {}, 0
    for ay in AY:
        if ay == dondur:
            out[ay] = (devir, 0)
            devir = devir if korur else 0
            continue
        toplam = hak + devir
        out[ay] = (devir, toplam)
        devir = min(toplam - kullanim.get(ay, 0), tavan)
    return out


def _kur(o, g: random.Random) -> dict:
    w = yer(o, g)
    hak = g.choice([8, 10, 12])
    tavan = g.choice([3, 4, 5])
    out, kul_normal = {}, None
    for k in KOSUL:
        dondur = "Şubat" if k in ("korur", "siler", "kural_yok") else None
        if k == "normal_kuralsiz":
            kul = dict(kul_normal)
        else:
            u1 = hak - g.randrange(1, tavan + 1) if k != "tavan" else hak - tavan - g.randrange(2, 4)
            kul = {"Ocak": u1}
            if not dondur:
                kul["Şubat"] = hak + min(hak - u1, tavan) - g.randrange(1, tavan + 1)
        if k == "normal":
            kul_normal = dict(kul)
        u1 = kul["Ocak"]
        korur = k != "siler"
        kural = ("dondurulan ayda yeni hak doğmaz" if k in ("kural_yok", "normal_kuralsiz") else
                 "dondurulan ayda yeni hak doğmaz, devreden hak korunur" if korur else
                 "dondurulan ayda yeni hak doğmaz, devreden hak silinir")
        dz = "Şubat dondurulmuş" if dondur else f"Şubat'ta {kul['Şubat']} ders kullanılmış"
        b = (f"{w}. Spor salonu üyeliği: her ay {hak} ders; kullanılmayan hak sonraki aya en çok {tavan} geçer; {kural}. "
             f"Ocak'ta {u1} ders kullanılmış. {dz}.")
        out[k] = (b, _konusma(hak, tavan, kul, dondur, korur, k))
    return out


def _konusma(hak, tavan, kul, dondur, korur, k) -> list[tuple[str, str]]:
    s = aylar(hak, tavan, kul, dondur, korur)
    kalan = hak - kul["Ocak"]
    dv = s["Şubat"][0]
    t = [("Ocak'tan kaç hak devretti?",
          f"Ocak'ta {hak} − {kul['Ocak']} = {kalan} hak kaldı; " +
          (f"tavan {tavan} olduğu için yalnız {dv} hak devretti, {kalan - dv} hak düştü." if kalan > tavan else
           f"tavanın altında olduğu için {dv} hakkın hepsi devretti."))]
    if k == "tavan":
        t.append(("Şubat'ta toplam kaç dersim var?", f"Şubat'ın {hak} yeni hakkına Ocak'tan devreden {dv} hak eklenir; toplamı {s['Şubat'][1]} ders."))
        t.append(("Kullanmadığım hakların hepsi neden geçmedi?",
                  f"Kural en çok {tavan} hak geçiyor diyor; {kalan} hakkın {kalan - tavan} tanesi bu yüzden düştü."))
        return t
    mdv, mtop = s["Mart"]
    if k == "kural_yok":
        t.append(("Şubat'ı dondurdum. Mart'ta kaç dersim var?",
                  f"Kesin söyleyemem: kural, dondurmada devreden hakkın korunup korunmadığını yazmıyor. Korunursa "
                  f"{hak} + {dv} = {hak + dv} ders, silinirse {hak} ders. Salona sormak gerekir."))
        t.append(("Şubat'ta kaç ders hakkım vardı?", "Hiç: dondurulan ayda ders kullanılamaz, yeni hak da doğmaz."))
        return t
    if dondur:
        t.append(("Şubat'ı dondurdum. Mart'ta kaç dersim var?",
                  (f"{hak} yeni hak + Ocak'tan korunan {mdv} = {mtop} ders. Şubat'ta yeni hak doğmadı ama devreden hak "
                   f"kurala göre korundu." if korur else
                   f"Yalnız {hak} yeni hak, toplam {mtop} ders. Bu salonun kuralına göre dondurmada devreden {dv} hak silindi.")))
        t.append(("Şubat'ta kaç ders hakkım vardı?", "Hiç: dondurulan ayda ders kullanılamaz, yeni hak da doğmaz."))
    else:
        st = s["Şubat"][1]
        t.append(("Mart'ta kaç dersim var?",
                  f"Şubat'ta {hak} + {dv} = {st} hak vardı, {kul['Şubat']} kullanıldı, {st - kul['Şubat']} kaldı; Mart'a "
                  f"{mdv} geçti. Mart: {hak} + {mdv} = {mtop} ders."))
        t.append(("Ocak'tan kalan haklar Mart'a da geçer mi?",
                  "Ayrıca geçmez: devir her ay kalan hakkın üzerinden yeniden hesaplanır; Ocak'ın hakkı Şubat'ın kalanına "
                  "karıştı."))
    return t


def abonelik_rows(d: dict, n: int = 1) -> list[dict]:
    return satirlar(d, "abonelik", _kur, n)


def abonelik_sinavi(olay_sayisi: int = 15, seed: int = 7) -> list[dict]:
    return sinav("abonelik", _kur, "akil", olay_sayisi, seed)
