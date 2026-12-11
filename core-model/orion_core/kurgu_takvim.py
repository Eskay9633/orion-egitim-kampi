"""Türk takvimi ve kültür (2026-12-05; sahibin isteği: "İkisini de yap", fikir 4).

Gerçek (miladi) takvimle tarih hesabı; ilçe simülasyonunun 30 günlük aylarından bağımsızdır, çünkü burada öğrenilen
hesap telefonda gerçek takvimde kullanılır. Aileler:
  takvim-kalan      sabit resmî tatile / özel güne kaç gün kaldı (geçtiyse gelecek yılınki)
  takvim-gun        bir tarih haftanın hangi gününe denk geliyor; hafta sonuna denk gelen tatil kaydırılmaz
  takvim-bayram     dini bayram: tarihler YALNIZ "Bilgi:" satırındaki kasaba takviminden okunur (ay takvimi her yıl
                    yaklaşık 11 gün öne kayar); Ramazan Bayramı 3, Kurban Bayramı 4 gün; arife öğleden sonra yarım gün
  takvim-bayramyok  takvim verilmemişse tarih uydurulmaz: "takvime bakmam gerekir"
  takvim-ozel       Anneler Günü (Mayıs'ın 2. pazarı), Babalar Günü (Haziran'ın 3. pazarı)
  takvim-mevsim     ayın mevsim işleri (salça, tarhana, turşu, kombi bakımı ...)
Kasaba takvimindeki bayram tarihleri yaklaşık hesaptır (her yıl 11 gün öne); gerçek yılın tarihi diye öğretilmez,
satırda "kasaba takvimi" diye geçer. Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random
from datetime import date, timedelta

from .kurgu_asistan import _row
from .kurgu_soz import vary_row

AY = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
# Ay adından sonra yönelme eki: Nisan'a, Eylül'e
AY_E = {"Ocak": "a", "Şubat": "a", "Mart": "a", "Nisan": "a", "Mayıs": "a", "Haziran": "a", "Temmuz": "a", "Ağustos": "a",
        "Eylül": "e", "Ekim": "e", "Kasım": "a", "Aralık": "a"}
GUN = ["pazartesi", "salı", "çarşamba", "perşembe", "cuma", "cumartesi", "pazar"]
# (ay, gün, ad) — sabit resmî tatiller (tam gün)
RESMI = [(1, 1, "Yılbaşı"), (4, 23, "Ulusal Egemenlik ve Çocuk Bayramı"), (5, 1, "Emek ve Dayanışma Günü"),
         (5, 19, "Atatürk'ü Anma, Gençlik ve Spor Bayramı"), (7, 15, "Demokrasi ve Millî Birlik Günü"),
         (8, 30, "Zafer Bayramı"), (10, 29, "Cumhuriyet Bayramı")]
# Ay → mevsim işleri (yaygın gelenek; yöreden yöreye değişir)
MEVSIM = {
    6: "vişne ve çilek reçeli yapılır, erken sebzeler toplanır",
    7: "kayısı kurutulur, reçel kaynatılır, bahçe sabah ya da akşam sulanır",
    8: "salça kaynatılır, tarhana yapılır, domates ve biber kurutulur",
    9: "bağ bozumu yapılır, pekmez kaynatılır, patlıcan ve biber kurutulur",
    10: "turşu kurulur, kombi ya da soba bakımı yaptırılır, kışlık yakacak alınır",
    11: "zeytin hasadı başlar, kışlık giysiler çıkarılır, pencere ve kapı aralıkları kontrol edilir",
    5: "don tehlikesi geçince domates ve biber fidesi dikilir, kışlıklar kaldırılır",
}
BASE_RAMAZAN = date(2024, 4, 10)  # kasaba takviminin başlangıcı; her yıl yaklaşık 11 gün öne


def tarih(d: date, yil: bool = False, gun: bool = False) -> str:
    s = f"{d.day} {AY[d.month - 1]}" + (f" {d.year}" if yil else "")
    return s + (f" {GUN[d.weekday()]}" if gun else "")


def dat(d: date) -> str:
    """'23 Nisan' → "23 Nisan'a" """
    m = AY[d.month - 1]
    return f"{d.day} {m}'{AY_E[m]}"


def bugun_line(d: date) -> str:
    return f"Bugün: {tarih(d, yil=True, gun=True)}."


def kasaba_bayram(year: int) -> tuple[date, date]:
    """Kasaba takvimi: (Ramazan Bayramı 1. gün, Kurban Bayramı 1. gün) — yaklaşık, her yıl 11 gün öne"""
    k = year - 2024  # 2024..2029 arası yılın içinde kalır
    r = BASE_RAMAZAN.replace(year=year) - timedelta(days=11 * k) + timedelta(days=k // 3)
    return r, r + timedelta(days=68)


def gun_sayimi(a: date, b: date) -> str:
    """a'dan b'ye gün sayısı ay ay, açık işlemle (2026-12-10 veri temizliği: "121 gün" işlemsiz yazılıyordu; model gün
    farkında yanılıyor, telefondaki hesap denetçisi de işlemsiz sayıyı denetleyemez).
    "Mayıs sonuna 2 gün, Haziran 30 gün, Temmuz içinde 15 gün: 2 + 30 + 15 = 47 gün"; aradaki ay 2'den çoksa toplu."""
    n = (b - a).days
    if a.year == b.year and a.month == b.month:
        return f"{b.day} − {a.day} = {n} gün"
    nxt = date(a.year + (a.month == 12), a.month % 12 + 1, 1)
    head = (nxt - a).days - 1
    mids, cur = [], nxt
    while (cur.year, cur.month) < (b.year, b.month):
        nn = date(cur.year + (cur.month == 12), cur.month % 12 + 1, 1)
        mids.append((AY[cur.month - 1], (nn - cur).days))
        cur = nn
    parts = [f"{AY[a.month - 1]} sonuna {head} gün"]
    nums = [head]
    if len(mids) <= 2:
        parts += [f"{m} {k} gün" for m, k in mids]
        nums += [k for _, k in mids]
    else:
        tot = sum(k for _, k in mids)
        parts.append(f"{mids[0][0]}–{mids[-1][0]} arası {' + '.join(str(k) for _, k in mids)} = {tot} gün")
        nums.append(tot)
    parts.append(f"{AY[b.month - 1]} içinde {b.day} gün")
    nums.append(b.day)
    assert sum(nums) == n
    return ", ".join(parts) + ": " + " + ".join(str(k) for k in nums) + f" = {n} gün"


