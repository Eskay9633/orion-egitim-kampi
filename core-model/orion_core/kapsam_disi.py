"""Kapsam dışı istekler ve gündelik komut söyleyişleri (2026-12-04, sahibin "küçültülmüş plan" kararı).

Saf Orion denemesinin hata analizi (docs/RAPOR.md): gerçek cümlelerdeki yanlış işlerin %96'sı Orion'un komutu OLMAYAN
isteklerdi (ışık, kombi, müzik, hava, taksi, restoran...). Dış verili modelde bu ayrımı akışın %15'i olan MASSIVE
"komutsuz" cümleleri öğretiyordu; saf modelde o pay yoktu. Burada aynı ayrımı KENDİ cümlelerimizle öğretiriz.

Sahibin kararı: Orion bu işleri YAPMAYI öğrenmez, yeni komut ya da alan eklenmez. Öğrendiği tek şey "bu benim işim
değil, sohbete bırakırım" ayrımıdır (cmd = ask; cevabı sohbet beyni verir). Küçük payla girer (ORION_KAPSAM_FRAC).

Üç parça:
  1. kapsam dışı istek → ask (ev cihazı, müzik, hava, ulaşım, restoran, genel bilgi, tarih-saat, sosyal medya, tarif,
     film/kitap, takvimden/listeden silme, şakalaşma). Cümleler kod kalıbıyla kurulur; sınav cümleleri kopyalanmaz,
     datagen'deki çitler (elle yazılmış kümeler + MASSIVE/xSID) benzerini dışlar.
  2. gündelik söyleyiş: Orion'un kendi işleri (mail.check, reminder.list) günlük konuşma biçimleriyle.
  3. üslup: küçük harf, noktalamasız, Türkçe harfsiz yazım, bağlam cümlesiyle uzatma, yazım hatası.
"""
from __future__ import annotations

import random

from .komut_v2 import roughen

ROOMS = ["salonun", "mutfağın", "yatak odasının", "banyonun", "koridorun", "çocuk odasının", "balkonun"]
DEVICES_ON = ["televizyonu", "klimayı", "kombiyi", "çamaşır makinesini", "bulaşık makinesini", "robot süpürgeyi",
              "kahve makinesini", "hoparlörü", "ısıtıcıyı", "aspiratörü"]
SONGS = ["Gesi Bağları", "Sarı Gelin", "Kara Toprak", "Yağmur", "Bir Teselli Ver", "Üsküdar'a Gider İken", "Çanakkale Türküsü"]
GENRES = ["türkü", "caz", "klasik müzik", "rock", "pop", "arabesk", "lo-fi"]
CITIES = ["Eskişehir", "Trabzon", "Kars", "Edirne", "Rize", "Muğla", "Sinop", "Van", "Bursa", "Konya"]
COUNTRIES = ["Japonya", "Kanada", "Mısır", "Norveç", "Arjantin", "Endonezya", "Kenya", "Portekiz"]
FOODS = ["mercimek çorbası", "karnıyarık", "mantı", "sütlaç", "menemen", "zeytinyağlı fasulye", "pişi", "kısır"]
VENUES = ["Köşe Kahve", "Liman Balıkçısı", "Asmalı Ev", "Yıldız Pide", "Bahçe Lokanta", "Çınaraltı"]
WORKS = ["Sessiz Orman", "Taş Köprü", "Uzak Ada", "Kırmızı Balon", "Gece Bekçisi", "Eski Liman"]
EVENTS = ["diş randevusu", "veli toplantısı", "doğum günü yemeği", "spor dersi", "ekip toplantısı", "kuaför randevusu"]
ITEMS = ["süt", "yumurta", "domates", "ekmek", "deterjan", "pirinç", "elma"]
PLATFORMS = ["Instagram'da", "Twitter'da", "Facebook'ta", "YouTube'da", "TikTok'ta"]


def _f(rng: random.Random, xs: list[str]) -> str:
    return rng.choice(xs)


