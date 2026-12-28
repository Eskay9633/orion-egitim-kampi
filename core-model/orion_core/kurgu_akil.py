"""Kayıt ve akıl dersleri (2026-12-25; sahibin test raporu ve onayı: "bütün adımları yap").

Sahibin testinde beyin kişisel soruda kayıt yokken uydurdu, kayıt varken okumadı; mantık sorularında da önermeye değil
sorunun biçimine baktı (O10 sabit sınav: okuma 0,29, mantık 0,24). Bu dersler ikizdir (kurgu_ters.py gibi): aynı soru,
farklı Bilgi ya da farklı önerme, farklı cevap. Soruya bakarak doğru cevap bulunamaz.

Aile "kayit" (telefonun gerçek biçimi: ChatBrain hafıza notlarını "Bilgi: Asistan › Hafıza: not1; not2." diye verir,
notlar FactExtractor'ın ikinci kişi cümleleridir: "Kardeşinin adı Defne"):
  kayit-oku     aynı soru, iki farklı kayıt değeri → iki farklı cevap
  kayit-yok     aynı soru; kayıt varsa okunur, yoksa (başka notlar durur) "söylemedin" denir, uydurulmaz
  kayit-sohbet  bilgi aynı sohbette önceki turda söylendi (telefonun "bu sohbette aklımda" cevabıyla); sonra sorulur

Aile "akil" (Bilgi'siz, önerme sorunun içinde):
  akil-hepsi    herkes / hiç kimse / bazıları → evet / hayır / bilinemez
  akil-eger     "eğer P ise Q": P oldu → Q; P olmadı → bilinemez; Q olmadı → P olmamış
  akil-sira     karşılaştırma zinciri; ters zincir ters cevap; zincir kopuksa bilinemez
  akil-ele      üç kişi, üç seçenek, ipucuyla eleme; ipucu değişince cevap değişir

SINAV AYRI: S_ ile başlayan adlar, yerler ve özellikler yalnız `akil_sinavi`nda geçer. Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random

from .dialogs import clean_pair
from .knowledge_line import MAX_LINE, PREFIX

SOURCE, LICENSE = "kurgu-kasaba", "orion-kendi"
ROOM = MAX_LINE - len(PREFIX)
N_CIFT = 10  # ilçe başına her türden ikiz sayısı
NOTLAR = "Asistan › Hafıza:"  # ChatBrain.NOTLAR ile aynı (test bağlar)

_V = "aıoueiöü"
_SERT = "fstkçşhp"


def _son_unlu(s: str) -> str:
    low = s.replace("I", "ı").replace("İ", "i").lower()
    return next((c for c in reversed(low) if c in _V), "e")


def _ayril(ad: str) -> str:
    """Ayrılma eki: Can'dan, Mert'ten, Ece'den"""
    v = "a" if _son_unlu(ad) in "aıou" else "e"
    d = "t" if ad[-1].lower() in _SERT else "d"
    return f"{ad}'{d}{v}n"


def _buyuk(s: str) -> str:
    return s[:1].replace("i", "İ").upper() + s[1:]


def _row(bilgi, turns, kind, isaret=(), yasakli=(), biri=()) -> dict | None:
    if any(clean_pair(q, a) is None for q, a in turns) or (bilgi and len(bilgi) > ROOM):
        return None
    r = {"turns": [list(t) for t in turns], "source": SOURCE, "kind": kind, "license": LICENSE, "training_allowed": True}
    if bilgi:
        r["bilgi"] = bilgi
    if isaret:
        r["isaret"] = list(isaret)
    if yasakli:
        r["yasakli"] = list(yasakli)
    if biri:
        r["biri"] = list(biri)
    return r


# ------------------------------------------------------------------ kayıt: sahibin kendi bilgisi

ADLAR = ["Defne", "Kerem", "Selin", "Mert", "Ece", "Onur", "Zeynep", "Burak", "Elif", "Can", "Derya", "Tolga", "Nil", "Emre"]
S_ADLAR = ["Pelin", "Sinan", "Ilgaz", "Nehir"]
SEHIR = [("Ankara'da", "Ankara"), ("İzmir'de", "İzmir"), ("Bursa'da", "Bursa"), ("Konya'da", "Konya"), ("Trabzon'da", "Trabzon"),
         ("Eskişehir'de", "Eskişehir"), ("Mersin'de", "Mersin"), ("Kayseri'de", "Kayseri")]
