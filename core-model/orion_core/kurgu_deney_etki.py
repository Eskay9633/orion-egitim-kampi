"""Deney evreni · G07 birleşik etkiler (ETKİN DEVİR 1. adım, 2026-12-30; 06 belgesi §9).

İki bağımsız olay (dün elektrik kesintisi, pazarda ek talep, bugün maaş, ek kamyon) aynı pazar gününü etkiler. Motor
(`kurgu_deney_eko.simulate`, yeni motor yok) dört kolu AYNI başlangıçtan ayrı ayrı koşturur: hiçbiri, yalnız A, yalnız B,
ikisi birlikte. Etkileşim türü kolların sonucundan (eksik kalan kg) çıkar; cevap yazan kod türü seçmez:

  birlikte zarar      ayrı ayrı sorun yok, birlikte eksik kalıyor
  birlikte gerekli    ihtiyaç ancak ikisi birlikteyken tamamlanıyor
  alternatif          ikisi de tek başına yetiyor
  bağımsız            A'nın etkisi B varken de yokken de aynı
  maskeleme           B'nin tek başına etkisi var ama A varken görünmüyor
  güçlendirme         B, A'nın etkisini büyütüyor
  azaltma             B, A'nın etkisini küçültüyor

Konuşma 5 tur: dört kol (her biri motorun gün kaydıyla) ve etkileşim sorusu. Dört kol aynı olayın görünümleridir,
ayrı olay sayılmaz (`olay_id`). Sınav dünyaları ayrık birleşimden (`AYRIK`) ve sınav adlarından gelir. Kaynak yalnız
Orion'un kendi motoru; dış veri yok.
"""
from __future__ import annotations

import random
from itertools import combinations

from .cesitlilik import ikiz_ekle
from .kurgu_deney import Ortam
from .kurgu_deney_eko import DUNYA_E, S_DUNYA_E, _row, mek, olay, simulate

SINIF = ("birlikte-zarar", "birlikte-gerekli", "alternatif", "bagimsiz", "maskeleme", "guclendirme", "azaltma")
OLAYLAR = ("kesinti", "talep", "maas", "kamyon")
# Sınavda kalan birleşimler (fiyat kuralı, olay çifti): 12 birleşimin 3'ü eğitimde hiç görülmez. Ölçüldü (20 000
# deneme): alternatif ve birlikte-gerekli yalnız (talep, maaş+kamyon), birlikte-zarar yalnız (talep, kesinti+şenlik)
# birleşiminde oluşuyor; bunlar eğitimde kalır, sınav öteki beş türü görülmemiş birleşimde ölçer.
AYRIK_ETKI = {("talep", ("talep", "kamyon")), ("kota", ("maas", "kamyon")), ("kota", ("kesinti", "maas"))}
N_ETKI = 3  # ilçe başına konuşma (kendi tohumu); seçimde aile `deney`


def _olay_metni(ad: str, p: dict) -> str:
    return {"kesinti": "dün elektrik kesintisi",
            "talep": f"şenlik (talep +{p['k']} kg)",
            "maas": f"bugün maaş (kasaya +{p['E']} lira)",
            "kamyon": f"ek kamyon (depoya +{p['T']} kg)"}[ad]


def _kural(w: dict) -> str:
    """Kısa kural metni (Bilgi sınırı): anlam kurgu_deney_eko.kural ile aynı"""
    fv, fp = w["f"]
    fiyat = ("Fiyat = taban × talep ÷ arz (taban ile üç katı arası)." if fv == "talep" else
             f"Fiyat sabit; kişi başı {fp['Q']} kg kota, arz talepten azsa kota yarıya iner.")
    return f"{fiyat} Depo günde {w['a'][1]['S']} kg verir, dün elektrik kesildiyse yarısı bozuk. Ödeme peşin."


def _kisa(ad: str) -> str:
    return {"kesinti": "elektrik kesintisi", "talep": "şenlik", "maas": "maaş", "kamyon": "ek kamyon"}[ad]


def _in(ad: str) -> str:
    """ilgi eki: "… etkisi" için"""
    return {"kesinti": "elektrik kesintisinin", "talep": "şenliğin", "maas": "maaşın", "kamyon": "ek kamyonun"}[ad]


