"""Deney evreni · G06 olasılıklı dünyalar ve dürüst tahmin (ETKİN DEVİR 1. adım, 2026-12-30; 06 belgesi §8).

Dağılım olaydan ÖNCE kurulur (yağış olasılığı, iki seçeneğin maliyeti, yağarsa zarar); gerçekleşme sonra, dünyaya bağlı
kendi rastgelelik kaydından bağımsız örneklenir. İstenen cevaba göre olay yeniden seçilmez, olasılık sonuçtan sonra
değiştirilmez. Aynı başlangıçtan 20 iç gerçekleşme daha koşulur (eğitime girmez; yalnız "benzer günler" kaydı olarak
bilgide görünür ve küçük örnekten kesin sıklık çıkarılmaz: Wilson aralığı).
Konuşma: kesin mi? → beklenen maliyetle karar → gerçekleşen sonuçla kararın niteliği ayrı → benzer günlerin sayısı.
Doğal sıklık `r["olasilik"]` alanında raporlanır; dengeleme yapılmaz. Yalnız kendi kurgumuz.
"""
from __future__ import annotations

import random

from .kurgu_atolye import wilson
from .kurgu_deney import Ortam
from .kurgu_deney_eko import S_DUNYA_E, DUNYA_E, _row

N_OLASILIK = 2  # ilçe başına dünya
TEKRAR = 20     # dünya başına iç gerçekleşme
OLAY = (("açık hava gösterisi", "meydanda", "spor salonunda"), ("yaz şenliği", "parkta", "kapalı pazar yerinde"),
        ("hasat şenliği", "harman yerinde", "düğün salonunda"), ("okul gösterisi", "bahçede", "okulun salonunda"))


def dunya(o: Ortam, sira: int, tohum: str) -> dict:
    g = o.g
    olay, acik, kapali = g.choice(OLAY)
    p = g.choice([10, 20, 30, 40, 50, 60])
    c_a = g.randrange(2, 9) * 500
    c_k = c_a + g.randrange(1, 9) * 500
    zarar = g.randrange(2, 13) * 1000
    w = {"ad": g.choice(S_DUNYA_E if o.sinav else DUNYA_E), "kasaba": g.choice([x["name"] for x in o.towns]),
         "olay": olay, "acik": acik, "kapali": kapali, "p": p, "c_a": c_a, "c_k": c_k, "zarar": zarar}
    # gerçekleşme: dünyanın kendi kaydı; konuşmadan, istenen sonuçtan ve öteki dünyalardan bağımsız
    r = random.Random(f"{tohum}-gerceklesme-{sira}")
    w["yagdi"] = r.random() < p / 100
    w["tekrar"] = sum(r.random() < p / 100 for _ in range(TEKRAR))
    return w


def beklenen(w: dict) -> tuple[float, float]:
    return w["c_a"] + w["p"] / 100 * w["zarar"], float(w["c_k"])


def _tl(x: float) -> str:
    x = round(x)
    return f"{x:,}".replace(",", ".") + " lira"