def _ask_templates(rng: random.Random) -> list[str]:
    """Her çağrıda yuvaları doldurulmuş aday cümleler (alan başına birkaç kalıp)."""
    room, dev, song, gen = _f(rng, ROOMS), _f(rng, DEVICES_ON), _f(rng, SONGS), _f(rng, GENRES)
    city, ctry, food, ven = _f(rng, CITIES), _f(rng, COUNTRIES), _f(rng, FOODS), _f(rng, VENUES)
    work, ev, item, plat = _f(rng, WORKS), _f(rng, EVENTS), _f(rng, ITEMS), _f(rng, PLATFORMS)
    deg, n = rng.choice([19, 20, 21, 22, 23, 24, 26]), rng.choice([2, 3, 4, 5, 6, 8])
    nm = _f(rng, NAMES)
    return [
        # ev cihazları (Orion'un ev komutu yok)
        f"{room} ışığını aç", f"{room} ışıklarını kapat", f"{room} lambasını biraz kıs", f"{room} ışığını maviye çevir",
        f"{dev} çalıştır", f"{dev} kapat", f"kombiyi {deg} dereceye ayarla", f"evi biraz ısıt", f"perdeleri kapat",
        f"kapıyı kilitledim mi bakar mısın", f"ışıkların hepsini söndür", f"{room} ısısını düşür",
        # müzik, ses, medya
        f"{song} çal", f"biraz {gen} aç", f"sesi biraz aç", f"sesi kıs", f"bu çalan şarkının adı ne", f"sonraki şarkıya geç",
        f"radyoda {gen} kanalı aç", f"kaldığım podcast'e devam et", f"şarkıyı baştan başlat", f"müziği durdur",
        # hava
        f"{city} için yarın hava nasıl", f"bugün dışarısı soğuk mu", f"akşama yağmur yağar mı", f"şemsiye alayım mı",
        f"bu hafta sonu {city} havası güneşli mi olacak", f"şu an kaç derece",
        # ulaşım
        f"bana bir taksi çağır", f"{city} merkezine nasıl giderim", f"yollar şu an trafik mi", f"en yakın benzinlik nerede",
        f"{city} otobüsü kaçta kalkıyor", f"tren bileti ne kadar tutar",
        # restoran ve yemek yeri
        f"{ven} için akşama {n} kişilik yer ayırt", f"{ven} kaçta kapanıyor", f"{ven} eve servis yapıyor mu",
        f"yakında açık bir lokanta var mı",
        # genel bilgi
        f"{ctry} başkenti neresi", f"{ctry} kaç saat uzakta", f"dolar bugün kaç lira", f"euro kaç TL oldu",
        f"bir muz kaç kalori", f"ay dünyadan ne kadar uzak", f"en uzun nehir hangisi", f"{ctry} para birimi ne",
        # tarih ve saat
        f"bugün ayın kaçı", f"{ctry} saatiyle şu an saat kaç", f"bu yıl bayram hangi güne denk geliyor", f"yarın günlerden ne",
        # sosyal medya
        f"{plat} son paylaşımlarıma bak", f"{plat} bu fotoğrafı paylaş", f"{plat} kimler beni takip etmiş",
        f"{plat} ne konuşuluyor",
        # tarif
        f"{food} nasıl yapılır", f"{food} için ne malzeme lazım", f"fırını kaç dereceye ayarlamalıyım", f"{food} kaç kişilik olur",
        # film, dizi, kitap
        f"bu akşam sinemada ne var", f"{work} filminin seansları ne zaman", f"{work} kitabına beş yıldız ver",
        f"{work} dizisinin yeni bölümü ne zaman", f"bana izleyecek güzel bir film söyle", f"bu akşam için bir film öner", f"okuyacak bir kitap öner",
        f"akşam yemeği için ne pişirsem", f"hafta sonu ne yapsam öner",
        # komutu olmayan silme ve değiştirme (Orion yalnız ekler ve listeler)
        f"takvimden {ev} etkinliğini sil", f"{ev} etkinliğini takvimden kaldır", f"alışveriş listemden {item} çıkar",
        f"listemdeki her şeyi temizle", f"{ev} saatini değiştir",
        # karşıt çiftler (3. deneme hata tablosu): liste/hesap/takvim sözcükleri ama Orion'un işi değil
        f"{song} şarkısını çalma listeme ekle", f"{gen} listeme {song} ekle", f"çalma listemden {song} çıkar",
        f"saat kaç", f"şu an saat kaç oldu", f"bugün haftanın kaçıncı günü", f"ay sonuna kaç gün kaldı",
        f"{ven} için yarın akşam {n} kişilik masa ayırt", f"{ven} için bu akşam yer ayırtır mısın",
        # karşıt çiftler (2026-12-05, komut-surekli 2.–3. tur kök nedenleri): Orion'un nesnesi ama işi değil.
        # Hatırlatıcı/alarm iptal, erteleme, olumsuz istek (Orion yalnız kurar ve listeler)
        f"{ev} hatırlatıcısını iptal et", f"sabahki alarmımı sil", f"alarmı on dakika ertele", f"tekrar eden {ev} hatırlatmasını kapat",
        f"yarın sabah beni erken uyandırma", f"bu gece hiç alarm çalmasın", f"{ev} hatırlatmasını bir saat sonraya kaydır",
        # rehber (kişi ekleme/arama komutu yok)
        f"rehberime {nm} adında yeni kişi ekle", f"{nm} adlı kişinin numarasını kaydet", f"rehberde {nm} adlı kişinin telefonu neydi", f"rehberimi aç",
        # gün sözcüğü var ama takvim işi değil
        f"yarın {city} için uçuş var mı", f"bugün hangi eczane nöbetçi", f"bu akşam maç var mı", f"yarın mağazalar açık mı",
        # film/dizi adı + göster/izle (görsel inceleme değil)
        f"{work} filmini izlemek istiyorum", f"{work} dizisini aç", f"{work} programını göster",
        # sosyal medya okuma/yazma
        f"{plat} akışımı oku", f"{plat} herkese günaydın yaz",
        # şakalaşma ve gündelik sohbet
        f"bana bir fıkra anlat", f"canım çok sıkılıyor", f"sence bugün ne yapsam", f"en sevdiğin renk ne",
        f"bana moral ver", f"bugün nasılsın",
    ]


