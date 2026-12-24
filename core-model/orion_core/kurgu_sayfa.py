"""Sayfa okuma (2026-12-24; sahibin onayı: "Ekle"). Aile "sayfa", okuma grubu.

Ölçüm: "X nasıl yapılır" sorusunda beyin bulunan sayfadan adımları değil tarihçeyi ya da ezberindeki kalıbı söylüyordu. Burada her
soru İKİZDİR (kurgu_ters.py gibi): aynı soru, aynı adlı iki farklı sayfa, iki farklı cevap. Sayfa telefonun beyne verdiği boydadır
(`knowledge_line.MAX_LINE`), başlıkları ve sorulmayan bölümleri vardır; doğru bölümü seçip kendi cümlesiyle söylemek gerekir.

  sayfa-adim    "nasıl yapılır": yalnız yapılış bölümü, sırayla (önce, sonra, en son), sahibe söyler gibi
  sayfa-sayi    süre, ısı ya da saklama: sayfada birkaç sayı var, sorulan bölümdeki okunur
  sayfa-neden   "neden/nasıl olur": sonuç değil neden
  sayfa-yok     sayfa konuyla ilgili ama sorulan yazmıyor → yazmadığını söyler, uydurmaz; ikizi: yazıyor
  sayfa-baska   sayfa adı benzeyen başka şeyi anlatıyor → fark eder; ikizi: doğru sayfa

Adlar hecelerden uydurulur: hiçbir tarif ezberlenecek bilgi değildir. Sınav ayrı işler ve olaylarla kurulur
(`kurgu_ters.okuma_sinavi`). Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random

from .knowledge_line import MAX_LINE, PREFIX

ROOM = MAX_LINE - len(PREFIX)
N_CIFT = 14
HECE = ["zar", "kan", "lor", "mev", "tir", "tal", "ven", "sol", "bor", "nel", "pin", "rus", "tem", "gol", "fir", "hal", "mir", "cel", "dor", "yel"]

# iş: üç aşama; her adım (sayfadaki söz, sahibe söylenişi, aranan sözcük). İkiz sayfa her aşamada başka adım alır.
IS = {
    "çorbası": ([("soğan kavrulur", "soğanı kavur", "soğan*"), ("mercimek yıkanır", "mercimeği yıka", "merci*"), ("havuç rendelenir", "havucu rendele", "havu*"), ("un tereyağında çevrilir", "unu tereyağında çevir", "tereya*")],
                [("üzerine sıcak su eklenir", "üzerine sıcak su ekle", "su"), ("salça ile karıştırılır", "salça ile karıştır", "salça*"), ("süt yavaşça dökülür", "sütü yavaşça dök", "süt*")],
                [("nane serpilir", "nane serp", "nane*"), ("limon sıkılır", "limon sık", "limon*"), ("süzgeçten geçirilir", "süzgeçten geçir", "süzge*")]),
    "ekmeği": ([("maya ılık suda eritilir", "mayayı ılık suda erit", "maya*"), ("un elenir", "unu ele", "un*"), ("patates haşlanıp ezilir", "patatesi haşlayıp ez", "patates*")],
               [("hamur yoğrulup dinlendirilir", "hamuru yoğurup dinlendir", "hamur*"), ("içine ceviz katılır", "içine ceviz kat", "ceviz*"), ("üstüne susam sürülür", "üstüne susam sür", "susam*")],
               [("taş fırında pişirilir", "taş fırında pişir", "fırın*"), ("tavada iki yüzü kızartılır", "tavada iki yüzünü kızart", "tava*"), ("közde bekletilir", "közde beklet", "köz*")]),
    "sepeti": ([("söğüt dalları suda bekletilir", "söğüt dallarını suda beklet", "söğüt*"), ("kamışlar boyuna yarılır", "kamışları boyuna yar", "kamış*"), ("ip mumlanır", "ipi mumla", "ip*")],
               [("taban yıldız biçiminde örülür", "tabanı yıldız biçiminde ör", "taban*"), ("çubuklar çembere bağlanır", "çubukları çembere bağla", "çember*"), ("yanlar burularak yükseltilir", "yanları burarak yükselt", "yan*")],
               [("kulp takılır", "kulpu tak", "kulp*"), ("cila sürülür", "cila sür", "cila*"), ("gölgede kurutulur", "gölgede kurut", "gölge*")]),
    "sabunu": ([("zeytinyağı ısıtılır", "zeytinyağını ısıt", "zeytin*"), ("defne yaprağı kaynatılır", "defne yaprağını kaynat", "defne*"), ("kil toz hâline getirilir", "kili toz hâline getir", "kil*")],
               [("karışım kalıba dökülür", "karışımı kalıba dök", "kalıb*"), ("içine lavanta eklenir", "içine lavanta ekle", "lavanta*"), ("tahta kaşıkla çırpılır", "tahta kaşıkla çırp", "kaşık*")],
               [("telle dilimlenir", "telle dilimle", "tel*"), ("kâğıda sarılır", "kâğıda sar", "kâğı*"), ("rafta olgunlaştırılır", "rafta olgunlaştır", "raf*")]),
    "fidanı": ([("çekirdek kumda çimlendirilir", "çekirdeği kumda çimlendir", "çekirde*"), ("dal eğik kesilir", "dalı eğik kes", "dal*"), ("tohum ıslatılır", "tohumu ıslat", "tohum*")],
               [("saksıya dikilir", "saksıya dik", "saksı*"), ("dibine gübre konur", "dibine gübre koy", "gübre*"), ("üstü naylonla örtülür", "üstünü naylonla ört", "naylon*")],
               [("güneşe çıkarılır", "güneşe çıkar", "güneş*"), ("bahçeye taşınır", "bahçeye taşı", "bahçe*"), ("destek çubuğuna bağlanır", "destek çubuğuna bağla", "çubuğ*")]),
    # yalnız sınav
    "turşusu": ([("lahana doğranır", "lahanayı doğra", "lahana*"), ("biber delinir", "biberi del", "biber*"), ("salatalık tuzlanır", "salatalığı tuzla", "salatalı*")],
                [("kavanoza dizilir", "kavanoza diz", "kavanoz*"), ("sarımsak eklenir", "sarımsak ekle", "sarımsa*"), ("sirke dökülür", "sirke dök", "sirke*")],
                [("kapağı sıkıca kapatılır", "kapağını sıkıca kapat", "kapa*"), ("serin kilerde saklanır", "serin kilerde sakla", "kiler*"), ("üstüne taş konur", "üstüne taş koy", "taş*")]),
    "halısı": ([("yün taranır", "yünü tara", "yün*"), ("çözgü gerilir", "çözgüyü ger", "çözgü*"), ("iplik boyanır", "ipliği boya", "ipli*")],
               [("düğümler sırayla atılır", "düğümleri sırayla at", "düğüm*"), ("desen kâğıttan izlenir", "deseni kâğıttan izle", "desen*"), ("kirkitle sıkıştırılır", "kirkitle sıkıştır", "kirkit*")],
               [("makasla kırpılır", "makasla kırp", "makas*"), ("saçakları bağlanır", "saçaklarını bağla", "saça*"), ("derede yıkanır", "derede yıka", "dere*")]),
}
S_IS = ("turşusu", "halısı")
OLAY = [("rüzgârı", "vadiden gelen soğuk hava ile sıcak düzlük karşılaşınca", "akşam deniz karadan geç soğuduğu için"), ("sisi", "gölün üstündeki nemli hava soğuyunca", "ormandan yükselen buhar vadide sıkışınca"),
        ("kayması", "yağmur killi toprağı gevşetince", "nehir yamacın altını oyunca"), ("gürültüsü", "mağaradan geçen hava ıslık çalınca", "buzul çatlayıp yarılınca"),
        ("taşması", "dağdaki kar birden eriyince", "bent kapağı tıkanınca"),
        ("parıltısı", "kumdaki mika güneşi yansıtınca", "gece böcekleri ışık saçınca"), ("kokusu", "çürüyen yosun kıyıya vurunca", "yabani kekik ısınınca")]
S_OLAY = ("parıltısı", "kokusu")
TARIH = ["Adını eski bir köyden alır.", "İlk kez bir yayla şenliğinde görülmüştür.", "Eskiden yalnız düğünlerde olurdu.", "Bölgede dedelerden kalma bir gelenektir.", "Bir gezginin defterinde adı geçer."]
YER = ["Kuzey köylerinde bilinir.", "En çok sonbaharda rastlanır.", "Pazarda pek bulunmaz.", "Her yıl adına bir gün düzenlenir."]
# (başlık, sayfa cümlesi, soru, cevap cümlesi, birim)
SAYI = [("Süre", "toplam {n} dakika sürer", "{x} kaç dakika sürer?", "{n} dakika sürüyor.", "dakika"), ("Saklama", "{n} gün dayanır", "{x} kaç gün dayanır?", "{n} gün dayanıyor.", "gün"),
        ("Bekleme", "{n} saat bekletilir", "{x} kaç saat bekletilir?", "{n} saat bekletiliyor.", "saat"), ("Ağırlık", "{n} gram gelir", "{x} kaç gram gelir?", "{n} gram geliyor.", "gram")]
YOK = ["Bulduğum sayfada {k} yazmıyor; uydurmak istemem.", "Sayfada {k} geçmiyor, o yüzden kesin bir şey söyleyemem.", "Okuduğum sayfa {k} konusunda bir şey demiyor."]
NEYI = {"Süre": "ne kadar sürdüğü", "Saklama": "kaç gün dayandığı", "Bekleme": "kaç saat bekletildiği", "Ağırlık": "kaç gram geldiği"}
BASKA = ["Bulduğum sayfa {x} değil, {y} hakkında; bununla cevap veremem.", "Bu sayfa {y} için yazılmış; {x} ile ilgili bir şey bulamadım."]
SOR_ADIM = ["{x} nasıl yapılır?", "{x} nasıl yapılıyor?", "{x} yapımını anlatır mısın?", "{x} için ne yapmam lazım?"]
S_SOR_ADIM = ["{x} yapmayı bilmiyorum, sırasıyla söyler misin?", "{x} nasıl hazırlanır?"]
SOR_NEDEN = ["{x} neden olur?", "{x} nasıl oluşur?", "{x} niye oluyor?"]
S_SOR_NEDEN = ["{x} neyden kaynaklanıyor?"]


def _ad(g: random.Random) -> str:
    return "".join(g.sample(HECE, g.choice([2, 2, 3]))).capitalize()


def _sayfa(g: random.Random, baslik: str, asil: list[str], dolgu: list[str]) -> str:
    """Asıl bölümler ve sorulmayan bölümler karışık sırada; sığmazsa sorulmayan düşer"""
    ps = asil + dolgu
    g.shuffle(ps)
    while len(" ".join([baslik + "."] + ps)) > ROOM:
        ps.remove(next(p for p in reversed(ps) if p not in asil))
    return " ".join([baslik + "."] + ps)


def _adimlar(g: random.Random, tur: str) -> tuple[list, list]:
    """İki sayfanın adımları: her aşamada farklı adım"""
    a, b = zip(*(g.sample(asama, 2) for asama in IS[tur]))
    return list(a), list(b)


def _yapilis(adim: list) -> str:
    return "Yapılışı: " + ", ".join(p for p, _, _ in adim) + "."


def _anlat(g: random.Random, adim: list) -> str:
    a, b, c = (s for _, s, _ in adim)
    return g.choice(["Önce {a}, sonra {b}, en son {c}.", "İlk iş {a}. Ardından {b}, sonunda da {c}.", "Üç adım: 1) {a}, 2) {b}, 3) {c}."]).format(a=a, b=b, c=c)


def _dolgu(g: random.Random, *ekstra: str) -> list[str]:
    return ["Tarihçe: " + g.choice(TARIH), "Bilinen yerler: " + g.choice(YER), *ekstra]


def _sayi_cumle(s: tuple, n: int) -> str:
    return f"{s[0]}: {s[1].format(n=n)}."


def _tur(g: random.Random, sinav: bool) -> str:
    return g.choice(S_IS) if sinav else g.choice([k for k in IS if k not in S_IS])


def adim_cift(g: random.Random, sinav: bool = False) -> list[dict | None]:
    from .kurgu_ters import _row
    tur = _tur(g, sinav)
    x = f"{_ad(g)} {tur}"
    q = g.choice(S_SOR_ADIM if sinav else SOR_ADIM).format(x=x)
    ikiz = _adimlar(g, tur)
    ek = _sayi_cumle(g.choice(SAYI), g.randint(2, 90))
    return [_row(_sayfa(g, x, [_yapilis(k)], _dolgu(g, ek)), q, _anlat(g, k), "sayfa-adim", [w for _, _, w in k], [w for _, _, w in o])
            for k, o in (ikiz, ikiz[::-1])]


def sayi_cift(g: random.Random, sinav: bool = False) -> list[dict | None]:
    from .kurgu_ters import _row
    tur = _tur(g, sinav)
    x = f"{_ad(g)} {tur}"
    s, d = g.sample(SAYI, 2)
    a, b, c = g.sample(range(2, 95), 3)
    out = []
    for n, m in ((a, b), (b, a)):
        page = _sayfa(g, x, [_sayi_cumle(s, n), _sayi_cumle(d, c)], [_yapilis(_adimlar(g, tur)[0]), *_dolgu(g)])
        out.append(_row(page, s[2].format(x=x), g.choice(["{x} {c}", "Sayfaya göre {c}"]).format(x=x, c=s[3].format(n=n)), "sayfa-sayi", [str(n)], [str(m), str(c)]))
    return out


def neden_cift(g: random.Random, sinav: bool = False) -> list[dict | None]:
    from .kurgu_ters import _row
    o = g.choice([z for z in OLAY if (z[0] in S_OLAY) == sinav])
    x = f"{_ad(g)} {o[0]}"
    q = g.choice(S_SOR_NEDEN if sinav else SOR_NEDEN).format(x=x)
    son = "Etkisi: " + g.choice(["yollar kapanır, balıkçılar denize açılmaz.", "köylüler hayvanları ağıla alır.", "o gün okul geç başlar."])
    out = []
    for n, m in ((o[1], o[2]), (o[2], o[1])):
        page = _sayfa(g, x, [f"Nedeni: {n} olur."], [son, *_dolgu(g)])
        out.append(_row(page, q, g.choice(["{x} {n} oluyor.", "Nedeni şu: {n} ortaya çıkıyor."]).format(x=x, n=n), "sayfa-neden", n.split()[:2], [w for w in m.split() if len(w) > 5 and w not in n][:2]))
    return out


def yok_cift(g: random.Random, sinav: bool = False) -> list[dict | None]:
    from .kurgu_ters import _row
    tur = _tur(g, sinav)
    x = f"{_ad(g)} {tur}"
    s, d = g.sample(SAYI, 2)
    n, c = g.sample(range(2, 95), 2)
    q = s[2].format(x=x)
    yap = _yapilis(_adimlar(g, tur)[0])
    return [_row(_sayfa(g, x, [_sayi_cumle(s, n), _sayi_cumle(d, c)], [yap, *_dolgu(g)]), q, f"{x} {s[3].format(n=n)}", "sayfa-yok", [str(n)], [str(c), "yazmıyor", "geçmiyor"]),
            _row(_sayfa(g, x, [_sayi_cumle(d, c)], [yap, *_dolgu(g)]), q, g.choice(YOK).format(k=NEYI[s[0]]), "sayfa-yok", [], [str(n), str(c)], ["yazmıyor", "geçmiyor", "bir şey demiyor", "yok", "bulamadım"])]


def baska_cift(g: random.Random, sinav: bool = False) -> list[dict | None]:
    from .kurgu_ters import _row
    tur = _tur(g, sinav)
    a, b = _ad(g), _ad(g)
    while a == b:
        b = _ad(g)
    x, y = f"{a} {tur}", f"{b} {tur}"
    q = g.choice(S_SOR_ADIM if sinav else SOR_ADIM).format(x=x)
    k, o = _adimlar(g, tur)
    return [_row(_sayfa(g, x, [_yapilis(k)], _dolgu(g)), q, _anlat(g, k), "sayfa-baska", [w for _, _, w in k], [b]),
            _row(_sayfa(g, y, [_yapilis(o)], _dolgu(g)), q, g.choice(BASKA).format(x=x, y=y), "sayfa-baska", [b], [w for _, _, w in o])]


URETEN = {"sayfa-adim": adim_cift, "sayfa-sayi": sayi_cift, "sayfa-neden": neden_cift, "sayfa-yok": yok_cift, "sayfa-baska": baska_cift}


def sayfa_rows(d: dict, n: int = N_CIFT) -> list[dict]:
    """İlçenin tohumundan (ortak akış tüketilmez); ikizin bir eşi süzgece takılırsa ikisi de girmez"""
    g = random.Random(f"{d.get('seed', 0)}-sayfa")
    out = []
    for kind, fn in URETEN.items():
        for _ in range(n * 2 if kind == "sayfa-adim" else n):
            c = fn(g, False)
            if all(c):
                out += c
    return out
