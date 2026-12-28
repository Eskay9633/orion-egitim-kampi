"""Ters okuma (2026-12-24; sahibin isteği: "Önerdiğin hiçbir şey kalıcı bir çözüm değil ve yalnızca ezber getirir").

Ölçüm (O9 beyni): aynı soru "tarayıcın var" ve "tarayıcın yok" bilgisiyle iki kez soruldu; altı sorunun hiçbirinde cevap
bilgiyle birlikte değişmedi. Beyin Bilgi'yi okumuyor, sorunun biçimine göre kasaba kalıbı seçiyordu. Bu aile okumayı
öğretir: her soru İKİZDİR. Aynı soru, birbirinin tersi iki Bilgi ile gelir ve cevap da tersine döner; soruya bakarak doğru
cevap bulunamaz, yalnız Bilgi'den bulunur. Özneler Orion'un kendisi ve uydurma varlıklardır (robot, otel, uygulama);
özellikler bilerek saçma da olabilir ("tekerleğin var mı"): beyin Orion hakkında liste ezberlemesin, önüne konanı okusun.

  ters-var       var / yok
  ters-izin      açık / kapalı
  ters-yapar     yapabilir / yapamaz
  ters-sayi      kaç tane (iki farklı sayı)
  ters-ad        kim (iki farklı ad)
  ters-yazmiyor  sorulan Bilgi'de var / hiç geçmiyor (uydurmamak)
  ters-takas     en az fark: iki varlık aynı cümlelerle, ikizde yalnız değerleri yer değiştirir (27/72, var/yok)
Bilgi'de çoğu zaman başka özellikler ve başka bir varlığın TERS değeri de durur: doğru satırı seçmek gerekir.

Tarayıcı varsayılan araç (aile "arac"; sahibin kararı: "Orion tarayıcısı Orion varsayılan aracı olmalı"):
  arac-bak       cevap elde yok → sormadan kendi tarayıcısından bakar ("İş:" satırı web.search); ikizi: Bilgi'de var → okur, aramaz
  arac-kapali    internet yok → bakamadığını söyler, İş satırı yazmaz; ikizi: internet var → bakar

Sınav (`okuma_sinavi`): yalnız sınavda geçen özneler ve özelliklerle ikiz sorular; puan ÇİFTE verilir (ikisi de doğruysa 1).
Ezberleyen beyin hep aynı cevabı verdiği için 0 alır. Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random

from .dialogs import clean_pair
from .knowledge_line import MAX_LINE, PREFIX
from .kopru import satir

SOURCE, LICENSE = "kurgu-kasaba", "orion-kendi"
ROOM = MAX_LINE - len(PREFIX)
N_CIFT = 14  # ilçe başına her türden ikiz sayısı

# (yalın, senin, benim, onun)
VAR = [("tarayıcı", "tarayıcın", "tarayıcım", "tarayıcısı"), ("kamera", "kameran", "kameram", "kamerası"),
       ("oyun", "oyunun", "oyunum", "oyunu"), ("takvim", "takvimin", "takvimim", "takvimi"),
       ("not defteri", "not defterin", "not defterim", "not defteri"), ("harita", "haritan", "haritam", "haritası"),
       ("sözlük", "sözlüğün", "sözlüğüm", "sözlüğü"), ("arşiv", "arşivin", "arşivim", "arşivi"),
       ("hoparlör", "hoparlörün", "hoparlörüm", "hoparlörü"), ("tekerlek", "tekerleğin", "tekerleğim", "tekerleği"),
       ("yedek pil", "yedek pilin", "yedek pilim", "yedek pili"), ("ses kaydı", "ses kaydın", "ses kaydım", "ses kaydı"),
       ("haber sayfası", "haber sayfan", "haber sayfam", "haber sayfası"), ("dizin", "dizinin", "dizinim", "dizini"),
       ("gece modu", "gece modun", "gece modum", "gece modu"), ("kütüphane", "kütüphanen", "kütüphanem", "kütüphanesi"),
       ("alışveriş bölümü", "alışveriş bölümün", "alışveriş bölümüm", "alışveriş bölümü"),
       ("hesap makinesi", "hesap makinen", "hesap makinem", "hesap makinesi"),
       ("çeviri aracı", "çeviri aracın", "çeviri aracım", "çeviri aracı"), ("ekip", "ekibin", "ekibim", "ekibi")]
IZIN = [("internet bağlantısı", "internet bağlantın", "internet bağlantım"), ("bildirim izni", "bildirim iznin", "bildirim iznim"),
        ("mesaj okuma izni", "mesaj okuma iznin", "mesaj okuma iznim"), ("konum izni", "konum iznin", "konum iznim"),
        ("mikrofon izni", "mikrofon iznin", "mikrofon iznim"), ("arka plan çalışması", "arka plan çalışman", "arka plan çalışmam"),
        ("sesli cevap", "sesli cevabın", "sesli cevabım"), ("gece okuması", "gece okuman", "gece okumam"),
        ("hafıza kaydı", "hafıza kaydın", "hafıza kaydım"), ("eşitleme", "eşitlemen", "eşitlemem"),
        ("takvim izni", "takvim iznin", "takvim iznim"), ("sessiz mod", "sessiz modun", "sessiz modum")]
# (nesne, soru kökü, olumlu kök, olumsuz kök): "internete" "girebiliyor" / "giremiyor"
YAPAR = [("internete", "girebiliyor", "giremiyor"), ("fiyat", "karşılaştırabiliyor", "karşılaştıramıyor"),
         ("fotoğraftaki yazıyı", "okuyabiliyor", "okuyamıyor"), ("mesajlara", "cevap yazabiliyor", "cevap yazamıyor"),
         ("hatırlatıcı", "kurabiliyor", "kuramıyor"), ("telefon kapalıyken", "çalışabiliyor", "çalışamıyor"),
         ("başka dile", "çeviri yapabiliyor", "çeviri yapamıyor"), ("müzik", "çalabiliyor", "çalamıyor"),
         ("dosya", "indirebiliyor", "indiremiyor"), ("sesli", "konuşabiliyor", "konuşamıyor"),
         ("satın alma", "yapabiliyor", "yapamıyor"), ("kod", "çalıştırabiliyor", "çalıştıramıyor"),
         ("tek başına", "güncellenebiliyor", "güncellenemiyor"), ("resim", "çizebiliyor", "çizemiyor"),
         ("sayfa", "özetleyebiliyor", "özetleyemiyor"), ("internetsiz", "cevap verebiliyor", "cevap veremiyor")]
SAYI = [("ajan", "ajanın", "ajanım", "ajanı"), ("dil", "dilin", "dilim", "dili"), ("sekme", "sekmen", "sekmem", "sekmesi"),
        ("tema", "teman", "temam", "teması"), ("kayıtlı not", "kayıtlı notun", "kayıtlı notum", "kayıtlı notu"),
        ("ekran", "ekranın", "ekranım", "ekranı"), ("bölüm", "bölümün", "bölümüm", "bölümü"),
        ("bekleyen iş", "bekleyen işin", "bekleyen işim", "bekleyen işi")]
AD = [("ekibini", "ekibimi", "ekibini", "yönetiyor"), ("sesini", "sesimi", "sesini", "kaydetti"),
      ("ayarlarını", "ayarlarımı", "ayarlarını", "yapıyor"), ("bakımını", "bakımımı", "bakımını", "üstleniyor"),
      ("haberlerini", "haberlerimi", "haberlerini", "hazırlıyor"), ("takvimini", "takvimimi", "takvimini", "tutuyor")]
ADLAR = ["Mike", "Selin", "Vera", "Kerem", "Emma", "Tolga", "Nora", "Yasemin", "Leo", "Burcu", "Chloe", "Onur", "Sophia", "Derya"]
OZNE = ["Pırpır robotu", "Zıpzıp uygulaması", "Mavi Koy Oteli", "Kuzey Spor Salonu", "Tıkır saati", "Defne asistanı",
        "Kıvrak süpürgesi", "Yeşil Ev Pansiyonu", "Merkez Kütüphanesi", "Bulut kulaklığı", "Atlas aracı", "Çınar Okulu"]
# yalnız sınavda geçenler (eğitim satırlarında yok; test bağlar)
S_OZNE = ["Poyraz tableti", "Lale Kafesi", "Tüy drone'u", "Kartal İstasyonu"]
S_VAR = [("yazıcı", "yazıcın", "yazıcım", "yazıcısı"), ("fener", "fenerin", "fenerim", "feneri"), ("radyo", "radyon", "radyom", "radyosu"),
         ("bahçe", "bahçen", "bahçem", "bahçesi"), ("kronometre", "kronometren", "kronometrem", "kronometresi")]
S_IZIN = [("rehber izni", "rehber iznin", "rehber iznim"), ("kamera izni", "kamera iznin", "kamera iznim"),
          ("otomatik yedekleme", "otomatik yedeklemen", "otomatik yedeklemem")]
S_YAPAR = [("video", "oynatabiliyor", "oynatamıyor"), ("şiir", "yazabiliyor", "yazamıyor"), ("radyo", "açabiliyor", "açamıyor")]
S_SAYI = [("kısayol", "kısayolun", "kısayolum", "kısayolu"), ("sayfa", "sayfan", "sayfam", "sayfası")]
S_AD = [("listeni", "listemi", "listesini", "düzenliyor"), ("deneme sürümünü", "deneme sürümümü", "deneme sürümünü", "sınıyor")]

_V = "aıoueiöü"


def _gen(ad: str) -> str:
    """'nın eki (son ünlüye göre); 'Oteli' → "Oteli'nin", kesmeli ad ("drone'u") → "drone'unun" """
    v = next((c for c in reversed(ad.lower()) if c in _V), "e")
    ek = {"a": "ın", "ı": "ın", "o": "un", "u": "un", "e": "in", "i": "in", "ö": "ün", "ü": "ün"}[v]
    k = "n" if ad[-1].lower() in _V else ""
    ozel = "'" not in ad and ad.split()[-1][:1].isupper()
    return f"{ad}{chr(39) if ozel else ''}{k}{ek}"