MAIL_PHRASES = ["postam var mı", "yeni e-posta geldi mi", "gelen kutuma bir bak", "e-postalarımı kontrol et",
                "bugün mail geldi mi", "son gelen e-postayı göster", "maillerime bak", "bana e-posta gelmiş mi",
                "e-posta kutumda yeni bir şey var mı", "son e-postalarım neler"]
MAIL_FROM = ["{N} e-posta gönderdi mi", "{N} mail geldi mi", "{N} gelen e-postaları göster", "{N} bir e-posta var mı"]
ALARM_PHRASES = ["alarmlarım ne zaman çalacak", "kurulu alarmlarımı göster", "hangi alarmları kurmuştum",
                 "alarm listemi aç", "hatırlatıcılarımda ne var", "bana neleri hatırlatacaksın", "kaç tane alarmım var",
                 "alarmlarımı bir göster", "kurduğum hatırlatmalar neler", "sıradaki alarmım hangisi"]
NAMES = ["Ayşe", "Mehmet", "Elif", "Kerem", "Zeynep", "Murat", "Selin", "Burak", "Deniz", "Oya"]

CONTEXT = ["bugün çok yoğunum, ", "işten yeni çıktım, ", "acaba ", "bi bakar mısın, ", "Orion, ", "pardon, ",
           "aklıma geldi, ", "sabah sabah ", "kusura bakma ama ", "hızlıca söyle, "]
_ASCII = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def _abl(name: str) -> str:
    """Ayrılma eki: Ayşe'den, Murat'tan."""
    v = next((c for c in reversed(name.lower()) if c in "aeıioöuü"), "e")
    e = "a" if v in "aıou" else "e"
    d = "t" if name[-1].lower() in "fstkçşhp" else "d"
    return f"{name}'{d}{e}n"


def uslup(rng: random.Random, s: str, args: dict | None = None, fold_ok: bool = True) -> str:
    """Gerçek cümlelerin dağınıklığı: bağlam, küçük harf, noktalama, Türkçe harfsiz yazım, yazım hatası."""
    q = any(w in s.split() for w in ("mı", "mi", "mu", "mü", "ne", "nasıl", "kaç", "nerede", "hangi", "neler", "hangisi"))
    if rng.random() < 0.3:
        s = rng.choice(CONTEXT if q else [c for c in CONTEXT if c != "acaba "]) + s
    if rng.random() < 0.25:
        s = s + rng.choice(["?", "?", " ya"] if q else ["", " lütfen", " bakalım", " ya"])
    if rng.random() < 0.2:
        s = roughen(rng, s, args or {})
    if fold_ok and rng.random() < 0.12:
        s = s.translate(_ASCII)
    if fold_ok and rng.random() < 0.35:  # argümanlı cümlede ilk sözcük argüman olabilir: kopyalanacak biçim bozulmasın
        s = s[:1].upper() + s[1:]
    return s.strip()


# Orion'un kendi işleri, gündelik söyleyiş (sahibin isteği: "film önerme, takvim, not alma, hesaplama işlerimi anlamalı").
# Film/kitap/tarif önerisi bir komut değil, sohbet beyninin cevabıdır (ask): Orion onları SOHBETTE yapar.
LISTS = [("alışveriş", "alışveriş listeme"), ("market", "market listeme"), ("yapılacaklar", "yapılacaklar listeme"),
         ("alışveriş", "alışveriş listesine"), ("masraf", "masraf listeme"), ("hediye", "hediye listeme")]
LIST_ITEMS = ["süt", "yumurta", "diş macunu", "deterjan", "iki kilo domates", "ekmek", "zeytin", "bulaşık süngeri",
              "faturayı öde", "anneme kart al", "pil", "çay"]