def _kol(w: dict, s: dict, p: dict, acik: set) -> dict:
    """Bir kol: olaylar yalnız tanımlı oldukları alana dokunur; geri kalan her şey aynı başlangıçtan"""
    w2 = dict(w)
    s2 = dict(s, kesinti={0} if "kesinti" in acik else set(), D0=s["D0"] + (p["k"] if "talep" in acik else 0))
    if "kamyon" in acik:
        w2["a"] = ("depo", {"S": w["a"][1]["S"] + p["T"]})
    if "maas" in acik:
        w2["b"] = ("maas", {"M": 1, "E": p["E"]})
    return simulate(w2, s2, gun_sayisi=1)


def sinif(e00: int, e10: int, e01: int, e11: int) -> str | None:
    """Dört kolun eksik kg değerinden etkileşim türü (yalnız aritmetik; cevap metninden bağımsız)"""
    dA0, dA1, dB0, dB1 = e10 - e00, e11 - e01, e01 - e00, e11 - e10
    if e00 == e10 == e01 == 0 < e11:
        return "birlikte-zarar"
    if e11 == 0 < min(e00, e10, e01):
        return "birlikte-gerekli"
    if e00 > 0 == e10 == e01 == e11:
        return "alternatif"
    if dA0 == dA1 != 0 and dB0 == dB1 != 0:
        return "bagimsiz"
    if (dB0 != 0 == dB1 and dA0 != 0) or (dA0 != 0 == dA1 and dB0 != 0):
        return "maskeleme"
    if dA0 * dA1 > 0 and abs(dA1) > abs(dA0):
        return "guclendirme"
    if dA0 * dA1 > 0 and abs(dA1) < abs(dA0):
        return "azaltma"
    return None


def _tur(o: dict) -> str:
    gun = o["iz"][0].split(": ", 1)[1]
    sonu = "İhtiyaç tamam." if not o["eksik"] else f"{o['eksik']} kg eksik kalır."
    return f"{gun[:1].upper()}{gun[1:]} {sonu}"


def _son(cls: str, a: str, b: str, e: tuple) -> tuple[str, str]:
    e00, e10, e01, e11 = e
    A, B = _kisa(a), _kisa(b)
    dA0, dA1 = e10 - e00, e11 - e01
    if cls == "birlikte-zarar":
        return (f"Eksikliğin tek nedeni {A} mi?",
                f"Hayır. Tek başına {A} de {B} de eksik bırakmıyor; ikisi aynı gün olunca {e11} kg eksik kalıyor. "
                "Eksikliği iki olayın birlikte olması yaratıyor.")
    if cls == "birlikte-gerekli":
        return (f"{A.capitalize()} tek başına yeter mi?",
                f"Hayır. Yalnız {A} olursa {e10} kg, yalnız {B} olursa {e01} kg eksik kalıyor. "
                "İhtiyaç ancak ikisi birlikte olunca tamamlanıyor.")
    if cls == "alternatif":
        return (f"İhtiyacın tamamlanması için {A} ve {B} birlikte mi gerekli?",
                f"Hayır. İkisi de yokken {e00} kg eksik kalıyor; {A} tek başına da {B} tek başına da ihtiyacı "
                "tamamlıyor. Biri yeterli.")
    if cls == "bagimsiz":
        return (f"{B.capitalize()} olunca {_in(a)} etkisi değişiyor mu?",
                f"Hayır. {A.capitalize()}, {B} yokken de varken de eksiği {abs(dA0)} kg "
                f"{'artırıyor' if dA0 > 0 else 'azaltıyor'}. İki etki birbirinden bağımsız, toplanıyor.")
    if cls == "maskeleme":
        if e01 - e00 != 0 and e11 - e10 == 0:
            x, y, d0, xi = B, A, e01 - e00, _in(b)
        else:
            x, y, d0, xi = A, B, dA0, _in(a)
        return (f"İki olay birlikteyken {xi} etkisi neden görünmüyor?",
                f"{x.capitalize()} tek başına eksiği {abs(d0)} kg {'artırıyor' if d0 > 0 else 'azaltıyor'}, ama {y} "
                f"varken eksik hiç değişmiyor: sonucu {y} belirliyor, {xi} etkisi örtülüyor.")
    yon = "artırıyor" if dA0 > 0 else "azaltıyor"
    if cls == "guclendirme":
        return (f"{B.capitalize()}, {_in(a)} etkisini nasıl değiştiriyor?",
                f"Büyütüyor. {A.capitalize()} eksiği {B} yokken {abs(dA0)} kg, {B} varken {abs(dA1)} kg {yon}.")
    return (f"{B.capitalize()}, {_in(a)} etkisini nasıl değiştiriyor?",
            f"Hafifletiyor. {A.capitalize()} eksiği {B} yokken {abs(dA0)} kg, {B} varken yalnız {abs(dA1)} kg {yon}.")