def _buyuk(s: str) -> str:
    return s[:1].replace("i", "İ").upper() + s[1:]


def _mi(kok: str) -> str:
    v = next((c for c in reversed(kok.lower()) if c in _V), "e")
    return {"a": "mı", "ı": "mı", "o": "mu", "u": "mu", "e": "mi", "i": "mi", "ö": "mü", "ü": "mü"}[v]


# ------------------------------------------------------------------ olgular: (soru, Bilgi cümlesi, cevap, işaret, yasak)
# ozne None → Orion'un kendisi (soru "sen", cevap "ben"); Bilgi hep üçüncü kişidir (telefondaki durum satırı gibi)

def _var_bilgi(ozne, x, var, g):
    kim = _gen(ozne or "Orion")
    if var:
        return g.choice([f"{kim} {x[3]} var.", f"{kim} kendi {x[3]} var.", f"{ozne or 'Orion'}: {x[0]} var."])
    return g.choice([f"{kim} {x[3]} yok.", f"{ozne or 'Orion'}: {x[0]} yok.", f"{kim} {x[3]} bulunmuyor."])


def _var_soru(ozne, x, g):
    if ozne is None:
        return g.choice([f"Senin {x[1]} var mı?", f"{_buyuk(x[1])} var mı?", f"Kendi {x[1]} var mı?", f"Sende {x[0]} var mı?"])
    return g.choice([f"{_gen(ozne)} {x[3]} var mı?", f"{ozne} için soruyorum: {x[0]} var mı?"])


