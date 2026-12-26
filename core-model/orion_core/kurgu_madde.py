"""Madde okuma (2026-12-26; sahibin isteği: "Vikipedi sınavının sonucuna göre okuma derslerini güçlendir, Vikipedisiz yola
devam edeceğiz"). Aile "madde", okuma grubu.

Ölçüm (Vikipedi sınavı, O10, 139 gerçek soru × kapalı/sayfa/ters): sayfa verilince %74, sayfa değiştirilince %53. Yanlışların
çoğu ezber değil "başka" (ne sayfadaki ne gerçek değer); dört kalıp:
  - doğum yılı sorusuna ÖLÜM yılı ("Jane Austen 1817 yılında doğdu"): (d. … – ö. …) parantezinde ilişkiyi seçemiyor
  - "X hangi ülkede?" sorusuna şehrin kendisi ya da başkent ("Halep'te.", "Göteborg'un başkenti Stockholm")
  - başkent sayfa değişince ezber ("Finlandiya'nın başkenti Helsinki"); başkent ile en kalabalık şehri karıştırma
  - yazar: sayfada geçmeyen ad uydurma ("Hayvan Çiftliği, Kemal Tahir tarafından yazıldı"); yazar/çevirmen ayrımı
Bu ders gerçek sayfalara benzeyen YOĞUN sayfalar kurar (ansiklopedi maddesi, haber, rehber, forum): aynı türden birkaç değer
(iki yıl, üç şehir, iki ülke, iki kişi) durur ve soru ilişkiyle seçilir. Her soru İKİZDİR: ikinci sayfada aynı değerler rol
değiştirir (birinin doğum yılı ötekinin ölüm yılı, başkent ile en büyük şehir yer değiştirir, yazar ile çevirmen); soruya bakarak
cevap bulunamaz. Cevap kısa ve yalnız sorulan değeri söyler, öteki değerleri tekrar etmez.

  madde-dogum    doğum yılı / doğum yeri (ölüm ve ödül yılı, ölüm yeri tuzak)
  madde-baskent  başkent (en kalabalık şehir, eski başkent, diğer şehirler tuzak)
  madde-ulke     şehir hangi ülkede (komşu ülke, eski adın dili tuzak)
  madde-yazar    kitabı kim yazdı (çevirmen, çizer, uyarlayan yönetmen tuzak)
  madde-yok      sorulan ilişki sayfada yok → "sayfada yazmıyor", ötekini söylemez; ikizi: yazıyor
  madde-gercek   ezbere karşı: gerçek bir ülke/şehir adı, sayfada başka değer → "Bulduğum sayfaya göre …" (sayfa ne diyorsa)

Konu adları çoğunlukla hecelerden uydurulur (ezberlenecek bilgi yok); değerler gerçek yer adları olabilir ("başkenti Atina olan
Zarlor"): beyin "Atina → Yunanistan" bağına değil sayfaya bakmayı öğrenir. Vikipedi'den hiçbir metin girmez. Sınav başka hece ve
başka gerçek adlarla kurulur (`kurgu_ters.okuma_sinavi`); Vikipedi sınavının (vikipedi_sinavi.py) konuları hiç kullanılmaz.
Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random

from .knowledge_line import MAX_LINE, PREFIX
from .vikipedi_sinavi import BASKENT, ULKE, uydur

ROOM = MAX_LINE - len(PREFIX)
N_CIFT = 38  # ilçe başına her türden ikiz sayısı (2026-12-26: 12 → 38; 12 ile pay %2,5 kaldı, hedef %8)

HECE = ["zar", "lor", "mev", "tir", "ven", "sol", "nel", "pin", "rus", "tem", "gol", "fir", "mir", "cel", "dor", "yel", "kas", "bel", "nar", "sen"]
S_HECE = ["ta", "vor", "lin", "ke", "sum", "ral", "do", "fen", "mu", "rek", "sa", "nil"]  # yalnız sınav

AD = ["Ayşe", "Mehmet", "Elif", "Kerem", "Zeynep", "Murat", "Selin", "Emre", "Nesrin", "Tarık", "Leyla", "Orhan", "Derya", "Cemil",
      "Hana", "Viktor", "Lena", "Pavel", "Clara", "Jonas", "Marta", "Tomas", "Irene", "Oskar"]
S_AD = ["Nilgün", "Kaan", "Sibel", "Adrian", "Greta", "Ruben"]
MESLEK = ["şair", "ressam", "besteci", "mimar", "kimyager", "romancı", "fotoğrafçı", "heykeltıraş", "gökbilimci", "çevirmen",
          "tiyatro oyuncusu", "matematikçi"]
ODUL = ["ulusal şiir ödülünü", "onur madalyasını", "büyük resim ödülünü", "yılın bilim insanı ödülünü", "kültür ödülünü"]
AY = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
# değer olarak gerçek yer adları (konu değil): beyin adın ezberdeki bağına değil sayfaya bakar
SEHIR = ["Kars", "İzmir", "Bursa", "Trabzon", "Konya", "Sivas", "Edirne", "Mardin", "Rize", "Antalya", "Atina", "Helsinki", "Lizbon",
         "Viyana", "Oslo", "Kahire", "Tokyo", "Lima", "Dublin", "Prag", "Varşova", "Bükreş", "Sofya", "Tiflis", "Bakü", "Roma",
         "Madrid", "Berlin", "Seul", "Hanoi", "Rabat", "Ottawa", "Bern", "Riga", "Zagreb", "Tahran", "Şam", "Amman", "Manila", "Kiev"]
ULKE_AD = ["Fransa", "Portekiz", "Almanya", "İtalya", "İspanya", "Polonya", "Belçika", "Hollanda", "İsveç", "Norveç", "Japonya",
           "Güney Kore", "Hindistan", "Çin", "Avustralya", "Kanada", "Brezilya", "Mısır", "Fas", "Suriye", "Irak", "İran",
           "Özbekistan", "Gürcistan", "Ukrayna", "Yunanistan", "Bulgaristan", "Avusturya", "İsviçre", "Macaristan", "Romanya",
           "Şili", "Meksika", "Tunus", "Kenya", "Peru", "Finlandiya", "Danimarka", "İrlanda", "Arjantin"]
YON = ["kuzey", "güney", "doğu", "batı", "kuzeybatı", "güneydoğu", "orta"]
SIFAT = ["Sessiz", "Kırık", "Uzak", "Mavi", "Son", "Gizli", "Yorgun", "Eski", "Dar", "Sisli", "Yalnız", "Kayıp"]
ISIM = ["Liman", "Saat", "Bahçe", "Köprü", "Ayna", "Fener", "Kuyu", "Pencere", "Yolcu", "Deniz", "Kapı", "Mektup"]
S_ISIM = ["Rüzgâr", "Vagon", "Kule"]
YAYIN = ["Çınar", "Kum", "Mavi Kalem", "Kuzey", "Pusula"]
# ezbere karşı (madde-gercek): Vikipedi sınavında OLMAYAN gerçek konular; son üçü yalnız sınavda
_SINAV_U = {u for u, _ in BASKENT}
_SINAV_S = {s for s, _ in ULKE}
G_ULKE = [u for u in ["Şili", "Bolivya", "Ekvador", "Uruguay", "Paraguay", "Meksika", "Tunus", "Cezayir", "Senegal", "Tanzanya", "Moğolistan",
                      "Nepal", "Bangladeş", "Malezya", "Kamboçya", "İzlanda", "Estonya", "Letonya", "Litvanya", "Slovakya", "Slovenya",
                      "Arnavutluk", "Moldova", "Ermenistan", "Kırgızistan", "Umman", "Katar", "Lübnan", "Panama", "Jamaika"] if u not in _SINAV_U]
G_SEHIR = [s for s in ["Lille", "Bordo", "Köln", "Dresden", "Torino", "Bologna", "Valensiya", "Malaga", "Gdansk", "Utrecht", "Malmö",
                       "Kyoto", "Nagoya", "Daegu", "Kalküta", "Melbourne", "Vancouver", "Montreal", "Leipzig", "Graz", "Cenevre",
                       "Debrecen", "Kaunas", "Tartu", "Aarhus", "Tampere", "Bilbao", "Nantes", "Antwerp", "Brno"] if s not in _SINAV_S]

YOK = ["Bulduğum sayfada {k} yazmıyor; uydurmak istemem.", "Sayfada {k} geçmiyor, o yüzden bilemem.", "Okuduğum sayfa {k} konusunda bir şey demiyor."]


def ek(soz: str, e: str) -> str:
    """Kesmeli ek, sözün söylenişine uyar: ek("Lima", "dır") → "'dır", ek("1931", "de") → "'de" """
    return "'" + uydur(soz, e)


def _hece(g: random.Random, sinav: bool) -> str:
    return "".join(g.sample(S_HECE if sinav else HECE, g.choice([2, 2, 3]))).capitalize()


def _kisi(g: random.Random, sinav: bool) -> str:
    return f"{g.choice(S_AD if sinav else AD)} {_hece(g, sinav)}"


def _tarih(g: random.Random, y: int) -> str:
    return f"{g.randint(1, 28)} {g.choice(AY)} {y}"


def _sayfa(g: random.Random, asil: list[str], dolgu: list[str]) -> str:
    """Asıl cümle başta (maddeler öyle başlar) ya da karışık; sığmazsa dolgu düşer, asıl hiç düşmez"""
    dolgu = list(dolgu)
    g.shuffle(dolgu)
    while True:
        ps = asil[:1] + sorted(asil[1:] + dolgu, key=lambda _: g.random()) if g.random() < 0.7 else sorted(asil + dolgu, key=lambda _: g.random())
        s = " ".join(ps)
        if len(s) <= ROOM or not dolgu:
            return s
        dolgu.pop()


YOK_IZ = ["yazmıyor", "geçmiyor", "bir şey demiyor", "bilemem", "bulamadım"]


def _row(bilgi, q, a, kind, isaret, yasakli):
    """Sayfada yoksa (isaret boş) cevap "yazmıyor" türünden bir söz taşımalı (sınav puanı `biri`)"""
    from .kurgu_ters import _row as r
    if not bilgi or len(bilgi) > ROOM or any(y in a for y in yasakli):
        return None
    return r(bilgi, q, a, kind, isaret, yasakli, () if isaret else YOK_IZ)


# ------------------------------------------------------------------ doğum: (d. … – ö. …)
def _dogum_sayfa(g, ad, meslek, d, o, yd, yo, tuzak, var_dogum=True):
    """d/o: yıllar; yd/yo: yerler. var_dogum=False ise doğum bilgisi sayfada yok (madde-yok)"""
    if var_dogum:
        asil = g.choice([
            f"{ad} (d. {_tarih(g, d)}, {yd} – ö. {_tarih(g, o)}, {yo}), {meslek}.",
            f"{ad} ({d}, {yd} - {_tarih(g, o)}, {yo}), {meslek}.",
            f"{ad} (doğum: {_tarih(g, d)}; ölüm: {_tarih(g, o)}), {yd} doğumlu {meslek}.",
            f"{ad}, {d} yılında {yd}{ek(yd, 'da')} doğdu; {o} yılında {yo}{ek(yo, 'da')} öldü. Bir {meslek}.",
            f"{yo}{ek(yo, 'da')} {o} yılında hayatını kaybeden {meslek} {ad}, {d} yılında {yd}{ek(yd, 'da')} doğmuştu.",
        ])
    else:
        asil = g.choice([f"{ad} (ö. {_tarih(g, o)}, {yo}), {meslek}.", f"{meslek.capitalize()} {ad}, {o} yılında {yo}{ek(yo, 'da')} öldü."])
    dolgu = [f"{tuzak} yılında {g.choice(ODUL)} aldı.", f"İlk eseri {tuzak} yılında yayımlandı.",
             f"Gençliğinde {g.choice(SEHIR)} ve {g.choice(SEHIR)} arasında gidip geldi.", "Eserleri birçok dile çevrildi.",
             "Hayatı bir belgesele konu oldu."]
    return _sayfa(g, [asil], dolgu[:4])


def dogum_cift(g: random.Random, sinav: bool = False) -> list:
    """İkiz: ilk sayfanın doğum yılı ikinci sayfada ÖLÜM yılıdır (ya da doğum yeri ölüm yeri)"""
    ad, meslek = _kisi(g, sinav), g.choice(MESLEK)
    y0 = g.randint(1650, 1840)  # ömür 40-90 yıl: en geç ölüm 2020
    y1 = y0 + g.randint(40, 90)
    y2 = y1 + g.randint(40, 90)
    a, b, c = g.sample(SEHIR, 3)
    if g.random() < 0.65:  # yıl
        q = g.choice(["{x} hangi yılda doğdu?", "{x} ne zaman doğdu?", "{x} kaç yılında doğmuş?", "{x} doğum yılı kaç?"]).format(x=ad)
        out = []
        for d, o, sayfa_d in ((y1, y2, a), (y0, y1, b)):
            tz = d + g.randint(18, 30)  # ilk eser / ödül yılı
            p = _dogum_sayfa(g, ad, meslek, d, o, sayfa_d, c, tz)
            cevap = g.choice([f"{ad} {d} yılında doğmuş.", f"Sayfaya göre {d} yılında doğdu.", f"{d} yılında doğdu."])
            out.append(_row(p, q, cevap, "madde-dogum", [str(d)], [str(x) for x in (o, tz)]))
        return out
    tuzak = y1 + g.randint(18, 30)
    q = g.choice(["{x} nerede doğdu?", "{x} hangi şehirde doğmuş?", "{x} doğduğu yer neresi?"]).format(x=ad)
    out = []
    for dy, oy in ((a, b), (b, a)):  # doğum yeri ↔ ölüm yeri
        p = _dogum_sayfa(g, ad, meslek, y1, y2, dy, oy, tuzak)
        cevap = g.choice([f"{ad} {dy}{ek(dy, 'da')} doğmuş.", f"Sayfaya göre doğum yeri {dy}."])
        out.append(_row(p, q, cevap, "madde-dogum", [dy], [oy]))
    return out


# ------------------------------------------------------------------ başkent
def _baskent_sayfa(g, u, bas, buyuk, eski, diger, var=True):
    ui = u + ek(u, "ın")
    asil = []
    if var:
        asil.append(g.choice([
            f"{u}, {g.choice(YON)} kesimde yer alan bir ülkedir. Başkenti {bas}{ek(bas, 'dır')}; en kalabalık şehri ise {buyuk}.",
            f"Başkenti {bas} olan {u}, {g.randint(2, 90)} milyonluk nüfusuyla bölgenin büyük ülkelerindendir. En büyük şehri {buyuk}{ek(buyuk, 'dır')}.",
            f"{ui} yönetim merkezi ve başkenti {bas}{ek(bas, 'dır')}. Nüfusun yarısı {buyuk} metropol bölgesinde yaşar.",
            f"{ui} başkenti {bas}{ek(bas, 'da')} yapılan toplantıya en büyük şehir {buyuk}{ek(buyuk, 'ın')} belediye başkanı da katıldı.",
        ]))
    else:
        asil.append(g.choice([f"{ui} en kalabalık şehri {buyuk}{ek(buyuk, 'dır')}.", f"{u}, {g.choice(YON)} kesimde yer alan bir ülkedir; en büyük şehri {buyuk}."]))
    dolgu = [f"{eski}, {g.randint(15, 19)}. yüzyıla kadar ülkenin başkentiydi.", f"Diğer büyük şehirleri {diger[0]} ve {diger[1]}{ek(diger[1], 'dır')}.",
             f"Para birimi {g.choice(['lira', 'dinar', 'kron', 'peso'])}.", "Ülke, yaz aylarında çok turist ağırlar."]
    return _sayfa(g, asil, dolgu)


def baskent_cift(g: random.Random, sinav: bool = False, gercek: bool = False) -> list:
    """İkiz: başkent ile en kalabalık şehir yer değiştirir"""
    u = g.choice(G_ULKE[-3:] if sinav else G_ULKE[:-3]) if gercek else _hece(g, sinav)
    a, b, eski, d1, d2 = g.sample(SEHIR, 5)
    q = g.choice(["{u} başkenti neresi?", "{u} başkenti hangi şehir?", "{u} başkentini söyler misin?"]).format(u=u + ek(u, "ın"))
    out = []
    for bas, buyuk in ((a, b), (b, a)):
        p = _baskent_sayfa(g, u, bas, buyuk, eski, (d1, d2))
        if gercek:
            cevap = g.choice([f"Bulduğum sayfaya göre {u}{ek(u, 'ın')} başkenti {bas}.", f"Sayfada başkent {bas} yazıyor."])
        else:
            cevap = g.choice([f"{u}{ek(u, 'ın')} başkenti {bas}.", f"Başkenti {bas}.", f"Sayfaya göre başkent {bas}."])
        out.append(_row(p, q, cevap, "madde-gercek" if gercek else "madde-baskent", [bas], [buyuk, eski, d1, d2]))
    return out


# ------------------------------------------------------------------ şehir hangi ülkede
def _ulke_sayfa(g, s, u, v, var=True):
    ui = u + ek(u, "ın")
    eski = _hece(g, False)
    asil = []
    if var:
        asil.append(g.choice([
            f"{s} ({v}{ek(v, 'ın')} eski haritalarında: {eski}), {ui} {g.choice(YON)} kesiminde yer alan bir liman kentidir.",
            f"{s}, {ui} en büyük {g.randint(2, 6)}. şehridir. {v} sınırına {g.randint(20, 300)} km uzaklıktadır.",
            f"{v} ile {u} arasındaki eski ticaret yolunda kurulan {s}, bugün {u} topraklarındadır.",
            f"{s} ({eski}), {ui} önemli bir sanayi şehridir; {v}{ek(v, 'dan')} gelen göçlerle büyümüştür.",
        ]))
    else:
        asil.append(g.choice([f"{s}, bir nehrin iki yakasına kurulmuş eski bir şehirdir; {v} sınırından gelen göçlerle büyümüştür.",
                              f"{s} ({v}{ek(v, 'ın')} eski haritalarında: {eski}), dağların eteğinde kurulmuş bir kenttir."]))
    dolgu = [f"Şehrin nüfusu yaklaşık {g.randint(2, 900)} bindir.", f"Kentte her yıl bir {g.choice(['müzik', 'kitap', 'film'])} şenliği yapılır.",
             f"Tren yolu şehri {g.choice(SEHIR)} hattına bağlar.", "Eski çarşısı ve kalesi ziyaretçi çeker."]
    return _sayfa(g, asil, dolgu)


def ulke_cift(g: random.Random, sinav: bool = False, gercek: bool = False) -> list:
    """İkiz: şehrin bulunduğu ülke ile komşu ülke yer değiştirir"""
    s = g.choice(G_SEHIR[-3:] if sinav else G_SEHIR[:-3]) if gercek else _hece(g, sinav)
    u, v = g.sample(ULKE_AD, 2)
    q = g.choice(["{s} hangi ülkede?", "{s} hangi ülkenin şehri?", "{s} nerede, hangi ülkede?"]).format(s=s)
    out = []
    for a, b in ((u, v), (v, u)):
        p = _ulke_sayfa(g, s, a, b)
        if gercek:
            cevap = g.choice([f"Bulduğum sayfaya göre {s}, {a}{ek(a, 'da')}.", f"Sayfada {s} için {a} yazıyor."])
        else:
            cevap = g.choice([f"{s}, {a}{ek(a, 'da')}.", f"{a}{ek(a, 'da')} bir şehir.", f"Sayfaya göre {a}{ek(a, 'da')}."])
        out.append(_row(p, q, cevap, "madde-gercek" if gercek else "madde-ulke", [a], [b]))
    return out


# ------------------------------------------------------------------ yazar
def _kitap(g, sinav):
    return f"{g.choice(SIFAT)} {g.choice(S_ISIM if sinav else ISIM)}"


def _yazar_sayfa(g, k, yazar, cevirmen, yon, var=True):
    y = g.randint(1850, 2010)
    if var:
        asil = g.choice([
            f"{k} ({_hece(g, False)}), yazar {yazar} tarafından yazılan ve {y} yılında yayımlanan bir romandır. Türkçeye {cevirmen} çevirdi.",
            f"{yazar}{ek(yazar, 'ın')} {y} tarihli romanı {k}, {cevirmen}{ek(cevirmen, 'ın')} çevirisiyle {g.choice(YAYIN)} Yayınları'ndan çıktı.",
            f"{k}, {cevirmen}{ek(cevirmen, 'ın')} resimleriyle yayımlanan ve {yazar}{ek(yazar, 'ın')} kaleme aldığı bir çocuk kitabıdır.",
            f"{yon} tarafından sinemaya uyarlanan {k}, {yazar}{ek(yazar, 'ın')} ilk romanıdır; çevirisi {cevirmen}{ek(cevirmen, 'a')} aittir.",
        ])
    else:
        asil = g.choice([f"{k}, {cevirmen}{ek(cevirmen, 'ın')} çevirisiyle {y} yılında yayımlandı.",
                         f"{k} romanını {yon} sinemaya uyarladı; kitabın Türkçesi {cevirmen}{ek(cevirmen, 'ın')}."])
    dolgu = [f"Kitap {g.randint(3, 40)} dile çevrildi.", f"{g.choice(YAYIN)} Yayınları kitabın {g.randint(2, 30)}. baskısını yaptı.",
             "Kitap bir liman kasabasında geçer.", f"Eleştirmen {_kisi(g, False)} kitabı yılın romanı seçti."]
    return _sayfa(g, [asil], dolgu)


def yazar_cift(g: random.Random, sinav: bool = False) -> list:
    """İkiz: yazar ile çevirmen (çizer) yer değiştirir"""
    k = _kitap(g, sinav)
    a, b, yon = _kisi(g, sinav), _kisi(g, sinav), _kisi(g, sinav)
    q = g.choice(["{k} kitabını kim yazdı?", "{k} kimin eseri?", "{k} romanının yazarı kim?"]).format(k=k)
    out = []
    for yz, cv in ((a, b), (b, a)):
        p = _yazar_sayfa(g, k, yz, cv, yon)
        cevap = g.choice([f"{k} kitabını {yz} yazmış.", f"Yazarı {yz}.", f"Sayfaya göre yazarı {yz}."])
        out.append(_row(p, q, cevap, "madde-yazar", [yz.split()[-1]], [cv.split()[-1], yon.split()[-1]]))
    return out


# ------------------------------------------------------------------ sorulan sayfada yok
def yok_cift(g: random.Random, sinav: bool = False) -> list:
    """İkiz: aynı soru; bir sayfada sorulan ilişki var, ötekinde yalnız komşu ilişki (onu söylemek yanlış)"""
    tur = g.choice(["dogum", "baskent", "ulke", "yazar"])
    if tur == "dogum":
        ad, m = _kisi(g, sinav), g.choice(MESLEK)
        d = g.randint(1750, 1950)
        o = min(2020, d + g.randint(40, 90))
        q = f"{ad} hangi yılda doğdu?"
        return [_row(_dogum_sayfa(g, ad, m, d, o, *g.sample(SEHIR, 2), o - 10), q, f"{ad} {d} yılında doğmuş.", "madde-yok", [str(d)], [str(o)]),
                _row(_dogum_sayfa(g, ad, m, d, o, *g.sample(SEHIR, 2), o - 10, var_dogum=False), q, g.choice(YOK).format(k="doğum yılı"), "madde-yok", [], [str(d), str(o)])]
    if tur == "baskent":
        u = _hece(g, sinav)
        a, b, e, d1, d2 = g.sample(SEHIR, 5)
        q = f"{u}{ek(u, 'ın')} başkenti neresi?"
        return [_row(_baskent_sayfa(g, u, a, b, e, (d1, d2)), q, f"Başkenti {a}.", "madde-yok", [a], [b]),
                _row(_baskent_sayfa(g, u, a, b, e, (d1, d2), var=False), q, g.choice(YOK).format(k="başkenti"), "madde-yok", [], [b])]
    if tur == "ulke":
        s = _hece(g, sinav)
        u, v = g.sample(ULKE_AD, 2)
        q = f"{s} hangi ülkede?"
        return [_row(_ulke_sayfa(g, s, u, v), q, f"{s}, {u}{ek(u, 'da')}.", "madde-yok", [u], [v]),
                _row(_ulke_sayfa(g, s, u, v, var=False), q, g.choice(YOK).format(k="hangi ülkede olduğu"), "madde-yok", [], [v, u])]
    k = _kitap(g, sinav)
    a, b, yon = _kisi(g, sinav), _kisi(g, sinav), _kisi(g, sinav)
    q = f"{k} kitabını kim yazdı?"
    return [_row(_yazar_sayfa(g, k, a, b, yon), q, f"Yazarı {a}.", "madde-yok", [a.split()[-1]], [b.split()[-1]]),
            _row(_yazar_sayfa(g, k, a, b, yon, var=False), q, g.choice(YOK).format(k="yazarı"), "madde-yok", [], [b.split()[-1], yon.split()[-1]])]


def gercek_cift(g: random.Random, sinav: bool = False) -> list:
    """Ezbere karşı: gerçek ülke/şehir adı, değer sayfadan; cevap kaynağı söyler"""
    return baskent_cift(g, sinav, True) if g.random() < 0.5 else ulke_cift(g, sinav, True)


URETEN = {"madde-dogum": dogum_cift, "madde-baskent": baskent_cift, "madde-ulke": ulke_cift, "madde-yazar": yazar_cift,
          "madde-yok": yok_cift, "madde-gercek": gercek_cift}
SAYI = {"madde-dogum": 2, "madde-ulke": 2}  # en çok yanlış çıkan iki tür iki kat


def madde_rows(d: dict, n: int = N_CIFT) -> list[dict]:
    """İlçenin tohumundan (ortak akış tüketilmez); ikizin bir eşi süzgece takılırsa ikisi de girmez"""
    g = random.Random(f"{d.get('seed', 0)}-madde")
    out = []
    for kind, fn in URETEN.items():
        for _ in range(n * SAYI.get(kind, 1)):
            c = fn(g, False)
            if all(c):
                out += c
    return out
