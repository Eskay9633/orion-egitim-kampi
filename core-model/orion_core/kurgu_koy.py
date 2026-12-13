"""Hayat paketi 1: beş köy (2026-12-13; sahibin kararı: "5 köy, 2 kasaba ve bir tam ölçekli şehir hayatı").

Her ilçeye beş köy bağlıdır; her köyün geçimi ayrıdır, adı ilçe tohumundan seçilir (model tek bir köyü ezberlemesin):
  dağ köyü (hayvancılık, yayla), ova köyü (buğday), sahil köyü (balık), bahçe köyü (meyve), orman köyü (arıcılık).
Ortak köy hayatı: muhtar, imece, günde iki seferli köy minibüsü, ilçedeki hastane, zayıf internet, yaşlı nüfus.

Ajanlar köyün işini kendi motorlarıyla, açık işlemle yapar (aynı işin köydeki hâli; model işi öğrensin, yeri değil):
  koy-chloe-hasat   dönüm × verim = kg; kg × fiyat = gelir; gelir − gider = net (ova)
  koy-chloe-sut     inek × litre × gün = süt; × litre fiyatı = kooperatif ödemesi (dağ)
  koy-chloe-balik   ayın fırtınasız günü × günlük av × fiyat (sahil)
  koy-chloe-bal     kovan × kg = bal; kavanoza bölme, artan (orman)
  koy-jack-sulama   dönüm × litre = ihtiyaç; pompa litre/saat ile kaç saat (bahçe)
  koy-mike-imece    iş (kişi-gün) ÷ gelen kişi = gün, yukarı yuvarlama
  koy-emma-minibus  randevuya yetişen sefer: kalkış + yol = varış; dönüş seferi
  koy-emma-ilaclama ilk ilaçlama tarihi + her N gün: sonraki iki tarih (gerçek ay uzunluklarıyla)
  koy-emma-is       köprü: nine/dede için her gün ilaç hatırlatması → 'İş:' satırı (reminder.set, onay kartı)
  koy-sophia-yok    Bilgi'de olmayan canlı soru (yarının havası, bugünkü fiyat): uydurmaz, bakmayı önerir

Kendi tohumu (ilçe tohumu + "koy"); ortak akışı tüketmez. Hepsi KURGU (yer ve kişi adları uydurma); lisans orion-kendi.
"""
from __future__ import annotations

import random

from . import kopru
from .ajan_motor_sinavi import tr_int
from .bilgi import loc
from .kurgu_asistan import _row
from .kurgu_ifade import gen

KOYLER = {
    "dag": ("dağ köyü", ["Karaçam", "Yücebelen", "Kayalıdere", "Akpınar", "Sarıkaya"]),
    "ova": ("ova köyü", ["Sarıova", "Düzyurt", "Başakköy", "Ekinli", "Harmanlı"]),
    "sahil": ("sahil köyü", ["Kumburnu", "Martılı", "Çakıllı", "Dalgalı", "Ilıcaköy"]),
    "bahce": ("bahçe köyü", ["Elmalık", "Kirazlı", "Bağbaşı", "Erikli", "Narlıdere"]),
    "orman": ("orman köyü", ["Kovanlı", "Çamlıca", "Ihlamurlu", "Gürgenli", "Meşeli"]),
}
ISIM = ["Hasan", "Ayşe", "Mehmet", "Fatma", "Ali", "Zeynep", "Mustafa", "Emine", "Hüseyin", "Hatice", "İbrahim", "Elif",
        "Osman", "Meryem", "Yusuf", "Sultan", "Halil", "Havva", "Kadir", "Gülsüm"]
AY = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
AY_GUN = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]  # kurgu yılı artık yıl değil


def koyler(g: random.Random, town: str) -> dict:
    """Bu ilçenin beş köyü: tür → profil"""
    out = {}
    for k, (tur, adlar) in KOYLER.items():
        sabah = g.choice([6, 7]) * 60 + g.choice([0, 10, 15, 20, 30, 40])
        out[k] = {"ad": g.choice(adlar), "tur": tur, "nufus": g.randint(8, 45) * 10, "muhtar": g.choice(ISIM),
                  "kasaba": town, "yol": g.choice([35, 40, 45, 50, 55, 60]), "sabah": sabah,
                  "aksam": g.choice([16, 17]) * 60 + g.choice([0, 15, 30, 45])}
    return out