def nth_sunday(year: int, month: int, n: int) -> date:
    d = date(year, month, 1)
    d += timedelta(days=(6 - d.weekday()) % 7)
    return d + timedelta(days=7 * (n - 1))


def _today(rng: random.Random) -> date:
    return date(2024, 1, 1) + timedelta(days=rng.randrange(365 * 6))


def kalan(rng: random.Random, today: date) -> tuple[str, list[tuple[str, str]]]:
    m, dd, ad = rng.choice(RESMI)
    t = date(today.year, m, dd)
    gecti = t < today
    if gecti:
        t = date(today.year + 1, m, dd)
    n = (t - today).days
    q = rng.choice([f"{dat(t)} kaç gün kaldı?", f"{ad} için kaç gün var?", f"{tarih(t)} ne zaman, kaç gün sonra?"])
    if n == 0:
        a = f"{tarih(t)} bugün! {ad} kutlu olsun."
    else:
        a = (f"{tarih(t)} {ad}. " + ("Bu yılki geçti; bugün" if gecti else "Bugün") +
             f" {tarih(today)}, {tarih(t, yil=True)} tarihine {n} gün var ({gun_sayimi(today, t)}). O gün {GUN[t.weekday()]}.")
    return bugun_line(today), [(q, a)]


def gun(rng: random.Random, today: date) -> tuple[str, list[tuple[str, str]]]:
    m, dd, ad = rng.choice(RESMI)
    t = date(today.year, m, dd)
    q = rng.choice([f"Bu yıl {tarih(t)} hangi güne denk geliyor?", f"{ad} bu yıl hafta içine mi geliyor?"])
    w = t.weekday()
    a = f"{tarih(t, yil=True)} {GUN[w]} gününe denk geliyor."
    if w >= 5:
        a += " Hafta sonuna denk geldiği için ayrıca bir iş günü tatil olmuyor; resmî tatil kaydırılmaz."
    else:
        a += " Hafta içi olduğu için o gün resmî tatil, işler ve okullar kapalı."
        if m == 10:
            a += " Bir de 28 Ekim öğleden sonra yarım gün tatildir."
    return bugun_line(today), [(q, a)]