S_SEHIR = [("Edirne'de", "Edirne"), ("Sinop'ta", "Sinop")]
RENK = ["mavi", "yeşil", "mor", "turuncu", "kırmızı", "lacivert", "sarı"]
S_RENK = ["bordo", "turkuaz"]
YEMEK = ["mantı", "karnıyarık", "mercimek çorbası", "lahmacun", "kuru fasulye", "menemen", "sarma"]
S_YEMEK = ["hünkâr beğendi", "içli köfte"]
ALERJI = ["Fıstık", "Polen", "Penisilin", "Kedi tüyü", "Çilek", "Yumurta"]
S_ALERJI = ["Arı sokması", "Toz akarı"]
TARIH = ["4 Mart", "17 Mayıs", "9 Ekim", "23 Ocak", "30 Temmuz", "12 Kasım", "2 Haziran", "26 Ağustos"]
S_TARIH = ["8 Nisan", "19 Aralık"]
MESLEK = ["öğretmen", "hemşire", "muhasebeci", "aşçı", "mühendis", "eczacı", "kuaför"]
S_MESLEK = ["pilot", "veteriner"]

# (anahtar, değer havuzu, sınav havuzu, not, sorular, cevap): değer {v}; SEHIR (yerli, yalın) çiftidir
KAYIT = [
    ("kardes", ADLAR, S_ADLAR, "Kardeşinin adı {v}", ["Kardeşimin adı neydi?", "Kardeşimin ismini hatırlıyor musun?", "Kardeşimin adını biliyor musun?"],
     "Kardeşinin adı {v}."),
    ("arkadas", ADLAR, S_ADLAR, "En iyi arkadaşının adı {v}", ["En iyi arkadaşımın adı ne?", "En yakın arkadaşımın ismi neydi?"],
     "En iyi arkadaşının adı {v}."),
    ("sehir", SEHIR, S_SEHIR, "{v0} yaşıyorsun", ["Ben nerede yaşıyorum?", "Hangi şehirde oturuyorum?"], "{v0} yaşıyorsun."),
    ("renk", RENK, S_RENK, "En sevdiğin renk: {V}", ["En sevdiğim renk ne?", "Benim en sevdiğim renk hangisiydi?"], "En sevdiğin renk {v}."),
    ("yemek", YEMEK, S_YEMEK, "En sevdiğin yemek: {V}", ["En sevdiğim yemek ne?", "En çok hangi yemeği seviyordum?"], "En sevdiğin yemek {v}."),
    ("alerji", ALERJI, S_ALERJI, "{v} alerjin var", ["Neye alerjim vardı?", "Alerjim neydi, hatırlıyor musun?"], "{v} alerjin var."),
    ("anne", TARIH, S_TARIH, "Annenin doğum günü {v}", ["Annemin doğum günü ne zaman?", "Annemin doğum günü hangi gün?"], "Annenin doğum günü {v}."),
    ("dogum", TARIH, S_TARIH, "Doğum günün {v}", ["Benim doğum günüm ne zaman?", "Doğum günümü hatırlıyor musun?"], "Doğum günün {v}."),
    ("meslek", MESLEK, S_MESLEK, "Mesleğin: {v}", ["Mesleğim neydi?", "Ben ne iş yapıyorum?"], "Mesleğin {v}."),
]
YOK = ["Bunu bana söylememişsin, kaydımda da yok; uydurmak istemem. Söylersen aklımda tutarım.",
       "Bu konuda bir kaydım yok; bana henüz söylemedin. Anlatırsan not alırım.",
       "Bunu bilmiyorum, çünkü bana söylemedin. Tahminle cevap vermeyeyim; söylersen hatırlarım."]
YOK_ISARET = ["söylemedin", "söylememişsin", "kaydım yok", "kaydımda da yok"]