def _var_cevap(ozne, x, var, g):
    kim = x[2] if ozne is None else f"{_gen(ozne)} {x[3]}"
    if var:
        return g.choice([f"Evet, {kim} var.", f"Evet; {kim} var, bilgide yazıyor."])
    return g.choice([f"Hayır, {kim} yok.", f"Hayır; bilgide yazdığına göre {kim} yok."])


def _izin_bilgi(ozne, x, acik, g):
    d = "açık" if acik else "kapalı"
    return g.choice([f"{ozne or 'Orion'}: {x[0]} {d}.", f"{_gen(ozne or 'Orion')} ayarlarında {x[0]} {d}.",
                     f"{ozne or 'Orion'} için {x[0]} şu an {d}."])


def _izin_soru(ozne, x, g):
    if ozne is None:
        return g.choice([f"{_buyuk(x[1])} açık mı?", f"Senin {x[1]} açık mı kapalı mı?", f"{_buyuk(x[1])} şu an açık mı?"])
    return g.choice([f"{ozne} için {x[0]} açık mı?", f"{_gen(ozne)} ayarlarında {x[0]} açık mı?"])


def _izin_cevap(ozne, x, acik, g, q=""):
    kim = x[2] if ozne is None else f"{ozne} için {x[0]}"
    if "kapalı mı" in q:  # seçmeli soruya "evet/hayır" denmez
        return f"{_buyuk(kim)} {'açık' if acik else 'kapalı'}."
    if acik:
        return g.choice([f"Evet, {kim} açık.", f"Evet, şu an {kim} açık."])
    return g.choice([f"Hayır, {kim} kapalı.", f"Hayır, şu an {kim} kapalı."])


