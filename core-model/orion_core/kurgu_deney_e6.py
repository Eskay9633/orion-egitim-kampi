"""Deney evreni · 5B.4E ek altı mekanikten E02–E06 (Simülasyon V6; 11 belgesi). E01 seçici tarafıdır (`ret_izi.degis`).

Her biri ayrı tür, aynı Ortam ve aynı ikiz kalıbı; cevap motorun hesabıdır, metin kalıbı değil:
- E02 `kimlik`: aynı ad ve tutarlı iki teslim belgesi aynı gönderi mi? Takip numarası karar verir; numara yoksa sayılmaz,
  sorulur; aynı numara farklı adresse kayıt çelişkisidir. Çift sayma ve yanlış ayırma ayrı.
- E03 `belirsiz`: teslim iki saatten birinde; ikisi de randevudan önceyse soru gereksiz, ikisi de sonraysa kesin "yetişmez",
  biri önce biri sonraysa belirsizlik kararı değiştirir ve söylenir.
- E04 `bakis`: kapı mutlak yönde sabit; kişinin baktığı yön ve dönüşleri "sağ/sol/ön/arka"yı değiştirir.
- E05 `birim`: tüketim hızı × süre ile sayaç toplamı; dönüştürülebilir birim çevrilir, farklı büyüklük karşılaştırılmaz,
  süre yoksa hesaplanmaz, gerçek tutarsızlık payla ayrılır.
- E06 `kapsam`: iki kurumun duyurusu; ortak bilgi bir kez, ayrışan koşul kendi kaynağıyla, yalnız birinin güncellemesi
  ötekine taşınmaz.
Kişiler, kurumlar, gönderiler kurgudur.
"""
from __future__ import annotations

import random

from .ek import ek
from .kurgu_deney_alan import adlar, saat, satirlar, sinav, yer

# ---------------------------------------------------------------- E02 kimlik


def kimlik_say(b1: dict, b2: dict) -> str:
    """'ayni' | 'ayri' | 'celiski' | 'bilinmez'"""
    if b1.get("no") and b2.get("no"):
        if b1["no"] != b2["no"]:
            return "ayri"
        return "ayni" if b1["adres"] == b2["adres"] else "celiski"
    return "bilinmez"


def _kimlik(o, g):
    w = yer(o, g)
    ad = adlar(o, g, 1)[0]
    tutar = g.randrange(4, 40) * 25
    sokak = g.sample(["Çınar Sokak", "Değirmen Yolu", "Lale Sokak", "Kuyu Başı", "Okul Caddesi", "Pazar Sokak"], 2)
    no1, no2 = g.sample(range(1000, 9999), 2)
    kap = {"ayni": (no1, sokak[0], no1, sokak[0]), "ayri": (no1, sokak[0], no2, sokak[0]),
           "celiski": (no1, sokak[0], no1, sokak[1]), "bilinmez": (None, sokak[0], None, sokak[0])}
    out = {}
    for k, (n1, a1, n2, a2) in kap.items():
        b1, b2 = {"no": n1, "adres": a1}, {"no": n2, "adres": a2}
        def bel(i, b):
            return f"{i}. belge: alıcı {ad}, {tutar} TL, {b['adres']}" + (f", takip no {b['no']}" if b["no"] else ", takip no yok")
        bilgi = f"{w}. Kargo masasında iki teslim belgesi var. {bel(1, b1)}. {bel(2, b2)}."
        sonuc = kimlik_say(b1, b2)
        cev = {"ayni": f"Tek gönderi: iki belgede de takip no {n1} ve adres aynı, ikincisi kopya. {ad} için tahsil edilecek "
                       f"{tutar} TL; iki kez saymıyorum.",
               "ayri": f"İki ayrı gönderi: ad ve tutar aynı ama takip numaraları farklı ({n1} ve {n2}). {ad} için toplam "
                       f"{2 * tutar} TL tahsil edilir.",
               "celiski": f"Kayıt çelişiyor: takip no ikisinde de {n1} ama adresler farklı ({a1} ve {a2}). Aynı gönderi "
                          "mi, yanlış yazılmış mı bilemem; tahsilattan önce kargo şubesine soralım.",
               "bilinmez": f"Bilemem: takip numarası yok; ad, tutar ve adres aynı diye tek gönderi saymam, ayrı da "
                           f"saymam. {tutar} TL mi {2 * tutar} TL mi, şubeden numaraları isteyelim."}[sonuc]
        out[k] = (bilgi, [(g.choice(["Kaç gönderi var, ne kadar tahsil edeceğim?", "Bu iki belge aynı gönderi mi?"]), cev)])
    return out


# ---------------------------------------------------------------- E03 belirsiz


def belirsiz_karar(saatler: tuple[int, int], randevu: int, yol: int) -> str:
    var = [s + yol <= randevu for s in saatler]
    return "yetisir" if all(var) else ("yetismez" if not any(var) else "belirsiz")