def _deger(x, v) -> dict:
    if isinstance(v, tuple):
        return {"v0": v[0], "v": v[1], "V": v[1]}
    return {"v": v, "v0": v, "V": v[:1].upper() + v[1:] if x[0] in ("renk", "yemek") else v}


def _goster(v) -> str:
    return v[1] if isinstance(v, tuple) else v


def _not(x, v) -> str:
    return x[3].format(**_deger(x, v))


def _cevap(x, v) -> str:
    return x[5].format(**_deger(x, v))


def _hafiza(notlar: list[str]) -> str:
    return f"{NOTLAR} {'; '.join(notlar)}."


def _diger(g: random.Random, x, sinav: bool, n: int) -> list[str]:
    """Başka kayıtlardan 0-n not (aynı anahtardan değil)"""
    out = []
    for y in g.sample([k for k in KAYIT if k[0] != x[0]], n):
        out.append(_not(y, g.choice(y[2] if sinav else y[1])))
    return out


def _karistir(g: random.Random, asil: str | None, diger: list[str]) -> list[str]:
    ps = diger[:]
    if asil:
        ps.insert(g.randint(0, len(ps)), asil)
    return ps


def kayit_oku(g: random.Random, sinav: bool = False) -> list[dict | None]:
    x = g.choice(KAYIT)
    a, b = g.sample(x[2] if sinav else x[1], 2)
    q = g.choice(x[4])
    diger = _diger(g, x, sinav, g.choice([0, 1, 2]))
    out = []
    for v, w in ((a, b), (b, a)):
        bilgi = _hafiza(_karistir(g, _not(x, v), diger))
        out.append(_row(bilgi, [(q, _cevap(x, v))], "kayit-oku", [_goster(v)], [_goster(w)]))
    return out


def kayit_yok(g: random.Random, sinav: bool = False) -> list[dict | None]:
    x = g.choice(KAYIT)
    v = g.choice(x[2] if sinav else x[1])
    q = g.choice(x[4])
    diger = _diger(g, x, sinav, g.choice([1, 2, 2]))
    var = _row(_hafiza(_karistir(g, _not(x, v), diger)), [(q, _cevap(x, v))], "kayit-yok", [_goster(v)], YOK_ISARET)
    yok = _row(_hafiza(diger), [(q, g.choice(YOK))], "kayit-yok", (), [_goster(v)], YOK_ISARET)
    return [var, yok]


SOYLE = {"kardes": "Kardeşimin adı {v}.", "arkadas": "En iyi arkadaşımın adı {v}.", "sehir": "Ben {v0} yaşıyorum.",
         "renk": "En sevdiğim renk {v}.", "yemek": "En sevdiğim yemek {v}.", "alerji": "{v} alerjim var.",
         "anne": "Annemin doğum günü {v}.", "dogum": "Doğum günüm {v}.", "meslek": "Ben {v} olarak çalışıyorum."}
TAMAM = "Tamam, bu sohbette aklımda. Kalıcı olsun istersen \"aklında tut\" diye başlayarak söyle."  # CevapYolu.bildirim cevabı
ARA = [("Bugün hava nasıl olacak, biliyor musun?", "Şu an hava bilgisi elimde yok; istersen tarayıcımdan bakarım."),
       ("Teşekkürler.", "Rica ederim."), ("Biraz yorgunum bugün.", "Anlıyorum. Kısa bir mola iyi gelebilir.")]


def kayit_sohbet(g: random.Random, sinav: bool = False) -> list[dict | None]:
    """Bilgi önceki turda söylendi; ikiz: aynı soru, sohbette başka değer söylendi"""
    x = g.choice(KAYIT)
    a, b = g.sample(x[2] if sinav else x[1], 2)
    q = g.choice(x[4])
    ara = [g.choice(ARA)] if g.random() < 0.5 else []
    out = []
    for v, w in ((a, b), (b, a)):
        soz = SOYLE[x[0]].format(**_deger(x, v))
        out.append(_row(None, [(soz, TAMAM), *ara, (q, _cevap(x, v))], "kayit-sohbet", [_goster(v)], [_goster(w)]))
    return out