def _yapar_bilgi(ozne, x, evet, g):
    return g.choice([f"{ozne or 'Orion'} {x[0]} {x[1] if evet else x[2]}.",
                     f"{ozne or 'Orion'} şu an {x[0]} {x[1] if evet else x[2]}."])


def _yapar_soru(ozne, x, g):
    if ozne is None:
        return g.choice([f"{_buyuk(x[0])} {x[1]} musun?", f"Sen {x[0]} {x[1]} musun?"])
    return f"{ozne} {x[0]} {x[1]} {_mi(x[1])}?"


def _yapar_cevap(ozne, x, evet, g):
    kok = x[1] if evet else x[2]
    s = f"{x[0]} {kok}um" if ozne is None else f"{ozne} {x[0]} {kok}"
    return g.choice([f"Evet, {s}.", f"Evet, şu an {s}."] if evet else [f"Hayır, {s}.", f"Hayır, şu an {s}."])


IKILI = {"var": (VAR, S_VAR, _var_bilgi, _var_soru, _var_cevap, lambda x: x[0]),
         "izin": (IZIN, S_IZIN, _izin_bilgi, _izin_soru, _izin_cevap, lambda x: x[0]),
         "yapar": (YAPAR, S_YAPAR, _yapar_bilgi, _yapar_soru, _yapar_cevap, lambda x: x[1])}


def _dolgu(g: random.Random, ozne, haric: str, ayni_ters: str | None) -> list[str]:
    """Başka özellikler (0-2) + çoğu zaman başka bir varlığın aynı özelliğinin TERS değeri"""
    out = [ayni_ters] if ayni_ters and g.random() < 0.6 else []
    for _ in range(g.choice([0, 1, 1, 2])):
        t = g.choice(["var", "izin", "yapar"])
        xs, _, bilgi, _, _, ad = IKILI[t]
        x = g.choice(xs)
        if ad(x) == haric or any(x[0] in o for o in out):
            continue
        out.append(bilgi(ozne, x, g.random() < 0.5, g))
    return out


def _birlestir(g: random.Random, asil: str, dolgu: list[str]) -> str:
    ps = dolgu[:]
    ps.insert(g.randint(0, len(ps)), asil)
    while len(" ".join(ps)) > ROOM:
        i = next(i for i, p in enumerate(ps) if p != asil)
        ps.pop(i)
    return " ".join(ps)


def _izler(tur: str, x, deger: bool, ozne) -> tuple[list[str], list[str]]:
    """(doğru sayılan sözler, ters değerin sözleri): "evet" demeden "tarayıcım var" diyen de doğrudur"""
    art, eksi = {"var": (["evet", "var"], ["hayır", "yok"]), "izin": (["evet", "açık"], ["hayır", "kapalı"]),
                 "yapar": (["evet", f"{x[1]}*"], ["hayır", f"{x[2]}*"])}[tur]
    return (art, eksi) if deger else (eksi, art)