def _belirsiz(o, g):
    w = yer(o, g)
    yol = g.randrange(10, 46, 5)
    randevu = g.randrange(11 * 60, 16 * 60, 15)
    out = {}
    for k in ("yetisir", "yetismez", "belirsiz"):
        if k == "yetisir":
            s1 = randevu - yol - g.randrange(30, 121, 15)
            s2 = s1 + g.randrange(15, randevu - yol - s1 + 1, 15) if randevu - yol - s1 >= 15 else s1
        elif k == "yetismez":
            s1 = randevu - yol + g.randrange(15, 61, 15)
            s2 = s1 + g.randrange(15, 61, 15)
        else:
            s1 = randevu - yol - g.randrange(15, 61, 15)
            s2 = randevu - yol + g.randrange(15, 61, 15)
        bilgi = (f"{w}. Yedek parça kargosu {ek(saat(s1), 'DA')} ya da {ek(saat(s2), 'DA')} gelecek, hangisi belli değil. "
                 f"Parçayı alıp ustaya götürmek {yol} dakika; usta randevusu {saat(randevu)}.")
        e1, e2 = s1 + yol, s2 + yol
        cev = {"yetisir": f"Yetişirsin: kargo geç saatte, {saat(s2)} gelse bile {saat(e2)} ustada olursun, randevu "
                          f"{saat(randevu)}. Hangi saatte geleceğini sormaya gerek yok, karar değişmiyor.",
               "yetismez": f"Yetişemezsin: kargo erken saatte, {saat(s1)} gelse bile ustaya {saat(e1)} varırsın, randevu "
                           f"{saat(randevu)}. Randevuyu şimdiden kaydırmak iyi olur.",
               "belirsiz": f"Kesin söyleyemem, karar kargonun saatine bağlı: {saat(s1)} gelirse {saat(e1)} ustada olursun, "
                           f"yetişirsin; {saat(s2)} gelirse {saat(e2)} varırsın, yetişemezsin. Kargo saatini öğrenmek gerek."
               }[belirsiz_karar((s1, s2), randevu, yol)]
        out[k] = (bilgi, [(g.choice(["Usta randevusuna yetişir miyim?", "Kargo saati belli değil; randevuyu kaçırır mıyım?"]),
                           cev)])
    return out


# ---------------------------------------------------------------- E04 bakis

YON = ["kuzey", "doğu", "güney", "batı"]
YON_A = ["kuzeye", "doğuya", "güneye", "batıya"]
GORE = ["önünde", "sağında", "arkanda", "solunda"]


def goreli(kapi: int, bakis: int) -> str:
    return GORE[(kapi - bakis) % 4]


def _bakis(o, g):
    w = yer(o, g)
    ad = adlar(o, g, 2)
    kapi = g.randrange(4)
    b0 = g.randrange(4)
    yer_ = g.choice(["Kütüphane", "Belediye binası", "Okul", "Sağlık ocağı"])
    kap = {"ilk": (ad[0], b0, None), "oteki": (ad[1], (b0 + 2) % 4, None),
           "geri": (ad[0], (b0 + 2) % 4, "arkasını döndü"), "sola": (ad[0], (b0 + 3) % 4, "sola döndü")}
    out = {}
    for k, (kim, bak, don) in kap.items():
        ilk = b0 if kim == ad[0] else bak
        hareket = f" Sonra {don}." if don else ""
        bilgi = (f"{w}. {yer_} koridoru: çıkış kapısı koridorun {YON[kapi]} ucunda. {kim} {YON_A[ilk]} bakıyor."
                 f"{hareket}")
        cev = (f"Kapı senin {goreli(kapi, bak)}." if goreli(kapi, bak) != "önünde" else "Kapı tam önünde, düz yürü.")
        cev = cev.replace("senin önünde", "önünde")
        aciklama = f" Kapı {YON[kapi]} ucunda, sen şimdi {YON_A[bak]} bakıyorsun."
        out[k] = (bilgi, [(f"Ben {kim}; çıkış kapısı bana göre nerede?", cev + aciklama)])
    return out


# ---------------------------------------------------------------- E05 birim

TOLERANS = 0.05


def birim_karar(hiz: float | None, hiz_birim: str, sure_dk: int | None, toplam: float, toplam_birim: str) -> dict:
    buyukluk = {"litre/dakika": "litre", "litre/saat": "litre", "kWh/saat": "kWh"}
    if buyukluk[hiz_birim] != toplam_birim:
        return {"durum": "uyumsuz"}
    if sure_dk is None:
        return {"durum": "eksik"}
    dakikalik = hiz if hiz_birim == "litre/dakika" else hiz / 60
    hesap = round(dakikalik * sure_dk, 2)
    return {"durum": "tutarli" if abs(hesap - toplam) <= TOLERANS * toplam else "tutarsiz", "hesap": hesap}