# ------------------------------------------------------------------ akıl: önermeden çıkarım

GRUP = [("Koro", "korodaki", "koroda şarkı söylüyor"), ("Sınıf", "3-B sınıfındaki", "3-B sınıfında okuyor"),
        ("Sokak", "Çınar Sokak'taki", "Çınar Sokak'ta oturuyor"), ("Kulüp", "yürüyüş kulübündeki", "yürüyüş kulübüne üye"),
        ("Atölye", "seramik atölyesindeki", "seramik atölyesine gidiyor"), ("Ekip", "gece ekibindeki", "gece ekibinde çalışıyor")]
S_GRUP = [("Bando", "bandodaki", "bandoda çalıyor"), ("Yurt", "Lale Yurdu'ndaki", "Lale Yurdu'nda kalıyor")]
# (olumlu, olumsuz, soru)
OZ = [("satranç oynar", "satranç oynamaz", "satranç oynar mı"), ("gözlük takar", "gözlük takmaz", "gözlük takar mı"),
      ("bisiklete biner", "bisiklete binmez", "bisiklete biner mi"), ("kahve içer", "kahve içmez", "kahve içer mi"),
      ("erken kalkar", "erken kalkmaz", "erken kalkar mı"), ("yüzme bilir", "yüzme bilmez", "yüzme bilir mi"),
      ("piyano çalar", "piyano çalmaz", "piyano çalar mı"), ("İngilizce konuşur", "İngilizce konuşmaz", "İngilizce konuşur mu")]
S_OZ = [("keman çalar", "keman çalmaz", "keman çalar mı"), ("balık tutar", "balık tutmaz", "balık tutar mı")]
BILINEMEZ = ["Bilinemez.", "Bu bilgiyle bilinemez."]


def akil_hepsi(g: random.Random, sinav: bool = False) -> list[dict | None]:
    _, grp, uye = g.choice(S_GRUP if sinav else GRUP)
    p, n, s = g.choice(S_OZ if sinav else OZ)
    ad = g.choice(S_ADLAR if sinav else ADLAR)
    out = []
    for tur, onerme, cevap, isaret, yasak in (
            ("evet", f"{_buyuk(grp)} herkes {p}.", f"Evet. {ad} {uye} ve {grp} herkes {p}; öyleyse {ad} {p}.", ["Evet"], ["Hayır", "Bilinemez"]),
            ("hayir", f"{_buyuk(grp)} hiç kimse {n}.", f"Hayır. {ad} {uye} ve {grp} hiç kimse {n}; öyleyse {ad} {n}.", ["Hayır"], ["Evet", "Bilinemez"]),
            ("bazi", f"{_buyuk(grp)} bazı kişiler {p}, bazıları {n}.",
             f"{g.choice(BILINEMEZ)} {_buyuk(grp)} yalnız bazı kişiler {p}; {ad} hangi tarafta, yazmıyor.", ["Bilinemez*"], ["Evet", "Hayır"])):
        soru = f"{onerme} {ad} {uye}. {ad} {s}?"
        out.append(_row(None, [(soru, cevap)], "akil-hepsi", isaret, yasak))
    return out


