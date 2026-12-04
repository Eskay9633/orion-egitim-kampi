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
        f"{work} dizisinin yeni bölümü ne zaman", f"bana izleyecek güzel bir film söyle",
        # komutu olmayan silme ve değiştirme (Orion yalnız ekler ve listeler)
        f"takvimden {ev} etkinliğini sil", f"{ev} etkinliğini takvimden kaldır", f"alışveriş listemden {item} çıkar",
        f"listemdeki her şeyi temizle", f"{ev} saatini değiştir",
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
    if rng.random() < 0.3:
        s = rng.choice(CONTEXT) + s
    if rng.random() < 0.25:
        q = any(w in s.split() for w in ("mı", "mi", "mu", "mü", "ne", "nasıl", "kaç", "nerede", "hangi", "neler", "hangisi"))
        s = s + rng.choice(["?", "?", " ya"] if q else ["", " lütfen", " bakalım", " ya"])
    if rng.random() < 0.2:
        s = roughen(rng, s, args or {})
    if fold_ok and rng.random() < 0.12:
        s = s.translate(_ASCII)
    if rng.random() < 0.35:
        s = s[:1].upper() + s[1:]
    return s.strip()


def kapsam_example(rng: random.Random) -> tuple[str, str, dict]:
    """(komut, cümle, argümanlar). %70 kapsam dışı → ask; %30 Orion'un kendi işinin gündelik söyleyişi."""
    if rng.random() < 0.7:
        tr = uslup(rng, rng.choice(_ask_templates(rng)))
        return "ask", tr, {"question": tr}
    if rng.random() < 0.5:
        if rng.random() < 0.25:
            n = rng.choice(NAMES)
            tr = rng.choice(MAIL_FROM).replace("{N}", _abl(n))
            return "mail.check", uslup(rng, tr, {"query": n}, fold_ok=False), {"query": n}
        return "mail.check", uslup(rng, rng.choice(MAIL_PHRASES)), {}
    return "reminder.list", uslup(rng, rng.choice(ALARM_PHRASES)), {}