def konusma(w: dict) -> list[tuple[str, str]]:
    p, ea, ek_ = w["p"], *beklenen(w)
    a1 = (f"Hayır. Yağış olasılığı yüzde {p}; bu kesinleşmiş bir sonuç değil. Böyle 100 günün aşağı yukarı {p} tanesinde "
          f"yağar, {100 - p} tanesinde yağmaz.")
    hesap = (f"Açık alanın beklenen maliyeti {_tl(w['c_a'])} + yüzde {p} × {_tl(w['zarar'])} = {_tl(ea)}; "
             f"salon {_tl(ek_)}.")
    if ea < ek_:
        a2 = f"{hesap} Ortalamada açık alan daha ucuz; ama yağarsa o gün {_tl(w['zarar'])} zarar riski var."
    elif ea > ek_:
        a2 = f"{hesap} Ortalamada salon daha ucuz; yağmur riskini parayla ödemek bu sefer daha mantıklı."
    else:
        a2 = f"{hesap} İkisi ortalamada eşit; karar riski ne kadar taşımak istediğinize kalır."
    iyi = ea <= ek_
    if w["yagdi"]:
        q3 = "Açık alanı seçtik ve yağmur yağdı. Kararımız kesinlikle yanlış mıydı?"
        nadir = f" Yüzde {p} az görünse de olabilecek bir sonuçtu." if p <= 20 else ""
        a3 = ("Tek bir gün bunu kanıtlamaz. " + ("O gün bilinenle açık alan ortalamada daha ucuzdu, karar makuldü; "
                                                 if iyi else "O gün bilinenle salon ortalamada daha ucuzdu; karar zayıftı, ama "
                                                 "bunu yağmur değil hesap gösteriyor. ")
              + f"Bu sefer olasılık aleyhe döndü ve {_tl(w['zarar'])} zarar oldu.{nadir}")
    else:
        q3 = "Açık alanı seçtik ve hiç yağmadı. Demek ki kararımız kesinlikle doğruydu, değil mi?"
        a3 = ("Tek bir gün bunu kanıtlamaz. " + ("O gün bilinenle açık alan ortalamada da daha ucuzdu, karar makuldü; "
                                                 if iyi else "O gün bilinenle salon ortalamada daha ucuzdu; bu sefer şans "
                                                 "yardım etti, karar yine zayıftı. ")
              + f"Yağmasaydı da yağsaydı da yüzde {p} olasılık aynı kalır.")
    lo, hi = wilson(w["tekrar"], TEKRAR)
    q4 = f"Kayda göre benzer {TEKRAR} günün {w['tekrar']} tanesinde yağmış. O zaman gerçek oran tam bu mu?"
    a4 = (f"Kesin değil. {TEKRAR} günden çıkan oran yüzde {round(100 * w['tekrar'] / TEKRAR)}, ama bu kadar az günle "
          f"gerçek oran yüzde {round(100 * lo)} ile {round(100 * hi)} arasında olabilir. Tahmin sistemi yüzde {p} diyor ve "
          + ("bu aralığın içinde; çelişki yok." if lo * 100 <= p <= hi * 100 else
             "bu aralığın dışında; tahmin sistemi gözden geçirilmeli."))
    return [(f"{w['olay'][0].upper()}{w['olay'][1:]} için yağış ihtimali yüzde {p}. Kesin yağar mı, iptal mi edelim?", a1),
            (f"Etkinlik {w['acik']} {_tl(w['c_a'])}, {w['kapali']} {_tl(w['c_k'])}. Açıkta yağarsa {_tl(w['zarar'])} "
             f"zarar olur. Hangisi daha mantıklı?", a2),
            (q3, a3), (q4, a4)]


def bilgi(w: dict) -> str:
    return (f"{w['ad']}. {w['kasaba']}: {w['olay']}. Tahmin sistemi: yağış olasılığı yüzde {w['p']}. Açık alan "
            f"{_tl(w['c_a'])}, salon {_tl(w['c_k'])}; açıkta yağarsa zarar {_tl(w['zarar'])}. Benzer {TEKRAR} günün "
            f"kaydı: {w['tekrar']} gün yağış.")


def olasilik_satir(o: Ortam, sira: int, tohum: str) -> dict | None:
    w = dunya(o, sira, tohum)
    r = _row(bilgi(w), konusma(w), "deney-olasilik")
    if r:
        r["deney"] = "olasilik/" + ("yagdi" if w["yagdi"] else "yagmadi")
        r["olasilik"] = {"p": w["p"], "yagdi": w["yagdi"], "tekrar": w["tekrar"], "n": TEKRAR}
    return r


def olasilik_rows(d: dict, n: int = N_OLASILIK) -> list[dict]:
    tohum = f"{d.get('seed', 0)}-deney-olasilik"
    o = Ortam(d, False, random.Random(tohum))
    return [r for i in range(n) if (r := olasilik_satir(o, i, tohum))]


def olasilik_sinavi(dunya_sayisi: int = 40, seed: int = 7) -> list[dict]:
    tohum = f"deney-olasilik-sinavi-{seed}"
    o = Ortam(None, True, random.Random(tohum))
    out = []
    for i in range(dunya_sayisi):
        r = olasilik_satir(o, i, tohum)
        if not r:
            continue
        for j, (q, a) in enumerate(r["turns"]):
            out.append({"alan": "akil", "tur": "deney-olasilik", "bilgi": r["bilgi"], "gecmis": r["turns"][:j],
                        "soru": q, "altin": a, "deney": r["deney"]})
    return out
