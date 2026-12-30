"""Deney evreni · G02 kusurlu ölçüm (ETKİN DEVİR 1. adım, 2026-12-30; 06 belgesi §4).

Motor gerçek değeri bilir; konuşma yalnız cihazların gösterdiğini görür. Her gözlem: değer, hata payı, çalışma durumu, kaynağı.
  aralık   çalışan bağımsız cihazların [değer − pay, değer + pay] kesişimi (gerçek değer hep içinde kalır)
  karar    kural "seviye sınırın altına inince / üstüne çıkınca" çalışır; aralık tümüyle bir yandaysa kesin, sınırı içeriyorsa
           kesin karar yok
  kopya    aynı sensörün ikinci ekranı yeni ölçüm değildir, aralığı daraltmaz
  arızalı  arızalı ya da süresi geçmiş cihazın değeri hesaba girmez (zorla ortalanmaz)
  gereksiz aralık zaten kesinse yeniden ölçme önerilmez
Aynı gerçek dünya dört gözlem durumuyla dört konuşma verir (tek ikiz grubu). Değerler onda bir birimle tam sayı tutulur.
Yalnız kendi kurgumuz.
"""
from __future__ import annotations

import random

from .cesitlilik import ikiz_ekle
from .ek import ek_yaz
from .kurgu_deney import Ortam
from .kurgu_deney_eko import S_DUNYA_E, DUNYA_E, _row

DURUM = ("tek", "iki", "kopya", "arizali")
N_OLCUM = 1  # ilçe başına dünya (× 4 durum)
# (yer, ölçülen, birim, kural yönü, işlem)
KONU = (("su deposu", "seviye", "yüzde", "alt", "otomatik dolum başlar"),
        ("serası", "sıcaklık", "derece", "alt", "ısıtıcı çalışır"),
        ("tahıl ambarı", "nem", "yüzde", "ust", "havalandırma açılır"),
        ("süt tankı", "sıcaklık", "derece", "ust", "soğutucu devreye girer"))
CIHAZ = ("duvar göstergesi", "el cihazı", "şamandıralı ölçer", "kayıt cihazı", "dijital panel")


