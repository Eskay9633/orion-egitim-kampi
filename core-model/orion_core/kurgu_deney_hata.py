"""Hedefi olan ve hata yapan kasabalılar (2026-12-28, sahibin onayı): kasabalının bir amacı ve bir kararı vardır; kararı
çoğu kez bir halkayı atlayan, sınırı yanlış okuyan ya da bir kuralı unutan bir hesaba dayanır. Orion kararı motorun
gün gün hesabıyla sınar: tutmuyorsa hatanın hangi adımda olduğunu ve nedenini söyler, doğru günü verir, amaca
yetişip yetişmediğini yazar; tutuyorsa "tutuyor" der ve hata uydurmaz (ikiz).

Motor `kurgu_deney_saglik` ile aynıdır (yol → ilaç → klinik); kasabalının yanlış inancı aynı motorun bir halkası
değiştirilmiş koşusudur (yolu yok saymak, reçete kalabalığını atlamak, taşanı unutmak, sınırı "≤" okumak, köyden
gelemeyenleri unutmak, günlük satışı düşmemek). Gerçekleşeni motor hesaplar. Tür `deney-hata`; sınav `hata_sinavi`
(sınav adları, ayrık birleşimler). Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random

from . import kurgu_deney_saglik as S
from .kurgu_deney import ROOM, Ortam, gun
from .kurgu_deney_bag import _duyuru_ekle, _gunler, _row

N_HATA = 10  # ilçe başına ikiz
HATA = {
    "yol": "Hata: yolu hesaba katmadın.",
    "ilac": "Hata: ilaç halkasını atladın.",
    "devir": "Hata: taşan hastaları unuttun.",
    "esit": "Hata: sınırı yanlış okudun.",
    "koy": "Hata: köyden gelemeyenleri unuttun.",
    "satis": "Hata: günlük satışı düşmedin.",
}
GEREKCE = {  # kasabalının kendi sözü (yarısında söylenir; hatayı Orion yine kendi bulur)
    "yol": ["yağmur ilacı etkilemez diye düşündüm", "yol kapansa da eczane işler dedim"],
    "ilac": ["o gün kliniğe hep gelen kadar hasta gelir dedim", "eczanedeki durum kliniği değiştirmez dedim"],
    "devir": ["önceki günün kalabalığı ertesi güne geçmez dedim", "her gün sıfırdan başlar diye düşündüm"],
    "esit": ["{C} hasta gelse de sığarım dedim", "tam {C} kişide de yer olur diye düşündüm"],
    "koy": ["köy yolu klinik sırasını değiştirmez dedim", "köyden gelenleri saymadım, nasılsa az"],
    "satis": ["stok başta yeterli dedim", "kamyon geldikçe stok artar diye düşündüm"],
}
ACILIS = ["Merhaba, ben {k}.", "{k} ben.", "Selam, {k} yazıyor.", ""]


def _neden(tur: str, w: dict, s: dict, yo: dict, il: dict) -> str:
    """Hatanın nedeni, motorun bulduğu olguyla"""
    (e, pe), (k, pk) = w["e"], w["k"]
    if tur == "yol":
        if e == "haftalik":
            return f"{gun(pe['X'])} yol kapalı, kamyon ilk açık güne kalıyor; bu yüzden ilaç {_gunler(il['yok'])} yetmiyor."
        gel = "kamyon gelmiyor" if e == "gunluk" else f"yedek depodan yalnız {pe['Q'] // 2} kutu geliyor"
        return f"Yol {_gunler(yo['kapali'])} kapalı, {gel}; bu yüzden ilaç {_gunler(il['yok'])} yetmiyor."
    if tur == "ilac":
        return f"İlaç {_gunler(il['yok'])} yetmiyor; o günler kliniğe {pk['E']} kişi de reçete için geliyor."
    if tur == "devir":
        return "Bu klinikte günde bakılamayan hasta ertesi güne kalıyor; sıra birikiyor."
    if tur == "esit":
        return f"Klinik günde {pk['C']} hasta bakar; {pk['C']} hasta gelince dolu, yer ancak {pk['C']} hastadan az gelince var."
    if tur == "koy":
        return (f"Yol {_gunler(yo['kapali'])} kapalı; o gün gelemeyen {pk['V']} köylü yolun açıldığı ilk gün geliyor, "
                "sıra o gün kabarıyor.")
    return f"Eczanede her gün {s['c']} kutu satılıyor; stok {_gunler(il['yok'])} yetmiyor."


def _inanc(tur: str, w: dict, s: dict, yo: dict, il: dict, hedef: str) -> int | None:
    """Kasabalının yanlış hesabıyla seçtiği gün (aynı motor, bir halka değişmiş)"""
    if tur == "yol" and S.kos_ilac(w, s, [])["yok"] == il["yok"]:
        return None  # yol ilacı değiştirmiyorsa "yolu hesaba katmadın" bu hatanın adı değildir
    if hedef == "ilac":
        if tur == "yol" and yo["kapali"]:
            yok = S.kos_ilac(w, s, [])["yok"]
        elif tur == "satis":
            yok = []
        else:
            return None
        return next((d for d in range(s["A"], S.GUN + 1) if d not in yok), None)
    kapali, yok, w2, esit = yo["kapali"], il["yok"], w, False
    k, pk = w["k"]
    if tur == "yol" and kapali:
        kapali, yok = [], S.kos_ilac(w, s, [])["yok"]
    elif tur == "ilac" and yok:
        yok = []
    elif tur == "devir" and k != "red":
        w2 = {**w, "k": ("red", pk)}
    elif tur == "esit":
        esit = True
    elif tur == "koy" and k == "koy":
        w2 = {**w, "k": ("sira", pk)}
    else:
        return None
    return S.kos_klinik(w2, s, kapali, yok, esit)["ilk"]


def konusma(o: Ortam, hata: bool) -> dict | None:
    g, sinav = o.g, o.sinav
    w = S.dunya(g, sinav, o.adlar)
    if not w:
        return None
    s = S.olay(o, w)
    yo, il, kl = S.kos(w, s)
    hedef = "ilac" if g.random() < 0.35 else "klinik"
    if hedef == "ilac":
        gercek = next((d for d in range(s["A"], S.GUN + 1) if d not in il["yok"]), None)
    else:
        gercek = kl["ilk"]
    G = g.randint(s["A"], S.GUN)
    tur = None
    if hata:
        turler = ["yol", "satis"] if hedef == "ilac" else ["yol", "ilac", "devir", "esit", "koy"]
        g.shuffle(turler)
        for t in turler:
            P = _inanc(t, w, s, yo, il, hedef)
            # yanlış karar: kasabalı gerçekte uygun olmayan, gerçek ilk günden önceki bir günü seçer
            if P is not None and (gercek is None or P < gercek):
                tur = t
                break
        if not tur:
            return None
    else:
        P = gercek
        if P is None:
            return None
    kisi = o.kisi()
    if hedef == "ilac":
        amac = g.choice([f"İlacım bitiyor, en geç {gun(G)} eczaneden almam lazım.", f"Amacım ilacımı en geç {gun(G)} almak."])
        karar = f"{gun(P)} eczaneye giderim"
    else:
        amac = g.choice([f"Amacım en geç {gun(G)} muayene olmak.", f"En geç {gun(G)} doktora görünmem lazım."])
        karar = f"{gun(P)} kliniğe giderim"
    neden = ""
    if tur and g.random() < 0.5:
        neden = ", çünkü " + g.choice(GEREKCE[tur]).format(C=w["k"][1]["C"])
    elif not tur and g.random() < 0.4:
        neden = ", çünkü gün gün hesapladım"
    q = " ".join(x for x in [
        g.choice(ACILIS).format(k=kisi), f"{s['kasaba']} köyündeyim.", S._yagis(s["yagis"]),
        f"Eczanede başta {s['S0']} kutu var, günde {s['c']} kutu satılıyor.",
        f"Kliniğe her gün {s['D0']} hasta geliyor." if hedef == "klinik" else "",
        f"{gun(s['A'])}den önce gidemem." if s["A"] > 1 else "", amac,
        f"Kararım: {karar}{neden}.", g.choice(["Doğru mu?", "Sence bu karar tutar mı?", "Bir bakar mısın, doğru mu düşünmüşüm?"]),
    ] if x)
    # gerçek hesap: yol → ilaç → (klinik); kasabalının seçtiği güne kadar ve doğru güne kadar
    adim = [f"Önce yol: {S.sonuc_yol(yo)}.", f"Sonra ilaç: {S.sonuc_ilac(il)}."]
    if hedef == "klinik":
        adim.append("Klinik gün gün: " + " ".join(kl["iz"] if gercek else S.kos_klinik(w, {**s, "A": P}, yo["kapali"], il["yok"])["iz"]))
        son = S.sonuc_klinik(kl)
        alt = f"klinikte ilk yer {gun(gercek)}" if gercek else "bu hafta klinikte yer yok"
    else:
        adim[1] = "Sonra ilaç gün gün: " + " ".join(il["iz"]) + f" Yani {S.sonuc_ilac(il)}."
        son = f"ilaç ilk {gun(gercek)} bulunur" if gercek else "bu hafta ilaç bulunmaz"
        alt = son
    yetis = gercek is not None and gercek <= G
    hedef_soz = (f"Hedef: yetişiyor, {gun(G)} sınırın içinde." if yetis else
                 f"Hedef: yetişmiyor; {gun(G)} sınırına kadar uygun gün yok.")
    if tur:
        olmaz = (f"{gun(P)} klinikte yer yok" if hedef == "klinik" else f"{gun(P)} ilaç yetmiyor")
        a = (f"Karar: tutmuyor. {HATA[tur]} {_neden(tur, w, s, yo, il)} Doğru hesap: " + " ".join(adim)
             + f" Sonuç: {olmaz}; {alt}. {hedef_soz}")
        isaret = ["Karar: tutmuyor.", HATA[tur], f"Sonuç: {olmaz}"]
        yasak = ["Karar: tutuyor."] + [h for t, h in HATA.items() if t != tur]
    else:
        a = "Karar: tutuyor. Hesabı sınadım: " + " ".join(adim) + f" Sonuç: {son}. {hedef_soz}"
        if not yetis:
            a += " Daha erken bir gün de yok; seçtiğin gün en iyisi."
        isaret = ["Karar: tutuyor.", f"Sonuç: {son}"]
        yasak = ["Karar: tutmuyor."] + list(HATA.values())
    isaret.append(hedef_soz.split(";")[0].split(",")[0])
    b = f"Dünya: {w['ad']}."
    kalan = []
    for k in S.kural(w):
        if not kalan and len(b + " " + k) <= ROOM:
            b += " " + k
        else:
            kalan.append(k)
    if kalan:
        q = _duyuru_ekle(q, kalan)
    return {"bilgi": b, "turns": [[q, a]], "isaret": isaret, "yasak": yasak, "tur": tur or "dogru", "hedef": hedef,
            "deney": "hata/" + "/".join(S.rel(w))}


def hata_cift(o: Ortam) -> list:
    """İkiz: biri yanlış karar (hatası ve nedeni), öteki doğru karar (hata uydurulmaz)"""
    out = []
    for hata in (True, False):
        for _ in range(20):
            k = konusma(o, hata)
            if k:
                break
        else:
            return []
        r = _row(k["bilgi"], k["turns"], "deney-hata", k["isaret"], k["yasak"], k["deney"])
        if not r:
            return []
        r["_k"] = k
        out.append(r)
    return out


def hata_rows(d: dict, n: int = N_HATA) -> list[dict]:
    """İlçenin tohumundan (ortak akış tüketilmez); kişiler, kasabalar, yağış ilçe kaydından"""
    o = Ortam(d, False, random.Random(f"{d.get('seed', 0)}-deney-hata"))
    out, k = [], 0
    for _ in range(n * 12):
        c = hata_cift(o)
        if c:
            for r in c:
                r.pop("_k", None)
            out += c
            k += 1
            if k >= n:
                break
    return out


def hata_sinavi(cift: int = 16, seed: int = 7) -> list[dict]:
    """Sınav adları, ayrık birleşimler; her ikizin iki maddesi ayrı puanlanır"""
    o = Ortam(None, True, random.Random(f"deney-hata-sinavi-{seed}"))
    out, i, deneme = [], 0, 0
    while i < cift and deneme < cift * 60:
        deneme += 1
        c = hata_cift(o)
        if not c:
            continue
        for ki, r in enumerate(c):
            k = r["_k"]
            q, a = k["turns"][0]
            out.append({"no": f"deney-hata-{i}-{ki}", "alan": "akil", "tur": "deney-hata", "bilgi": k["bilgi"], "gecmis": [],
                        "soru": q, "altin": a, "beklenen": k["isaret"], "biri": [],
                        "yasak": [y for y in k["yasak"] if y not in k["isaret"]], "sirali": False, "ajan": "sophia",
                        "bakis": "capa", "cift": f"deney-hata-{i}", "deney": k["deney"], "hata": k["tur"]})
        i += 1
    return out