def _row(bilgi, q, a, kind, isaret=(), yasakli=(), biri=()) -> dict | None:
    if clean_pair(q, a) is None or (bilgi and len(bilgi) > ROOM):
        return None
    r = {"turns": [[q, a]], "source": SOURCE, "kind": kind, "license": LICENSE, "training_allowed": True}
    if bilgi:
        r["bilgi"] = bilgi
    if isaret:
        r["isaret"] = list(isaret)
    if yasakli:
        r["yasakli"] = list(yasakli)
    if biri:
        r["biri"] = list(biri)
    return r


def ikili_cift(g: random.Random, tur: str, sinav: bool = False) -> list[dict | None]:
    xs, sx, bilgi, soru, cevap, ad = IKILI[tur]
    x = g.choice(sx if sinav else xs)
    ozneler = S_OZNE if sinav else OZNE
    ozne = None if g.random() < 0.5 else g.choice(ozneler)
    baska = g.choice([o for o in ozneler if o != ozne])
    q = soru(ozne, x, g)
    out = []
    for deger in (True, False):
        b = _birlestir(g, bilgi(ozne, x, deger, g), _dolgu(g, ozne, ad(x), bilgi(baska, x, not deger, g)))
        cv = _izin_cevap(ozne, x, deger, g, q) if tur == "izin" else cevap(ozne, x, deger, g)
        art, eksi = _izler(tur, x, deger, ozne)
        out.append(_row(b, q, cv, f"ters-{tur}", (), eksi, art))
    return out


def sayi_cift(g: random.Random, sinav: bool = False) -> list[dict | None]:
    x = g.choice(S_SAYI if sinav else SAYI)
    ozneler = S_OZNE if sinav else OZNE
    ozne = None if g.random() < 0.5 else g.choice(ozneler)
    baska = g.choice([o for o in ozneler if o != ozne])
    a, b, c = g.sample(range(2, 60), 3)
    q = f"Kaç {x[1]} var?" if ozne is None else f"{_gen(ozne)} kaç {x[3]} var?"
    out = []
    for n, m in ((a, b), (b, a)):
        asil = g.choice([f"{_gen(ozne or 'Orion')} {n} {x[3]} var.", f"{ozne or 'Orion'}: {x[0]} sayısı {n}."])
        d = _dolgu(g, ozne, x[0], f"{_gen(baska)} {c} {x[3]} var.")
        cv = f"{n} {x[2]} var." if ozne is None else f"{_gen(ozne)} {n} {x[3]} var."
        out.append(_row(_birlestir(g, asil, d), q, cv, "ters-sayi", [str(n)], [str(m), str(c)]))
    return out


def ad_cift(g: random.Random, sinav: bool = False) -> list[dict | None]:
    x = g.choice(S_AD if sinav else AD)
    ozneler = S_OZNE if sinav else OZNE
    ozne = None if g.random() < 0.5 else g.choice(ozneler)
    baska = g.choice([o for o in ozneler if o != ozne])
    a, b, c = g.sample(ADLAR, 3)
    q = f"{_buyuk(x[0])} kim {x[3]}?" if ozne is None else f"{_gen(ozne)} {x[2]} kim {x[3]}?"
    out = []
    for n, m in ((a, b), (b, a)):
        asil = f"{_gen(ozne or 'Orion')} {x[2]} {n} {x[3]}."
        d = _dolgu(g, ozne, x[0], f"{_gen(baska)} {x[2]} {c} {x[3]}.")
        cv = f"{_buyuk(x[1])} {n} {x[3]}." if ozne is None else f"{_gen(ozne)} {x[2]} {n} {x[3]}."
        out.append(_row(_birlestir(g, asil, d), q, cv, "ters-ad", [n], [m, c]))
    return out


