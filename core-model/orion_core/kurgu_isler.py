"""Telefon hayatı (2026-12-24; sahibin onayı: "simülasyonu dört gruba topla"). Aile "telefon".

Ölçüm (O9 beyni, tools/kiyas): günlük konuşmayla söylenen 90 işin 51'i doğru ajana gitti; sohbet beyninin eğitiminde iş
satırı yalnız %2,4 idi ve 52 komutun 19'unu görüyordu. Bu aile konuşmanın içinden işi seçmeyi öğretir:

  telefon-<ajan>-<komut>  iş var: cevap "İş: {...}" satırıyla başlar (kopru.py; telefonda daima onay kartı)
  telefon-degil-<konu>    aynı sözcükler geçer ama iş YOK ("dün kurduğum alarm çalmadı"): sohbetle cevap, İş satırı yok
  telefon-eksik           iş belli ama zorunlu bilgi yok: tek soru sorulur, bilgi uydurulmaz, İş satırı yok

Ezber olmasın: istek cümlesi, durum (açılış sözü), kişinin üslubu (yaş, acele, kibarlık, telefon yazımı) ve içerik ayrı ayrı
seçilir. SINAV AYRI: "S" listesindeki istek biçimleri, açılışlar ve içerikler eğitime hiç girmez (`isler_sinavi`).
Argümanlar komut şemasıyla doğrulanır; geçmeyen satır üretilmez. Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import json
import random
import re
from functools import lru_cache

from . import SHARED, datagen
from .dialogs import clean_pair
from .kopru import satir
from .protocol import ProtocolError, load_schema, validate_request

SOURCE, LICENSE = "kurgu-kasaba", "orion-kendi"
N_TUR = 7  # ilçe başına her türden satır
N_DEGIL = 4  # "iş değil" konusu başına N_TUR katı (2027-01-02)
EK_URI = datagen.ATTACHED

# ------------------------------------------------------------------ Türkçe ekler


def _ses(w: str) -> tuple[str, bool]:
    low = w.replace("I", "ı").replace("İ", "i").lower().replace("â", "a")
    son = next((c for c in reversed(low) if c in "aeıioöuü"), "e")
    return son, low[-1] in "aeıioöuü"


def ek(w: str, hal: str, ozel: bool = True) -> str:
    """Hâl eki, ünlü uyumuyla: i (belirtme), e (yönelme), de, den, in (ilgi); özel adda kesme işareti"""
    son, unlu = _ses(w)
    ince = w.lower().endswith(("kemal", "hilal", "iclal", "festival", "saat"))  # ince söylenir: Kemal'e, saate
    kalin = son in "aıou" and not ince
    dort = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}["e" if ince else son]
    sert = w[-1].lower() in "fstkçşhp"
    s = {"i": ("y" if unlu else "") + dort, "e": ("y" if unlu else "") + ("a" if kalin else "e"),
         "de": ("t" if sert else "d") + ("a" if kalin else "e"), "den": ("t" if sert else "d") + ("a" if kalin else "e") + "n",
         "in": ("n" if unlu else "") + dort + "n"}[hal]
    return f"{w}{chr(39) if ozel else ''}{s}"


# ------------------------------------------------------------------ içerik (listenin son dörtte biri yalnız sınavda)

FIIL = ["ekmek almak", "faturayı ödemek", "çiçekleri sulamak", "annemi aramak", "ilacımı içmek", "çamaşırı asmak", "kediye mama vermek",
        "arabayı servise götürmek", "çocuğu okuldan almak", "kira parasını yatırmak", "toplantı notlarını göndermek", "fırını kapatmak",
        "kargoyu teslim almak", "ödevi bitirmek", "dişçiyi aramak", "çöpü çıkarmak", "kitabı geri vermek", "lastikleri değiştirmek",
        "pasaport randevusuna bakmak", "köpeği gezdirmek", "su siparişi vermek", "aidatı yatırmak", "babaanneme uğramak", "sınava çalışmak",
        "valizi hazırlamak", "ütüyü yapmak", "tamirciye haber vermek", "bisikleti yağlamak", "tohumları ekmek", "gözlüğü almak",
        "balkonu yıkamak", "yedek anahtarı bırakmak", "aşı kartını bulmak", "terziye gitmek", "sayacı okumak", "ablamı kutlamak"]
OLAY = ["diş randevusu", "veli toplantısı", "ekip toplantısı", "göz muayenesi", "kuaför randevusu", "doğum günü yemeği", "halı saha maçı",
        "iş görüşmesi", "araç muayenesi", "piyano dersi", "nikâh", "kan tahlili", "apartman toplantısı", "yüzme kursu", "tapu randevusu", "aile yemeği"]
NOT = ["bodrumdaki dolabın anahtarı mavi kutuda", "tesisatçı salı günü geliyor", "duvar boyasının rengi kırık beyaz", "kapıcıya 300 lira borcum var",
       "su saatini ayın onunda okuyorlar", "misafir odasının ampulü 9 watt", "köfteye bir dilim bayat ekmek koymak lazım", "park yeri 47 numara",
       "yazlığın vanası sağdaki kapağın altında", "Selim'in ayakkabı numarası 38", "kargo komşuya bırakıldı", "arabanın yağı kasımda değişti",
       "perde ölçüsü 180'e 240", "halanın yeni evi üçüncü katta", "bahçe hortumu kısa geliyor", "kombi basıncı 1,5 olmalı"]
ANAHTAR = ["perde ölçüsü", "park yeri", "boya rengi", "misafir listesi", "köfte tarifi", "tesisatçının günü", "kargo takip numarası", "ayakkabı numarası",
           "hediye fikirleri", "tatil planı", "ilaç saatleri", "kombi basıncı"]
KONU = ["güneş paneli", "ev yapımı yoğurt", "elektrikli bisiklet", "bebek uyku düzeni", "yağmur suyu toplama", "ikinci el araba alımı", "zeytin budama",
        "uyku ve ekran ilişkisi", "kedi kısırlaştırma", "çocuklara kodlama öğretme", "evde ekşi maya", "arıcılığa başlama", "sırt ağrısına iyi gelen hareketler",
        "topraksız tarım", "ahşap mobilya bakımı", "yurt dışında dil okulu"]
ADLAR = ["Ayşe", "Mehmet", "Elif", "Zeynep", "Murat", "Selin", "Kemal", "Derya", "Hakan", "Sevgi", "Onur", "Gülay", "Tarık", "Nuran", "Cem", "Pelin", "Ufuk", "Meltem"]
SOZ = ["yarım saat gecikeceğim", "akşam yemeğe geliyoruz", "toplantı yarına kaldı", "paketi aldım, çok teşekkür ederim", "bu hafta gelemeyeceğim", "anahtarı komşuya bıraktım",
       "yolda trafik var", "teklifi kabul ediyorum", "doktordan çıktım, her şey iyi", "pazar günü müsaitim", "parayı yarın yatıracağım", "çocuğu ben alırım"]
CEVIRI = ["Yarın orada olurum", "Bu bavul bana ait değil", "Fiyatı biraz indirir misiniz", "Fıstığa alerjim var", "En yakın eczane nerede", "Odamız ne zaman hazır olur",
          "Uçağımı kaçırdım", "Hesabı alabilir miyiz", "Kızım ateşlendi", "Bu otobüs merkeze gider mi", "Pencere kenarı olsun lütfen", "Şarj aletimi unuttum"]
DIL = [("İngilizce", "en"), ("Almanca", "de"), ("Fransızca", "fr"), ("İspanyolca", "es"), ("Rusça", "ru"), ("Arapça", "ar"), ("İtalyanca", "it")]
RESIM = ["sisli bir köy sabahı", "bisiklete binen bir tilki", "eski bir deniz kasabası", "uzayda çay içen astronot", "sonbaharda taş köprü", "kitap okuyan baykuş",
         "karpuz dilimi şeklinde bir tekne", "yağmurda sarı şemsiyeli çocuk", "çöldeki yalnız ağaç", "bulutların üstünde bir ev", "balkonda uyuyan kedi", "ışıklı lunapark gecesi"]
COIN = ["bitcoin", "ethereum", "solana", "avalanche", "cardano", "dogecoin", "chainlink", "polkadot"]
REPO = ["ayse/bahce-defteri", "kemal/fatura-robotu", "okul/etut-programi", "deniz/hava-kutusu", "selin/tarif-sitesi", "kulup/puan-tablosu", "murat/stok-takip", "elif/masal-oyunu"]
SITE = ["https://cicekdunyam.com", "https://ustaeller.com.tr", "https://koyyumurtasi.net", "https://minikterzi.com", "https://dagevikamp.com", "https://sesstudyom.net"]
SAYFA = ["https://yerelhaber.net/su-kesintisi", "https://bahcerehberi.org/gul-budama", "https://okulbulteni.com/gezi", "https://saglikkosesi.net/uyku", "https://kampnotlari.com/cadir",
         "https://mutfakdefteri.net/tarhana"]
UYG = [("Spotify", "Spotify"), ("YouTube", "YouTube"), ("WhatsApp", "WhatsApp"), ("Instagram", "Instagram"), ("Haritalar", "Haritalar"), ("Telegram", "Telegram")]
POSTA = ["nuran.kaya@ornek.com", "muhasebe@firma.com.tr", "servis@beyazesya.net", "okul@ornekkoleji.k12.tr", "hakan.demir@ornek.com", "bilgi@otelimiz.com"]
BASLIK = ["Fatura sorusu", "Randevu değişikliği", "Teklif hakkında", "Gezi izin formu", "Teşekkür", "Servis kaydı"]
BECERI = ["sabah hazırlığı", "akşam kapanışı", "pazar listesi", "haftalık temizlik", "sınav haftası", "yolculuk öncesi"]
HEDEF = ["faturaları tarihine göre ayırmayı", "her cuma haftanın özetini çıkarmayı", "alışveriş listesini reyonlara bölmeyi", "toplantı notundan görev çıkarmayı",
         "yemek tarifini iki kişiliğe küçültmeyi", "okul duyurularını sıraya dizmeyi", "aylık harcamaları gruplamayı", "gezi planını güne bölmeyi"]
ROL = ["bitki bakımından anlayan bir yardımcı", "vergi işlerini bilen bir uzman", "çocuk etkinlikleri bulan bir yardımcı", "yemek planı yapan bir aşçı",
       "ev tadilatından anlayan bir usta", "gezi rotası çizen bir rehber", "sınav programı yapan bir koç", "eski eşya onarımını bilen bir usta"]
HAFIZA = ["çayı açık içerim", "sabahları bana mesaj gelmesin", "et yemiyorum", "kahveyi sütsüz severim", "kısa cevapları severim", "yükseklik korkum var",
          "hafta sonu iş konuşmak istemem", "tansiyon ilacı kullanıyorum", "ekşi elma severim", "geceleri on birden sonra uyurum"]
KOD = ["iki tarih arasındaki gün sayısını bulan", "bir metindeki kelimeleri sayan", "sıcaklığı Fahrenhayta çeviren", "listeyi büyükten küçüğe sıralayan",
       "rastgele parola üreten", "bir sayının asal olup olmadığına bakan", "notların ortalamasını alan", "tekrar eden satırları silen"]
REPO_IS = ["ana sayfadaki yazım hatasını düzelt", "kurulum adımlarını güncelle", "giriş ekranındaki hatayı gider", "eski sürüm numarasını değiştir", "açıklama dosyasına örnek ekle",
           "bozuk bağlantıyı onar"]
KONTROL = ["Fuar 14 Nisan salı günü başlıyor, 12 Nisan'da bitiyor", "Toplam 3 kalem: 40, 55 ve 60; toplamı 165", "Tren 09.10'da kalkıp 08.50'de varıyor",
           "Sınıfta 28 öğrenci var: 15 kız, 14 erkek", "Paket 2 kilo, yani 200 gram", "Kira yılda 12 ay, ayda 9.000; yıllık 98.000"]
REKLAM = ["Bu fırsat bir daha gelmez, hemen al", "Taze yumurta her sabah kapınızda", "Üç günde on kilo verdiren çay", "El dokuması kilimlerde sezon sonu", "Evinize gelen piyano öğretmeni",
          "Herkesin konuştuğu terlik burada"]
RENK = [("lacivert", "#1B2A49"), ("krem", "#FFF6E0"), ("koyu yeşil", "#14532D"), ("açık gri", "#E5E7EB"), ("bordo", "#7F1D1D"), ("beyaz", "#FFFFFF"), ("turuncu", "#F97316"), ("siyah", "#000000")]
HABER = ["ekonomi", "bilim", "teknoloji", "sinema", "basketbol", "uzay", "galatasaray", "müzik"]
URUN = [("2 paket makarna 28 lira", "2 paket makarna 28 lira"), ("3 kilo portakal 45 lira", "3 kilo portakal 45 lira"), ("1 şişe zeytinyağı 320 lira", "1 şişe zeytinyağı 320 lira"),
        ("4 kutu süt 36 lira", "4 kutu süt 36 lira"), ("2 düzine yumurta 95 lira", "2 düzine yumurta 95 lira"), ("5 defter 40 lira", "5 defter 40 lira")]
SORGU = ["bisiklet lastiği değişimi", "ehliyet yenileme evrakları", "kedi tüyü dökülmesi", "müze giriş saatleri", "kestane pişirme", "pasaport ücreti", "kombi hata kodu", "tren biletinde iade"]
ETIKET = ["çay", "makarna", "mola", "ütü", "kek", "ders", "meditasyon", "saç maskesi"]
KART = [("su içme", "metric"), ("haftalık yürüyüş", "chart"), ("alışveriş", "list"), ("günün notu", "note"), ("kitap okuma", "metric"), ("ev harcaması", "chart")]
# Chloe › Ucuzcum ihtiyaç cümlesi (2027-01-01): yalnız isteğin biçimi; fiyat ya da ürün bilgisi cevaba girmez
ALIS = ["2.000 TL altında kulaklık, gürültü engelleme", "airfryer, en az 4 litre", "kablosuz süpürge, torbasız", "20000 mAh powerbank",
        "1.500 TL altında su ısıtıcı", "27 inç monitör, 144 Hz", "mekanik klavye, kablosuz", "5.000 TL altında tablet, 128 GB",
        "buharlı ütü", "akıllı saat, GPS", "blender, 1000 W", "saç kurutma makinesi, iyonik"]
IHTIYAC = ["uzun metin özeti", "kod yazma", "resim tanıma", "Türkçe düzeltme", "tablo okuma", "ses yazma"]


# Kurulu kayda verilen yeni zaman: (söyleniş, makine değeri, hangi kısmı değişir)
YENI = [("yarına", "d+1@09:00", "day"), ("cumaya", "fri@09:00", "day"), ("pazartesiye", "mon@09:00", "day"), ("öbür güne", "d+2@09:00", "day"), ("çarşambaya", "wed@09:00", "day"),
        ("yarın 10'a", "d+1@10:00", "full"), ("cuma 14:00'e", "fri@14:00", "full"), ("saat 16:00'ya", "d+0@16:00", "time"), ("akşam 8'e", "d+0@20:00", "time"), ("saat 11'e", "d+0@11:00", "time"),
        ("perşembeye", "thu@09:00", "day"), ("yarın 15:30'a", "d+1@15:30", "full"), ("akşam 7'ye", "d+0@19:00", "time")]
KADAR = [("yarım saat", 30), ("15 dakika", 15), ("1 saat", 60), ("bir gün", 1440), ("10 dakika", 10), ("2 gün", 2880), ("2 saat", 120), ("20 dakika", 20)]
KURULU = ["ilaç", "spor", "çöp", "fatura", "ders", "su içme", "çiçek sulama", "yürüyüş", "kira", "servis", "aidat", "pazar alışverişi"]


# ------------------------------------------------------------------ geniş eğitim havuzları (2027-01-02, O13 karnesi)
# O13 öz sınavında telefon işlerinin çoğunda argüman sorudan kopyalanmıyordu: model eğitimde ~100 kez gördüğü değeri
# ("perde ölçüsü", "bebek uyku düzeni") yazıyordu. Neden: her serbest metin yuvasının eğitim havuzu 6-16 değerdi.
# Çözüm: eğitimde yuvaların çoğu kendi sözcüklerimizden birleşik üretilir (her değer nadir görülür, kopyalamak tek
# genellenebilir yol olur). Sınav havuzu (_bol'un son dörtte biri) aynen kalır ve üretilen değer onunla çakışamaz.
# Sözcükler bizim; dış kaynak yok.
_OWNER = ["ayse", "kemal", "elif", "deniz", "selin", "murat", "zeynep", "hakan", "derya", "onur", "gulay", "tarik", "nuran", "cem", "pelin", "ufuk",
          "meltem", "okul", "kulup", "koop", "muhtarlik", "atolye", "dernek", "ekip", "aile", "kasaba", "mahalle", "kutuphane"]
_REPO_A = ["bahce", "fatura", "etut", "hava", "tarif", "puan", "stok", "masal", "nobet", "kira", "aidat", "ders", "servis", "pazar", "hasat", "sut",
           "arı", "bal", "yol", "minibus", "ilac", "randevu", "sinav", "gezi", "harita", "foto", "muzik", "oyun", "kitap", "kumbara"]
_REPO_B = ["defteri", "robotu", "programi", "kutusu", "sitesi", "tablosu", "takip", "oyunu", "cizelgesi", "hesap", "listesi", "botu", "paneli",
           "arsivi", "sayaci", "haritasi", "rehberi", "kayit", "planlayici", "uygulamasi"]
_YER = ["mutfak", "balkon", "bodrum", "bahçe", "salon", "çatı", "garaj", "banyo", "yazlık", "depo", "koridor", "çocuk odası", "ahır", "kümes", "dükkân", "ofis"]
_ESYA = ["dolabı", "perdesi", "lambası", "kilidi", "musluğu", "prizi", "rafı", "halısı", "penceresi", "kapısı", "sobası", "saati", "aynası", "boyası", "zemini"]
_BILGI = ["ölçüsü", "rengi", "anahtarı", "faturası", "garantisi", "tamir günü", "fiyatı", "numarası", "ustası", "siparişi"]
_KONU_A = ["balkonda", "evde", "kışın", "köyde", "okulda", "bahçede", "yazın", "apartmanda", "çocuklarla", "az bütçeyle", "yaşlılar için", "sabahları"]
_KONU_B = ["domates yetiştirme", "kompost yapma", "enerji tasarrufu", "su biriktirme", "kitap kulübü kurma", "tavuk besleme", "turşu kurma", "bisiklet bakımı",
           "yürüyüş rotası", "ekmek mayalama", "arı kovanı bakımı", "fide çoğaltma", "ev içi egzersiz", "kışlık odun saklama", "salça yapma", "çilek yetiştirme",
           "kedi bakımı", "uyku düzeni", "kurutulmuş meyve", "yün örme"]
_SOZ_ZAMAN = ["yarın sabah", "akşama doğru", "cumartesi", "hafta sonu", "öğleden sonra", "bu akşam", "pazartesi", "biraz sonra", "yarın öğlen", "salı günü"]
_SOZ_EYLEM = ["seni arayacağım", "pazara gidiyorum", "ilaçlarını getiririm", "toplantıya geç kalacağım", "anahtarı bırakırım", "bahçeyi sularım", "kargoyu alırım",
              "çocukları ben alırım", "sana uğrayacağım", "faturayı yatırırım", "dükkânı açmayacağım", "minibüsle geliyorum", "tarladayım, dönünce yazarım",
              "yemeği ben yaparım", "kitabını getiririm", "ustayı çağırdım", "hesabı sonra konuşuruz", "erken çıkacağım"]
_TAT = ["çayı", "kahveyi", "çorbayı", "yemeği", "salatayı", "ayranı", "tatlıyı", "ekmeği", "peyniri", "zeytini", "pilavı", "meyve suyunu"]
_TERCIH = ["şekersiz severim", "acısız severim", "az tuzlu isterim", "sıcak içerim", "soğuk severim", "hiç sevmem", "bol limonlu severim", "az pişmiş istemem"]
_HUY = ["akşam sekizden sonra aranmak istemem", "pazar günleri dinlenirim", "uzun mesaj okumam", "sabah erken kalkarım", "kalabalıktan hoşlanmam",
        "cuma akşamları bahçedeyim", "gece vardiyasında çalışıyorum", "merdiven çıkmakta zorlanıyorum", "gözlüksüz okuyamam", "toz alerjim var"]
_SOYAD = ["kaya", "demir", "yildiz", "aydin", "ozturk", "celik", "sahin", "arslan", "dogan", "kurt", "koc", "bulut", "tekin", "aksoy", "polat"]
_ALAN = ["ornek.com", "posta.net", "kooperatif.org", "ciftlik.com.tr", "okulumuz.k12.tr", "dukkan.com", "atolye.net", "dernek.org.tr"]
_SORGU_A = ["tohum", "kombi", "bisiklet", "buzdolabı", "traktör", "çamaşır makinesi", "telefon", "minibüs", "kümes", "sulama borusu", "arı kovanı", "soba"]
_SORGU_B = ["arıza kodu", "bakım zamanı", "fiyatları", "yedek parçası", "kullanım kılavuzu", "temizliği", "garanti şartı", "kurulumu"]
_NOT_SON = ["mavi kutuda", "üst rafta", "salı günü geliyor", "ayın onunda ödenecek", "komşuda duruyor", "kırmızı defterde yazılı", "arabanın torpidosunda",
            "perşembeye kadar lazım", "tamirciye verildi", "kapının arkasında asılı", "çekmecenin en altında", "cumartesi teslim edilecek"]


def _uret(ad: str, g: random.Random) -> str | None:
    """Eğitimde serbest metin yuvası için birleşik değer (sınav havuzuna değmez)"""
    c = g.choice
    if ad == "repo":
        return f"{c(_OWNER)}/{c(_REPO_A)}-{c(_REPO_B)}"
    if ad == "anahtar":
        e = c(_ESYA)  # "kapısı" → "kapısının" (iyelikten sonra ilgi eki: n + son ünlü + n)
        return c([f"{c(_YER)} {e}", f"{c(_YER)} {e}n{e[-1]}n {c(_BILGI)}"])
    if ad == "konu":
        return f"{c(_KONU_A)} {c(_KONU_B)}"
    if ad == "soz":
        return f"{c(_SOZ_ZAMAN)} {c(_SOZ_EYLEM)}"
    if ad == "hafiza":
        return c([f"{c(_TAT)} {c(_TERCIH)}", c(_HUY)])
    if ad == "not":
        return f"{c(_YER)} {c(_ESYA)} {c(_NOT_SON)}"
    if ad == "posta":
        return f"{c(_OWNER)}.{c(_SOYAD)}@{c(_ALAN)}"
    if ad == "sorgu":
        return f"{c(_SORGU_A)} {c(_SORGU_B)}"
    return None


_URET_PAY = 0.75  # eğitimde yuvanın bu payı birleşik üretilir; kalanı eski havuzdan


def _bol(xs: list, sinav: bool) -> list:
    k = max(1, len(xs) // 4)
    return xs[-k:] if sinav else xs[:-k]


_OKUNUS = {"Spotify": ("ı", "a"), "YouTube": ("u", "a")}


class _Slot:
    """Bir satırın içeriği: aynı ad aynı satırda aynı değeri verir"""

    def __init__(self, g: random.Random, sinav: bool):
        self.g, self.sinav, self.v = g, sinav, {}

    def _sec(self, ad: str, xs: list):
        if ad not in self.v:
            x = None
            if not self.sinav and self.g.random() < _URET_PAY:
                x = _uret(ad, self.g)
                if x is not None and x in _bol(xs, True):  # sınav değeri eğitimde görülmez
                    x = None
            self.v[ad] = x if x is not None else self.g.choice(_bol(xs, self.sinav))
        return self.v[ad]

    def _num(self, ad: str, xs: list):
        return self.v.setdefault(ad, self.g.choice(xs))

    def yazi(self, ad: str) -> str:
        """Şablondaki {ad} → cümledeki söyleniş"""
        s = self._sec
        taban, _, hal = ad.partition("_")
        if taban == "v":
            v = s("v", FIIL)
            kok, son = v[:-3], v[-2]  # "ekmek al", a/e
            return {"": kok, "mek": v, "meyi": f"{kok}m{son}y{'ı' if son == 'a' else 'i'}", "mem": f"{kok}m{son}m", "meliyim": f"{kok}m{son}l{'ıyım' if son == 'a' else 'iyim'}"}[hal]
        if taban == "t":
            return self.zaman()[0]
        if taban == "ay":  # aylık tekrar (2026-12-25): "15'inde akşam 8'de"; 31 = ayın son günü
            return self.aylik()[0]
        if taban == "g":
            return self._num("g", [("bugün", "d+0"), ("yarın", "d+1"), ("öbür gün", "d+2")])[0]
        if taban == "ad":
            return ek(s("ad", ADLAR), hal) if hal else s("ad", ADLAR)
        if taban == "coin":
            return ek(s("coin", COIN), hal) if hal else s("coin", COIN)
        if taban == "uyg":
            u = s("uyg", UYG)[0]
            if hal in ("i", "e") and u in _OKUNUS:  # yazılışa göre değil okunuşa göre
                return f"{u}'{_OKUNUS[u][hal == 'e']}"
            return ek(u, hal) if hal else u
        if taban == "dil":
            d = s("dil", DIL)[0]
            return {"": d, "ye": ek(d, "e", False), "si": d + "sı"}[hal]
        if taban in ("renk", "renk2"):
            return self._renk()[0 if taban == "renk" else 1][0]
        if taban == "urun":
            return self._urun()[0 if not hal else 1]
        if taban == "kart":
            return s("kart", KART)[0]
        if taban == "yeni":
            return s("yeni", YENI)[0]
        if taban == "kadar":
            return s("kadar", KADAR)[0]
        if taban in _LISTE:
            x = s(taban, _LISTE[taban])
            if taban == "olay" and hal in ("i", "e", "den") and " " in x:  # tamlama: "toplantısını", "maçına"
                return x + "n" + ek(x, {"i": "i", "e": "e", "den": "den"}[hal], False)[len(x):].lstrip("y")
            return ek(x, hal, False) if hal else x
        if taban in _SAYI:
            x = self._num(taban, _SAYI[taban])
            return f"{x:,}".replace(",", ".") if taban == "fiyat" else str(x)
        raise KeyError(ad)

    def zaman(self) -> tuple[str, str]:
        if "t" not in self.v:
            t = datagen.random_time(self.g, True, "test" if self.sinav else "train")
            self.v["t"] = (t.tr, t.when)
        return self.v["t"]

    def aylik(self) -> tuple[str, int, str]:
        """(söz, ayın günü, saat). Tarihi yürütücü günden bulur; derste "bugünden kaç gün sonra" hesabı istenmez."""
        if "ay" not in self.v:
            g = self.g
            d = g.choice(list(range(1, 29)) + [30, 31])
            ek_ = {1: "inde", 5: "inde", 8: "inde", 2: "sinde", 7: "sinde", 3: "ünde", 4: "ünde", 6: "sında", 9: "unda"}.get(d % 10) or ("sinde" if d == 20 else "unda")
            gun = "her ayın son günü" if d == 31 else "her ayın ilk günü" if d == 1 and g.random() < 0.5 else f"her ayın {d}'{ek_}"
            soz, saat = g.choice([("", "09:00"), ("", "09:00"), ("sabah 8'de", "08:00"), ("saat 10'da", "10:00"), ("öğlen 12'de", "12:00"), ("saat 14:30'da", "14:30"),
                                  ("akşam 7'de", "19:00"), ("akşam 9'da", "21:00")])
            self.v["ay"] = (f"{gun} {soz}".strip(), d, f"d+0@{saat}")
        return self.v["ay"]

    def _renk(self):
        if "renk" not in self.v:
            self.v["renk"] = self.g.sample(RENK, 2)
        return self.v["renk"]

    def _urun(self):
        if "urun" not in self.v:
            self.v["urun"] = self.g.sample([a for a, _ in URUN], 2)
        return self.v["urun"]

    def deger(self, ad: str):
        """Komut argümanındaki $ad → makine değeri"""
        if ad == "v":
            return self.yazi("v")
        if ad == "t":
            return self.zaman()[1]
        if ad in ("aygun", "ayan"):
            return self.aylik()[1 if ad == "aygun" else 2]
        if ad == "g":
            self.yazi("g")
            return self.v["g"][1]
        if ad == "dil":
            self.yazi("dil")
            return self.v["dil"][1]
        if ad == "uyg":
            self.yazi("uyg")
            return self.v["uyg"][1]
        if ad == "renkler":
            return [r[1] for r in self._renk()]
        if ad == "urunler":
            return ", ".join(self._urun())
        if ad == "hedefmek":  # "gruplamayı" → "gruplamak"
            return self.yazi("hedef")[:-2] + "k"
        if ad in ("yeni", "yenikisim"):
            self.yazi("yeni")
            return self.v["yeni"][1 if ad == "yeni" else 2]
        if ad == "kadar":
            self.yazi("kadar")
            return self.v["kadar"][1]
        if ad == "karttur":
            self.yazi("kart")
            return self.v["kart"][1]
        if ad in _SAYI:
            self.yazi(ad)
            return self.v[ad]
        return self.yazi(ad)


_LISTE = {"olay": OLAY, "not": NOT, "anahtar": ANAHTAR, "konu": KONU, "soz": SOZ, "ceviri": CEVIRI, "resim": RESIM, "repo": REPO, "site": SITE, "sayfa": SAYFA,
          "posta": POSTA, "baslik": BASLIK, "beceri": BECERI, "hedef": HEDEF, "rol": ROL, "hafiza": HAFIZA, "kod": KOD, "repois": REPO_IS, "kontrol": KONTROL,
          "reklam": REKLAM, "haber": HABER, "sorgu": SORGU, "etiket": ETIKET, "ihtiyac": IHTIYAC, "kurulu": KURULU, "alis": ALIS}
_SAYI = {"dk": [3, 4, 6, 7, 8, 9, 12, 14, 18, 22, 35, 40, 50], "a": list(range(13, 98, 7)), "b": list(range(3, 29, 4)), "saat": [7, 8, 9, 18, 19, 20, 21],
         "butce": [1500, 2000, 4000, 6000, 7500, 12000], "tik": [2, 3, 5, 6, 8], "fiyat": [90, 120, 250, 1800, 2400, 3500, 70000, 95000]}

# ------------------------------------------------------------------ işler: komut → (ajan, argümanlar, eğitim, sınav, onay sözü)
# "$x" argümanda içerik değeri. Eğitim ve sınav biçimleri kesişmez.
IS: dict[str, list[tuple]] = {}


def _is(cmd: str, ajan: str, args: dict, egitim: list[str], sinav: list[str], soz: list[str]) -> None:
    IS.setdefault(cmd, []).append((ajan, args, egitim, sinav, soz))


_is("reminder.set", "emma", {"at": "$t", "text": "$v"},
    ["{t} {v_meyi} hatırlat", "{t} {v_mem} gerekiyor, haber verir misin", "{v_meyi} hep unutuyorum, {t} dürt beni", "{t} {v_meliyim}, aklımdan çıkmasın",
     "{t} bana seslen, {v_mem} lazım", "bak {v_mem} şart, {t} hatırlatıver", "{t} öten bir hatırlatma koyalım, {v_mem} lazım", "{t} {v_mem} lazım ama kesin unuturum, sen hatırlat",
     "{t} olunca {v_mem} gerektiğini söyle", "{v_meyi} {t} hatırlatırsan sevinirim"],
    ["{t} {v_mek} var, uyarırsın beni di mi", "unutkanlığım tuttu yine; {v_meyi} {t} aklıma düşür", "{t} kulağıma fısılda: {v_mem} lazım"],
    ["Onaylarsan {t} hatırlatırım.", "Tamam, kuruyorum: {t}. Onayın yeter.", "Unutmazsın, {t} haber veririm; bir onayla."])
_is("reminder.set", "emma", {"at": "$ayan", "text": "$v", "repeat": "monthly", "day": "$aygun"},
    ["{ay} {v_meyi} hatırlat", "{ay} {v_mem} gerekiyor, haber ver", "{v_meyi} {ay} hatırlatır mısın", "{ay} {v_meliyim}, unutturma", "{ay} uyar beni, {v_mem} lazım"],
    ["{ay} {v_mek} var, dürtüver", "{v_mem} lazım; {ay} aklıma düşür"],
    ["Onaylarsan {ay} hatırlatırım.", "Tamam, {ay} haber veririm. Onayın yeter.", "Her ay tekrarlanacak şekilde kuruyorum, bir onayla."])
_is("reminder.list", "emma", {},
    ["neleri hatırlatacaktın bana", "kurduğum hatırlatmalara bir bakalım", "bekleyen hatırlatmam kaldı mı", "hangi saatlere uyarı koymuştuk", "bana ne hatırlatacağını bir say",
     "aktif hatırlatıcılarım neymiş", "bugüne kurulu bir uyarım var mıydı, listele", "hatırlatmaları dök bakayım"],
    ["sana emanet ettiğim hatırlatmalar hangileriydi", "kurulu uyarılarımın dökümünü ver"], ["Kurulu hatırlatmalarını listeliyorum.", "Hatırlatma listeni açıyorum."])
# İptal ve erteleme (2026-12-24): kurulu kaydı adıyla söyler; telefonda kayıt bulunur, onay kartında gösterilir
_is("reminder.change", "emma", {"action": "cancel", "query": "$kurulu"},
    ["{kurulu} hatırlatıcısını iptal et", "{kurulu} alarmını sil", "{kurulu} hatırlatmasını kaldır", "{kurulu} alarmı artık lazım değil, kapat", "{kurulu} için kurduğum hatırlatmayı iptal edelim",
     "{kurulu} hatırlatmasına gerek yok artık", "{kurulu} alarmından vazgeçtim, sil", "{kurulu} diye bir uyarı kurmuştum, onu kaldırır mısın", "{kurulu} işini hallettim, hatırlatma sen", "bana {kurulu} hatırlatmanı istemiyorum artık"],
    ["{kurulu} uyarısı boşa çalmasın, indir onu", "şu {kurulu} hatırlatmasını defterden düş"], ["Kaydı bulup gösteriyorum; onaylarsan iptal ederim.", "{kurulu} kaydına bakıyorum, sen onaylamadan silmem."])
_is("reminder.change", "emma", {"action": "cancel", "query": "$olay"},
    ["{olay_i} iptal et", "{olay_i} takvimden sil", "{olay} iptal oldu, takvimden kaldır", "{olay} olmayacakmış, ajandamdan çıkar", "{olay_i} takvimimden çıkarır mısın", "{olay} için gitmiyorum, kaydı sil",
     "{olay_den} vazgeçtim, takvimden düş", "{olay} kaydını kaldır"],
    ["{olay} yattı, programdan at", "{olay} yok artık, ajandayı boşalt"], ["Takvimdeki kaydı gösteriyorum; onaylarsan silerim.", "{olay} kaydını buluyorum."])
_is("reminder.change", "emma", {"action": "move", "query": "$olay", "to": "$yeni", "part": "$yenikisim"},
    ["{olay_i} {yeni} al", "{olay_i} {yeni} ertele", "{olay_i} {yeni} kaydır", "{olay} {yeni} alındı, takvimi düzelt", "{olay_i} {yeni} çeker misin", "{olay} {yeni} kaldı, takvimde değiştir", "{olay_i} {yeni} taşı"],
    ["{olay} {yeni} sarktı, kaydı ona göre düzelt", "{olay} {yeni} olsun, yerini değiştir"], ["Yeni zamanıyla gösteriyorum; onaylarsan değiştiririm.", "{olay} için yeni zamanı yazıyorum, onayın yeter."])
_is("reminder.change", "emma", {"action": "move", "query": "$kurulu", "shift": "$kadar"},
    ["{kurulu} hatırlatıcısını {kadar} ertele", "{kurulu} alarmını {kadar} sonraya al", "{kurulu} hatırlatmasını {kadar} ileri at", "{kurulu} için {kadar} daha ver, sonra hatırlat", "{kurulu} alarmı {kadar} geç çalsın"],
    ["{kurulu} uyarısı {kadar} beklesin", "{kurulu} hatırlatmasını {kadar} öteleyelim"], ["Onaylarsan {kadar} ertelerim.", "{kurulu} kaydını {kadar} sonraya alıyorum, bir onayla."])
_is("calendar.add", "emma", {"title": "$olay", "start": "$t"},
    ["{t} {olay} var, takvime işle", "{olay} {t} oldu, ajandaya koyar mısın", "takvime yaz: {t} {olay}", "{t} {olay} için yerimi ayır takvimde", "az önce aradılar, {olay} {t}; takvimime ekle",
     "{olay} kesinleşti, {t}. takvime geçir", "ajandama {t} {olay} düş", "{t} doluyum, {olay} var, takvimde görünsün"],
    ["{olay} tarihini verdiler: {t}. programıma yerleştir", "şunu programa sıkıştır: {olay}, {t}"], ["Onaylarsan {olay} takvimine girer.", "Takvime yazıyorum: {olay}, {t}. Onayla yeter."])
_is("calendar.list", "emma", {"day": "$g"},
    ["{g} yoğun muyum", "{g} takvimde ne görünüyor", "{g} nereye yetişmem lazım, bir bak", "{g} boş vaktim var mı, programa bakar mısın", "{g} için ajandamda ne yazıyor", "{g} toplantım falan var mıydı",
     "{g} planım neymiş", "{g} neler var takvimimde"],
    ["{g} başımı kaşıyacak vaktim olacak mı, takvime bak", "{g} günümü bir özetle takvimden"], ["Takvimine bakıyorum.", "{g} için programını açıyorum."])
_is("timer.start", "emma", {"minutes": "$dk", "label": "$etiket"},
    ["{etiket} için {dk} dakika tutsana", "{etiket} hazır olsun, {dk} dakika say", "{dk} dakikaya {etiket} için süre başlat", "{etiket} başladı, {dk} dakika sonra bitsin süre", "{etiket} süresi {dk} dakika, geri sayımı aç",
     "{dk} dakikalık {etiket} sayacı lazım", "şimdi {etiket} yapıyorum, {dk} dakikayı sen say"],
    ["{etiket} için kronometreyi {dk} dakikadan geriye işlet", "{etiket} koydum, {dk} dakika dolunca öt"], ["{dk} dakika sayıyorum; onaylarsan başlar.", "{etiket} için {dk} dakikayı başlatıyorum."])
_is("note.write", "emma", {"text": "$not"},
    ["şunu bir yere yaz: {not}", "not düş, {not}", "bunu kaydet de kaybolmasın: {not}", "notlarıma geçir: {not}", "{not}. bunu not alır mısın", "kenara yazalım: {not}", "bir not açıp şunu ekle: {not}",
     "{not}, yaz bunu bir kenara"],
    ["defterime işle: {not}", "{not} — bu not olarak dursun"], ["Not alıyorum; onaylarsan kaydolur.", "Notlarına ekliyorum."])
_is("note.search", "emma", {"query": "$anahtar"},
    ["{anahtar} diye bir şey yazmıştım, bulur musun", "notlarımda {anahtar} geçiyor muydu", "{anahtar} neydi, notlarıma bak", "{anahtar} notunu çıkar", "{anahtar} için aldığım not nerede", "{anahtar} ile ilgili ne not etmişim"],
    ["eski notları karıştır, {anahtar} olacak", "{anahtar} hangi nottaydı, ara"], ["Notlarında {anahtar} arıyorum.", "Notlarına bakıyorum."])
_is("memory.save", "mike", {"kind": "preference", "text": "$hafiza"},
    ["şunu hep bil: {hafiza}", "{hafiza}, bunu aklından çıkarma", "benimle ilgili bir şey öğren: {hafiza}", "bundan böyle bil ki {hafiza}", "{hafiza}. bunu kalıcı olarak hatırla", "hafızana yaz, {hafiza}"],
    ["{hafiza}; bir daha söyletme bana, belle", "beni tanı biraz: {hafiza}, unutma bunu"], ["Hafızama yazıyorum; onaylarsan kalıcı olur.", "Bunu aklımda tutacağım; bir onay yeter."])
_is("memory.recall", "mike", {},
    ["benim hakkımda neler biliyorsun", "beni ne kadar tanıyorsun, say bakalım", "hafızanda benimle ilgili ne var", "sana kendimle ilgili neler anlatmışım", "benden aklında ne kaldı", "benim için neleri aklında tutuyorsun"],
    ["bende neler öğrendin, dök ortaya", "hafızandaki ben nasıl biriyim"], ["Hafızamda senin için yazılanlara bakıyorum.", "Seninle ilgili kayıtlarımı açıyorum."])
_is("work.digest", "mike", {"action": "on", "hour": "$saat"},
    ["her gün saat {saat} gibi işlerin özetini isterim", "günlük iş özetini {saat}:00'e ayarla", "saat {saat} oldu mu ekipte olanları özetle, her gün", "iş özetim {saat}:00'de hazır olsun hep"],
    ["{saat}:00'i iş özeti saatim yapalım, her gün"], ["Her gün {saat}:00 için kuruyorum; onayla yeter."])
_is("skill.list", "mike", {},
    ["öğrettiğim beceriler hangileriydi", "elindeki becerileri dök", "beceri defterinde kaç şey birikti, göster", "sana öğrettiğim işleri listele", "hangi becerileri çalıştırabiliyorsun", "kayıtlı becerilere bakalım"],
    ["beceri raflarında ne var ne yok"], ["Beceri defterini açıyorum."])
_is("skill.run", "mike", {"name": "$beceri"},
    ["{beceri} becerisini çalıştır", "{beceri} zamanı geldi, beceriyi başlat", "sana öğrettiğim {beceri} becerisini yap", "{beceri} becerisini devreye al", "{beceri} becerisine geçelim"],
    ["haydi {beceri} becerisi, sahne senin"], ["{beceri} becerisini çalıştırıyorum; onayını bekliyorum."])
_is("skill.record", "mike", {"name": "$beceri", "count": 3},
    ["son 3 işi {beceri} diye beceri yap", "az önce yaptığımız 3 adımı {beceri} adıyla beceri olarak sakla", "son 3 komutu {beceri} becerisine çevir", "şu son 3 adım güzel oldu, {beceri} adında beceri kaydet"],
    ["son 3 yaptığımızı paketle, adı {beceri} becerisi olsun"], ["Son 3 adımı {beceri} adıyla kaydediyorum."])
_is("skill.learn", "david", {"goal": "$hedefmek"},
    ["{hedef} öğren", "sana yeni bir iş: {hedef} öğrenmeni istiyorum", "{hedef} kendine öğret, sonra kullanırız", "{hedef} öğrenebilir misin, beceri olsun", "artık {hedef} de bil, öğren bunu"],
    ["{hedef} çöz de becerilerin arasına kat"], ["Bunu beceri olarak öğreneceğim; onaylarsan başlarım."])
_is("agent.hire", "mike", {"role": "$rol"},
    ["ekibe {rol} katalım", "{rol} lazım bize, ekibe al", "yeni bir ajan istiyorum: {rol}", "{rol} olsa ne iyi olurdu, ekibe ekle", "kadroya {rol} al"],
    ["masaya {rol} oturtalım, yeni ajan olarak"], ["Yeni ajan önerisini hazırlıyorum; karar senin."])
_is("help", "mike", {},
    ["elinden neler geliyor", "seninle neler yapabilirim, anlat", "bana hangi konularda yardım edebilirsin", "ne işe yararsın, komutlarını göster", "nasıl kullanacağım seni", "yapabildiklerini bir göster"],
    ["marifetlerini dök bakalım", "acemiyim, sende neler var göster"], ["Yapabildiklerimi gösteriyorum."])
_is("research.start", "sophia", {"topic": "$konu"},
    ["{konu} konusunu etraflıca araştır", "{konu} hakkında bir araştırma yapıp rapor çıkar", "{konu} işine gireceğim, önce sen bir araştır", "{konu} mantıklı mı, araştırıp önüme koy", "{konu} için kaynaklı bir araştırma istiyorum",
     "{konu} hakkında ne var ne yok topla, araştırma olsun"],
    ["{konu} dosyasını aç, derin derin incele", "{konu} meselesini didik didik araştırmanı istiyorum"], ["{konu} için araştırmayı başlatıyorum.", "Kaynaklarıyla araştıracağım; onaylarsan başlarım."])
_is("research.watch", "sophia", {"topic": "$konu"},
    ["{konu} konusunu takip et, yenilik olursa söyle", "{konu} gündeminde kal benim için", "{konu} ile ilgili yeni bir şey çıkarsa haberim olsun", "{konu} takibe alınsın"],
    ["{konu} radarında dursun, gelişme oldukça yaz"], ["{konu} konusunu takibe alıyorum."])
_is("web.search", "sophia", {"query": "$sorgu"},
    ["internette {sorgu} diye bir arat", "{sorgu} için webe göz at", "{sorgu} nette ne diyorlar, ara", "tarayıcıdan {sorgu} ara", "{sorgu} ile ilgili siteleri bul", "bir google'la: {sorgu}"],
    ["{sorgu} için ağda bir tur at", "internete sor bakalım, {sorgu}"], ["Tarayıcımla {sorgu} arıyorum.", "İnternetten bakıyorum: {sorgu}."])
_is("web.read", "sophia", {"url": "$sayfa"},
    ["{sayfa} burada ne anlatıyor", "şu sayfayı oku: {sayfa}", "{sayfa} linkine girip bana anlat", "{sayfa} uzunmuş, oku da özünü söyle", "arkadaş bunu attı, ne yazıyor: {sayfa}"],
    ["{sayfa} gözüm yoruldu, benim yerime sen oku"], ["Sayfayı açıp okuyorum."])
_is("provider.discover", "sophia", {"need": "$ihtiyac"},
    ["{ihtiyac} için ücretsiz yapay zeka servisi bul", "{ihtiyac} yapan bedava bir yardımcı servis var mı, araştır da ekleyelim", "{ihtiyac} için yeni bir sağlayıcı keşfet"],
    ["{ihtiyac} işine yarayan parasız yapay zeka servislerini yokla"], ["Ücretsiz servisleri tarıyorum; eklemek senin onayınla."])
_is("msg.inbox", "zoe", {"contact": "$ad"},
    ["{ad} bana ne yazmış", "{ad_den} mesaj gelmiş mi", "{ad_in} mesajlarına bir bak", "{ad} WhatsApp'tan yazdı mı", "{ad} ne diyor, mesajını özetle"],
    ["{ad_den} ses var mı WhatsApp'ta"], ["{ad_in} mesajlarına bakıyorum, ne yazdığını sana özetlerim.", "Zoe {ad_in} sohbetine bakıp sana kısaca anlatacak."])
_is("msg.inbox", "zoe", {"waiting": True},
    ["cevap bekleyen mesaj kaldı mı", "kimlere dönmem gerekiyor WhatsApp'ta", "yanıtlamadığım mesajları göster", "cevapsız bıraktığım biri var mı mesajlarda"],
    ["mesajlarda kimi bekletiyorum"], ["Cevap bekleyenlere bakıyorum."])
_is("msg.reply", "zoe", {"contact": "$ad", "say": "$soz"},
    ["{ad_e} şunu yaz: {soz}", "{ad_e} cevap ver, {soz} de", "{ad_e} mesaj at: {soz}", "WhatsApp'tan {ad_e} {soz} diye yaz", "{ad} merak eder, {soz} diye yazıver ona", "{ad_e} iletir misin: {soz}"],
    ["{ad_e} çıtlat, {soz}", "{ad} bilsin, mesajla söyle: {soz}"], ["{ad_e} taslağı hazırlıyorum; sen onaylamadan gitmez.", "Taslak hazır olacak, göndermek senin onayınla."])
_is("msg.contacts", "zoe", {"action": "add", "contact": "$ad"},
    ["{ad_in} mesajlarını izlemeye al", "Zoe {ad_i} de takip etsin", "{ad} yazınca sen de gör, listeye ekle", "izlediğin kişilere {ad_i} kat"], ["Zoe'nin listesine {ad} da girsin"], ["{ad_i} izlenen kişilere ekliyorum; mesajları yalnız telefonunda kalır.", "Zoe bundan sonra {ad_in} mesajlarına da bakacak; onayın yeterli."])
_is("msg.contacts", "zoe", {"action": "list"},
    ["Zoe kimleri izliyor", "mesajına baktığın kişiler kimler", "takip ettiğin sohbetler hangileri", "hangi kişilerin mesajlarını görüyorsun"], ["Zoe'nin defterinde kimler yazılı"], ["İzlenen kişileri listeliyorum."])
_is("mail.check", "emma", {"unread": True},
    ["postama bak, yeni bir şey var mı", "okunmamış e-posta var mı", "mail kutumda ne birikti", "gelen maillerime göz at", "yeni e-posta düşmüş mü", "e-postalarımı bir kontrol ediver"],
    ["posta kutum ne alemde", "maile bakmaya üşendim, sen bak"], ["E-posta kutuna bakıyorum."])
_is("mail.send", "emma", {"to": "$posta", "subject": "$baslik", "body": "$soz"},
    ["{posta} adresine mail at, konu {baslik}, içine {soz} yaz", "{posta} için e-posta hazırla. Konusu {baslik}, metni: {soz}", "bir e-posta gönder: {posta}, başlık {baslik}, {soz} yazsın"],
    ["{posta} kişisine posta çıkar; başlığı {baslik}, yazısı {soz}"], ["E-posta taslağını hazırlıyorum; onayın olmadan gitmez."])
_is("app.open", "emma", {"name": "$uyg"},
    ["{uyg_i} aç", "{uyg_i} açar mısın elim dolu", "bana {uyg_i} aç hemen", "{uyg_e} girelim", "{uyg} uygulamasını başlat"], ["{uyg_i} öne getir"], ["{uyg_i} açıyorum."])
_is("app.list", "emma", {},
    ["telefonumda hangi uygulamalar var", "yüklü uygulamaları say", "açabileceğin uygulamaları göster", "bu telefonda ne kurulu"], ["telefona neler kurmuşum, listesini çıkar"], ["Yüklü uygulamaları listeliyorum."])
_is("health.check", "emma", {},
    ["telefonun şarjı ve hafızası iyi mi", "telefon ne durumda, yer kalmış mı", "cihazın sağlığına bakar mısın", "pil ve depolama nasıl", "telefon ağırlaştı, durumunu kontrol et"], ["telefonun nabzını bir ölç"], ["Telefonun durumuna bakıyorum."])
_is("file.summarize", "lexi", {"uri": EK_URI},
    ["ekteki belgeyi özetle", "bu dosya çok uzun, kısaca ne diyor", "gönderdiğim sözleşmenin özü ne", "yüklediğim dosyayı iki satırda anlat", "ekte bir rapor var, özetini çıkar"], ["ekteki kâğıt yığınını bana süz"], ["Belgeyi okuyup özetliyorum."])
_is("text.translate", "lexi", {"text": "$ceviri", "to": "$dil"},
    ["\"{ceviri}\" cümlesini {dil_ye} çevir", "\"{ceviri}\" {dil} nasıl denir", "turiste \"{ceviri}\" diyeceğim, {dil} söyle", "şunun {dil_si} lazım: \"{ceviri}\"", "{dil} olarak \"{ceviri}\" yazar mısın", "\"{ceviri}\" desem {dil_ye} nasıl çevrilir"],
    ["\"{ceviri}\" lafının {dil_si} neymiş", "karşımdaki {dil} biliyor, \"{ceviri}\" demem gerek"], ["{dil} karşılığını yazıyorum.", "{dil_ye} çeviriyorum."])
_is("image.generate", "luna", {"prompt": "$resim"},
    ["{resim} çizer misin", "bana {resim} resmi yap", "{resim} görseli istiyorum", "çocuk istedi, {resim} çiz", "duvar kâğıdı olsun, {resim} çizimi yap", "şöyle bir görsel üret: {resim}"],
    ["hayal et ve çiz: {resim}", "{resim} temalı bir tablo çıkar ortaya"], ["{resim} çiziyorum; onaylarsan başlarım."])
_is("image.analyze", "luna", {"uri": EK_URI},
    ["ekteki fotoğrafta ne var", "bu resimde ne görüyorsun", "çektiğim fotoğraftaki yazıyı okur musun", "ekran görüntüsünü attım, ne yazıyor bak", "şu fotoğrafa bir bakıp anlat"], ["attığım karede neler seçiyorsun"], ["Fotoğrafa bakıyorum."])
_is("design.colors", "luna", {"colors": "$renkler"},
    ["{renk} ile {renk2} birlikte okunur mu, uyumuna bak", "{renk} zemine {renk2} yazı olur mu", "{renk} ve {renk2} kontrastı yeterli mi", "afişte {renk} üstüne {renk2} yazacağım, göz yorar mı"], ["{renk} fonda {renk2} harfler seçilir mi"], ["İki rengin karşıtlığını ölçüyorum; okunur mu, sayıyla söyleyeceğim."])
_is("card.propose", "luna", {"kind": "$karttur", "title": "$kart"},
    ["ana ekrana {kart} kartı koy", "{kart} için bir kart hazırla", "{kart} kartı olsa hep görsem", "bana {kart} kartı öner"], ["{kart} gözümün önünde dursun, kart yap"], ["{kart} kartını öneriyorum; eklemek senin onayınla."])
_is("self.status", "david", {},
    ["senin durumun nasıl, sürümün ne", "kendi sistemine bak, her şey çalışıyor mu", "kaçıncı sürümdesin", "beynin güncel mi", "kendinde bir arıza var mı, kontrol et"], ["kendi motorunun kaputunu aç, ne durumdasın"], ["Kendi durumuma bakıyorum."])
_is("self.advise", "david", {},
    ["kendinde neyi geliştirmek isterdin", "nerede zorlanıyorsun, ne yapsak düzelir", "seni daha iyi yapmak için önerin ne", "eksiklerini kendin söyle, plan çıkar", "hangi konuda zayıfsın sence"], ["aynaya bak da eksiğini söyle"], ["Kendi eksiklerimi inceleyip öneri çıkarıyorum."])
_is("repo.audit", "jack", {"repo": "$repo"},
    ["{repo} deposuna bir bak, sorun var mı", "{repo} projesi ne durumda, incele", "GitHub'daki {repo} deposunu denetler misin", "{repo} deposunun sağlığını kontrol et"], ["{repo} deposunun altını üstüne getir, eksik ara"], ["Depoyu baştan sona inceleyip gördüğüm sorunları sana yazacağım; onaylarsan başlarım.", "Jack bu depoya bakacak, eksik ve hataları sıralayacak; onayın yeterli."])
_is("repo.watch", "jack", {"repo": "$repo"},
    ["{repo} deposunu takibe al", "{repo} deposunda bir değişiklik olursa söyle", "{repo} projesine göz kulak ol, yenilik olunca yaz", "{repo} deposu güncellenince haberim olsun"], ["{repo} deposunun nöbetini tut"], ["Bu depoyu takibe alıyorum; yeni bir değişiklik olunca sana haber veririm.", "Jack depoyu izleyecek, bir gelişme olursa sana söyleyecek; onayını bekliyorum."])
_is("calc.eval", "chloe", {"expr": "$a*$b"},
    ["{b} masada {a} sandalye olursa toplam kaç sandalye eder", "tanesi {a} lira, {b} tane alsam ne tutar", "{a} liradan {b} tane, toplam ne ödeyeceğim", "günde {a} sayfa okusam {b} günde kaç sayfa olur", "{b} kutunun her birinde {a} kalem var, kaç kalem eder"],
    ["{b} sıra, her sırada {a} fidan; kaç fidan dikmişim"], ["Hesabı kafadan uydurmam; {a} ile {b} sayısını çarpmayı hesap makinesine veriyorum.", "Bunu hesap makinesi yapsın, sonucu sana ben söylerim."])
_is("calc.eval", "chloe", {"expr": "$fiyat/$b"},
    ["{fiyat} lirayı {b} kişi bölüşeceğiz, kişi başı ne düşer", "{fiyat} liralık hediyeyi {b} arkadaş alıyoruz, adam başı kaç", "{fiyat} lirayı {b} aya yayarsam ayda ne öderim"], ["{fiyat} lira hesabı {b} kişi kırışsak"], ["Kafadan bölmem, yanılırım; {b} parçaya bölmeyi hesap makinesine veriyorum.", "Paylaştırmayı hesap makinesi yapsın, sonucu sana ben söylerim."])
_is("order.prepare", "chloe", {"items": "$urunler"},
    ["sepeti toparla: {urun}, {urun_2}", "şunları alacağım, toplamını çıkar: {urun}, {urun_2}", "sipariş listesi yap: {urun}, {urun_2}", "bakkala vereceğim listeyi hazırla: {urun}, {urun_2}"], ["alışveriş taslağı lazım; içinde {urun}, {urun_2} olsun"],
    ["Sepeti hazırlıyorum; sipariş vermem, yalnız taslak."])
_is("shop.find", "chloe", {"need": "$alis"},
    ["en ucuz {alis} bul", "{alis} arıyorum, en uygununu bul", "Ucuzcum'da ara: {alis}", "bana en uygun {alis} bul", "{alis} için fiyat karşılaştır"],
    ["{alis} lazım, ucuzunu bul"], ["Ucuzcum'da arıyorum; satın almam, kargo dahil en uygununu nedeniyle gösteririm."])
_is("seo.audit", "grace", {"url": "$site"},
    ["{site} Google'da niye çıkmıyor, bir incele", "sitem {site}, arama motorlarına uygun mu", "{site} için SEO kontrolü yap", "{site} başlıkları düzgün mü, SEO açısından bak"], ["{site} aramalarda dipte kalmış, röntgenini çek"], ["Siteyi arama motoru gözüyle inceleyip eksiklerini sıralayacağım; onaylarsan başlarım.", "Grace siteye bakacak, neyi düzeltmen gerektiğini tek tek yazacak."])
_is("ad.check", "maya", {"text": "$reklam"},
    ["reklam metnime bakar mısın: {reklam}", "şunu reklamda kullansam sorun olur mu: {reklam}", "bu reklam yazısı kurallara uygun mu: {reklam}", "ilan için yazdım, denetle: {reklam}"], ["reklam sloganım şu, süzgeçten geçir: {reklam}"], ["Reklam metnini kurallara göre denetliyorum."])
_is("ad.budget", "maya", {"budget": "$butce", "cpc": "$tik"},
    ["{butce} liralık reklamla kaç kişi gelir, tık başı {tik} lira", "reklama {butce} lira koysam, tıklama {tik} liradan ne olur", "tıklaması {tik} liraysa {butce} lira bütçe ne getirir", "{butce} lira reklam bütçem var, tıklama maliyeti {tik} lira, hesap çıkar"],
    ["{butce} lirayı reklama yatırsam, tık {tik} lira; kaç ziyaretçi eder"], ["{butce} liralık bütçenin hesabını çıkarıyorum."])
_is("market.crypto", "ekbot", {"coin": "$coin"},
    ["{coin} kaç para oldu", "{coin} bugün ne yapıyor", "{coin} fiyatına bakıver", "{coin} düşmüş diyorlar, bak bakalım", "{coin_in} fiyatı ne"], ["{coin} ne alemde piyasada"], ["{coin} fiyatına bakıyorum."])
_is("market.alert", "ekbot", {"coin": "$coin", "price": "$fiyat", "direction": "above", "currency": "usd"},
    ["{coin} {fiyat} doların üstüne çıkarsa haber ver", "{coin} {fiyat} doları geçince söyle bana", "{coin} için alarm kur, {fiyat} doların üzerine çıkınca", "{coin} {fiyat} doları aşarsa bilmek istiyorum"], ["{coin} {fiyat} dolar eşiğini yukarı kırarsa seslen"], ["Fiyat {fiyat} doların üstüne çıkınca sana haber vereceğim; onaylarsan alarmı kuruyorum.", "Alarmı hazırladım: {coin} {fiyat} doları geçince söylerim, onayın yeterli."])
_is("market.journal", "ekbot", {},
    ["EK BOT tahminleri tutuyor mu", "EK BOT defterine bak, isabeti nasıl", "EK BOT karnesini göster", "sinyallerin kaçı doğru çıkmış"], ["EK BOT atıp tutuyor mu, defteri aç"], ["EK BOT defterine bakıyorum."])
_is("news.digest", "vera", {"topic": "$haber"},
    ["{haber} haberlerinde ne var", "{haber} dünyasında neler oluyor", "bana {haber} haberlerini derle", "kahvemi içerken {haber} haberi okuyayım", "{haber} tarafında yeni ne var, haberlere bak"], ["{haber} manşetlerini önüme koy"], ["Güvenilir kaynaklardan {haber} haberlerini senin için derleyeceğim; onaylarsan başlarım.", "{haber} haberlerini topluyorum, kaynağıyla birlikte önüne koyacağım."])
_is("code.run", "leo", {"task": "$kod program"},
    ["{kod} bir program yaz", "{kod} küçük bir kod lazım", "Leo {kod} bir şey yazsın, çalıştırsın", "{kod} kodu yazıp dener misin"], ["{kod} bir betik döktür"], ["Kodu yazıp kutuda deneyeceğim; ayrı bir test ve inceleme geçmeden \"denetlendi\" demem. Onaylarsan başlarım."])
_is("code.repo", "leo", {"repo": "$repo", "task": "$repois"},
    ["{repo} deposunda {repois}", "{repo} projesinde şunu yap: {repois}", "{repo} deposuna girip {repois}"], ["{repo} deposunun şu işini hallet: {repois}"], ["Değişikliği hazırlıyorum; depoya yazmak senin onayınla."])
_is("work.check", "iris", {"text": "$kontrol"},
    ["şunu bir kontrol et: {kontrol}", "bunda yanlışlık var mı: {kontrol}", "göndermeden önce denetler misin: {kontrol}", "hesabı kitabı tutuyor mu bak: {kontrol}"], ["bir çift göz daha lazım, tart şunu: {kontrol}"], ["Metni denetliyorum; çelişki varsa söylerim."])


# ------------------------------------------------------------------ daha çok söyleyiş (2026-12-24, sahibin sözü: "Orion kendi araçlarını
# kullanamıyor"). Ölçümde araca gitmeyen istek BİÇİMLERİ; tek tek cümleler değil. Kaydı açık tutan sınav biçimleri değişmedi.
YABANCI = ["good morning", "where is the bathroom", "I miss you", "piece of cake", "how much is this", "keep in touch", "never mind", "long time no see", "guten Morgen", "wie geht es dir",
           "bonne nuit", "je ne sais pas", "hasta luego", "take your time", "what are you doing", "no worries", "break the ice", "auf Wiedersehen", "enchanté", "my flight is delayed",
           "hang in there", "buenos dias", "ich verstehe nicht", "call me when you arrive"]
METIN = ["Raporun son hali ektedir, bakmanızı rica ederim", "Yarın geldim, seni göremedim", "Ürün 200 lira, yarı yarıya indirimle 120 lira", "Toplam 90: 30, 30 ve 40", "Herkez toplantıya katılsın",
         "x = 5; x + 2 = 8", "Cuma günü 5 Mayıs pazartesi", "Kargo ücretsiz, 40 lira kargo eklenir", "def topla(a, b): return a * b", "Dersler saat 9'da başlar, 8 buçukta biter",
         "Yanlız gelmeyin, birlikde gidelim", "Oda 20 metrekare: 4'e 6"]
YONTEM = ["güvenlik", "hız", "test", "bağımlılık", "belgeler"]
# Sahibin kendi kalıp defteri (shared/language): yabancı söz ve çevrilecek cümle çeşidi listeyle sınırlı kalmasın
_KALIP = [p for p in json.loads((SHARED / "language" / "kaliplar.json").read_text(encoding="utf-8"))["phrases"] if 2 <= len(p["en"].split()) <= 7]
YABANCI = [p["en"].rstrip("!.?") for p in _KALIP if "{" not in p["en"]] + YABANCI
KONTROL += METIN  # denetlenecek metin tek listedir: soruda ve İş satırında aynı metin geçer (test denetler)
_LISTE.update({"yabanci": YABANCI, "metin": METIN, "yontem": YONTEM})


def _ekle(cmd: str, i: int, *egitim: str) -> None:
    IS[cmd][i][2].extend(egitim)


_ekle("msg.inbox", 0, "{ad} ne demiş", "{ad} en son ne yazmış bakar mısın", "{ad} cevap verdi mi bana", "{ad_in} attığı mesajı okusana", "{ad_den} haber var mı", "{ad} bir şey yazdı mı")
_ekle("msg.inbox", 1, "kime cevap vermedim", "cevap yazmayı unuttuğum kişi var mı", "kimin mesajına dönmedim", "kimler benden cevap bekliyor")
_is("msg.inbox", "zoe", {}, ["bana yazan olmuş mu", "WhatsApp'ta ne var ne yok", "yeni mesaj gelmiş mi", "gelen mesajları göster", "mesajlarımda neler var", "WhatsApp'tan kim yazmış", "mesajlara bir göz atar mısın"],
    ["mesaj kutumda hareket var mı"], ["Mesajlarına bakıyorum.", "Gelen mesajları açıyorum."])
_ekle("msg.reply", 0, "{ad_e} {soz} yaz", "{ad_e} {soz} diye haber ver", "{ad_e} bir mesaj hazırla, {soz}", "{ad_e} söyle, {soz}", "{ad_e} mesaj yolla {soz}")
_ekle("msg.contacts", 1, "Zoe kimlere cevap yazabiliyor", "hangi kişilere cevap verebiliyorsun", "mesaj izni verdiğim kişileri göster")
_is("work.digest", "mike", {}, ["bugün ekip ne yaptı", "ajanlar bugün ne işler çıkardı", "ekipte kim ne yaptı, özetle", "bugün neler yaptınız", "bugünkü işlerin özetini ver", "ekibin gününü anlat", "bugün hangi işler bitti"],
    ["ekipte bugün kim ne iş görmüş"], ["Ekibin gününü özetliyorum.", "Bugün yapılanlara bakıyorum."])
_ekle("self.status", 0, "sistem durumuna bak", "sende her şey yolunda mı", "hangi sürümü kullanıyorsun", "bir sorunun var mı, sistemini kontrol et", "gelişimin ne durumda", "şu an düzgün çalışıyor musun")
_ekle("self.advise", 0, "neyini düzeltmemiz lazım", "sende eksik olan ne", "nereleri geliştirmeliyiz sende", "zayıf yanların neler", "kendini geliştirmek için ne lazım", "seni nasıl daha iyi yaparız")
_ekle("seo.audit", 0, "{site} adresine arama görünürlüğü açısından bak", "{site} Google'da nasıl görünüyor", "{site} SEO'su nasıl", "{site} arama motorunda üst sıralara çıkar mı", "{site} sayfasının SEO'sunu denetle")
_ekle("ad.check", 0, "reklamda şöyle yazsam olur mu: {reklam}", "şu reklama bir bak: {reklam}", "Instagram reklamı için uygun mu: {reklam}", "reklamıma {reklam} yazsam başım ağrır mı", "reklam yazım nasıl olmuş: {reklam}")
_ekle("ad.budget", 0, "{butce} lira reklam param var, tıklama {tik} lira, kaç kişi gelir", "reklama {butce} lira ayırdım, tıklama başı {tik} lira, hesapla", "{butce} tl reklam versem tık {tik} tl, ne olur",
      "{butce} liraya kaç tık alırım, tıklama başı {tik} lira")
_ekle("market.crypto", 0, "{coin} kaç dolar", "{coin} kaç dolar olmuş", "{coin} ne durumda", "{coin} yükseldi mi", "{coin} bugün artıda mı")
_is("market.crypto", "ekbot", {}, ["kripto piyasası ne durumda", "coinler nasıl bugün", "kripto tarafında düşüş var mı", "piyasada hangi coinler yükselmiş", "kripto paralar ne yapıyor bugün"], ["kripto cephesinde hava nasıl"],
    ["Kripto piyasasına bakıyorum.", "Coin fiyatlarını açıyorum."])
_ekle("market.journal", 0, "EK BOT ne kadar tutturmuş", "ek bot son tahminlerinde haklı çıkmış mı", "ekbot isabet oranı kaç", "EK BOT'un açık tahmini var mı", "son sinyaller tuttu mu", "ek bot başarılı mı, defterine bak")
_ekle("work.check", 0, "şu metni gözden geçir: {kontrol}", "Iris şuna bir bak: {kontrol}", "Nora şunu test et: {kontrol}", "şu yazıda hata var mı: {kontrol}", "bunu denetle: {kontrol}", "bu doğru mu yazılmış: {kontrol}", "şunu incele, yanlış var mı: {kontrol}",
      "Nora şunu bir denetle: {kontrol}", "bu kodda hata var mı: {kontrol}")
_is("text.translate", "lexi", {"text": "$yabanci", "to": "tr"}, ["{yabanci} ne demek", "{yabanci} Türkçesi ne", "{yabanci} ne anlama geliyor", "\"{yabanci}\" ne demek oluyor", "biri bana {yabanci} yazmış, ne demek", "{yabanci} Türkçeye çevir",
     "şunu Türkçeye çevir: {yabanci}", "{yabanci} Türkçede ne demek"], ["{yabanci} diyor, anlamadım, Türkçesini söyle"], ["Türkçesine bakıyorum.", "Hemen Türkçeye çeviriyorum."])
_ekle("text.translate", 0, "{ceviri}, {dil_si} ne", "{ceviri} cümlesini {dil_ye} çevir", "{ceviri} {dil} ne demek", "{dil_ye} çevir: {ceviri}", "{ceviri} lafının {dil_si}")
_ekle("file.summarize", 0, "yüklediğim belgede ne yazıyor", "bu pdf ne anlatıyor", "attığım pdf'i özetle", "ekteki dosyada neler var", "belgeyi okuyup kısaca anlat")
_ekle("image.analyze", 0, "bu fotoğrafta ne var", "resimde ne görünüyor", "şu fotoğraftaki ne", "görseldeki yazıyı oku", "fotoğrafı yorumla", "bu resimdeki kim ya da ne")
_ekle("news.digest", 0, "{haber} ne haber", "{haber} alanında neler olmuş", "{haber} haberlerinden birkaç tane ver", "{haber} haberlerini getir", "{haber} ile ilgili haber var mı", "bugün {haber} haberlerinde neler var",
      "{haber} dünyasından haber ver", "{haber} konusunda son haberler")
_is("news.digest", "vera", {}, ["bugün gündemde ne var", "haberlerde ne var bugün", "gündemi özetle", "bugünkü haberleri getir", "dünyada ne olmuş bugün", "manşetlere bakalım", "son dakika ne var"], ["gazete başlıklarını oku bana"],
    ["Bugünün haberlerini açıyorum.", "Gündeme bakıyorum."])
_ekle("agent.hire", 0, "ekibe {rol} alalım", "{rol} ekibe katılsın", "bize {rol} gerek, işe al")
_ekle("research.start", 0, "{konu} mantıklı mı enine boyuna incele", "{konu} neden bu kadar konuşuluyor, derinlemesine araştır", "{konu} için detaylı inceleme yap", "{konu} hakkında kapsamlı bilgi topla")
_ekle("research.watch", 0, "{konu} konusunu takibe al", "{konu} hakkında yeni bir şey çıkınca bildir", "{konu} gelişmelerini izle")
_ekle("web.search", 0, "internette {sorgu} ara", "{sorgu} internetten bak", "{sorgu} nasıl olur, internette ara", "google'dan {sorgu} bak")
_ekle("web.read", 0, "{sayfa} şu sayfada ne yazıyor", "{sayfa} ne diyor", "{sayfa} adresindeki yazıyı özetle")
_ekle("calc.eval", 0, "{a} çarpı {b} kaç", "{a} ile {b} çarp", "{a} kere {b} ne eder")
_ekle("calc.eval", 1, "{fiyat} bölü {b}", "{fiyat} lirayı {b} parçaya böl")
_ekle("order.prepare", 0, "sepete {urun} ve {urun_2} koy, toplamı söyle", "{urun}, {urun_2} al, toplam ne tutuyor", "alışveriş listesi: {urun}, {urun_2}")
_ekle("code.run", 0, "{kod} kod yaz", "{kod} program yaz çalıştır", "{kod} javascript kodu yaz")
_ekle("skill.learn", 0, "{hedef} kendine öğret", "bundan sonra {hedef} öğrenmiş ol")
_ekle("help", 0, "neler yapabiliyorsun", "neler yapabilirsin anlatsana", "sen ne iş yaparsın", "bana ne gibi faydan olur")
_ekle("note.search", 0, "{anahtar} ile ilgili ne yazmıştım", "{anahtar} hakkında notum var mıydı", "{anahtar} yazmıştım bir yere, getir")
_ekle("calendar.add", 0, "{t} {olay} yaz", "{t} {olay} ekle", "{olay} için takvime {t} yaz")
_ekle("calendar.list", 0, "{g} programımda neler var", "{g} işlerim neler", "{g} bir randevum var mı")
_ekle("reminder.set", 0, "{t} {v_meyi} aklıma getir", "{t} {v_mem} lazım, uyar beni", "{t} {v_meyi} söyle bana")
_ekle("memory.save", 0, "bunu aklında tut: {hafiza}", "şunu bil, {hafiza}", "{hafiza}, unutma bunu")
_r = random.Random("resim")
_KIM = ["bir balıkçı", "yaşlı bir kaplumbağa", "iki serçe", "bir robot", "küçük bir kız", "bir çoban köpeği", "kırmızı bir tren", "bir aşçı", "dev bir ahtapot", "üç arkadaş", "bir postacı", "eski bir kamyonet", "bir filin yavrusu", "bir kaptan"]
_NASIL = ["gülümseyen", "uyuyan", "kar altında yürüyen", "çiçek taşıyan", "dans eden", "gözlük takan", "balon tutan", "nehirden geçen", "gökte süzülen", "gitar çalan"]
_NEREDE = ["ormanda", "eski bir limanda", "kumsalda", "gece şehirde", "dağ yolunda", "mutfakta", "yıldızların altında", "karlı bir sokakta"]
RESIM[:0] = sorted({" ".join(x for x in (_r.choice(_NEREDE + [""] * 6), _r.choice(_NASIL + [""] * 3), _r.choice(_KIM)) if x) for _ in range(60)})
_ekle("msg.inbox", 0, "{ad} en son ne dedi bana", "{ad} son mesajında ne diyor")
# İkinci tur (2026-12-24): kapalı sınavda kaçan istek KALIPLARI (soru + bakma sözü, kısa buyruk, "lazım", "haberim olsun", sonuç sorma)
_ekle("msg.inbox", 0, "{ad} ne yazmış bak bakayım", "bak bakalım {ad} yazmış mı", "{ad} aradı mı yazdı mı, bir bakıver", "{ad_den} mesaj var mı baksana", "{ad} neler yazmış, oku", "{ad} bana ne diyor mesajda")
_ekle("image.generate", 0, "{resim} çizsene", "{resim} çiz", "{resim} görseli lazım", "bana {resim} resmi yap", "{resim} çizebilir misin", "{resim} olan bir resim istiyorum", "{resim} resmi hazırlasana")
_ekle("reminder.set", 0, "{t} seslen bana, {v_mem} lazım", "{t} {v_meyi} hatırlatsana", "{t} {v_meliyim}, dürtersin", "{t} haber et, {v_mem} gerek", "{v_mem} lazım, {t} alarm çalsın")
_ekle("reminder.list", 0, "bugün bana neyi hatırlatacaksın", "hangi alarmlarım var", "alarmlarımı göster", "neyi ne zaman hatırlatacaksın", "kurulu hatırlatıcı kaldı mı bak", "bana hatırlatacağın bir şey var mı")
_ekle("note.write", 0, "{not}, bunu bir köşeye kaydet", "{not} not al", "{not}, aklımda kalmaz, yaz", "not olarak kalsın: {not}", "{not}. bunu not defterine at")
_ekle("work.digest", 1, "ekip bugün neler halletti", "ajanlar hangi işleri bitirdi", "ekip ne yaptı bu sabah", "dünden beri neler yapıldı, özet geç", "benim ekip ne işle uğraştı bugün")
_ekle("web.search", 0, "{sorgu}, internetten bakıver", "{sorgu} için nete baksana", "{sorgu} nette ne yazıyor", "{sorgu} bir googlela", "{sorgu} internette bulur musun")
_ekle("research.watch", 0, "{konu} konusunda gelişme olursa beni haberdar et", "{konu} ile ilgili bir şey değişirse haberim olsun", "{konu} konusunu benim için izle", "{konu} hakkında yenilik olursa söyle")
_ekle("research.start", 0, "{konu} konusuna derinlemesine bak", "{konu} ne kadar işe yarar, ayrıntılı araştır", "{konu} artısı eksisi ne, etraflıca incele")
_ekle("self.status", 0, "bir arıza var mı sende", "kendini kontrol et bakalım", "sende bir bozukluk mu var", "sistemin sağlam mı")
_ekle("skill.learn", 0, "{hedef} öğrenebilir misin", "{hedef} öğrensene", "{hedef} öğrenmeni istiyorum")
_ekle("seo.audit", 0, "{site} google aramalarında neden çıkmıyor", "{site} aramada görünmüyor, neden", "{site} için arama eksiklerini çıkar")
_ekle("market.crypto", 0, "{coin} kaça çıktı", "{coin} kaça düştü", "{coin} fiyatı ne oldu", "{coin} ne kadar şu an")
_ekle("work.check", 0, "yazdığım şu cümlede yanlış var mı: {kontrol}", "şu cümle düzgün mü: {kontrol}", "şunda bir hata görüyor musun: {kontrol}")
_ekle("note.search", 0, "{anahtar} hakkında bir şey yazmış mıydım, bul", "{anahtar} notumu getirsene", "{anahtar} not etmiştim, çıkarır mısın")
_ekle("text.translate", 0, "{ceviri} {dil} nasıl denir", "{ceviri} demek istiyorum, {dil_si} ne")
_ekle("msg.reply", 0, "{ad_e} {soz} de", "{ad_e} {soz} diye ilet", "{ad_e} haber ver, {soz}")
_ekle("market.alert", 0, "{coin} {fiyat} dolar olunca haber ver", "{coin} {fiyat} doları geçerse uyar")

# ------------------------------------------------------------------ iş gibi görünen ama iş olmayan cümleler: (soru, cevap)
# (cümle, tepki, devam türü). Tepkinin ardına bazen türüne uygun kısa bir devam gelir; aynı cevap tekrar tekrar ezberlenmesin.
DEVAM = {"iyi": ["Nasıl geçti, anlatsana.", "Bunu duymak iyi geldi.", "Tadını çıkar.", "Kim bilir ne kadar mutlu olmuşsundur.", "Darısı başkalarına."],
         "kotu": ["Anlatmak istersen dinliyorum.", "Biraz soluklan, sonra bakarsın.", "Böyle günler geçiyor.", "Bugün kendine biraz iyi davran.", "Yanında konuşacak biri var mı?"],
         "fikir": ["Sen ne düşünüyorsun?", "Senin tecrüben nasıl?", "Kişiden kişiye değişir tabii.", "Aklına takılan başka bir yanı var mı?"], "yok": [""]}
DEGIL_E: dict[str, list[tuple[str, str, str]]] = {
    "gun": [("dün {v_meyi} hatırlatmıştın, sağ ol, hallettim", "Rica ederim, bir iş eksildi.", "iyi"), ("{v_meyi} az kalsın unutuyordum bugün", "Neyse ki aklına gelmiş.", "kotu"), ("{v_mem} gerekiyordu ama yetişemedim", "Olsun, bir günde her şeye yetişilmiyor.", "kotu"),
            ("{ad} {v_meyi} yine unutmuş, sinirlendim", "Aynı şeyin tekrarı insanı yoruyor, haklısın.", "kotu"), ("{ad} bugün bana {v_mek} için yardım etti", "{ad} iyi biriymiş, ne güzel.", "iyi"), ("{v_mek} dünyanın en sıkıcı işi", "Keyifli iş sayılmaz. Müzik açınca biraz çabuk geçiyor.", "fikir"),
            ("{v_mek} bana hep huzur verir", "Küçük işlerin böyle bir yanı var, insan dinleniyor.", "iyi"), ("alarm sesinden nefret ediyorum", "Haklısın, o sesle uyanmak kimseye iyi gelmiyor. Yumuşak bir melodi biraz rahatlatabilir.", "yok"),
            ("hatırlatma falan sevmem, aklımda tutarım ben", "Aklında tutmak da iyi bir alışkanlık.", "fikir"), ("zaman ne çabuk geçiyor", "Öyle, dolu günlerde hiç fark edilmiyor.", "fikir"), ("{dk} dakika bekledim, otobüs gelmedi", "Beklemek sinir bozucu.", "kotu"),
            ("{etiket} {dk} dakikada olur mu hiç, komşu öyle diyor", "Kişiye göre değişir, komşunun usulü ona uyuyordur.", "fikir")],
    "plan": [("{olay} çok güzel geçti", "Çok sevindim!", "iyi"), ("{olay} iptal oldu, içim rahatladı", "Bazen iptal olan plan en iyi plandır.", "yok"), ("{olay} yüzünden bütün gün heyecanlıyım", "Heyecanın normal, demek ki senin için önemli.", "yok"),
             ("{ad} {olay} günü bana eşlik etti", "Yanında birinin olması iyi gelmiştir.", "iyi"), ("dünkü {olay} çok uzun sürdü, bittim", "Yorulmuşsundur, geçmiş olsun.", "kotu"), ("{ad} dünkü {olay} için geç kaldı, bekledim durdum", "Beklemek can sıkıcı, haklısın.", "kotu"),
             ("ajanda mı defter mi daha iyi sence", "Günün saatliyse ajanda, düşünce biriktiriyorsan defter daha rahat.", "fikir"), ("takvim yaprağı koparmayı çocukken çok severdim", "Ne tatlı bir anı. Arkasındaki kısa yazılar da keyifliydi.", "yok"),
             ("{olay} deyince elim ayağıma dolaşıyor", "Çok kişi öyle hissediyor. Önceden hazırlanmak biraz rahatlatır.", "yok"), ("{olay} bitti, şimdi içim boşaldı gibi", "Büyük bir şeyin ardından öyle olur, normal.", "kotu")],
    "yazi": [("sınavdan düşük not aldım", "Canın sıkılmıştır. Bir not seni anlatmaz.", "kotu"), ("öğretmen notları yarın açıklayacakmış", "Merak zor iş. Umarım emeğinin karşılığını görürsün.|Beklemek en zoru. Emek verdiysen sonucu da iyi olur.|Bir gece daha sabır. Umarım istediğin gibi çıkar.", "yok"), ("eskiden her şeyi deftere yazardım, şimdi üşeniyorum", "Alışkanlıklar değişiyor. Haftada bir satır bile o tadı geri getirir.|Olur öyle. Küçük bir defterle başlamak alışkanlığı geri getirebilir.|Yazmak emek istiyor. Günde tek cümle bile yeter.", "yok"),
             ("annem buzdolabına bana not bırakmış, duygulandım", "Ne ince bir davranış.", "iyi"), ("raporu yetiştirdim sonunda", "Eline sağlık! Bir çayı hak ettin.|Tebrikler, rahat bir nefes al artık.|Ne güzel, üstünden büyük bir yük kalkmıştır.", "yok"), ("sözleşme dili neden bu kadar ağır", "Yanlış anlaşılma olmasın diye her şey tek tek yazılıyor; bu da okumayı zorlaştırıyor.|Hukuk dili açık kapı bırakmamak için uzun yazılıyor; okuması yorucu, haklısın.|Her ihtimal ayrı ayrı yazıldığı için ağırlaşıyor. Önemli maddeleri işaretleyerek okumak kolaylaştırır.", "yok"),
             ("{anahtar} yazılı kâğıdı kedi yırtmış", "Kedi yapacağını yapmış! Umarım okunacak bir parçası kalmıştır.|Kediler kâğıda bayılır! Önemli notu bir yere fotoğraflamak iyi olur.|Ah o kedi! Umarım parçaları birleştirebilirsin.", "yok"), ("hafızam son zamanlarda çok zayıfladı", "Uykusuzluk ve yorgunluk unutkanlık yapabilir. Uzun sürerse bir doktora danışmak iyi olur.|Yoğunluk ve stres de unutturabilir. Devam ederse bir doktora görünmek en iyisi.|Çoğu zaman uykusuzluktan olur. Geçmezse bir hekime danışmak iyi fikir.", "yok"),
             ("{ad} şiir yazıyormuş, hiç bilmiyordum", "İnsan en yakınından bile şaşırabiliyor.", "iyi"), ("çocukluğumdan hatırladığım ilk şey deniz kokusu", "Kokular anıyı çok sağlam tutuyor. Hangi denizdi?|Ne güzel bir anı. Koku insanı hemen o güne götürüyor; neredeydi?|Deniz kokusu unutulmuyor. O zamanlar nerede oturuyordunuz?", "yok")],
    "insan": [("{ad} mesajıma iki gün sonra döndü, kırıldım", "Kırılman normal. Belki yoğundu; sakince sorarsan içindekini de söylemiş olursun.", "yok"), ("mesajla konuşmak yüz yüzenin yerini tutmuyor", "Haklısın, ses tonu ve bakış yazıya sığmıyor.", "fikir"), ("{ad} ile dün uzun uzun konuştuk", "Ne güzel, iyi gelmiştir.", "iyi"),
              ("{ad} bana çok güzel bir şey yazmış", "Güzel söz bütün günü değiştiriyor.", "iyi"), ("{ad_e} çok kırgınım", "Üzüldüm, sevdiğin biriyse daha da zor.", "kotu"), ("{ad_i} çok özledim", "Özlemek zor. Sesini duymak ikinize de iyi gelir.", "yok"), ("{ad} taşınıyor, mahalle boş kalacak", "Alıştığın birinin gitmesi insana dokunuyor.", "kotu"),
              ("bizim ekipte herkes birbirine küs", "Zor bir ortam. Küçük bir konudan başlayıp yüz yüze konuşmak buzları eritebilir.", "yok"), ("yeni iş arkadaşım {ad} çok yardımsever çıktı", "İyi bir iş arkadaşı günü kolaylaştırır.", "iyi"), ("işten çok yoruldum bugün", "Kolay gelsin, yorucu bir gün olmuş.", "kotu"),
              ("{ad} yalan söylemiş bana", "Güvenin sarsılmıştır, kolay değil.", "kotu"), ("{ad} ile barıştık", "Çok sevindim! İkinizin de omzundan yük kalkmıştır.", "yok"), ("{ad} doğum yaptı, teyze oldum", "Gözünüz aydın! Sağlıkla büyüsün.", "yok")],
    "merak": [("{konu} işine kuzenim girdi, çok memnun", "Denemiş birini tanımak iyi.", "iyi"), ("araştırmacı olmak isterdim küçükken", "Merakın duruyorsa geç değil; her gün bir soruya cevap aramak da araştırmacılıktır.", "yok"), ("{konu} konusunda {ad} ile tartıştık", "Fikir ayrılığı olur. İkiniz de haklı olduğunuz yanı söylerseniz konuşma yumuşar.", "yok"),
              ("internet kopunca ne yapacağımı şaşırıyorum", "Hepimiz alıştık. Böyle anlar için bir kitap ya da yürüyüş iyi bir yedek.", "yok"), ("çocuklar internette çok vakit geçiriyor", "Yasak yerine birlikte konan saat kuralı daha kolay tutuyor.", "fikir"), ("eskiden ansiklopedi karıştırırdık", "Aradığından fazlasını öğrenirdin, o sayfaların tadı ayrıydı.", "fikir"),
              ("{konu} bana hep zor gelmiştir", "İlk bakışta çok kişiye öyle geliyor. Küçük bir parçadan başlamak kolaylaştırır.", "yok"), ("{ad} her şeyi bildiğini sanıyor", "Yorucu olabiliyor. Bazen gülüp geçmek en kolayı.", "fikir")],
    "telefon": [("{uyg} beni çok oyalıyor", "Fark etmiş olman iyi. Günde belli bir saat ayırmak çoğu kişiye yarıyor.|Bunu görmen ilk adım. Bildirimleri kısmak da işe yarıyor.|Çoğumuz öyleyiz. Akşamları telefonu başka odaya bırakmak deneyebileceğin bir yol.", "yok"), ("{uyg_i} sildim, kafam rahatladı", "Güzel karar. Boşalan vakti neye ayırıyorsun?|İyi yapmışsın, rahatlaman da bunun işareti. Boşalan vakit neye gidiyor?|Cesur karar. Kafanın rahatlaması her şeye değer.", "yok"), ("telefonum düştü ama kırılmadı", "Ucuz atlatmışsın! Bir kılıf sonraki düşüşü de kurtarır.|Şanslıymışsın. Sağlam bir kılıf bir dahakine de korur.|Oh, iyi ki kırılmamış! Ekran koruyucu da ucuz bir sigorta sayılır.", "yok"),
                ("telefonun şarjı bitti, yolda kaldım dün", "Zor olmuştur. Çantada küçük bir taşınabilir şarj dursa rahat edersin.|Kötü bir an olmalı. Evden çıkmadan şarjı doldurmayı alışkanlık yapmak yardımcı olur.|Can sıkıcı. Yanında bir şarj kablosu taşımak bir dahakini kurtarır.", "yok"), ("{uyg} yüzünden {ad} ile konuşmaz olduk", "Ekran bazen araya giriyor. Bir çay içmeyi teklif etmek iyi bir başlangıç.|Telefon insanları uzaklaştırabiliyor. {ad} ile yüz yüze kısa bir buluşma iyi gelir.|Üzücü. Belki {ad} da aynı şeyi düşünüyordur; ilk adımı sen atabilirsin.", "yok"), ("iş mailleri akşam bile bitmiyor", "Yorucu. Akşam için bir kapanış saati koymak dinlenmeni kolaylaştırır.|İşin eve taşınması yorar. Akşam bildirimleri sessize almak işe yarayabilir.|Zor. Belli bir saatten sonra cevap vermeyeceğini söylemek sınır koyar.", "yok"),
                ("postacı bugün kapıyı iki kez çaldı", "Israrcıymış. Umarım güzel bir haber getirmiştir.|İki kez çaldıysa önemli bir şeydir. Umarım iyi haberdir.|Postacı kararlıymış! Kargo mu geldi yoksa?", "yok"), ("seninle konuşmak iyi geldi", "Bunu duymak güzel. Ne zaman istersen buradayım.|Sevindim. Konuşmak istediğinde yazman yeter.|Benim için de güzeldi. Aklına bir şey takılırsa buradayım.", "yok"), ("sen de yoruluyor musun hiç", "Ben yorulmuyorum ama sen yorulduysan biraz mola iyi gelir.|Benim yorgunluğum yok ama seninkini önemserim. Kısa bir mola nasıl olur?|Yorulmam ama sen yorgun görünüyorsan biraz dinlenmek iyi gelir.", "yok")],
    "hobi": [("{dil} öğrenmek istiyorum ama gözüm korkuyor", "Korkma, günde on dakikayla başla. Sık kullandığın yirmi cümle bile kapı açar.", "yok"), ("{dil} çok güzel bir dil bence", "Kulağa hoş geliyor. Sende ilgiyi ne uyandırdı?", "yok"), ("yurt dışında dil bilmeden bayağı zorlandım", "Zor olmuştur ama işaretle bile anlaşılıyor bazen.", "kotu"),
             ("kızım bugün {resim} çizmiş, duvara astık", "Ne tatlı! Duvarda görmek onu çok mutlu etmiştir.", "yok"), ("resim yapmayı hiç beceremem", "Güzel olması şart değil; çizmek zihni dinlendiriyor.", "fikir"), ("sergide {resim} tablosu gördüm", "Bir tablonun insanda iz bırakması güzel şey. Seni en çok ne etkiledi?", "yok"),
             ("en sevdiğim renk {renk}", "{renk} güzel seçim.", "fikir"), ("salonu {renk} boyadık, pişman olduk", "Boya her zaman yenilenir. {renk2} eşyalar biraz dengeleyebilir.", "yok"), ("yazılımcı olmak zor mu", "Başı biraz sabır istiyor. Küçük bir programın çalıştığını görünce devamı kolaylaşıyor.", "yok"),
             ("{ad} bütün gün kod yazıyor, gözleri bozuldu", "Ara vermesi iyi olur; sık sık uzağa bakmak gözü dinlendirir.", "yok"), ("{haber} benim için bir tutku", "Bir tutkusu olmak güzel şey. Nasıl başladı?", "yok")],
    "para": [("hesabı {ad} ödedi, mahcup oldum", "Bir dahaki sefere sen ısmarlarsın, ödeşirsiniz.|Mahcup olma, {ad} içten yapmıştır. Sıra sende olur.|Arkadaşlıkta olur böyle. Bir dahaki çayı sen ısmarlarsın.", "yok"), ("matematikten hep korkmuşumdur", "Çok kişi öyle. Günlük hayattan küçük hesaplarla başlayınca korku azalıyor.|Yalnız değilsin. Alışverişte kafadan toplama yapmak iyi bir alıştırma.|Korku çoğu zaman kötü bir öğretmenden kalır. Küçük adımlarla gider.", "yok"), ("{fiyat} lira bir ayakkabıya verilir mi", "Çok giyeceksen değebilir, bir kez giyeceksen pahalı. Bütçeni zorluyorsa bekle.|Kaç kez giyeceğine bağlı. Her gün giyeceksen değer, yoksa indirimi bekle.|Kaliteliyse uzun gider ama bütçeni zorlayacaksa acele etme.", "yok"),
             ("her şeyin fiyatı el yakıyor", "Öyle, insan alışverişe çıkmaya çekiniyor.|Haklısın, market fişine bakmak bile insanı yoruyor.|Öyle, aynı parayla eskisi kadar şey alınmıyor.", "kotu"), ("{ad} benden {fiyat} lira borç istedi, zor durumda kaldım", "Zor bir durum. Veremeyeceksen bunu açıkça ve kibarca söylemek arkadaşlığı korur.|İkilemde kalmışsın. Gücün yetmeyecekse dürüstçe söylemek en temizi.|Zor. Verebileceğin kadarını söylemek ya da kibarca hayır demek ikisi de olur.", "yok"), ("{coin} yüzünden {ad} çok para kaybetti", "Üzüldüm. Kaybetmeyi göze alamayacağın parayı böyle şeylere koymamak lazım.|Geçmiş olsun ona. Fiyatı çok oynayan şeylere yalnız kaybını kaldırabileceğin para konmalı.|Kötü olmuş. Bu işlerde kayıp çabuk büyüyor, {ad} biraz ara versin.", "yok"),
             ("babam {coin} diye bir şey duymuş, bana soruyor", "Ona dijital para olduğunu ve fiyatının çok oynadığını söyleyebilirsin.|Ona bunun bir dijital para olduğunu, fiyatının bir günde çok değişebildiğini anlatabilirsin.|Kısaca: internette alınıp satılan, fiyatı çok oynayan bir para. Babana dikkatli olmasını söyle.", "yok"), ("komşu bir internet sitesi açmış, çok hevesli", "Heves en büyük sermaye. Ne satıyormuş?|Ne güzel, hevesli olmak işin yarısı. Ne satıyormuş?|Kolay gelsin ona. Başlarda sabır lazım, ne iş yapıyormuş?", "yok"), ("reklamlardan bıktım usandım", "Haklısın, her yerde karşımıza çıkıyorlar.|Anlıyorum, nereye baksan bir reklam var.|Haklısın, bazen asıl içerikten fazla oluyorlar.", "fikir"),
             ("pazardan {urun} aldım, taşıyana kadar canım çıktı", "Ağır olmuştur. Tekerlekli pazar arabası çok işe yarıyor.|Kolların yorulmuştur. Bir dahakine tekerlekli çanta işini kolaylaştırır.|Pazar dönüşü hep böyle. Alışverişi iki seferde taşımak da olur.", "yok"), ("alışveriş yapmak bana terapi gibi", "Keyif alıyorsan ne güzel. Arada listesiz gezmek de hoş.|Sana iyi geliyorsa güzel. Bütçeyi aşmamak için küçük bir sınır koyabilirsin.|Gezmek bile insanı rahatlatıyor, anlıyorum.", "yok"), ("haberleri izleyince moralim bozuluyor", "Anlıyorum. Günde bir kez kısa bakıp kapatmak iyi gelebilir.|Haklısın, üst üste kötü haber yoruyor. Haberlere ayırdığın süreyi kısaltmak işe yarar.|Çok kişi öyle hissediyor. Sabah bir kez bakıp günü öyle geçirmek iyi gelebilir.", "yok"),
             ("sana bir haberim var, işe girdim", "Tebrikler! Çok sevindim, ne zaman başlıyorsun?|Harika haber, hayırlı olsun! Ne iş?|Çok sevindim, emeğin karşılığını almışsın. Hayırlı olsun!", "yok")],
}
DEGIL_E["benzer"] = [("{ad} ne demiş biliyor musun, çok güldüm", "Anlatsana, ben de gülerim.", "yok"), ("bugün iş yerinde neler oldu neler", "Merak ettim, anlat bakalım.", "yok"), ("haberlerde yine kötü şeyler vardı", "Üst üste gelince insanı yoruyor.", "kotu"),
                     ("{ad} bana hata yaptığımı söyledi", "Duymak zor gelmiştir. Sence haklı mıydı?", "yok"), ("bu yazıyı kim yazdıysa çok güzel yazmış", "İyi yazılmış bir şey okumak keyifli.", "fikir"), ("{coin} hakkında herkes konuşuyor", "Öyle, her yerde karşına çıkıyor.", "fikir"),
                     ("sen benim en iyi yardımcımsın", "Bunu duymak güzel, sağ ol.", "yok"), ("eskiden gazete okurduk kahvaltıda", "Güzel bir alışkanlıktı.", "fikir"), ("çevirmen olan bir arkadaşım var", "Güzel meslek, dil bilmek kapı açar.", "iyi"),
                     ("{haber} deyince aklıma çocukluğum geliyor", "Ne güzel, nasıl bir anıydı?", "yok"), ("{ad} yeni telefon almış, pek memnun", "Güle güle kullansın.", "iyi"), ("bütçemiz bu ay çok sıkıştı", "Zor bir ay olmuş. En çok hangi kalem zorladı?", "yok"),
                     ("vefalı olmak ne demek sence", "Bence zor günde de yanında durabilmek.", "fikir"), ("huzur ne demek unuttum", "Yorucu bir dönemden geçiyorsun belli ki.", "kotu"), ("fotoğraflarda hiç güzel çıkmıyorum", "Çoğumuz kendimize öyle bakıyoruz.", "fikir"),
                     ("bu dosya işleri beni bitirdi", "Kâğıt işi yorar. Biraz ara vermeyi dene.", "yok"), ("program yapmayı seven insanlara imreniyorum", "Plan herkese uymuyor; küçük bir liste de yeter.", "fikir"), ("sepet örmeyi babaannemden öğrendim", "Ne güzel bir el işi.", "iyi")]
DEGIL_E["dert"] = [("{ad} mesajıma cevap vermedi, canım sıkıldı", "Cevap beklemek yorucu. Belki yoğundur, biraz zaman ver.", "kotu"), ("{ad} yazdığımı okumuş ama dönmemiş, kırıldım", "Kırılman normal. Belki uygun bir anda sebebini sorarsın.", "kotu"),
                   ("müdürüm mesajıma dönmedi, gerildim", "Beklemek geriyor insanı. Çoğu zaman sebebi yoğunluk oluyor.", "kotu"), ("{coin} hiç ilgimi çekmiyor", "Herkesin merakı ayrı, zorunda değilsin.", "fikir"),
                   ("kripto işlerine aklım ermiyor", "Karışık bir alan, yalnız değilsin.", "fikir"), ("kripto parayı sevmiyorum, kumar gibi geliyor", "Temkinli olman anlaşılır.", "fikir"), ("{haber} haberlerinden soğudum artık", "Ara vermek bazen iyi geliyor.", "fikir"),
                   ("{konu} bana göre değil", "Herkese uymaz, haklısın.", "fikir"), ("{ad} ile mesajlaşmak beni yoruyor", "Biraz mesafe koymak iyi gelebilir.", "kotu"), ("çeviri dersinden hiç hoşlanmazdım", "Zorla okutulan ders kolay sevilmiyor.", "fikir"),
                   ("{uyg} yüzünden uykumdan oluyorum", "Ekranı erken bırakmak zor ama işe yarıyor.", "yok"), ("resim yapmayı beceremem ben", "Kimse güzel çizerek başlamıyor.", "fikir"), ("alarm kurmaktan bıktım, tatil olsa", "Tatil iyi gelirdi. Az kaldı mı?", "yok"),
                   # 2027-01-01: not ya da hatırlatıcı sözü geçen dert cümlesi arama/liste emri değildir
                   ("not tutmayı bir türlü beceremedim", "Çok kişi öyle. Tek bir yere, kısa yazmak alışkanlığı kolaylaştırır.", "fikir"), ("defterim karmakarışık, hiçbir şey bulamıyorum", "Karışınca insan vazgeçiyor. Sayfa başına tarih yazmak epey işe yarar.", "kotu"),
                   ("yazdıklarım hep dağınık kalıyor", "Tek bir yer seçmek ilk adım olabilir.", "fikir"), ("hatırlatıcılar çoğaldı, bunaldım", "Fazlası insanı yoruyor. Önemli olanları ayırmak rahatlatır.", "kotu"),
                   ("notlarıma hiç bakmıyorum aslında", "Olur öyle. Haftada bir göz atmak yeter.", "fikir"), ("alarmlarım beni çok geriyor", "Haklısın, sürekli çalan ses insanı geriyor.", "kotu")]
DEGIL_E["iptal"] = [("{olay} iptal oldu, çok üzüldüm", "Üzülmekte haklısın, hevesin kursağında kalmıştır.", "kotu"), ("{olay_i} ertelediler, planım bozuldu", "Plan bozulunca insanın canı sıkılıyor.", "kotu"),
                    ("işleri hep son güne erteliyorum, kötü huy", "Çok kişide var. Küçük bir parçayla başlamak işe yarıyor.", "fikir"), ("eski fotoğrafları silmeye kıyamıyorum", "Anlıyorum, her birinde bir anı var.", "yok"),
                    ("{ad} beni hayatından sildi galiba", "Bunu hissetmek zor. Konuşma şansınız oldu mu?", "yok"), ("bazı anıları kafamdan silebilsem keşke", "Ağır bir yük gibi duruyor. Anlatmak istersen dinliyorum.", "yok"),
                    ("tatili iptal etmek zorunda kaldık", "Çok yazık. Umarım başka bir zaman gidersiniz.", "yok"), ("düğünü ileri bir tarihe aldılar", "Belki böylesi daha rahat olur.", "yok"), ("{olay} ertelenince rahatladım açıkçası", "Bazen ertelenmesi iyi geliyor.", "yok"),
                    ("{ad} her buluşmayı son dakika iptal ediyor", "Bu yıpratıcı. Ona nasıl hissettirdiğini söyledin mi?", "yok"), ("alarmı kapatıp geri uyumuşum", "Bedenin dinlenmek istemiş demek ki.", "yok"), ("ameliyatım ertelendi, gerginim", "Beklemek yorucu, gerginliğin çok doğal.", "kotu"),
                    ("hatırlatmaya gerek yok, ben unutmam öyle şeyi", "Hafızana güveniyorsun, ne güzel.", "yok"), ("randevu almak için saatlerce telefonda bekledim", "Sabır isteyen bir iş, geçmiş olsun.", "kotu"),
                    # 2027-01-01 (araç seçici yalnız kendi verisiyle: "vazgeçtim" bir kaydı iptal etme emri değildir, konuşmayı kapatır)
                    ("yok yok, boş ver", "Tamam, bir şey yapmıyorum.", "yok"), ("hayır, gerek kalmadı", "Peki, bıraktım.", "yok"), ("vazgeç, öyle kalsın", "Tamam, dokunmuyorum.", "yok"),
                    ("istemiyorum artık, sağ ol", "Peki, bir şey yapmadım.", "yok"), ("neyse, sonra bakarız", "Olur, ne zaman istersen.", "yok"), ("hayır teşekkürler, lazım değil", "Tamam, gerekirse söylersin.", "yok"),
                    ("yok canım, fikrimi değiştirdim", "Sorun değil, bir şey yapmadım.", "yok"), ("tamam tamam, boşverdim", "Peki, öyle kalsın.", "yok"), ("hayır, öyle bir şey istemedim", "Anladım, bir şey yapmıyorum.", "yok")]
DEGIL_S: list[tuple[str, str]] = [
    ("{ad} dün hatırlatma yapmasa {v_meyi} unutacaktım", ""), ("{olay} için bütün gece uyuyamadım", ""), ("bizimkiler {etiket} yüzünden {dk} dakika kavga etti", ""), ("müdür notlarımı beğenmiş, havalara uçtum", ""),
    ("{ad} eski mesajlarımızı saklamış, içim ısındı", ""), ("{uyg} çıkmadan önce hayat daha sakindi", ""), ("{dil} şarkı dinlemek bana huzur veriyor", ""), ("dedem resim çizerdi, ellerini özledim", ""),
    ("{coin} konuşan insanlardan kaçıyorum", ""), ("arama motoru olmasa ödev nasıl yapılırdı düşünemiyorum", ""), ("{konu} meraklısı bir komşumuz vardı, taşındı", ""), ("hesapta olmayan bir misafir geldi dün", ""),
]
# ------------------------------------------------------------------ zorunlu bilgi eksik: (istek, sorulacak soru)
EKSIK_E = [("{v_meyi} hatırlat", "Ne zaman hatırlatayım?"), ("hatırlatma kurar mısın", "Neyi, ne zaman hatırlatayım?"), ("{olay} var, takvime yaz", "Hangi gün, saat kaçta?"), ("süre tut", "Kaç dakika tutayım?"),
           ("{ad_e} mesaj yazalım", "{ad_e} ne yazayım?"), ("bir resim çiz bana", "Ne çizeyim?"), ("şunu çevirir misin", "Hangi cümleyi, hangi dile çevireyim?"), ("bir araştırma yap benim için", "Hangi konuyu araştırayım?"),
           ("{coin} için alarm kur", "Hangi fiyatta haber vereyim, üstüne çıkınca mı altına inince mi?"), ("bir not alalım", "Ne yazayım?"), ("mail atmam lazım birine", "Kime göndereyim ve ne yazayım?"),
           ("reklam bütçemi hesapla", "Bütçen ne kadar, tıklama başına kaç lira?"), ("sitemi kontrol et", "Sitenin adresi ne?"), ("bir uygulama aç", "Hangi uygulamayı açayım?"), ("{olay_i} ertele", "Hangi güne ya da saate alayım?"),
           ("bana alarm kursana", "Neyi, ne zaman hatırlatayım?"), ("bir hatırlatma ekle", "Neyi, ne zaman hatırlatayım?"), ("hatırlatıcı oluştur benim için", "Neyi, ne zaman hatırlatayım?")]  # 2027-01-01
EKSIK_S = [("{olay} varmış, ajandaya işleyelim", ""), ("{etiket} için geri sayım istiyorum", ""), ("{ad} haber bekliyor, yaz ona", ""), ("{v_meyi} aklıma getir olur mu", ""), ("bana bir görsel hazırlasana", "")]

# ------------------------------------------------------------------ durum (açılış) ve üslup
ACILIS_E = ["işten yeni çıktım", "çocukları yeni uyuttum", "elim hamur içinde", "otobüsteyim, gürültü var", "bugün çok koşturdum", "misafir geldi gelecek", "kahvemi aldım oturdum", "arabadayım, yazamıyorum pek", "sabahtan beri ayaktayım",
            "toplantıya giriyorum birazdan", "yağmura yakalandım", "annemdeyim şu an", "pazardan dönüyorum", "ders arası", "gözlüğüm yanımda değil", "kafam çok dağınık", "bir dakikam var", "evde kimse yok", "yemek ocakta", "hastane sırasındayım",
            "bayram telaşı işte", "uykum kaçtı", "köye geldim, çekim az", "nöbetteyim", "torunlar burada", "bahçedeyim, ellerim toprak", "spordan geldim", "vapur bekliyorum", "taşınma işi canımı çıkardı", "kedi kucağımda uyudu, kıpırdayamıyorum",
            "dükkânı yeni açtım", "fırında sıra bekliyorum", "sınav haftasındayım", "komşu kahveye çağırdı", "servis gecikti"]
ACILIS_S = ["tıraş oluyorum", "asansörde kaldım sanıp korktum", "kuaförde boya bekliyorum", "tarladan yeni döndüm", "halı yıkıyorum", "trenin kalkmasına az var", "bebek kucağımda", "gece vardiyası bitti"]
# (ad, önce, sonra, yazım bozulsun mu)
USLUP = [("sade", [""], [""], False), ("genc", ["kanka ", "ya ", "hocam ", "bro "], [" ya", " hadi", "", " be"], True), ("yasli", ["evladım ", "kızım ", "oğlum ", "yavrum "], [" kolaysa", " sağ olasın", ""], False),
         ("aceleci", ["çabuk ", "hemen ", "acele "], ["", " hızlıca"], True), ("kibar", ["rica etsem ", "müsaitsen "], [" lütfen", " çok sevinirim", " teşekkür ederim"], False), ("dusunur", ["şey ", "bir dakika, hah, ", "nasıl desem, "], ["", " işte"], False),
         ("seslenir", ["Orion ", "Orion, ", "hey Orion "], ["", ""], False), ("yorgun", ["of ", "offf "], [" artık", ""], True)]
# Sohbet cümlesinde istek sözü ("lütfen", "hemen") olmaz
USLUP_SOHBET = [("sade", [""], [""], False), ("genc", ["kanka ", "ya ", "hocam "], ["", " ya"], True), ("yasli", ["evladım ", "kızım ", "oğlum "], [""], False), ("dusunur", ["şey ", "nasıl desem, "], [""], False),
                ("seslenir", ["Orion ", "Orion, "], [""], False), ("yorgun", ["of ", "offf "], [""], True)]
_FOLD = str.maketrans("şçğıöü", "scgiou")
_SLOT = re.compile(r"(\{[a-z0-9_]+\})")


def _kur(sablon: str, s: _Slot, yaz: bool, g: random.Random) -> str:
    """Şablonu doldurur; telefon yazımı yalnız şablonun kendi sözlerine uygulanır (içerik ve adlar aynen kalır)"""
    fold = yaz and g.random() < 0.5
    out = []
    for p in _SLOT.split(sablon):
        if _SLOT.fullmatch(p):
            out.append(s.yazi(p[1:-1]))
        elif yaz:
            for a, b in (("bir ", "bi "), ("değil", "diil"), ("var mı", "varmı"), (" misin", "misin"), (" mısın", "mısın")):
                if g.random() < 0.4:
                    p = p.replace(a, b)
            out.append(p.translate(_FOLD) if fold else p)
        else:
            out.append(p)
    return "".join(out)


def _cumle(sablon: str, s: _Slot, g: random.Random, sinav: bool, uslup: list = USLUP) -> str:
    _, once, sonra, yaz = g.choice(uslup)
    x = _kur(sablon, s, yaz, g)
    son = g.choice(sonra)
    x = g.choice(once) + x
    if son and not re.search(r'[:"/]|\d$', sablon[-14:]) and not re.search(r"\{(not|soz|kontrol|reklam|hafiza|sayfa|urun_2|repois|t|resim)\}$", sablon):
        x += son
    if g.random() < 0.45:
        ac = g.choice(ACILIS_S if sinav else ACILIS_E)
        x = f"{ac}{g.choice([', ', '. ', '; ', ' '])}{x}" if g.random() < 0.85 or sablon.endswith("}") else f"{x}, {ac}"
    if g.random() < 0.35:
        x = _buyuk(x)
    if g.random() < 0.3 and re.search(r"\b(mı|mi|mu|mü|ne|kaç|hangi\w*|neler|kimler?|nasıl)\b", sablon):
        x += "?"
    return re.sub(r"\s+", " ", x).strip()


def _buyuk(x: str) -> str:
    """Cümle başı büyük harf; adres ve depo adına dokunmaz"""
    return x if "/" in x.split(" ")[0] else x[:1].replace("i", "İ").upper() + x[1:]


def _args(kalip: dict, s: _Slot) -> dict:
    out = {}
    for k, v in kalip.items():
        if isinstance(v, str) and re.fullmatch(r"\$[a-z0-9]+", v):
            x = s.deger(v[1:])
            out[k] = str(x) if k == "cpc" else x
        elif isinstance(v, str) and "$" in v:
            out[k] = re.sub(r"\$([a-z0-9]+)", lambda m: str(s.deger(m.group(1))), v)
        else:
            out[k] = v
    return out


def gecerli(cmd: str, args: dict) -> bool:
    try:
        validate_request({"v": 1, "id": "g", "cmd": cmd, "args": args})
        return True
    except ProtocolError:
        return False


def _norm(q: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", "", q.replace("İ", "i").lower().translate(_FOLD)).strip()


@lru_cache(maxsize=1)
def sinav_cumleleri() -> frozenset:
    """Bütün sınav dosyalarının ve kıyas listelerinin cümleleri: eğitime girmez"""
    out: set[str] = set()
    cm = SHARED / "core-model"
    for p in [*cm.glob("*sinav*.jsonl"), cm / "blind-eval.jsonl", cm / "handwritten-eval.jsonl", cm / "cognitive-exam.jsonl"]:
        if p.exists():
            for x in p.read_text(encoding="utf-8").splitlines():
                if x.strip():
                    o = json.loads(x)
                    out |= {_norm(str(o[k])) for k in ("src", "soru", "q", "text", "tr", "input") if isinstance(o.get(k), str)}
    for p in (SHARED.parent / "tools" / "kiyas").glob("*.txt"):
        out |= {_norm(x.split("|")[-1]) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()}
    return frozenset(x for x in out if len(x) >= 6)


def _satir(kind: str, turns: list[list[str]], extra: dict | None = None) -> dict | None:
    if any(clean_pair(q, a) is None or _norm(q) in sinav_cumleleri() for q, a in turns):
        return None
    return {"turns": turns, "source": SOURCE, "kind": kind, "license": LICENSE, "training_allowed": True, **(extra or {})}


# Serbest metin istemeyen komutlarda komut beyninin kendi cümle dilbilgisi de kullanılır (söyleyiş sayısı kat kat artar)
DILBILGISI = {"help", "reminder.list", "self.status", "skill.list", "app.list", "health.check", "memory.recall", "self.advise", "calendar.list", "market.crypto",
              "file.summarize", "mail.check"}


def _dilbilgisi(g: random.Random, cmd: str) -> tuple[str, dict] | None:
    q, args = datagen.grammar_example(g, cmd, "train")
    if "provider" in args or re.search(r"'d[ae]n mail|güncelle\b|ertesi gün|uygulamalarımı göster", q):
        return None
    return q.replace("{", "").replace("}", ""), args


def is_satiri(g: random.Random, cmd: str, sinav: bool = False) -> tuple[dict, dict] | None:
    """(satır, altın çağrı) — iş var"""
    ajan, kalip, egitim, sin, soz = g.choice(IS[cmd])
    s = _Slot(g, sinav)
    hazir = _dilbilgisi(g, cmd) if not sinav and cmd in DILBILGISI and g.random() < 0.5 else None
    if hazir:
        egitim, kalip, soz = [hazir[0]], hazir[1], [x for x in soz if "{" not in x] or ["Bakıp hemen söylüyorum, onayın yeterli."]
    sablon = g.choice(sin if sinav else egitim)
    q = _cumle(sablon, s, g, sinav)
    args = _args(kalip, s)
    if not gecerli(cmd, args):
        return None
    lead = _kur(g.choice(soz), s, False, g)
    lead = _buyuk(lead)
    turns = [[q, f"{satir(cmd, args)}\n{lead}"]]
    if not sinav and g.random() < 0.2:  # önce sohbet, sonra iş: konuşmanın ortasında gelen isteği yakalamak
        d = degil_satiri(g, g.choice(sorted(DEGIL_E)))
        if d:
            turns = d["turns"] + turns
    r = _satir(f"telefon-{ajan}-{cmd.replace('.', '_')}", turns)
    return (r, {"cmd": cmd, "args": args}) if r else None


def degil_satiri(g: random.Random, konu: str) -> dict | None:
    q, a, tur = g.choice(DEGIL_E[konu])
    a = g.choice(a.split("|"))  # 2026-12-28: aynı cevap sınırında eriyordu; aynı anlamın farklı söyleyişleri
    s = _Slot(g, False)
    q = _cumle(q, s, g, False, USLUP_SOHBET)
    a = _kur(a, s, False, g) + (" " + g.choice(DEVAM[tur]) if g.random() < 0.7 else "")
    return _satir(f"telefon-degil-{konu}", [[q, _buyuk(a.strip())]])


def eksik_satiri(g: random.Random) -> dict | None:
    q, a = g.choice(EKSIK_E)
    s = _Slot(g, False)
    return _satir("telefon-eksik", [[_cumle(q, s, g, False), _kur(a, s, False, g)]])


def isler_rows(d: dict, n: int = N_TUR) -> list[dict]:
    """İlçe başına her komuttan, her "iş değil" konusundan ve eksik bilgiden n satır (kendi tohumu)"""
    g = random.Random(f"{d['seed']}-isler")
    out: list[dict] = []
    for cmd in sorted(IS):
        out += [x[0] for x in (is_satiri(g, cmd) for _ in range(n * len(IS[cmd]))) if x]
    # 2027-01-02 (O13 karnesi: iş olmayan sözde %92 yanlış İş): "iş değil" satırları dört katı
    for konu in sorted(DEGIL_E):
        out += [x for x in (degil_satiri(g, konu) for _ in range(n * N_DEGIL)) if x]
    return out + [x for x in (eksik_satiri(g) for _ in range(n * 3)) if x]


def kapsanan() -> set[str]:
    return set(IS)


def eksik_komutlar() -> set[str]:
    """Şemada olup burada dersi olmayan komutlar ("ask" bir iş değildir)"""
    return set(load_schema().commands) - kapsanan() - {"ask"}


def isler_sinavi(n: int = 80, seed: int = 7) -> list[dict]:
    """Sınav: yalnız sınavda geçen istek biçimleri, içerikler ve açılışlar. n iş + n//2 "iş yok" (benzer söz ya da eksik bilgi)"""
    g = random.Random(f"isler-sinavi-{seed}")
    taban = {"alan": "telefon", "bilgi": None, "gecmis": [], "beklenen": [], "biri": [], "yasak": [], "ajan": "mike", "bakis": "capa"}
    out, seen, cmds, i = [], set(), sorted(IS), 0
    g.shuffle(cmds)
    while len(out) < n:
        cmd = cmds[i % len(cmds)]
        i += 1
        x = is_satiri(g, cmd, True)
        if not x or x[0]["turns"][0][0] in seen:
            continue
        r, gold = x
        q, a = r["turns"][0]
        seen.add(q)
        out.append({**taban, "tur": "telefon-is", "soru": q, "altin": a, "is": gold, "ajan": r["kind"].split("-")[1]})
    yok = [("telefon-degil", q) for q, _ in DEGIL_S] + [("telefon-eksik", q) for q, _ in EKSIK_S]
    for j in range(n // 2):
        tur, sablon = yok[j % len(yok)]
        while True:  # karne soru metniyle eşlenir; aynı soru iki kez sorulmaz
            q = _cumle(sablon, _Slot(g, True), g, True, USLUP if tur == "telefon-eksik" else USLUP_SOHBET)
            if q not in seen:
                break
        seen.add(q)
        out.append({**taban, "tur": tur, "soru": q, "altin": "", "is_yok": True})
    return out


def isler_karnesi(items: list[dict], answers: list[str]) -> dict:
    """is: işi doğru komutla verme (ve argüman puanı); yok: iş olmayan cümlede İş satırı yazmama oranı"""
    from .kopru import cagri
    from .sinav_salonu import score_is
    isler = [(score_is(it["is"], a), (cagri(a or "") or ("",))[0] == it["is"]["cmd"]) for it, a in zip(items, answers) if it.get("is")]
    yok = [bool((a or "").strip()) and "İş:" not in a for it, a in zip(items, answers) if it.get("is_yok")]
    ort = lambda v: round(sum(v) / len(v), 3) if v else None  # noqa: E731
    return {"is_n": len(isler), "komut": ort([k for _, k in isler]), "is": ort([p for p, _ in isler]), "yok_n": len(yok), "yok": ort(yok)}