def etki_vaka(o: Ortam, istenen: str | None = None, deneme: int = 60) -> dict | None:
    """Bir dünya + iki olay → dört kol + tür. `istenen` verilirse yalnız o türe denk gelen vaka döner."""
    g = o.g
    for _ in range(deneme):
        s = olay(o)
        fv = g.choice(["talep", "kota"])
        a, b = g.choice(list(combinations(OLAYLAR, 2)))
        if ((fv, (a, b)) in AYRIK_ETKI) != o.sinav:
            continue
        w = {"ad": g.choice(S_DUNYA_E if o.sinav else DUNYA_E), "f": ("kota", {"Q": g.choice([6, 8, 10, 12])}) if fv == "kota" else mek(g, "f", fv), "a": mek(g, "a", "depo"),
             "b": ("nakit", {}), "d": ("sabit", {})}
        p = {"k": g.choice([4, 6, 8, 12]), "E": g.choice([40, 60, 100, 150]), "T": g.choice([6, 10, 16])}
        s["C"] = s["P0"] * g.randint(2, 16)
        kol = {k: _kol(w, s, p, set(k)) for k in [(), (a,), (b,), (a, b)]}
        e = tuple(kol[k]["eksik"] for k in [(), (a,), (b,), (a, b)])
        cls = sinif(*e)
        if cls is None or (istenen and cls != istenen):
            continue
        return {"w": w, "s": s, "p": p, "a": a, "b": b, "kol": kol, "e": e, "sinif": cls}
    return None


def konusma(v: dict, g: random.Random) -> dict | None:
    w, s, p, a, b, kol, e = v["w"], v["s"], v["p"], v["a"], v["b"], v["kol"], v["e"]
    b_ = (f"{w['ad']}. {_kural(w)} İhtiyaç {s['N']} kg {s['mal']}, kasa {s['C']} lira, taban {s['P0']} lira/kg, "
          f"pazar talebi {s['D0']} kg. Olası olaylar: {_olay_metni(a, p)}; {_olay_metni(b, p)}.")
    A, B = _kisa(a), _kisa(b)
    sor = g.choice([("İkisi de olmazsa ihtiyaç karşılanır mı?", "Yalnız {x} olursa?", "İkisi aynı gün olursa?"),
                    ("Hiçbir olay yaşanmazsa ne kadar alırım?", "Sadece {x} olsa?", "İkisi birden olursa?")])
    turns = [(sor[0], _tur(kol[()])), (sor[1].format(x=A), _tur(kol[(a,)])), (sor[1].format(x=B), _tur(kol[(b,)])),
             (sor[2], _tur(kol[(a, b)])), _son(v["sinif"], a, b, e)]
    r = _row(b_, turns, "deney-etki-" + v["sinif"], w=w)
    if r:
        r["etki"] = {"olaylar": [a, b], "eksik": list(e), "sinif": v["sinif"]}
    return r


def etki_rows(d: dict, n: int = N_ETKI) -> list[dict]:
    """İlçe tohumundan (ortak akış tüketilmez); türler sırayla istenir, bulunamayan tür zorlanmaz"""
    o = Ortam(d, False, random.Random(f"{d.get('seed', 0)}-deney-etki"))
    out = []
    for i in range(n):
        v = etki_vaka(o, SINIF[(d.get("seed", 0) + i) % len(SINIF)], deneme=600)
        r = konusma(v, o.g) if v else None
        if r:
            ikiz_ekle(out, [r], d, "kurgu_deney_etki")
    return out


def etki_sinavi(adet: int = 70, seed: int = 7) -> list[dict]:
    """Bağımsız sınav: sınav dünya adları ve eğitimde görülmeyen birleşimler; her tür eşit"""
    o = Ortam(None, True, random.Random(f"deney-etki-sinavi-{seed}"))
    out = []
    for i in range(adet):
        v = etki_vaka(o, SINIF[i % len(SINIF)], deneme=600)
        r = konusma(v, o.g) if v else None
        if not r:
            continue
        *gecmis, (q, ans) = r["turns"]
        out.append({"alan": "akil", "tur": r["kind"], "bilgi": r["bilgi"], "gecmis": gecmis, "soru": q, "altin": ans,
                    "etki": r["etki"], "deney": r.get("deney")})
    return out