LIST_READ = ["listemi oku", "listemi göster", "listemde ne var", "listemi getir", "listemi kontrol et", "listesinde neler var"]
CAL_EVENTS = ["diş randevusu", "veli toplantısı", "doktor randevusu", "proje toplantısı", "kuaför randevusu", "spor dersi",
              "akşam yemeği", "banka görüşmesi"]
CAL_FRAMES = ["{D} {C} {E} takvime ekle", "{E} için {D} {C} takvime yaz", "takvimime {D} {C} {E} ekle",
              "{D} {C} {E} var, takvime koy", "{E} {D} {C}, ajandama ekle"]
_ONES = ["", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
_TENS_W = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]
CALC_OPS = [("artı", "+"), ("eksi", "-"), ("çarpı", "*"), ("kere", "*"), ("bölü", "/")]
CALC_END = ["kaç eder", "kaç yapar", "ne eder", "nedir", "kaç"]


def num_words(n: int) -> str:
    """1-999 → Türkçe sözle: 125 → "yüz yirmi beş"."""
    h, t, o = n // 100, n // 10 % 10, n % 10
    parts = ([] if h == 0 else (["yüz"] if h == 1 else [_ONES[h], "yüz"])) + ([_TENS_W[t]] if t else []) + ([_ONES[o]] if o else [])
    return " ".join(parts)


def gunluk_example(rng: random.Random) -> tuple[str, str, dict]:
    """Orion'un kendi işlerinin gündelik söyleyişi (komut ve argüman kesin)."""
    r = rng.random()
    if r < 0.2:
        if rng.random() < 0.25:
            n = rng.choice(NAMES)
            tr = rng.choice(MAIL_FROM).replace("{N}", _abl(n))
            return "mail.check", uslup(rng, tr, {"query": n}, fold_ok=False), {"query": n}
        return "mail.check", uslup(rng, rng.choice(MAIL_PHRASES)), {}
    if r < 0.38:
        return "reminder.list", uslup(rng, rng.choice(ALARM_PHRASES)), {}
    if r < 0.58:
        tag, lst = rng.choice(LISTS)
        x = rng.choice(LIST_ITEMS)
        tr = rng.choice([f"{lst} {x} ekle", f"{lst} {x} ekler misin", f"{lst} {x} koy"])
        args = {"text": x, "tags": [tag]}
        return "note.write", uslup(rng, tr, {"t": x, "g": tag}, fold_ok=False), args
    if r < 0.7:
        tag = rng.choice(["alışveriş", "market", "yapılacaklar", "masraf", "hediye"])
        rd = rng.choice(LIST_READ)
        tr = f"{tag} {rd}" if rd.startswith("listesinde") else f"{tag} {rd}"
        return "note.search", uslup(rng, tr, {"query": tag}, fold_ok=False), {"query": tag}
    if r < 0.85:
        w, sym = rng.choice(CALC_OPS)
        a = rng.randint(2, 999 if sym in "+-" else 99)
        b = rng.randint(2, 99 if sym in "+-" else 12)
        if sym == "/":
            a = b * rng.randint(2, 40)
        tr = f"{num_words(a)} {w} {num_words(b)} {rng.choice(CALC_END)}"
        return "calc.eval", uslup(rng, tr, {"q": tr}, fold_ok=False), {"expr": f"{a}{sym}{b}"}
    from .kasaba_komut import CLOCK, DAYS
    (dt, code), (ct, hm), ev = rng.choice(DAYS), rng.choice(CLOCK), rng.choice(CAL_EVENTS)
    tr = rng.choice(CAL_FRAMES).replace("{D}", dt).replace("{C}", ct).replace("{E}", ev)
    args = {"title": ev, "start": f"{code}@{hm}"}
    return "calendar.add", uslup(rng, tr, {"t": ev, "d": dt, "c": ct}, fold_ok=False), args


# Telefon günü (2026-12-04): ailenin yarısı simülasyonun telefon defterinden (kurgu_telefon.py) gelir; defter yoksa kalıplar
TELEFON_SHARE = 0.5


def kapsam_example(rng: random.Random) -> tuple[str, str, dict]:
    """(komut, cümle, argümanlar). Yarısı telefon defteri; kalanın %60'ı kapsam dışı → ask, %40'ı Orion'un kendi işi."""
    if rng.random() < TELEFON_SHARE:
        from .kurgu_telefon import telefon_example
        ex = telefon_example(rng)
        if ex:
            return ex
    if rng.random() < 0.6:
        tr = uslup(rng, rng.choice(_ask_templates(rng)))
        return "ask", tr, {"question": tr}
    return gunluk_example(rng)