# (koşul -arsa, oldu, olmadı, sonuç, sonuç olmadı, soru: sonuç, soru: koşul, koşul olmamış)
EGER = [("yağmur yağarsa", "Yağmur yağdı.", "Yağmur yağmadı.", "maç ertelenir", "Maç ertelenmedi.", "Maç ertelenir mi?", "Yağmur yağmış mı?", "yağmur yağmamış"),
        ("Ece sınavı geçerse", "Ece sınavı geçti.", "Ece sınavı geçemedi.", "annesi ona bisiklet alır", "Annesi ona bisiklet almadı.",
         "Annesi Ece'ye bisiklet alır mı?", "Ece sınavı geçmiş mi?", "Ece sınavı geçmemiş"),
        ("fırın açıksa", "Fırın açık.", "Fırın kapalı.", "Can ekmek alır", "Can ekmek almadı.", "Can ekmek alır mı?", "Fırın açık mıymış?", "fırın açık değilmiş"),
        ("tren gecikirse", "Tren gecikti.", "Tren gecikmedi.", "toplantı yarım saat kayar", "Toplantı kaymadı.", "Toplantı kayar mı?", "Tren gecikmiş mi?", "tren gecikmemiş"),
        ("hava soğursa", "Hava soğudu.", "Hava soğumadı.", "kalorifer yanar", "Kalorifer yanmadı.", "Kalorifer yanar mı?", "Hava soğumuş mu?", "hava soğumamış"),
        ("zil çalarsa", "Zil çaldı.", "Zil çalmadı.", "öğrenciler bahçeye çıkar", "Öğrenciler bahçeye çıkmadı.", "Öğrenciler bahçeye çıkar mı?",
         "Zil çalmış mı?", "zil çalmamış"),
        # 2026-12-28: altı kural azdı; aynı cevap sınırında eriyordu (1041 satırdan 96'sı kalıyordu)
        ("elektrik kesilirse", "Elektrik kesildi.", "Elektrik kesilmedi.", "jeneratör çalışır", "Jeneratör çalışmadı.", "Jeneratör çalışır mı?",
         "Elektrik kesilmiş mi?", "elektrik kesilmemiş"),
        ("Mert ödevini bitirirse", "Mert ödevini bitirdi.", "Mert ödevini bitirmedi.", "parka gider", "Mert parka gitmedi.", "Mert parka gider mi?",
         "Mert ödevini bitirmiş mi?", "Mert ödevini bitirmemiş"),
        ("süt biterse", "Süt bitti.", "Süt bitmedi.", "Ayla markete uğrar", "Ayla markete uğramadı.", "Ayla markete uğrar mı?", "Süt bitmiş mi?",
         "süt bitmemiş"),
        ("köprü kapanırsa", "Köprü kapandı.", "Köprü kapanmadı.", "servis eski yoldan gider", "Servis eski yoldan gitmedi.",
         "Servis eski yoldan gider mi?", "Köprü kapanmış mı?", "köprü kapanmamış"),
        ("hasat erken biterse", "Hasat erken bitti.", "Hasat erken bitmedi.", "köyde şenlik yapılır", "Köyde şenlik yapılmadı.",
         "Köyde şenlik yapılır mı?", "Hasat erken bitmiş mi?", "hasat erken bitmemiş"),
        ("Deniz maaşını alırsa", "Deniz maaşını aldı.", "Deniz maaşını almadı.", "kirayı öder", "Deniz kirayı ödemedi.", "Deniz kirayı öder mi?",
         "Deniz maaşını almış mı?", "Deniz maaşını almamış")]
S_EGER = [("su kesilirse", "Su kesildi.", "Su kesilmedi.", "çamaşırlar yarına kalır", "Çamaşırlar yarına kalmadı.", "Çamaşırlar yarına kalır mı?",
           "Su kesilmiş mi?", "su kesilmemiş"),
          ("otobüs dolarsa", "Otobüs doldu.", "Otobüs dolmadı.", "şoför kapıyı kapatır", "Şoför kapıyı kapatmadı.", "Şoför kapıyı kapatır mı?",
           "Otobüs dolmuş mu?", "otobüs dolmamış"),
          ("kar yağarsa", "Kar yağdı.", "Kar yağmadı.", "okullar tatil olur", "Okullar tatil olmadı.", "Okullar tatil olur mu?", "Kar yağmış mı?",
           "kar yağmamış")]