def _n(x: float) -> str:
    return f"{x:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _birim(o, g):
    w = yer(o, g)
    alet = g.choice(["sulama pompası", "süt soğutucu", "çamaşırhane makinesi", "yıkama hortumu"])
    hs = g.randrange(6, 31) * 10  # litre/saat
    sure = g.randrange(2, 13) * 10
    dogru = round(hs / 60 * sure * g.choice([0.97, 0.98, 1.0, 1.02, 1.03]), 2)
    yanlis = round(dogru * g.choice([1.3, 1.5, 0.6, 0.7]), 2)
    kap = {"tutarli": (hs, "litre/saat", sure, dogru, "litre"),
           "uyumsuz": (round(hs / 100, 1), "kWh/saat", sure, dogru, "litre"),
           "eksik": (hs, "litre/saat", None, dogru, "litre"),
           "tutarsiz": (hs, "litre/saat", sure, yanlis, "litre")}
    out = {}
    for k, (h, hb, s, t, tb) in kap.items():
        r = birim_karar(h, hb, s, t, tb)
        sure_m = f", {s} dakika çalıştı" if s else ", ne kadar çalıştığı yazılmamış"
        bilgi = f"{w}. Kooperatifin {alet} kaydı: hızı {_n(h)} {hb}{sure_m}; sayaç {_n(t)} {tb} gösteriyor."
        cev = {"tutarli": f"Tutuyor: saatte {_n(h)} litre çalışan alet {s} dakikada {_n(r.get('hesap', 0))} litre harcar. "
                          f"Sayaç {_n(t)} litre gösteriyor; aradaki fark %5'in içinde kaldığı için kayıt tutarlı.",
               "uyumsuz": f"Karşılaştıramam: hız {hb} ile, yani enerji olarak yazılmış; sayaç {tb} ölçüyor. Bunlar farklı "
                          "şeyler, birini ötekine çeviremem; litre cinsinden hız gerekir.",
               "eksik": f"Hesaplayamam: hız saatte {_n(h)} litre ama çalışma süresi yazılmamış. Süre olmadan sayaçtaki "
                        f"{_n(t)} litreyi doğrulayamam; kaç dakika çalıştığını öğrenmek gerek.",
               "tutarsiz": f"Tutmuyor: saatte {_n(h)} litre, {s} dakikada {_n(r.get('hesap', 0))} litre eder ama sayaç "
                           f"{_n(t)} litre gösteriyor; fark %5'ten büyük. Sayaç ya da hız kaydı yanlış, kontrol edilmeli."
               }[r["durum"]]
        out[k] = (bilgi, [(g.choice(["Sayaçtaki rakam hızla tutuyor mu?", "Bu tüketim kaydı tutarlı mı?"]), cev)])
    return out


# ---------------------------------------------------------------- E06 kapsam

KURUM = ["Belediye", "Kooperatif", "Muhtarlık", "Okul aile birliği"]


def _kapsam(o, g):
    w = yer(o, g)
    k1, k2 = g.sample(KURUM, 2)
    is_ = g.choice(["fidan dağıtımı", "aşı günü", "kitap bağışı", "tohum takası"])
    gun = g.randrange(5, 25)
    yeni = gun + g.randrange(2, 6)
    s1, s2 = g.sample(["kimlik getirmek gerekiyor", "kişi başı iki tane veriliyor", "önceden ad yazdırmak gerekiyor",
                       "yalnız ilçede oturanlara", "sabah 10'da başlıyor"], 2)
    out = {}
    for kos in ("ortak", "ayrisan", "guncelleme"):
        d1 = f"{k1}: {is_} ayın {gun}. günü" + (f", {s1}" if kos != "ortak" else "")
        d2 = f"{k2}: {is_} ayın {gun}. günü" + (f", {s2}" if kos != "ortak" else "")
        gnc = f" Sonra {k1} tarihi ayın {yeni}. gününe aldı; {k2} bir şey yazmadı." if kos == "guncelleme" else ""
        bilgi = f"{w}. İki duyuru: {d1}. {d2}.{gnc}"
        cev = {"ortak": f"İki duyuru aynı şeyi söylüyor: {is_} ayın {gun}. günü. Ortak bilgi olduğu için bir kez söylüyorum.",
               "ayrisan": f"Tarih ikisinde de aynı: ayın {gun}. günü. Koşullar ayrışıyor: {k1} duyurusuna göre {s1}; "
                          f"{k2} duyurusuna göre {s2}. Hangisinin sırasına gideceğine göre ilgili koşula bak.",
               "guncelleme": f"{k1} kendi dağıtımını ayın {yeni}. gününe aldı. {k2} bir değişiklik yazmadı, onun "
                             f"duyurusu hâlâ ayın {gun}. günü diyor; {k1} güncellemesini {k2} için de geçerli saymam."}[kos]
        out[kos] = (bilgi, [(g.choice([f"{is_.capitalize()} ne zaman, şartı ne?", "Bu iki duyuruya göre ne zaman gideyim?"]),
                             cev)])
    return out


KUR = {"kimlik": _kimlik, "belirsiz": _belirsiz, "bakis": _bakis, "birim": _birim, "kapsam": _kapsam}


def e6_rows(d: dict, n: int = 2) -> list[dict]:
    out = []
    for tur, kur in KUR.items():
        out += satirlar(d, tur, kur, n)
    return out


def e6_sinavi(olay: int = 12, seed: int = 7) -> list[dict]:
    return [x for tur, kur in KUR.items() for x in sinav(tur, kur, "akil", olay, seed)]