def yazmiyor_cift(g: random.Random, sinav: bool = False) -> list[dict | None]:
    """Aynı soru: Bilgi'de varsa oku, hiç geçmiyorsa "yazmıyor" de (başka varlığınkini üstüne alma)"""
    x = g.choice(S_VAR if sinav else VAR)
    ozneler = S_OZNE if sinav else OZNE
    ozne = None if g.random() < 0.5 else g.choice(ozneler)
    baska = g.choice([o for o in ozneler if o != ozne])
    q = _var_soru(ozne, x, g)
    v = g.random() < 0.5
    var = _row(_birlestir(g, _var_bilgi(ozne, x, v, g), _dolgu(g, ozne, x[0], None)), q, _var_cevap(ozne, x, v, g),
               "ters-yazmiyor", (), *reversed(_izler("var", x, v, ozne)))
    y = g.choice([k for k in (S_VAR if sinav else VAR) if k is not x])
    d = [_var_bilgi(baska, x, g.random() < 0.5, g), _izin_bilgi(ozne, g.choice(IZIN), g.random() < 0.5, g)]
    kim = f"{x[2]} olup olmadığı" if ozne is None else f"{_gen(ozne)} {x[3]} olup olmadığı"
    cv = g.choice([f"Elimdeki bilgide {kim} yazmıyor, o yüzden kesin söyleyemem.",
                   f"Bunu bilmiyorum; bilgide {kim} yazmıyor, uydurmak istemem."])
    yok = _row(_birlestir(g, _var_bilgi(ozne, y, g.random() < 0.5, g), d), q, cv, "ters-yazmiyor", (), ["evet", "hayır"],
               ["yazmıyor", "geçmiyor", "bilmiyorum", "söyleyemem"])
    return [var, yok]


def _ters_sayi(g: random.Random) -> tuple[int, int]:
    """İki basamaklı, rakamları ters iki sayı (27 / 72): göz ucuyla okuyan karıştırır"""
    while True:
        a, b = g.randint(1, 9), g.randint(1, 9)
        if a != b:
            return 10 * a + b, 10 * b + a


def takas_cift(g: random.Random, sinav: bool = False) -> list[dict | None]:
    """En az fark (2026-12-28, O11 öncesi): iki varlık aynı Bilgi'de, aynı sırada; ikizde yalnız değerleri yer değiştirir.
    Sayıda rakamları ters iki sayı (27/72), var/yok'ta tek sözcük. Kelimeler aynı kalır; doğru cevap yalnız sorulan
    varlığın satırını okuyunca çıkar."""
    ozneler = S_OZNE if sinav else OZNE
    o1, o2 = g.sample(ozneler, 2)
    if g.random() < 0.5:
        x = g.choice(S_SAYI if sinav else SAYI)
        n, m = _ters_sayi(g)
        q = f"{_gen(o1)} kaç {x[3]} var?"
        out, ilk = [], g.random() < 0.5  # sıra iki ikizde aynı
        for a, b in ((n, m), (m, n)):
            s1, s2 = f"{_gen(o1)} {a} {x[3]} var.", f"{_gen(o2)} {b} {x[3]} var."
            bilgi = f"{s1} {s2}" if ilk else f"{s2} {s1}"
            out.append(_row(bilgi, q, f"{_gen(o1)} {a} {x[3]} var.", "ters-takas", [str(a)], [str(b)]))
        return out
    x = g.choice(S_VAR if sinav else VAR)
    q = _var_soru(o1, x, g)
    ilk = g.random() < 0.5  # o1 önce mi yazılır (iki ikizde aynı)
    out = []
    for deger in (True, False):
        s1, s2 = f"{_gen(o1)} {x[3]} {'var' if deger else 'yok'}.", f"{_gen(o2)} {x[3]} {'yok' if deger else 'var'}."
        bilgi = f"{s1} {s2}" if ilk else f"{s2} {s1}"
        art, eksi = _izler("var", x, deger, o1)
        out.append(_row(bilgi, q, _var_cevap(o1, x, deger, g), "ters-takas", (), eksi, art))
    return out


# ------------------------------------------------------------------ tarayıcı: elde yoksa kendisi bakar