def _hm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def _profil(k: dict) -> str:
    return (f"{k['ad']} bir {k['tur']}, {k['kasaba']} ilçesine bağlı. Nüfus {k['nufus']}, muhtar {k['muhtar']}. "
            f"Köy minibüsü günde iki sefer: {_hm(k['sabah'])} ve {_hm(k['aksam'])}; ilçeye yol {k['yol']} dakika.")


def hasat(g, kk):
    k = kk["ova"]
    don, verim = g.randint(10, 80), g.choice([300, 350, 400, 450, 500])
    fiyat, gider = g.choice([8, 9, 10, 11, 12]), g.randint(5, 30) * 1000
    kg = don * verim
    gelir = kg * fiyat
    ctx = (_profil(k) + f" {g.choice(ISIM)} {don} dönüm buğday ekti; dönüm başı verim {verim} kg, kooperatif kilosunu {fiyat} "
           f"kese veriyor. Mazot, gübre ve tohum gideri {tr_int(gider)} kese.")
    a = (f"Chloe › Para motoru: ürün {don} × {verim} = {tr_int(kg)} kilo olur. Satıştan gelir {tr_int(kg)} × {fiyat} = "
         f"{tr_int(gelir)} kese eder. Giderleri düşünce elinde {tr_int(gelir)} − {tr_int(gider)} = {tr_int(gelir - gider)} kese kalır. "
         "Verim bir tahmin; hava bozarsa düşebilir, o zaman hesap da değişir.")
    return _row(ctx, [("Hasattan elime net ne geçer?", a)], "koy-chloe-hasat")


def sut(g, kk):
    k = kk["dag"]
    inek, lt, gun, fiyat = g.randint(3, 25), g.choice([10, 12, 14, 15, 18, 20]), g.choice([15, 30]), g.choice([6, 7, 8, 9])
    top = inek * lt * gun
    ctx = (_profil(k) + f" {gen(g.choice(ISIM))} {inek} ineği var; inek başı günde {lt} litre süt. Süt kooperatifi litresini "
           f"{fiyat} kese veriyor, ödemeyi {gun} günde bir yapıyor.")
    a = (f"Chloe › Para motoru: günde {inek} × {lt} = {inek * lt} litre; {gun} günde {inek * lt} × {gun} = {tr_int(top)} litre. "
         f"Ödeme {tr_int(top)} × {fiyat} = {tr_int(top * fiyat)} kese. Yaylaya çıkınca verim değişirse hesap da değişir.")
    return _row(ctx, [("Kooperatiften bir ödemede ne alırım?", a)], "koy-chloe-sut")


def balik(g, kk):
    k = kk["sahil"]
    ay = g.randrange(12)
    firtina, kg, fiyat = g.randint(3, 12), g.randint(20, 90), g.choice([40, 50, 60, 70, 80])
    acik = AY_GUN[ay] - firtina
    ctx = (_profil(k) + f" Liman kaydı: {AY[ay]} ayında {firtina} gün fırtına bekleniyor, o günler tekne çıkmaz. Teknesi günde "
           f"ortalama {kg} kg balık tutuyor; hal kilosunu {fiyat} kese alıyor.")
    a = (f"Chloe › Para motoru: {AY[ay]} {AY_GUN[ay]} gün; denize çıkılan gün {AY_GUN[ay]} − {firtina} = {acik}. Av {acik} × {kg} = "
         f"{tr_int(acik * kg)} kg; gelir {tr_int(acik * kg)} × {fiyat} = {tr_int(acik * kg * fiyat)} kese. Fırtına sayısı tahmin; "
         "kesin hava için güncel tahmine bakmak gerekir.")
    return _row(ctx, [(f"{AY[ay]} ayında balıktan ne kazanırız?", a)], "koy-chloe-balik")


