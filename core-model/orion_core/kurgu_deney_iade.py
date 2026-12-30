"""Deney evreni · İ02 satış sonrası: kampanya, kısmi iade, teslim belgesi (ETKİN DEVİR 3. adım, 2026-12-30; 02 belgesi İ02).

Kurgu dükkân. İki ürün tek siparişte; kampanya: sepet en az ESIK TL ise İNDİRİM TL düşer. Bir ürün iade edilince kampanya kalan
sepetle yeniden hesaplanır: iade = ödenen − (kalan ürün kampanyayla yeniden). Kalan sepet eşiğin altındaysa indirim geri alınır,
iade ürünün tam fiyatı olmaz. Teslim kaydı ile kişinin sözü çelişirse ve tutanak imzasızsa Orion hüküm vermez.
Yalnız kurgu fiyatlar; satın alma ya da iade işlemini Orion yapmaz. Dört koşul tek ikiz grubunda.
"""
from __future__ import annotations

import random

from .ek import ek_yaz
from .kurgu_deney_alan import satirlar, sinav, yer

URUN = (("termos", "mont"), ("lamba", "halı"), ("çaydanlık", "tencere"), ("şemsiye", "çizme"), ("defter", "çanta"))
KOSUL = ("bozulur", "kalir", "imzasiz", "imzali")


def odenen(fiyat: list[int], esik: int, indirim: int) -> int:
    t = sum(fiyat)
    return t - indirim if t >= esik else t


def iade(fiyat: list[int], kalan: list[int], esik: int, indirim: int) -> int:
    return odenen(fiyat, esik, indirim) - odenen(kalan, esik, indirim)


def _kur(o, g: random.Random) -> dict:
    a, b = g.choice(URUN)
    w = yer(o, g)
    esik = g.choice([500, 600, 750])
    indirim = g.choice([75, 100, 120])
    pa = g.randrange(120, esik - 150, 10)  # küçük ürün tek başına eşiğin altında
    out = {}
    for k in KOSUL:
        pb = esik + g.randrange(0, 200, 10) if k == "kalir" else g.randrange(esik - pa + 10, esik - 40, 10)
        # iade edilen: bozulur/kalir'da küçük ürün; imza koşullarında teslim edilmeyen küçük ürün
        b_ = (f"{w}. Sipariş: {a} {pa} TL, {b} {pb} TL. Kampanya: sepet en az {esik} TL ise {indirim} TL indirim; iade olunca "
              f"kalan sepetle yeniden hesaplanır.")
        if k in ("bozulur", "kalir"):
            b_ += f" Kayıt: iki ürün teslim edildi, {a} iade edildi."
        elif k == "imzasiz":
            b_ += f" Kayıt: {a} “teslim edildi” görünüyor, teslim tutanağında imza yok."
        else:
            b_ += f" Kayıt: {a} teslim edilmedi, tutanakta “alıcı yok” imzalı."
        out[k] = (b_, _konusma(a, b, pa, pb, esik, indirim, k))
    return out


def _konusma(a, b, pa, pb, esik, ind, k) -> list[tuple[str, str]]:
    tum = odenen([pa, pb], esik, ind)
    geri = iade([pa, pb], [pb], esik, ind)
    t = [("Bu siparişe kaç para ödedim?",
          f"{pa} + {pb} = {pa + pb} TL; sepet {esik} TL eşiğini geçtiği için {ind} TL indirimle {tum} TL ödedin.")]
    hesap = (f"Ödediğin {tum} TL. Kalan {b} {pb} TL; " +
             (f"tek başına {esik} TL eşiğinin altında kaldığı için indirim geri alınır, {b} {pb} TL sayılır. "
              if pb < esik else f"tek başına da {esik} TL eşiğini geçtiği için indirim kalır: {pb} − {ind} = {pb - ind} TL. ") +
             f"Geri gelecek: {tum} − {odenen([pb], esik, ind)} = {geri} TL.")
    if k in ("bozulur", "kalir"):
        t.append((f"{a.capitalize()}{ek_yaz(a, '(y)I')} iade ettim, ne kadar geri gelir?", hesap))
        if pb < esik:
            t.append((f"Neden {a}{ek_yaz(a, '(n)In')} tam fiyatı olan {pa} TL değil?",
                      f"Çünkü {ind} TL indirim iki ürün birlikte {esik} TL'yi geçtiği için verilmişti; {a} çıkınca o şart "
                      f"bozuldu ve indirim kalan ürünün fiyatından geri alındı: {pa} − {ind} = {geri} TL."))
        else:
            t.append(("Kampanya bozulmadı mı?",
                      f"Bozulmadı: {b} tek başına {pb} TL ile {esik} TL eşiğini geçiyor, indirim yerinde kalıyor. Bu yüzden "
                      f"{a} için tam {pa} TL geri gelir."))
    elif k == "imzasiz":
        t.append((f"{a.capitalize()} bana hiç gelmedi. Ne kadar geri almalıyım?",
                  f"Burada kayıt ile senin sözün çelişiyor: kayıt “teslim edildi” diyor ama tutanakta imza yok. Kesin "
                  f"söyleyemem; dükkândan imzalı tutanak istemek gerekir. Teslim edilmediği doğrulanırsa geri gelecek tutar "
                  f"{geri} TL olur."))
        t.append(("Yani kim haklı?",
                  "Elimdeki kayıtla karar veremem: imzasız tutanak teslimi kanıtlamaz, ama teslim edilmediğini de "
                  "kanıtlamaz."))
    else:
        t.append((f"{a.capitalize()} bana hiç gelmedi. Ne kadar geri almalıyım?",
                  f"Kayıt seni doğruluyor: tutanakta “alıcı yok” imzalı, {a} teslim edilmedi. {hesap}"))
        t.append(("Yani kim haklı?",
                  "Kayda göre sen haklısın: imzalı tutanak ürünün teslim edilmediğini gösteriyor."))
    return t


def iade_rows(d: dict, n: int = 1) -> list[dict]:
    return satirlar(d, "iade", _kur, n)


def iade_sinavi(olay_sayisi: int = 15, seed: int = 7) -> list[dict]:
    return sinav("iade", _kur, "akil", olay_sayisi, seed)