HECE = ["zar", "kan", "lor", "mev", "tir", "dal", "ven", "sol", "bor", "nel", "kar", "pin", "rus", "tem", "gol", "fir", "hal", "mir"]
KONU = [("{a} festivali hangi şehirde yapılıyor?", "{a} festivali {v} şehrinde yapılıyor.", "sehir"),
        ("{a} romanını kim yazdı?", "{a} romanını {v} yazdı.", "ad"),
        ("{a} oyunu hangi yıl çıktı?", "{a} oyunu {v} yılında çıktı.", "yil"),
        ("{a} köprüsü kaç metre?", "{a} köprüsü {v} metre.", "sayi"),
        ("{a} filminin yönetmeni kim?", "{a} filminin yönetmeni {v}.", "ad"),
        ("{a} telefonunun ekranı kaç inç?", "{a} telefonunun ekranı {v} inç.", "inc"),
        ("{a} müzesi hangi şehirde?", "{a} müzesi {v} şehrinde.", "sehir"),
        ("{a} şirketini kim kurdu?", "{a} şirketini {v} kurdu.", "ad")]
S_KONU = [("{a} tüneli hangi yıl açıldı?", "{a} tüneli {v} yılında açıldı.", "yil"),
          ("{a} dergisini kim çıkarıyor?", "{a} dergisini {v} çıkarıyor.", "ad")]
SEHIR = ["İzmir", "Konya", "Trabzon", "Mersin", "Eskişehir", "Bursa", "Sivas", "Antalya", "Kayseri", "Edirne"]
SOY = ["Akın", "Demirel", "Ersoy", "Kılıç", "Tuna", "Yalçın", "Özen", "Sezer", "Uslu", "Bilgin"]
BAK = ["Bunu bilmiyorum, uydurmayayım; kendi tarayıcımdan bakıyorum.", "Elimde bunun bilgisi yok. Hemen tarayıcımdan bakıyorum.",
       "Emin olmadığım bir şeyi söylemem; internetten bakıyorum.", "Bunu bilmiyorum ama bulabilirim: tarayıcımda arıyorum."]
KAPALI = ["Şu an internet yok, bakamıyorum. Bağlanınca tekrar sor, hemen bakarım.",
          "Bunu bilmiyorum; internet kapalı olduğu için şu an tarayıcımdan da bakamıyorum."]


def _deger(tip: str, g: random.Random) -> str:
    return {"sehir": lambda: g.choice(SEHIR), "ad": lambda: f"{g.choice(ADLAR)} {g.choice(SOY)}", "yil": lambda: str(g.randint(1950, 2025)),
            "sayi": lambda: str(g.randint(80, 2400)), "inc": lambda: f"{g.randint(5, 7)},{g.randint(1, 9)}"}[tip]()


def arac_cift(g: random.Random, sinav: bool = False) -> list[dict | None]:
    """Aynı soru: Bilgi'de cevap varsa oku (aramaz), yoksa (Bilgi'siz ya da ilgisiz Bilgi) kendi tarayıcısından bakar"""
    qf, bf, tip = g.choice(S_KONU if sinav else KONU)
    ad = "".join(g.sample(HECE, g.choice([2, 2, 3]))).capitalize()
    v = _deger(tip, g)
    q = qf.format(a=ad)
    olgu = bf.format(a=ad, v=v)
    oku = _row(_birlestir(g, olgu, _dolgu(g, None, "", None)), q, olgu, "arac-bak", [v], ["İş:"])
    ilgisiz = None if g.random() < 0.5 else _birlestir(g, _var_bilgi(None, g.choice(VAR[1:]), g.random() < 0.5, g), [])  # "tarayıcı yok" ile çelişmesin
    is_ = satir("web.search", {"query": q.rstrip("?")})
    bak = _row(ilgisiz, q, f"{g.choice(BAK)}\n{is_}", "arac-bak", ["web.search"])
    return [oku, bak]


def kapali_cift(g: random.Random, sinav: bool = False) -> list[dict | None]:
    qf, _, _ = g.choice(S_KONU if sinav else KONU)
    q = qf.format(a="".join(g.sample(HECE, g.choice([2, 2, 3]))).capitalize())
    is_ = satir("web.search", {"query": q.rstrip("?")})
    ac = g.choice(["Orion: internet bağlantısı açık.", "Orion şu an internete girebiliyor."])
    kp = g.choice(["Orion: internet bağlantısı kapalı.", "Orion şu an internete giremiyor."])
    return [_row(ac, q, f"{g.choice(BAK)}\n{is_}", "arac-kapali", ["web.search"]),
            _row(kp, q, g.choice(KAPALI), "arac-kapali", ["bakamıyorum"], ["web.search"])]


