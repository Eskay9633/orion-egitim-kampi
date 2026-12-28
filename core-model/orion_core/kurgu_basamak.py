"""Zorluk basamakları (2026-12-25; sahibin onayı: "zorluk basamaklarına devam et").

Ortalama puan zor soruları örtüyordu: aynı ailede tek işlemli "oku-söyle" ile koşullu çok adımlı soru karışıktı (O10 aritmetik
puan 0,42, tam doğru 0,27). Burada her soru türü bir BASAMAKTIR ve adı basamağını taşır; öz sınav her basamağı ayrı puanlar,
tür çarpanı (carpan.json "tur_carpan") seçimde modelin takıldığı basamağa daha çok satır verir. Hepsi ikizdir: aynı soru,
farklı Bilgi ya da önerme, farklı cevap (soruya bakarak bulunmaz).

  basamak-hesap-1      tek işlem: Bilgi'deki fiyat × miktar
  basamak-hesap-2      iki çarpım + toplam
  basamak-hesap-3      iki çarpım + toplam + koşul (sınırı geçerse indirim); ikizin biri sınırın altında
  basamak-mantik-2/3/4 karşılaştırma zinciri, 2/3/4 önerme karışık sırada; ikizde zincir ters
  basamak-mantik-kopuk zincir kopuk → "bilinemez"; ikizde eksik önerme var → cevap çıkar

Hesap adımları açık yazılır; iki basamaklı sayı çarpımı onluk ve birlik diye bölünür (kafadan değil, adım adım).
SINAV AYRI: S_ ile başlayan ürünler ve adlar yalnız `basamak_sinavi`nda geçer. Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random

from .sinav_salonu import NUM
from .kurgu_akil import ADLAR, DIZI, S_ADLAR, SIRA, S_SIRA, _ayril, _row, _yaz

N_CIFT = 10  # ilçe başına her basamaktan ikiz sayısı
URUN = [("domates", "kilo"), ("biber", "kilo"), ("süt", "litre"), ("peynir", "kilo"), ("elma", "kilo"), ("patates", "kilo"),
        ("simit", "tane"), ("çay", "paket"), ("pirinç", "kilo"), ("mercimek", "kilo"), ("yoğurt", "kova"), ("deterjan", "kutu")]
S_URUN = [("kiraz", "kilo"), ("bal", "kavanoz"), ("zeytin", "kilo"), ("ceviz", "paket")]
DUKKAN = ["Pazar", "Bakkal", "Manav", "Market", "Kooperatif dükkânı"]
S_DUKKAN = ["Çarşı tezgâhı", "Köy pazarı"]


def _tl(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _carp(a: int, p: int) -> str:
    """Adım adım çarpım: 3 × 47 = 3 × 40 + 3 × 7 = 120 + 21 = 141"""
    if p >= 20 and p % 10 and 2 <= a <= 9:
        o, b = p // 10 * 10, p % 10
        return f"{a} × {p} = {a} × {o} + {a} × {b} = {_tl(a * o)} + {a * b} = {_tl(a * p)}"
    return f"{a} × {p} = {_tl(a * p)}"


def _fiyatlar(g: random.Random, urun: list, n: int = 3) -> list[tuple[str, str, int]]:
    return [(u, b, g.randint(12, 95)) for u, b in g.sample(urun, n)]


IYELIK = {"kilo": "kilosu", "litre": "litresi", "paket": "paketi", "kova": "kovası", "kutu": "kutusu", "kavanoz": "kavanozu", "tane": "tanesi"}


def _birim(u: str, b: str) -> str:
    return f"{u} {IYELIK[b]}"


def _bilgi(dukkan: str, fy: list[tuple[str, str, int]], ek: str = "") -> str:
    return f"{dukkan} fiyatları: " + ", ".join(f"{_birim(u, b)} {p} lira" for u, b, p in fy) + "." + ek


def _miktar(a: int, u: str, b: str) -> str:
    return f"{a} {u}" if b == "tane" else f"{a} {b} {u}"


def _yeni(g: random.Random, p: int) -> int:
    while True:
        q = g.randint(12, 95)
        if abs(q - p) >= 4:
            return q


def hesap1(g: random.Random, sinav: bool = False) -> list[dict | None]:
    fy, dk = _fiyatlar(g, S_URUN if sinav else URUN), g.choice(S_DUKKAN if sinav else DUKKAN)
    u, b, p = fy[0]
    a = g.randint(2, 9)
    q = _yeni(g, p)
    soru = f"{_miktar(a, u, b)} kaç lira tutar?"
    out = []
    for fiyat, karsi in ((p, q), (q, p)):
        f2 = [(u, b, fiyat)] + fy[1:]
        g.shuffle(f2)
        cv = (f"Hesabı adım adım yapıyorum. Bilgiye göre {_birim(u, b)} {fiyat} lira yazıyor. Bunu {a} ile çarpıyorum: {_carp(a, fiyat)}. "
              f"Yani tutar {_tl(a * fiyat)} lira olur.")
        if _tl(a * karsi) in NUM.findall(cv):
            return [None]
        out.append(_row(_bilgi(dk, f2), [(soru, cv)], "basamak-hesap-1", [_tl(a * fiyat)], [_tl(a * karsi)]))
    return out


def _iki(g: random.Random, sinav: bool):
    fy, dk = _fiyatlar(g, S_URUN if sinav else URUN), g.choice(S_DUKKAN if sinav else DUKKAN)
    (u1, b1, p1), (u2, b2, p2) = fy[0], fy[1]
    a1, a2 = g.randint(2, 6), g.randint(2, 6)
    return fy, dk, (u1, b1, p1, a1), (u2, b2, p2, a2)


def _adimlar(x, y) -> tuple[str, int]:
    (u1, b1, p1, a1), (u2, b2, p2, a2) = x, y
    t = a1 * p1 + a2 * p2
    return (f"Hesabı adım adım yapıyorum. Bilgiden okuyorum: {_birim(u1, b1)} {p1}, {_birim(u2, b2)} {p2} lira. Önce {u1} için: {_carp(a1, p1)}. "
            f"Sonra {u2} için: {_carp(a2, p2)}. İkisini topluyorum: {_tl(a1 * p1)} + {_tl(a2 * p2)} = {_tl(t)} lira."), t


def hesap2(g: random.Random, sinav: bool = False) -> list[dict | None]:
    fy, dk, x, y = _iki(g, sinav)
    soru = f"{_miktar(x[3], x[0], x[1])} ve {_miktar(y[3], y[0], y[1])} alırsam kaç lira öderim?"
    y2 = (y[0], y[1], _yeni(g, y[2]), y[3])
    rows, toplam = [], []
    for yy in (y, y2):
        f2 = [(x[0], x[1], x[2]), (yy[0], yy[1], yy[2])] + fy[2:]
        g.shuffle(f2)
        adim, t = _adimlar(x, yy)
        toplam.append(t)
        rows.append((_bilgi(dk, f2), adim, t))
    if toplam[0] == toplam[1] or any(_tl(toplam[1 - i]) in NUM.findall(cv) for i, (_, cv, _) in enumerate(rows)):
        return [None]
    return [_row(b, [(soru, cv)], "basamak-hesap-2", [_tl(t)], [_tl(toplam[1 - i])]) for i, (b, cv, t) in enumerate(rows)]


def hesap3(g: random.Random, sinav: bool = False) -> list[dict | None]:
    fy, dk, x, y = _iki(g, sinav)
    t0 = x[3] * x[2] + y[3] * y[2]
    sinir = max(100, (t0 // 50) * 50)  # t0 sınırın üstünde ya da eşit; ikizde fiyat düşer, sınırın altına iner
    if t0 <= sinir:
        sinir -= 50
    ind = g.choice([10, 15, 20, 25, 30])
    soru = f"{_miktar(x[3], x[0], x[1])} ve {_miktar(y[3], y[0], y[1])} alırsam indirimle kaç lira öderim?"
    ek = f" {_tl(sinir)} liranın üstündeki alışverişe {ind} lira indirim."
    # ikiz: ikinci ürünün fiyatı toplam sınırın altına inecek kadar düşer
    dus = None
    for q in range(12, y[2]):
        if x[3] * x[2] + y[3] * q <= sinir and abs(q - y[2]) >= 4:
            dus = q
    if dus is None:
        return [None]
    out, son = [], []
    for yy in (y, (y[0], y[1], dus, y[3])):
        f2 = [(x[0], x[1], x[2]), (yy[0], yy[1], yy[2])] + fy[2:]
        g.shuffle(f2)
        adim, t = _adimlar(x, yy)
        if t > sinir:
            s = t - ind
            cv = f"{adim} Şimdi koşula bakıyorum: {_tl(t)} lira sınırı ({_tl(sinir)} lira) geçiyor, indirim var. {_tl(t)} − {ind} = {_tl(s)}; yani {_tl(s)} lira ödersin."
        else:
            s = t
            cv = f"{adim} Şimdi koşula bakıyorum: {_tl(t)} lira sınırı ({_tl(sinir)} lira) geçmiyor, indirim yok; yani {_tl(s)} lira ödersin."
        son.append(s)
        out.append((_bilgi(dk, f2, ek), cv, s))
    if son[0] == son[1] or any(_tl(son[1 - i]) in NUM.findall(cv) for i, (_, cv, _) in enumerate(out)):
        return [None]
    return [_row(b, [(soru, cv)], "basamak-hesap-3", [_tl(s)], [_tl(son[1 - i])]) for i, (b, cv, s) in enumerate(out)]


def _zincir(adlar: list[str], k: str) -> list[str]:
    return [f"{adlar[i]}, {_ayril(adlar[i + 1])} daha {k}." for i in range(len(adlar) - 1)]


# Soru ve cevap çeşidi (2026-12-28, sahibin onayı "tekrarlı dersleri yenile"): önce her cevap "Önermeleri sıraya dizelim:
# A > B > C. Sonuç: A." idi (kalite kapısı: türün %100'ü tek kalıp). Şimdi dört soru biçimi (uç, sıra yeri, ikili, sayım)
# ve beş yazım biçimi var; ikizde zincir ters döner, cevap değişir. Yazım biçimi ikizin iki eşinde aynıdır (fark içerikte).
SIRA_SOZ = ["birinci", "ikinci", "üçüncü", "dördüncü", "beşinci"]


def _soru(g: random.Random, sira: list[str], k: str, en: str, az: str):
    """Soru biçimi ve iki yönün cevabı: (soru, [(cevap ileri, cevap ters)]) — ters, zincirin tersten okunmuşudur"""
    ters = sira[::-1]
    n = len(sira)
    tur = g.choice(["uc", "uc", "yer", "ikili", "sayim"] if n >= 3 else ["uc", "uc", "ikili"])
    if tur == "uc":
        soru, i = (en, 0) if g.random() < 0.5 else (az, -1)
        return soru, sira[i], ters[i], ""
    if tur == "yer" and k in DIZI:
        i = g.choice([x for x in range(1, n - 1) if sira[x] != ters[x]] or [1])
        if sira[i] != ters[i]:
            return f"{DIZI[k][0].upper()}{DIZI[k][1:]} sıralasak {SIRA_SOZ[i]} kim olur?", sira[i], ters[i], f" {SIRA_SOZ[i].capitalize()} sırada"
    if tur == "sayim":
        x = g.choice([y for y in sira if sira.index(y) != ters.index(y)] or sira)
        a, b = sira.index(x), ters.index(x)
        if a != b:
            return f"Kaç kişi {_ayril(x)} daha {k}?", f"{a} kişi", f"{b} kişi", f" {x} sırada {'yerinde'}"
    x, y = g.sample(sira, 2)
    return f"{x}, {_ayril(y)} daha mı {k}?", ("evet" if sira.index(x) < sira.index(y) else "hayır"), \
        ("evet" if ters.index(x) < ters.index(y) else "hayır"), f"{x}|{y}"


def _gerekce(cevap: str, ek: str, sira: list[str], k: str) -> str:
    """İkili ve sayım sorusunda sonucun zincirden nasıl okunduğu"""
    if "|" in ek:
        x, y = ek.split("|")
        on, son = (x, y) if sira.index(x) < sira.index(y) else (y, x)
        return f" {on}, zincirde {_ayril(son)} önce geliyor."
    if cevap.endswith(" kişi"):
        return f" Önünde {cevap.split()[0]} kişi var."
    return ""


def _mantik(n: int):
    def fn(g: random.Random, sinav: bool = False) -> list[dict | None]:
        k, en, az = g.choice(S_SIRA if sinav else SIRA)
        adlar = g.sample(S_ADLAR + ADLAR[:2] if sinav else ADLAR, n + 1)
        soru, c_ileri, c_ters, ek = _soru(g, adlar, k, en, az)
        bicim = g.randrange(5)
        out = []
        for sira, cevap, obur in ((adlar, c_ileri, c_ters), (adlar[::-1], c_ters, c_ileri)):
            on = _zincir(sira, k)
            g.shuffle(on)
            cv = f"{_yaz(bicim, sira, k)}{_gerekce(cevap, ek, sira, k)} Sonuç: {cevap}."
            out.append(_row(None, [(f"{' '.join(on)} {soru}", cv)], f"basamak-mantik-{n}", [f"Sonuç: {cevap}"],
                            [f"Sonuç: {obur}"]))
        return out
    return fn


def mantik_kopuk(g: random.Random, sinav: bool = False) -> list[dict | None]:
    """A > B, A > C, C > D: en sondaki B mi D mi bilinemez; B > C eklenince D. Yarısında ilişkiler ters (en öndeki
    bilinemez, "en" sorusu); bilinemez cevabının söyleyişi değişir (2026-12-28)."""
    k, en, az = g.choice(S_SIRA if sinav else SIRA)
    a, b, c, d = g.sample(S_ADLAR if sinav else ADLAR, 4)
    ters = g.random() < 0.5
    rel = [(a, b), (a, c), (c, d)]
    ek = (b, c)
    if ters:
        rel, ek = [(y, x) for x, y in rel], (c, b)
    soz = lambda x, y: f"{x}, {_ayril(y)} daha {k}."
    on = [soz(*r) for r in rel]
    on2 = on + [soz(*ek)]
    g.shuffle(on)
    g.shuffle(on2)
    soru, uc, yer = (en, "en önde", "geride") if ters else (az, "en sonda", "önde")
    tam = [d, c, b, a] if ters else [a, b, c, d]  # her zaman "en çok"tan "en az"a
    cevap = tam[0] if ters else tam[-1]
    bil = g.choice([f"Bilinemez: {a} hepsinden {yer}, ama {b} ile {d} hiç karşılaştırılmamış; {uc} hangisinin olduğu belli değil.",
                    f"Bilinemez. {b} ile {d} arasında hiçbir önerme yok; ikisi de {uc} olabilir.",
                    f"Bu önermelerle bilinemez: {b} ve {d} başkalarıyla kıyaslanmış, ama birbiriyle kıyaslanmamış.",
                    f"Bilinemez: zincir {b} ile {d} arasında kopuk. {uc.capitalize()} olan ikisinden biri, hangisi yazmıyor."])
    return [_row(None, [(f"{' '.join(on)} {soru}", bil)], "basamak-mantik-kopuk", ["Bilinemez*"], ["Sonuç:"]),
            _row(None, [(f"{' '.join(on2)} {soru}", f"{_yaz(g.randrange(5), tam, k)} Sonuç: {cevap}.")],
                 "basamak-mantik-kopuk", [f"Sonuç: {cevap}"], ["Bilinemez"])]


URETEN = {"basamak-hesap-1": hesap1, "basamak-hesap-2": hesap2, "basamak-hesap-3": hesap3, "basamak-mantik-2": _mantik(2),
          "basamak-mantik-3": _mantik(3), "basamak-mantik-4": _mantik(4), "basamak-mantik-kopuk": mantik_kopuk}


def basamak_rows(d: dict, n: int = N_CIFT) -> list[dict]:
    """İlçenin tohumundan (ortak akış tüketilmez); ikizin bir eşi süzgece takılırsa hiçbiri girmez"""
    g = random.Random(f"{d.get('seed', 0)}-basamak")
    out = []
    for fn in URETEN.values():
        for _ in range(n):
            c = fn(g, False)
            if all(c):
                out += c
    return out


def basamak_sinavi(cift: int = 28, seed: int = 7) -> list[dict]:
    """Sınav: yalnız sınavda geçen ürünler/adlarla; her basamak ayrı tür, ikizler aynı "cift" numarasıyla puanlanır"""
    g = random.Random(f"basamak-sinavi-{seed}")
    out, gorulen, i, deneme, turlar = [], set(), 0, 0, list(URETEN)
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
            out.append({"alan": "akil", "tur": kind, "bilgi": r.get("bilgi"), "gecmis": [], "soru": q, "altin": a,
                        "beklenen": r.get("isaret", []), "biri": r.get("biri", []), "yasak": r.get("yasakli", []),
                        "ajan": "chloe" if "hesap" in kind else "sophia", "bakis": "capa", "cift": f"basamak-{i}"})
        i += 1
    return out