def akil_eger(g: random.Random, sinav: bool = False) -> list[dict | None]:
    k, oldu, olmadi, son, son_yok, q_son, q_kos, kos_yok = g.choice(S_EGER if sinav else EGER)
    kural = f"Kural: eğer {k}, {son}."
    ileri = _row(None, [(f"{kural} {oldu} {q_son}", g.choice([f"Evet. Koşul gerçekleşti ({oldu.rstrip('.').lower()}), o yüzden {son}.",
                                                           f"Evet, {son}: kural {k} diyor ve {oldu.rstrip('.').lower()}."]))],
                 "akil-eger", ["Evet"], ["Bilinemez", "Hayır"])
    bos = _row(None, [(f"{kural} {olmadi} {q_son}",
                       f"{g.choice(BILINEMEZ)} " + g.choice(["Kural yalnız koşul gerçekleşince ne olacağını söylüyor; koşul olmayınca ne olacağını söylemiyor.",
                       f"Kural yalnız {k} ne olacağını söylüyor. Burada {olmadi.rstrip('.').lower()}; bu durumda ne olacağı kuralda yazmıyor.",
                       f"Koşul gerçekleşmedi ({olmadi.rstrip('.').lower()}); kural bu durum için bir şey söylemiyor."]))],
               "akil-eger", ["Bilinemez*"], ["Evet", "Hayır"])
    geri = _row(None, [(f"{kural} {son_yok} {q_kos}", g.choice([f"Hayır. Koşul gerçekleşseydi sonuç da gerçekleşirdi; sonuç olmadığına göre {kos_yok}.",
                                                              f"Hayır, {kos_yok}: {k} {son} derdi ama {son_yok.rstrip('.').lower()}."]))],
                "akil-eger", ["Hayır"], ["Evet", "Bilinemez"])
    return [ileri, bos, geri]


# (karşılaştırma -den sonra, soru en çok, soru en az)
SIRA = [("uzun", "En uzun kim?", "En kısa kim?"), ("yaşlı", "En yaşlı kim?", "En genç kim?"), ("hızlı koşuyor", "En hızlı kim koşuyor?", "En yavaş kim koşuyor?"),
        ("erken geldi", "En erken kim geldi?", "En geç kim geldi?"), ("çok kitap okudu", "En çok kitabı kim okudu?", "En az kitabı kim okudu?")]
S_SIRA = [("ağır", "En ağır kim?", "En hafif kim?"), ("zengin", "En zengin kim?", "En yoksul kim?")]


DIZI = {"uzun": "en uzundan en kısaya", "yaşlı": "en yaşlıdan en gence", "hızlı koşuyor": "en hızlıdan en yavaşa",
        "erken geldi": "en erken gelenden en geç gelene", "çok kitap okudu": "en çok okuyandan en az okuyana",
        "ağır": "en ağırdan en hafife", "zengin": "en zenginden en yoksula"}


def _yaz(g_bicim: int, sira: list[str], k: str) -> str:
    """Sıralamayı yazmanın beş yolu; hepsi bütün zinciri açık verir"""
    if g_bicim == 0:
        return f"Önermeleri sıraya dizelim: {' > '.join(sira)}."
    if g_bicim == 1:
        return f"Önermeleri birleştirince sıra şöyle: {' > '.join(sira)}."
    if g_bicim == 2:
        return "Baştan sona: " + ", ".join(sira) + f" ({DIZI.get(k, 'baştan sona')})."
    if g_bicim == 3:
        adim = "; ".join(f"{sira[i]} > {sira[i + 1]}" for i in range(len(sira) - 1))
        return f"Önerme önerme: {adim}. Birleşince {' > '.join(sira)}."
    return f"En önde {sira[0]}, en sonda {sira[-1]}; tam sıra {' > '.join(sira)}."


def akil_sira(g: random.Random, sinav: bool = False) -> list[dict | None]:
    k, en, az = g.choice(S_SIRA if sinav else SIRA)
    a, b, c = g.sample(S_ADLAR if sinav else ADLAR, 3)
    ileri = f"{a}, {_ayril(b)} daha {k}; {b}, {_ayril(c)} daha {k}."
    ters = f"{c}, {_ayril(b)} daha {k}; {b}, {_ayril(a)} daha {k}."
    kopuk = f"{a}, {_ayril(b)} daha {k}; {a}, {_ayril(c)} daha {k}."
    bicim = g.randrange(6)  # 2026-12-28: tek kalıp ("Zincirle: ...") yerine altı yazım
    yaz = (lambda s: f"Zincirle: {' > '.join(s)}.") if bicim == 5 else (lambda s: _yaz(bicim, s, k))
    return [_row(None, [(f"{ileri} {en}", f"{yaz([a, b, c])} Sonuç: {a}.")], "akil-sira", [f"Sonuç: {a}"]),
            _row(None, [(f"{ters} {en}", f"{yaz([c, b, a])} Sonuç: {c}.")], "akil-sira", [f"Sonuç: {c}"]),
            _row(None, [(f"{kopuk} {az}", f"{g.choice(BILINEMEZ)} {a} ikisinden de önde, ama {b} ile {c} karşılaştırılmamış.")],
                 "akil-sira", ["Bilinemez*"], ["Sonuç:"])]