def bayram(rng: random.Random, today: date, var: bool) -> tuple[str, list[tuple[str, str]]]:
    r1, k1 = kasaba_bayram(today.year)
    which = rng.choice(["ramazan", "kurban"])
    first, days, ad = (r1, 3, "Ramazan Bayramı") if which == "ramazan" else (k1, 4, "Kurban Bayramı")
    last = first + timedelta(days=days - 1)
    arife = first - timedelta(days=1)
    q = rng.choice([f"{ad} bu yıl ne zaman, kaç gün sürüyor?", f"Bu yıl {ad} hangi tarihlerde?",
                    f"{ad} arifesi ne zaman? O gün çalışıyor muyuz?"])
    if not var:
        a = (f"{ad} ay takvimine göre belirlenir; her yıl yaklaşık 11 gün öne kayar. Bu yılki tarihi kesin bilmeden "
             "söylemeyeyim; takvimden bakmam gerekir. İstersen internetten bakayım.")
        return bugun_line(today), [(q, a)]
    ctx = (bugun_line(today) + f" Kasaba takvimi: Ramazan Bayramı {tarih(r1)}, Kurban Bayramı {tarih(k1)} başlıyor.")
    gunler = ", ".join(tarih(first + timedelta(days=i)) for i in range(days))
    a = (f"Kasaba takvimine göre {ad} {tarih(first)} {GUN[first.weekday()]} başlıyor ve {days} gün sürüyor: {gunler}; son günü "
         f"{tarih(last)} {GUN[last.weekday()]}. Arifesi bir gün önce, {tarih(arife)}; arife günü öğleden sonra yarım gün tatildir.")
    if first > today:
        a += f" Bugünden {(first - today).days} gün sonra ({gun_sayimi(today, first)})."
    return ctx, [(q, a)]


def ozel(rng: random.Random, today: date) -> tuple[str, list[tuple[str, str]]]:
    anne = rng.random() < 0.5
    y = today.year
    t = nth_sunday(y, 5, 2) if anne else nth_sunday(y, 6, 3)
    ad, kural = ("Anneler Günü", "Mayıs'ın ikinci pazarı") if anne else ("Babalar Günü", "Haziran'ın üçüncü pazarı")
    if t < today:
        y += 1
        t = nth_sunday(y, 5, 2) if anne else nth_sunday(y, 6, 3)
    q = rng.choice([f"{ad} bu sene ne zaman?", f"{ad} hangi gün, hediye için ne kadar vaktim var?"])
    ilk = nth_sunday(y, t.month, 1)
    k = 2 if anne else 3
    a = (f"{ad} her yıl {kural}dır; {y} yılında {AY[t.month - 1]} ayının ilk pazarı {ilk.day}, {k}. pazar "
         f"{ilk.day} + {7 * (k - 1)} = {t.day}: {tarih(t)} pazar. Bugünden {(t - today).days} gün sonra ({gun_sayimi(today, t)}).")
    return bugun_line(today), [(q, a)]


def mevsim(rng: random.Random, today: date) -> tuple[str, list[tuple[str, str]]] | None:
    m = today.month
    if m not in MEVSIM:
        return None
    q = rng.choice(["Bu ay hangi kışlık hazırlıklar yapılır?", "Bu mevsim evde ne iş yapılır, ne hazırlanır?",
                    f"{AY[m - 1]} ayında neler yapılır, annem hep bir şeyler hazırlardı?"])
    a = f"{AY[m - 1]} ayında genelde {MEVSIM[m]}. Bunlar yaygın geleneklerdir; yöreden yöreye değişebilir."
    return bugun_line(today), [(q, a)]


def takvim_rows(d: dict, rng: random.Random, n: int = 60) -> list[dict]:
    g = random.Random(int(d.get("seed", 0)) * 7331 + 73)  # ayrı akış: eski aileler aynen kalır
    ages = [a["who"].get("age") for a in (d.get("asistan") or [])[:200]] or [None]
    out = []
    for _ in range(n):
        today = _today(g)
        k = g.choice(["kalan", "gun", "bayram", "bayramyok", "ozel", "mevsim"])
        got = (kalan(g, today) if k == "kalan" else gun(g, today) if k == "gun" else
               bayram(g, today, k == "bayram") if k in ("bayram", "bayramyok") else ozel(g, today) if k == "ozel"
               else mevsim(g, today))
        if not got:
            continue
        ctx, turns = got
        out.append(vary_row(_row(ctx, turns, f"takvim-{k}"), g.choice(ages), g, 0.4))
    return [x for x in out if x]