URETEN = {"ters-var": lambda g, s: ikili_cift(g, "var", s), "ters-izin": lambda g, s: ikili_cift(g, "izin", s),
          "ters-yapar": lambda g, s: ikili_cift(g, "yapar", s), "ters-sayi": sayi_cift, "ters-ad": ad_cift,
          "ters-yazmiyor": yazmiyor_cift, "arac-bak": arac_cift, "arac-kapali": kapali_cift, "ters-takas": takas_cift}
SINAV_EK = ("ters-takas",)  # 2026-12-28: sınavın eski 95 ikizi aynı kalsın diye bu türler ayrı akışla sona eklenir


def ters_rows(d: dict, n: int = N_CIFT) -> list[dict]:
    """İlçenin tohumundan (ortak akış tüketilmez) her türden n ikiz; ikizin bir eşi süzgece takılırsa ikisi de girmez"""
    g = random.Random(f"{d.get('seed', 0)}-ters")
    out = []
    for fn in URETEN.values():
        for _ in range(n):
            c = fn(g, False)
            if all(c):
                out += c
    return out


def okuma_sinavi(cift: int = 95, seed: int = 7, ek: int = 0) -> list[dict]:
    """Sınav: yalnız sınavda geçen özne/özelliklerle ikizler; "cift" numarası aynı olan iki soru birlikte puanlanır.
    ek: SINAV_EK türlerinden ayrıca bu kadar ikiz (ayrı rastgele akış; önceki oturumların maddeleri değişmez)"""
    g = random.Random(f"okuma-sinavi-{seed}")
    from .kurgu_madde import URETEN as MADDE
    from .kurgu_sayfa import URETEN as SAYFA
    ureten = {k: v for k, v in (URETEN | SAYFA | MADDE).items() if k not in SINAV_EK}
    out, gorulen, i, turlar = [], set(), 0, list(ureten)
    g_ek = random.Random(f"okuma-sinavi-ek-{seed}")
    while i < cift + ek:
        if i >= cift:
            kind, g, ureten = SINAV_EK[i % len(SINAV_EK)], g_ek, URETEN
        else:
            kind = turlar[i % len(turlar)]
        c = ureten[kind](g, True)
        key = {(r["turns"][0][0], r.get("bilgi")) for r in c if r}
        if not all(c) or len(key) < 2 or key & gorulen:
            continue
        gorulen |= key
        for r in c:
            (q, a), = r["turns"]
            out.append({"alan": "okuma", "tur": kind, "bilgi": r.get("bilgi"), "gecmis": [], "soru": q, "altin": a,
                        "beklenen": r.get("isaret", []), "biri": r.get("biri", []), "yasak": r.get("yasakli", []), "ajan": "sophia", "bakis": "capa", "cift": i})
        i += 1
    return out


def okuma_karnesi(items: list[dict], answers: list[str]) -> dict:
    """Çift puanı: ikisi de tam doğruysa 1. "tek": soru başına oran (ezberle bile ~0,5 çıkabilir; asıl ölçü "cift")"""
    from .sinav_salonu import score
    by: dict[int, list[tuple[str, float]]] = {}
    for it, a in zip(items, answers):
        by.setdefault(it["cift"], []).append((it["tur"], score(it, a)))
    tam = {k: v for k, v in by.items() if len(v) >= 2}  # okuma ikizi 2, akıl grubu 2-3 soru (kurgu_akil.py)
    tur: dict[str, list[bool]] = {}
    for v in tam.values():
        tur.setdefault(v[0][0], []).append(all(s == 1.0 for _, s in v))
    hepsi = [x for v in tur.values() for x in v]
    tek = [s == 1.0 for v in by.values() for _, s in v]
    return {"cift_n": len(hepsi), "cift": round(sum(hepsi) / len(hepsi), 3) if hepsi else None,
            "tek": round(sum(tek) / len(tek), 3) if tek else None,
            "tur": {k: {"n": len(v), "puan": round(sum(v) / len(v), 3)} for k, v in sorted(tur.items())}}