def v(x: int) -> str:
    """Onda bir birimden yazı: 292 → "29,2", 290 → "29\""""
    return str(x // 10) if x % 10 == 0 else f"{x // 10},{x % 10}"


def aralik(olcumler: list[tuple[int, int]]) -> tuple[int, int] | None:
    lo = max(a - h for a, h in olcumler)
    hi = min(a + h for a, h in olcumler)
    return (lo, hi) if lo <= hi else None


def karar(lo: int, hi: int, t: int, yon: str) -> bool | None:
    if yon == "alt":
        return True if hi < t else False if lo >= t else None
    return True if lo > t else False if hi <= t else None


def dunya(o: Ortam) -> dict:
    g = o.g
    yer, ad, birim, yon, islem = g.choice(KONU)
    t = g.choice([200, 250, 300, 350, 400])
    gercek = t + g.randrange(-14, 15)
    if gercek == t:
        gercek += 1
    h1, h2, h3 = g.choice([20, 30]), g.choice([20, 30, 40]), g.choice([1, 2])

    def oku(h):  # çalışan cihaz: gerçek değer payın içinde
        return gercek + g.randrange(-h, h + 1)
    a1 = oku(h1)
    a2 = oku(h2)
    a3 = oku(h3)
    sapma = g.choice([-1, 1]) * g.randrange(40, 80)
    cihaz = g.sample(CIHAZ, 4)
    return {"ad": g.choice(S_DUNYA_E if o.sinav else DUNYA_E), "kasaba": g.choice([x["name"] for x in o.towns]),
            "yer": yer, "olcu": ad, "birim": birim, "yon": yon, "islem": islem, "t": t, "gercek": gercek,
            "o1": (a1, h1), "o2": (a2, h2), "o3": (a3, h3), "bozuk": (gercek + sapma, h1), "cihaz": cihaz,
            "bozuk_neden": g.choice(["kalibrasyon süresi geçen ay doldu", "dün arıza kaydı açıldı",
                                     "pili bitmek üzere, ekranında uyarı var"])}


def _deger(w, a, h):
    return f"{w['birim']} {v(a)}" if w["birim"] == "yüzde" else f"{v(a)} {w['birim']}"


def _ara(w, lo, hi):
    if lo == hi:
        return f"tam {_deger(w, lo, 0)}"
    return (f"yüzde {v(lo)} ile {v(hi)} arası" if w["birim"] == "yüzde" else f"{v(lo)} ile {v(hi)} {w['birim']} arası")


def _sinir(w):
    return _deger(w, w["t"], 0)


def _yorum(w, lo, hi) -> str:
    k = karar(lo, hi, w["t"], w["yon"])
    yan = "altında" if w["yon"] == "alt" else "üstünde"
    if k is None:
        return f"Gerçek değer {_ara(w, lo, hi)}; sınır ({_sinir(w)}) bu aralığın içinde, kesin karar verilemez."
    if k:
        return f"Gerçek değer {_ara(w, lo, hi)}; aralığın tamamı sınırın {yan}, kurala göre {w['islem']}."
    return (f"Gerçek değer {_ara(w, lo, hi)}; aralık sınırı geçmiyor, kurala göre "
            f"{w['islem'].replace('başlar', 'başlamaz').replace('çalışır', 'çalışmaz').replace('açılır', 'açılmaz').replace('girer', 'girmez')}.")


def _yeniden(w, lo, hi) -> str:
    if karar(lo, hi, w["t"], w["yon"]) is None:
        return "Evet, daha hassas bir ölçüm gerekir; şu anki aralık sınırı içeriyor."
    return "Gerek yok. Aralık zaten sınırın bir yanında; yeni ölçüm kararı değiştirmez."


def konusma(w: dict, durum: str) -> tuple[str, list[tuple[str, str]]]:
    c1, c2, c3, c4 = w["cihaz"]
    (a1, h1), (a2, h2), (a3, h3) = w["o1"], w["o2"], w["o3"]
    kural = (f"Kural: {w['olcu']} sınırın ({_sinir(w)}) {'altına inince' if w['yon'] == 'alt' else 'üstüne çıkınca'} "
             f"{w['islem']}.")
    b = f"{w['ad']}. {w['kasaba']} {w['yer']}. {kural}"
    gos = lambda c, a, h: f"{c} {_deger(w, a, h)} gösteriyor, payı ±{v(h)}"
    lo1, hi1 = a1 - h1, a1 + h1
    q1 = f"{gos(c1, a1, h1)[0].upper()}{gos(c1, a1, h1)[1:]}. Ne olur?"
    t1 = (q1, _yorum(w, lo1, hi1))
    if durum == "tek":
        return b, [t1, ("Bir daha ölçmeli miyiz?", _yeniden(w, lo1, hi1))]
    if durum == "iki":
        lo2, hi2 = aralik([(a1, h1), (a2, h2)])
        lo3, hi3 = aralik([(a1, h1), (a2, h2), (a3, h3)])
        return b, [t1,
                   (f"Ayrı bir {c2} da {_deger(w, a2, h2)} gösteriyor, payı ±{v(h2)}. Şimdi?",
                    f"İki ölçümün birlikte mümkün olduğu aralık: {_ara(w, lo2, hi2)}. " + _yorum(w, lo2, hi2).split("; ", 1)[1][0].upper()
                    + _yorum(w, lo2, hi2).split("; ", 1)[1][1:]),
                   (f"Hassas {c3} {_deger(w, a3, h3)} ölçtü, payı ±{v(h3)}.", _yorum(w, lo3, hi3))]
    if durum == "kopya":
        return b, [t1,
                   (f"Aynı sensöre bağlı ikinci ekran da {_deger(w, a1, h1)} yazıyor. Bu kesinleştirir mi?",
                    f"Hayır. Bu ikinci bir ölçüm değil, aynı sensörün kopyası; aralık {_ara(w, lo1, hi1)} olarak kalır."),
                   ("Bir daha ölçmeli miyiz?", _yeniden(w, lo1, hi1))]
    # arızalı: ölçümü hesaba katılmaz
    ab, hb = w["bozuk"]
    return b, [t1,
               (f"{c4[0].upper()}{c4[1:]} {_deger(w, ab, hb)} gösteriyor ama {w['bozuk_neden']}. Ortalamasını alalım mı?",
                f"Hayır. {c4[0].upper()}{c4[1:]}{ek_yaz(c4, '(n)In')} değeri güvenilir değil, hesaba katmıyorum ve ortalamaya da sokmuyorum. "
                f"Çalışan cihaza göre {_ara(w, lo1, hi1)}."),
               ("Bir daha ölçmeli miyiz?", _yeniden(w, lo1, hi1))]


def olcum_ikiz(o: Ortam) -> list[dict]:
    w = dunya(o)
    rows = []
    for du in DURUM:
        b, turns = konusma(w, du)
        r = _row(b, turns, "deney-olcum")
        if not r:
            return []
        r["deney"] = f"olcum/{du}"
        r["olcum"] = {"durum": du, "gercek": w["gercek"], "t": w["t"], "yon": w["yon"]}
        rows.append(r)
    return rows


def olcum_rows(d: dict, n: int = N_OLCUM) -> list[dict]:
    o = Ortam(d, False, random.Random(f"{d.get('seed', 0)}-deney-olcum"))
    out = []
    for _ in range(n):
        c = olcum_ikiz(o)
        if c:
            ikiz_ekle(out, c, d, "kurgu_deney_olcum")
    return out


def olcum_sinavi(dunya_sayisi: int = 15, seed: int = 7) -> list[dict]:
    o = Ortam(None, True, random.Random(f"deney-olcum-sinavi-{seed}"))
    out = []
    for _ in range(dunya_sayisi):
        for r in olcum_ikiz(o):
            for j, (q, a) in enumerate(r["turns"]):
                out.append({"alan": "akil", "tur": "deney-olcum", "bilgi": r["bilgi"], "gecmis": r["turns"][:j],
                            "soru": q, "altin": a, "deney": r["deney"]})
    return out
