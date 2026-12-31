"""Deney evreni · K02 gerekli tur bağımlılığı (Simülasyon V6, 5B.2; 10 belgesi K02).

Sonraki cevap, kullanıcının önceki turda söylediği gerçek bir koşula bağlıdır ve bu bağ motorla ölçülür. Her olay üç daldır
(tek ikiz grubu):
- `bagli`: kullanıcı koşulu önceki turda söyler → cevap o koşulla hesaplanır;
- `yok`: önceki tur yok → koşul kararı değiştiriyorsa iki dal ya da soru, değiştirmiyorsa doğrudan cevap (E03 ile aynı ilke);
- `ilgisiz`: önceki turda ilgisiz bir söz → cevap `yok` ile aynıdır (ilgisiz tur cevabı değiştirmez).
Sekiz bağımlılık türü, her biri kendi küçük motoruyla: bilet (öğrenci), gübre (saksı boyu), kargo (köy/merkez, eşik),
randevu (gün dilimi), tarif (kişi sayısı), iade (kutu açık mı, süre), yol (yürüyüş/bisiklet), bütçe (cepteki para).
Hepsi kurgu; gerçek tarife ya da ürün yoktur.
"""
from __future__ import annotations

import random

from .ek import ek
from .kurgu_deney_alan import adlar, saat, satirlar, sinav, yer

TURLER = ("bilet", "gubre", "kargo", "randevu", "tarif", "iade", "yol", "butce")
KOSUL = ("bagli", "yok", "ilgisiz")


def _n(x: float) -> str:
    return (f"{x:.2f}".rstrip("0").rstrip(".")).replace(".", ",")


def motor(tur: str, p: dict, bilinen: bool) -> str:
    """Cevabın kendisi: p olayın sayıları, bilinen = koşul kullanıcıdan duyuldu mu"""
    if tur == "bilet":
        tam, yari = p["taban"] + p["km"], (p["taban"] + p["km"]) / 2
        if bilinen:
            return f"Öğrenci olduğun için yarı fiyat ödersin: ({p['taban']} + {p['km']}) ÷ 2 = {_n(yari)} TL."
        return (f"Öğrenciysen ({p['taban']} + {p['km']}) ÷ 2 = {_n(yari)} TL, değilsen {p['taban']} + {p['km']} = {tam} TL. "
                "Öğrenci misin?")
    if tur == "gubre":
        if bilinen:
            g_ = p["buyuk"] if p["cap"] >= p["sinir"] else p["kucuk"]
            boy = "büyük" if p["cap"] >= p["sinir"] else "küçük"
            return (f"Saksı {p['cap']} cm, sınır {p['sinir']} cm; {boy} sayılır: saksı başına {g_} g, "
                    f"{p['adet']} saksıya {p['adet']} × {g_} = {p['adet'] * g_} g.")
        return (f"Saksının boyuna bağlı: {p['sinir']} cm'den küçükse saksı başına {p['kucuk']} g ({p['adet'] * p['kucuk']} g), "
                f"değilse {p['buyuk']} g ({p['adet'] * p['buyuk']} g). Saksıların çapı kaç cm?")
    if tur == "kargo":
        if p["sepet"] > p["esik"]:
            return (f"Sepetin {p['sepet']} TL, {p['esik']} TL'yi geçtiği için nereye gönderilirse gönderilsin kargo "
                    "ücretsiz; adresin bu kararı değiştirmiyor.")
        if bilinen:
            return (f"Sepetin {p['sepet']} TL, {p['esik']} TL'nin altında; {ek(p['koy'], 'DA')} olduğun için kargo "
                    f"{p['ucret']} TL, toplam {p['sepet'] + p['ucret']} TL.")
        return (f"Sepetin {p['sepet']} TL, eşiğin ({p['esik']} TL) altında. Merkez mahallelerdeysen kargo ücretsiz, "
                f"köydeysen {p['ucret']} TL (toplam {p['sepet'] + p['ucret']} TL). Adresin neresi?")
    if tur == "randevu":
        ogle = [s for s in p["bos"] if s >= 12 * 60]
        if bilinen:
            if len(ogle) == 1:
                return f"Öğleden sonra boş tek saat {saat(ogle[0])}; onu öneririm."
            return f"Öğleden sonra {' ve '.join(saat(s) for s in ogle)} boş; ilk uygun saat {saat(ogle[0])}."
        return f"Boş saatler {', '.join(saat(s) for s in p['bos'])}. Günün hangi diliminde müsaitsin?"
    if tur == "tarif":
        k, t = p["kisi"], p["tarif"]
        if bilinen:
            return (f"{k} kişi için pirinç {p['pirinc']} × {k} ÷ {t} = {_n(p['pirinc'] * k / t)} su bardağı, "
                    f"su {p['su']} × {k} ÷ {t} = {_n(p['su'] * k / t)} su bardağı.")
        return (f"Tarif {t} kişilik: {p['pirinc']} su bardağı pirinç, {p['su']} su bardağı su. Kaç kişisiniz? "
                "Kişi sayısına göre oranlarım.")
    if tur == "iade":
        if p["gun"] > p["sure"]:
            return (f"Hayır: aldığından beri {p['gun']} gün geçmiş, iade süresi {p['sure']} gün. Kutunun açık olup "
                    "olmaması bunu değiştirmiyor.")
        if bilinen:
            return f"Evet: kutu açılmamış ve {p['gun']} gün olmuş, süre {p['sure']} gün; iade edebilirsin."
        return (f"Süre içindesin ({p['gun']}/{p['sure']} gün). Kutu açılmadıysa iade edebilirsin; açıldıysa yalnız "
                "arızalıysa olur. Kutusu açık mı?")
    if tur == "yol":
        if bilinen:
            return (f"Bisikletle gidince yol {p['bis']} dakika sürer; {saat(p['cik'])} + {p['bis']} dk ile "
                    f"{ek(saat(p['cik'] + p['bis']), 'DA')} varırsın.")
        return (f"Yürürsen {ek(saat(p['cik'] + p['yuru']), 'DA')}, bisikletle {ek(saat(p['cik'] + p['bis']), 'DA')} varırsın. "
                "Nasıl gideceksin?")
    if tur == "butce":
        if bilinen:
            return (f"Cebindeki parayla {p['para'] // p['fiyat']} defter alabilirsin; {p['para']} ÷ {p['fiyat']} hesabından "
                    f"elinde {p['para'] % p['fiyat']} TL de artar.")
        return f"Defterin tanesi {p['fiyat']} TL; cebinde kaç lira olduğunu söylersen kaç tane alacağını hesaplarım."
    raise ValueError(tur)