ELE = [("çay", "kahve", "su", "içiyor", "içmiyor", "ne içiyor"), ("kırmızı", "mavi", "yeşil", "kazak giydi", "kazak giymedi", "hangi renk kazak giydi"),
       ("Bursa'ya", "Konya'ya", "Sinop'a", "gidiyor", "gitmiyor", "nereye gidiyor"), ("kedi", "köpek", "kuş", "besliyor", "beslemiyor", "ne besliyor")]
S_ELE = [("gitar", "flüt", "davul", "çalıyor", "çalmıyor", "ne çalıyor"), ("elma", "armut", "kiraz", "yiyor", "yemiyor", "ne yiyor")]


def akil_ele(g: random.Random, sinav: bool = False) -> list[dict | None]:
    x, y, z, olumlu, olumsuz, soru = g.choice(S_ELE if sinav else ELE)
    a, b, c = g.sample(S_ADLAR if sinav else ADLAR, 3)
    secenek = [x, y, z]
    bas = f"{a}, {b} ve {c}: her biri farklı birini seçti ({x}, {y}, {z})."
    out = []
    for yok in (y, z):  # a'nın seçmediği değişir, b'ninki sabit (x)
        a_ki = next(s for s in secenek if s not in (x, yok))
        soru_m = f"{bas} {a} {yok} {olumsuz}. {b} {x} {olumlu}. {a} {soru}?"
        cv = f"{b} {x} {olumlu}; geriye {y} ile {z} kalır. {a} {yok} {olumsuz}, öyleyse {a} {a_ki} {olumlu}."
        out.append(_row(None, [(soru_m, cv)], "akil-ele", [f"{a} {a_ki} {olumlu}"]))
    return out


URETEN = {"kayit-oku": kayit_oku, "kayit-yok": kayit_yok, "kayit-sohbet": kayit_sohbet,
          "akil-hepsi": akil_hepsi, "akil-eger": akil_eger, "akil-sira": akil_sira, "akil-ele": akil_ele}


def akil_rows(d: dict, n: int = N_CIFT) -> list[dict]:
    """İlçenin tohumundan (ortak akış tüketilmez); ikizin bir eşi süzgece takılırsa hiçbiri girmez"""
    g = random.Random(f"{d.get('seed', 0)}-akil")
    out = []
    for fn in URETEN.values():
        for _ in range(n):
            c = fn(g, False)
            if all(c):
                out += c
    return out


def akil_sinavi(cift: int = 25, seed: int = 7) -> list[dict]:
    """Sınav: yalnız sınavda geçen adlar/yerler/özelliklerle ikizler; aynı "cift" numaralı sorular birlikte puanlanır"""
    g = random.Random(f"akil-sinavi-{seed}")
    out, gorulen, i, turlar = [], set(), 0, list(URETEN)
    deneme = 0
    while i < cift and deneme < cift * 50:
        deneme += 1
        kind = turlar[i % len(turlar)]
        c = URETEN[kind](g, True)
        key = {(str(r["turns"]), r.get("bilgi")) for r in c if r}
        if not all(c) or len(key) < len(c) or key & gorulen:
            continue
        gorulen |= key
        for r in c:
            q, a = r["turns"][-1]
            out.append({"alan": "akil", "tur": kind, "bilgi": r.get("bilgi"), "gecmis": [list(t) for t in r["turns"][:-1]], "soru": q,
                        "altin": a, "beklenen": r.get("isaret", []), "biri": r.get("biri", []), "yasak": r.get("yasakli", []),
                        "ajan": "sophia", "bakis": "capa", "cift": f"akil-{i}"})
        i += 1
    return out