def bal(g, kk):
    k = kk["orman"]
    kovan, kg, kav = g.randint(8, 60), g.choice([8, 10, 12, 15]), g.choice([2, 3, 4])  # kavanoz yarım kg birimi
    top = kovan * kg
    adet, artan = divmod(top * 2, kav)
    kav_txt = {2: "1 kilo", 3: "1,5 kilo", 4: "2 kilo"}[kav]
    ctx = (_profil(k) + f" Arıcı {g.choice(ISIM)} {kovan} kovandan bal süzecek; kovan başı {kg} kg. Pazarda her kavanoza {kav_txt} bal koyuyor.")
    a = (f"Chloe › Para motoru: bal {kovan} × {kg} = {top} kg. Kavanoz {kav_txt}; {top} kg yarım kilo birimiyle {tr_int(top * 2)}, "
         f"{tr_int(top * 2)} ÷ {kav} = {tr_int(adet)} kavanoz" + (f", {artan * 0.5:g} kg".replace(".", ",") + " artar." if artan else ", hiç artmaz.")
         + " Süzme sırasında fire olursa sayı biraz düşer.")
    return _row(ctx, [("Kaç kavanoz bal çıkar?", a)], "koy-chloe-bal")


def sulama(g, kk):
    k = kk["bahce"]
    don, lt, pompa = g.randint(3, 30), g.choice([2000, 2500, 3000, 4000]), g.choice([5000, 6000, 8000, 10000])
    top = don * lt
    saat, kalan = divmod(top, pompa)
    ctx = (_profil(k) + f" {gen(g.choice(ISIM))} {don} dönüm elma bahçesi var; yaz sulamasında dönüm başı {tr_int(lt)} litre su "
           f"gerekiyor. Kuyu pompası saatte {tr_int(pompa)} litre basıyor.")
    if kalan == 0:
        sonuc = f"{tr_int(top)} ÷ {tr_int(pompa)} = {saat} saat."
    else:
        dk = -(-kalan * 60 // pompa)
        sonuc = f"{tr_int(top)} ÷ {tr_int(pompa)}: {saat} saat, artan {tr_int(kalan)} litre için {dk} dakika daha; toplam {saat} saat {dk} dakika."
    a = (f"Jack › Mühendislik motoru: ihtiyaç {don} × {tr_int(lt)} = {tr_int(top)} litre. Pompa süresi {sonuc} Elektrik kesilirse "
         "süre uzar; sulamayı akşam serinliğine koymak suyu korur.")
    return _row(ctx, [("Bahçeyi sulamak pompayla kaç saat sürer?", a)], "koy-jack-sulama")


def imece(g, kk):
    k = kk[g.choice(list(kk))]
    is_ = g.choice([("cami avlusunun duvarı", 12, 40), ("köy yolunun taşı", 20, 60), ("okulun çatısı", 10, 30),
                    ("çeşmenin borusu", 6, 24), ("harman yerinin çiti", 8, 32)])
    ad, lo, hi = is_
    kg = g.randint(lo, hi)
    kisi = g.randint(3, 12)
    gun = -(-kg // kisi)
    tam = kg % kisi == 0
    ctx = _profil(k) + f" Muhtar {k['muhtar']} imece çağrısı yaptı: {ad} işi {kg} kişi-gün tutuyor. Gelen gönüllü {kisi} kişi."
    a = (f"Mike › Yönetim motoru: {kg} ÷ {kisi} " + (f"= {gun} gün." if tam else
         f"≈ {kg / kisi:.1f}".replace(".", ",") + f"; yarım gün olmaz, yukarı yuvarlayınca {gun} gün.")
         + " Daha çok kişi gelirse süre kısalır; hava bozarsa uzar.")
    return _row(ctx, [("İmece kaç günde biter?", a)], "koy-mike-imece")


def minibus(g, kk):
    k = kk[g.choice(list(kk))]
    var = k["sabah"] + k["yol"]
    randevu = var + g.choice([30, 45, 60, 90, 120, 150])
    randevu -= randevu % 15
    if randevu <= var:
        randevu += 15
    bitis = randevu + g.choice([30, 45, 60])
    ctx = _profil(k) + f" {gen(g.choice(ISIM))} ilçe hastanesinde saat {_hm(randevu)} randevusu var; muayene yaklaşık {bitis - randevu} dakika."
    bekle = k["aksam"] - bitis
    a = (f"Emma › Takvim motoru: sabah minibüsü {_hm(k['sabah'])} + {k['yol']} dk = {_hm(var)} ilçede; randevu {_hm(randevu)}, "
         f"yetişir. Muayene {_hm(bitis)} gibi biter. Dönüş tek sefer {_hm(k['aksam'])}"
         + (f"; arada {bekle // 60} saat {bekle % 60} dakika var." if bekle >= 60 else f"; arada {bekle} dakika var.")
         + " Dönüşü kaçırırsan bir sonraki minibüs yarın sabah.")
    return _row(ctx, [("Hangi minibüse bineyim, ne zaman dönerim?", a)], "koy-emma-minibus")


def ilaclama(g, kk):
    k = kk["bahce"]
    ay, gun, n = g.randint(2, 6), g.randint(1, 28), g.choice([10, 12, 14, 15, 21])
    seq, a_, d_ = [], ay, gun
    for _ in range(2):
        d_ += n
        while d_ > AY_GUN[a_]:
            d_ -= AY_GUN[a_]
            a_ += 1
        seq.append((d_, a_))
    ctx = (_profil(k) + f" Ziraat odası takvimi: ilk ilaçlama {gun} {AY[ay]}; sonra her {n} günde bir. "
           f"{AY[ay]} {AY_GUN[ay]} gün çeker.")
    (d1, a1), (d2, a2) = seq
    hes1 = (f"{gun} + {n} = {gun + n}" + (f"; {AY[ay]} {AY_GUN[ay]} gün çektiği için {gun + n} − {AY_GUN[ay]} = {d1} {AY[a1]}"
                                         if a1 != ay else f" {AY[ay]}"))
    a = (f"Emma › Takvim motoru: ilk {gun} {AY[ay]}. İkinci: {hes1}. Üçüncü: {d1} {AY[a1]} + {n} gün = {d2} {AY[a2]}. "
         "Yağmur yağarsa ilaçlama ertelenir; ertelenen tarih takvime yeniden yazılır.")
    return _row(ctx, [("Sonraki iki ilaçlama hangi günler?", a)], "koy-emma-ilaclama")


def ilac_is(g, kk):
    k = kk[g.choice(list(kk))]
    kim = g.choice(["Ninem", "Dedem", "Annem", "Babam"])
    ilac = g.choice(["tansiyon ilacını", "şeker ilacını", "kalp ilacını", "vitaminini"])
    h, m = g.choice([7, 8, 9, 20, 21]), g.choice([0, 30])
    hm = f"{h:02d}:{m:02d}"
    q = f"{kim} {loc(k['ad'])} yalnız yaşıyor, {ilac} unutuyor. Her gün saat {hm} olunca bana hatırlat da arayayım."
    metin = f"{kim.lower()} ilaç araması"
    line = kopru.satir("reminder.set", {"at": f"d+0@{hm}", "text": metin, "repeat": "daily"})
    a = (f"{line}\nHatırlatmayı Emma'nın motoruna verdim: her gün saat {hm} olunca çalacak; sen onaylayınca başlar. Köyde çekim zayıfsa "
         "aramayı sabit hattan denemek iyi olur.")
    return _row(_profil(k), [(q, a)], "koy-emma-is")


def yok(g, kk):
    k = kk[g.choice(list(kk))]
    soru, cevap = g.choice([
        (f"Yarın {loc(k['ad'])} yağmur yağacak mı?",
         "Elimdeki bilgilerde yarının hava tahmini yok; uydurmayayım. İstersen internetten güncel tahmine bakayım."),
        ("Bugün buğdayın kilosu kaç kese?",
         "Bugünkü fiyat elimde yok; kooperatifin ya da borsanın güncel fiyatına bakmak gerekir. İstersen internetten araştırayım."),
        ("Minibüs bugün sefer yapıyor mu, yol açık mı?",
         "Bugünkü yol durumunu bilmiyorum; elimde yalnız sefer saatleri var. Muhtarlığa sormak ya da internetten bakmak gerekir."),
    ])
    return _row(_profil(k), [(soru, f"Sophia › Araştırma: {cevap}")], "koy-sophia-yok")


MAKERS = (hasat, sut, balik, bal, sulama, imece, minibus, ilaclama, ilac_is, yok)


def koy_rows(d: dict, n: int = 12) -> list[dict]:
    g = random.Random(f"{d.get('seed', 0)}-koy")
    towns = [t["name"] for t in d.get("towns") or []]
    if not towns:
        return []
    out = []
    for town in towns[:3]:
        kk = koyler(g, town)
        for make in MAKERS:
            for _ in range(max(1, n // 3)):
                r = make(g, kk)
                if r:
                    out.append(r)
    return out