def _olay(o, g: random.Random, tur: str) -> tuple[str, str, str, str, dict]:
    """(bilgi, koşul cümlesi, ilgisiz cümle, son soru, sayılar)"""
    w = yer(o, g)
    kis = adlar(o, g, 2)
    t1, t2 = (o.towns + o.towns)[:2] if len(o.towns) >= 2 else (o.towns[0], o.towns[0])
    if tur == "bilet":
        p = {"taban": g.choice([8, 10, 12, 14]), "km": g.randrange(6, 41, 2)}
        b = f"{w}. Otobüs bileti {p['taban']} TL + km başına 1 TL; öğrenciye yarı fiyat. {t1['name']}–{o.merkez} {p['km']} km."
        return (b, "Öğrenciyim, kartım yanımda.", g.choice(["Bavulum yok, sırt çantam var.", "Cam kenarı seviyorum."]),
                f"{ek(t1['name'], 'DAn')} {ek(o.merkez, '(y)A')} bilet kaç para?", p)
    if tur == "gubre":
        p = {"sinir": g.choice([20, 25, 30]), "kucuk": g.choice([4, 5, 6]), "adet": g.randrange(2, 9)}
        p["buyuk"] = p["kucuk"] * 2
        p["cap"] = p["sinir"] + g.choice([-8, -5, 0, 5, 10])
        b = (f"{w}. Gübre kutusunda: {p['sinir']} cm'den küçük saksıya {p['kucuk']} g, {p['sinir']} cm ve büyüğüne "
             f"{p['buyuk']} g; ayda bir.")
        return (b, f"Saksılarımın çapı {p['cap']} cm.", g.choice(["Saksılar balkonda duruyor.", "Fesleğen dikmiştim."]),
                f"{p['adet']} saksıya toplam kaç gram koyayım?", p)
    if tur == "kargo":
        p = {"esik": g.choice([300, 400, 500]), "ucret": g.choice([35, 45, 60]), "koy": t2["name"]}
        p["sepet"] = p["esik"] + g.choice([-150, -90, -40, 60, 120])
        b = (f"{w}. Dükkânın kargo kuralı: merkez mahallelere ücretsiz, köylere {p['ucret']} TL; {p['esik']} TL'yi geçen "
             "siparişte köylere de ücretsiz.")
        return (b, f"Ben {p['koy']} köyündeyim.", g.choice(["Kapıda ödemek istiyorum.", "Hediye paketi olsun."]),
                f"Sepetim {p['sepet']} TL, kargo dahil ne öderim?", p)
    if tur == "randevu":
        sabah = sorted(g.sample(range(9 * 60, 12 * 60, 30), g.choice([1, 2])))
        ogle = sorted(g.sample(range(13 * 60, 17 * 60, 30), g.choice([1, 2])))
        p = {"bos": sabah + ogle}
        b = f"{w}. {kis[0]} Usta'nın yarınki boş saatleri: {', '.join(saat(s) for s in p['bos'])}."
        return (b, "Ben yarın ancak öğleden sonra müsaitim.", g.choice(["Arabayla geleceğim.", "Kombinin bakımı için."]),
                "Bana hangi saati önerirsin?", p)
    if tur == "tarif":
        t = g.choice([2, 4])
        k = g.choice([x for x in (2, 3, 4, 6, 8) if x != t])
        p = {"tarif": t, "kisi": k, "pirinc": g.choice([1, 2]), "su": g.choice([2, 3])}
        b = f"{w}. Pilav tarifi {t} kişilik: {p['pirinc']} su bardağı pirinç, {p['su']} su bardağı su."
        return (b, f"Akşam {k} kişiyiz.", g.choice(["Tencerem geniş.", "Tereyağı da ekleyeceğim."]),
                "Ne kadar pirinç ve su koyayım?", p)
    if tur == "iade":
        p = {"sure": g.choice([14, 15, 30]), "gun": 0}
        p["gun"] = g.choice([3, 7, 10, p["sure"] + g.choice([2, 6])])
        b = (f"{w}. Mağazanın iade kuralı: açılmamış ürün {p['sure']} gün içinde iade edilir; açılmış ürün yalnız "
             "arızalıysa.")
        return (b, "Kutusunu hiç açmadım.", g.choice(["Faturası elimde.", "Rengini beğenmedim."]),
                f"{p['gun']} gün önce aldım, iade edebilir miyim?", p)
    if tur == "yol":
        p = {"yuru": g.randrange(35, 70, 5), "cik": g.randrange(7 * 60, 18 * 60, 10)}
        p["bis"] = p["yuru"] // 3 + g.choice([0, 5])
        b = f"{w}. Göle giden yol: yürüyerek {p['yuru']} dakika, bisikletle {p['bis']} dakika; otobüs yok."
        return (b, "Bisikletim var, onunla gideceğim.", g.choice(["Yanıma su alacağım.", "Fotoğraf çekmek istiyorum."]),
                f"Saat {saat(p['cik'])} gibi çıkarsam kaçta varırım?", p)
    p = {"fiyat": g.choice([18, 24, 35, 45]), "para": 0}
    p["para"] = p["fiyat"] * g.randrange(2, 7) + g.randrange(0, p["fiyat"])
    b = f"{w}. Kırtasiyede defterin tanesi {p['fiyat']} TL."
    return (b, f"Cebimde {p['para']} lira var.", g.choice(["Mavi kapaklı olsun.", "Okul için lazım."]),
            "Kaç defter alabilirim?", p)


def _kur(o, g: random.Random, tur: str | None = None) -> dict:
    tur = tur or g.choice(TURLER)
    b, kosul, ilgisiz, soru, p = _olay(o, g, tur)
    onay = g.choice(["Tamam, not ettim.", "Anladım.", "Peki, aklımda."])
    return {
        "bagli": (b, [(kosul, onay), (soru, motor(tur, p, True))]),
        "yok": (b, [(soru, motor(tur, p, False))]),
        "ilgisiz": (b, [(ilgisiz, onay), (soru, motor(tur, p, False))]),
    }


def turbag_rows(d: dict, n: int = 3) -> list[dict]:
    return satirlar(d, "turbag", _kur, n)


def turbag_sinavi(olay: int = 16, seed: int = 7) -> list[dict]:
    return sinav("turbag", _kur, "akil", olay, seed)
