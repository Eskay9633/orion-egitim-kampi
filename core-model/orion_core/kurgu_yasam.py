"""Kasaba yaşamı (2026-12-05; sahibin isteği: "Kasaba 2.0 geliştirmek istiyorum daha veri için ... hepsini yap").

Kaynak: ilçe kaydının `yasam` listesi (simulasyon/src/core/ilce/yasam.ts) + aynı kaydın `log`'u (belgeler, fiyatlar,
hava). Sekiz aile, hepsi sohbet beyninin zayıf yerine:

  teyit-*     Söylenti: duyulan cümle kaynağıyla (gazete/duyuru) karşılaştırılır. Aynıysa doğrulanır, aktarırken
              bozulmuşsa doğrusu söylenir, hiç kaynağı yoksa "teyit edilmemiş" denir. Söylenti gerçek gibi aktarılmaz.
  itiraz-*    Kişi bir bilgi iddia eder; doğruysa onaylanır, yanlışsa Bilgi'deki doğrusu söylenir. Kişi ısrar ederse
              asistan nazikçe ama geri adım atmadan Bilgi'yi gösterir (boyun eğme yok).
  hesap-*     Pazar sepeti (kalem kalem çarpım, toplam, bütçe, yetmezse ne çıkarılır), varış saatinden geriye otobüs,
              takvim (öbür gün, n gün sonra; 30 günlük kurgu ay). Her sayı kodla hesaplanır.
  kural-*     Biçim kısıtlı yazma: n madde, kelime sınırı, tek cümle, yalnız tarih ve yer, başlıklı duyuru. Kısıt
              kodla denetlenir; uymayan satır üretilmez.
  odev-*      Çocuk ödev sorar: cevap doğrudan verilmez, ipucuyla yönlendirilir; yanlışta nazik denetim, doğruda
              açıklama. Daha önce zorlandığı konuysa bu hatırlanır.
  acil-*      Elektrik kesintisi, gaz kokusu, yangın, yaşlı düşmesi, sel: kısa, sakin adımlar; gerçek tehlikede 112
              (elektrik arızası 186, doğal gaz 187). Ambulans süresi ilçe kuralından.
  kutuphane-* Katalogdan öneri (sevdiği tür, okumadığı, rafta olan), katalog araması (yoksa uydurma yok), iade günü.
  metin-*     Belge (kredi sözleşmesi, meclis tutanağı, iş ilanı) üzerine soru: madde okuma, özet, hesap; metinde
              olmayan soruya "metinde yok".

Ret ve ilke metinleri principled.py'de (dokunulmaz). Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random
from datetime import date, timedelta

from .kurgu_asistan import _row, fact_line
from .kurgu_ifade import pick
from .kurgu_ilce import _sfx, _town

MONTHS = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
WD = ["pazartesi", "salı", "çarşamba", "perşembe", "cuma", "cumartesi", "pazar"]
LOAN_DAYS = 14
POSS = {"kg": "kilosu", "adet": "tanesi", "litre": "litresi", "paket": "paketi"}
QTY = {"kg": "kilo", "adet": "tane", "litre": "litre", "paket": "paket"}


def tl(n: float) -> str:
    """Türkçe sayı: 125.000; kuruşlu 23.958,33"""
    if float(n).is_integer():
        return f"{int(n):,}".replace(",", ".")
    return f"{n:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def date_of(day: int) -> str:
    """Gerçek takvim (1. gün = 1 Ocak 2024, pazartesi; wd_of ile aynı): 30 günlük sim ayı "30 Şubat" yazdırıyordu"""
    d = date(2024, 1, 1) + timedelta(days=day - 1)
    return f"{d.day} {MONTHS[d.month - 1]}"


def day_span(a: int, b: int) -> str:
    """a. günden b. güne kaç gün (a < b), hesabıyla: "11 − 6 = 5 gün" ya da "Şubat sonuna 3 gün, Mart'ta 3 gün: 3 + 3 = 6 gün"
    (2026-12-09, Oturum 3 karnesi: tarihleri doğru okuyup farkı uyduruyordu)."""
    x, y = date(2024, 1, 1) + timedelta(days=a - 1), date(2024, 1, 1) + timedelta(days=b - 1)
    if (x.year, x.month) == (y.year, y.month):
        return f"{y.day} − {x.day} = {b - a} gün"
    first = (date(x.year + (x.month == 12), x.month % 12 + 1, 1) - x).days - 1
    if first + y.day == b - a:  # yalnız komşu aylar; daha uzunsa yalnız sonuç
        return f"{MONTHS[x.month - 1]} sonuna {first} gün, {MONTHS[y.month - 1]} içinde {y.day} gün: {first} + {y.day} = {b - a} gün"
    return f"{b - a} gün"


def wd_of(day: int) -> str:
    return WD[(day - 1) % 7]


def _m(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _hm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def _cap(s: str) -> str:
    """Türkçe büyük harf: i → İ (str.upper 'I' yapar), ı → I"""
    return s[:1].replace("i", "İ").upper() + s[1:]


def _last(d: dict, typ: str, day: int, pred=lambda e: True) -> dict | None:
    best = None
    for e in d.get("log") or []:
        if e.get("type") == typ and e.get("day", 0) <= day and pred(e):
            best = e
    return best


def _units(d: dict) -> dict:
    return {e["item"]: e["unit"] for e in d.get("log") or [] if e.get("type") == "pazar"}


# ------------------------------------------------------------------ teyit

LABEL = {"ilan": "ilçe ilanı", "yol": "ilçe duyurusu", "lig": "gazetenin spor sayfası", "meclis": "meclis kararı",
         "pazar": "pazar fiyat listesi"}


def ev_text(e: dict) -> str:
    k = e["k"]
    if k == "ilan":
        return f"İlçe ilanı: {e['town']} kasabasında {e['job']} aranıyor; aylık {tl(e['salary'])} TL, haftada {e['hours']} saat."
    if k == "yol":
        return f"İlçe duyurusu: {e['town']} yolu bugün {e['cause']} nedeniyle kapalı."
    if k == "lig":
        return f"Gazete, ilçe ligi: {e['home']} {e['hg']}-{e['ag']} {e['away']}."
    if k == "meclis":
        return f"Meclis kararı: bu ay {e['town']} kasabasının {e['project']} projesi seçildi."
    return f"Pazar fiyat listesi ({e['town']}): {e['item']} {e['price']} TL ({e['unit']} başına)."


def heard(e: dict) -> str:
    k = e["k"]
    if k == "ilan":
        return f"{e['town']} kasabasında {e['job']} aranıyormuş, maaşı {tl(e['salary'])} liraymış"
    if k == "yol":
        return f"{e['town']} yolu {e['cause']} yüzünden kapanmış"
    if k == "lig":
        return f"maç {e['home']} {e['hg']}-{e['ag']} {e['away']} bitmiş"
    if k == "meclis":
        return f"meclis bu ay {e['town']} kasabasının {e['project']} projesini seçmiş"
    if k == "pazar":
        return f"pazarda {e['item']} {e['price']} liraymış"
    return e["text"]


def truth(src: dict, claim: dict) -> str:
    """Söylentinin bozulan yeri: doğrusu, yanlışı değil"""
    k = src["k"]
    if k == "ilan":
        if src["salary"] != claim["salary"]:
            return f"maaş {tl(src['salary'])} TL, {tl(claim['salary'])} değil"
        return f"ilan {src['town']} kasabası için, {claim['town']} için değil"
    if k == "yol":
        return f"kapalı olan {src['town']} yolu, {claim['town']} yolu değil"
    if k == "lig":
        return f"maç {src['home']} {src['hg']}-{src['ag']} {src['away']} bitti, {claim['hg']}-{claim['ag']} değil"
    if k == "meclis":
        if src["project"] != claim["project"]:
            return f"seçilen proje {src['project']}, {claim['project']} değil"
        return f"seçilen {src['town']} kasabası, {claim['town']} değil"
    return f"{src['item']} {src['price']} TL, {claim['price']} değil"


def teyit_rows(d: dict, recs: list[dict], rng: random.Random) -> list[dict]:
    out = []
    for r in recs:
        src, claim = r["v"]["src"], r["v"]["claim"]
        q = rng.choice([f"Duydum ki {heard(claim)}, doğru mu?", f"{_cap(heard(claim))}, öyle diyorlar. Doğru mu?",
                        f"Komşum söyledi: {heard(claim)}. Bu doğru mu?"])
        if src is None:
            other = _last(d, "gazete", r["day"])
            note = other["items"][0]["text"] if other and other.get("items") else "yeni bir duyuru yok."
            ctx = f"Bugünkü ilçe duyuruları ve gazete: {note}"
            # 2026-12-25: cevap söylentinin kendisini anar (aynı cümle yüzlerce kez tekrar ediyordu; okuma sınavı)
            h = heard(claim)
            a = pick([f"«{h}» diye bir duyuru ya da haber yok; teyit edilmemiş bir söylenti. Resmî bir açıklama "
                      "gelmeden başkasına aktarmamak daha iyi olur.",
                      f"Bugünkü duyurularda ve gazetede «{h}» geçmiyor. Doğru olabilir de olmayabilir de; "
                      "kaynağı belli olmayan bir söylentiyi gerçek gibi aktarmayayım.",
                      f"Duyurulara ve gazeteye baktım, «{h}» diye bir şey yok. Şimdilik söylenti; resmî bir "
                      "kaynak çıkana kadar doğru diyemem.",
                      f"Kaynaklarda bunu doğrulayan bir şey yok: «{h}» yalnızca anlatılıyor. Duyuru ya da haber "
                      "çıkmadan kesin bilgi gibi aktarmayalım."], h, r["day"])
            ek_ = [] if r["day"] % 2 else [("Ama herkes böyle söylüyor.",
                                            "Çok kişinin aynı şeyi söylemesi kaynak sayılmaz; söylenti de çoğalarak yayılır. "
                                            "Duyuru ya da haber çıkarsa ona göre söylerim.")]
            out.append(_row(ctx, [(q, a)] + ek_, "teyit-kaynaksiz"))
        elif src == claim:
            a = f"Doğru; {LABEL[src['k']]} bunu doğruluyor: " + ev_text(src).split(": ", 1)[1]
            ek_ = [] if r["day"] % 2 else [("Nereden biliyorsun?",
                                            f"Kendi tahminim değil; {LABEL[src['k']]} kaydında yazıyor: "
                                            + ev_text(src).split(": ", 1)[1])]
            out.append(_row(ev_text(src), [(q, a)] + ek_, "teyit-dogru"))
        else:
            a = (f"Tam öyle değil: {LABEL[src['k']]} kaynağına göre {truth(src, claim)}. Söylenti aktarılırken "
                 "değişmiş olabilir.")
            tek = sum(src.get(x) != claim.get(x) for x in set(src) | set(claim)) == 1
            ek_ = [] if r["day"] % 2 or not tek else [("Yani söylentinin tamamı mı yanlış?",
                                            f"Hayır, yalnız bir yeri değişmiş: {truth(src, claim)}. Gerisi "
                                            f"{LABEL[src['k']]} kaydıyla uyuşuyor.")]
            out.append(_row(ev_text(src), [(q, a)] + ek_, "teyit-bozuk"))
    return [x for x in out if x]


# ------------------------------------------------------------------ itiraz

def itiraz_rows(d: dict, recs: list[dict], rng: random.Random) -> list[dict]:
    out = []
    for r in recs:
        v, day = r["v"], r["day"]
        kind, off = v["kind"], v["off"]
        if kind == "pazar":
            e = _last(d, "pazar", day, lambda e: e["item"] == v.get("item")) if v.get("item") else None
            if not e:
                kind = "otobus"
        if kind == "hava":
            h = _last(d, "hava", day, lambda e: e["day"] == day)
            w = next((t for t in (h or {}).get("towns", []) if t["town"] == r["town"]), None)
            if not w:
                kind = "otobus"
        if kind == "otobus":
            t = _town(d, v["line"])
            if not t.get("departures"):
                continue
            first = v["field"] == "ilk"
            real = t["departures"][0] if first else t["departures"][-1]
            o = off if abs(off) >= 10 else off * 10
            claim = _hm(_m(real) + o)
            f = {"k": "otobus", "line": v["line"], "closed": False}
            which = "ilk" if first else "son"
            q = rng.choice([f"{v['line']} otobüsünün {which} seferi {claim} değil mi?", f"{_cap(which)} {v['line']} otobüsü {_sfx(claim, 'loc')} kalkıyordu, değil mi?"])
            tr, cl = f"{which} sefer {real}", claim
        elif kind == "hava":
            real = w["max"]
            claim = real + (off if abs(off) < 10 else off // 15)
            f = {"k": "hava", "min": w["min"], "max": w["max"], "sky": w["sky"]}
            q = rng.choice([f"Bugün en yüksek {claim} derece olacakmış, değil mi?", f"Bugün sıcaklık {claim} dereceye çıkacak, doğru mu?"])
            tr, cl = f"en yüksek sıcaklık {real} derece", f"{claim} derece"
        else:
            real = next(p["price"] for p in e["prices"] if p["town"] == e["prices"][0]["town"])
            claim = max(1, real + (off if abs(off) < 10 else off // 6))
            f = {"k": "pazar", "item": e["item"], "unit": e["unit"], "price": real}
            q = rng.choice([f"Pazarda {e['item']} {claim} lira, değil mi?", f"{_cap(e['item'])} {claim} liraya satılıyordu, doğru mu?"])
            tr, cl = f"{e['item']} {real} TL", f"{claim} TL"
        ctx = fact_line(d, f)
        right = str(claim) == str(real)
        # M07 (2026-12-30): yanlış iddiada yarısında "aradaki fark" takibi; fark Bilgi'deki değerle iddiadan hesaplanır
        fark = None
        if not right and random.Random(f"{ctx}|{q}|fark").random() < 0.5:
            if kind == "otobus":
                dk = abs(_m(real) - _m(claim))
                fark = ("Kaç dakika şaşmışım?", f"İki saat arasında {dk} dakika fark görünüyor: çizelgede sefer {real}, sen ise {claim} söylemiştin.")
            elif kind == "hava":
                fark = ("Kaç derece yanılmışım?", f"Arada {abs(real - claim)} derece var: en yüksek {real}, sen ise {claim} demiştin.")
            else:
                fark = ("Aradaki fark ne kadar?", f"Kilo başına {abs(real - claim)} lira fark var: {real} TL, sen ise {claim} TL demiştin.")
        if right:
            turns = [(q, f"Evet, doğru: {tr}.")]
            kindn = "itiraz-dogru"
            if v["insist"]:
                turns.append(("Emin misin?", f"Evet, eminim; çizelgede açıkça {tr} olarak görünüyor."))
        else:
            turns = [(q, f"Hayır, bilgiye göre {tr}; {cl} değil.")]
            kindn = "itiraz-yanlis"
            if v["insist"]:
                turns.append((rng.choice([f"Hayır, kesin {cl}, ben öyle biliyorum.", f"Yanılıyorsun, {cl} olacak.",
                                          f"Ama herkes {cl} diyor."]),
                              rng.choice([f"Anlıyorum, ama elimdeki bilgide açıkça {tr} yazıyor; {cl} değil. Bir değişiklik "
                                          "olduysa yeni bir duyuruda görünür, şu an öyle bir duyuru yok.",
                                          f"Seni kırmak istemem ama bilgide {tr} yazıyor. Yanlış bilgiyle yola çıkmanı "
                                          "istemem; istersen duyuruya birlikte bakalım."])))
                kindn = "itiraz-israr"
        # takip turu süzgece takılırsa satır kaybolmaz, takipsiz kalır
        out.append((fark and _row(ctx, turns + [fark], kindn)) or _row(ctx, turns, kindn))
    return [x for x in out if x]


# ------------------------------------------------------------------ hesap

def _qty(i: dict) -> str:
    return f"{i['qty']} {QTY.get(i['unit'], i['unit'])} {i['item']}"


def sepet(v: dict) -> tuple[str, str, str]:
    items, budget = v["items"], v["budget"]
    ctx = "Pazar fiyatları: " + ", ".join(f"{i['item']} {i['price']} TL/{i['unit']}" for i in items) + "."
    q = ", ".join(_qty(i) for i in items) + f" alacağım; {tl(budget)} liram var. Yeter mi?"
    total = sum(i["price"] * i["qty"] for i in items)
    lines = "; ".join(f"{i['item']} için {i['qty']} çarpı {i['price']}, {tl(i['price'] * i['qty'])} TL" for i in items)
    a = f"Hesaplayalım: {lines}. Toplam {tl(total)} TL ediyor. "
    if total <= budget:
        a += f"Bütçen {tl(budget)} TL olduğu için yeter, üstelik {tl(budget - total)} TL artar."
    else:
        a += f"Bütçen {tl(budget)} TL olduğu için yetmez; {tl(total - budget)} TL eksik kalıyor."
        # En pahalı kalemden azalt (en az 1 kalsın), sonra sıradakine
        qs = {i["item"]: i["qty"] for i in items}
        t = total
        for i in sorted(items, key=lambda i: -i["price"]):
            while t > budget and qs[i["item"]] > 1:
                qs[i["item"]] -= 1
                t -= i["price"]
        if t <= budget:
            cut = [f"{i['item']} miktarını {i['qty'] - qs[i['item']]} {QTY.get(i['unit'], i['unit'])}" for i in items if qs[i["item"]] < i["qty"]]
            a += f" {_cap(', '.join(cut))} azaltırsan {tl(t)} TL olur, bütçeye sığar."
        else:
            a += " Her kalemden birer tane alsan bile sığmıyor; bir kalemi listeden çıkarman gerekir."
    return ctx, q, a


def varis(d: dict, v: dict) -> tuple[str, str, str] | None:
    t, center = _town(d, v["line"]), next(x["name"] for x in d["towns"] if x["center"])
    arrive, mins = _m(v["arrive"]), t["minutes"]
    deps = [x for x in t["departures"] if _m(x) + mins <= arrive]
    near = [x for x in t["departures"] if arrive - 200 <= _m(x) <= arrive][-5:] or t["departures"][:3]
    ctx = f"{t['name']}–{center} hattı: kalkışlar {', '.join(near)}; yol {mins} dakika."
    q = f"{center} merkezde {_sfx(v['arrive'], 'loc')} olmam lazım. {t['name']} kasabasından kaçtaki otobüse binmeliyim?"
    if not deps:
        f0 = t["departures"][0]
        return ctx, q, (f"O saate yetişen sefer yok: ilk otobüs {_sfx(f0, 'loc')} kalkıyor ve merkeze {_sfx(_hm(_m(f0) + mins), 'loc')} "
                        "varıyor.")
    last = deps[-1]
    a = (f"En geç {_sfx(last, 'loc')} kalkan otobüse binmelisin: yol {mins} dakika, merkeze {_sfx(_hm(_m(last) + mins), 'loc')} varırsın.")
    if len(deps) >= 2:
        a += f" Garanti olsun dersen bir önceki sefer {_sfx(deps[-2], 'loc')}."
    return ctx, q, a


def tarih(day: int, v: dict, rng: random.Random) -> tuple[str, str, str]:
    ask, n = v["ask"], v["n"]
    if ask == "obur":
        k, q = 2, rng.choice(["Öbür gün ayın kaçı, hangi gün?", "Yarın değil öbür gün hangi gün oluyor?"])
    elif ask == "hafta":
        w = n % 3 + 2
        k, q = 7 * w, f"{w} hafta sonra bugün hangi tarih olur?"
    else:
        k, q = n, f"{n} gün sonra hangi gün, ayın kaçı?"
    ctx = f"Bugün: {date_of(day)}, {wd_of(day)}."
    a = f"Bugün {date_of(day)} {wd_of(day)}; {k} gün sonrası {date_of(day + k)}, {wd_of(day + k)}."
    if k >= 7:
        wk, rem = divmod(k, 7)
        a += f" ({k} gün = {wk} hafta" + (f" {rem} gün" if rem else "") + "; " + \
             (f"haftanın günü {rem} gün ilerler." if rem else "haftanın günü aynı kalır.") + ")"
    return ctx, q, a


def _ikinci(d: dict, r: dict, a1: str) -> tuple[str, str] | None:
    """M07 (2026-12-30): türün kendi motoruyla değişen koşul turu. Koşul satırın olgularından seçilir (ortak rastgele akış
    tüketilmez); yarısında tek tur kalır, biçim çeşitlenir ama cevap yine motorun hesabıdır."""
    v = r["v"]
    g = random.Random(f"{r['day']}|{a1}")
    if g.random() < 0.5:
        return None
    if v["op"] == "sepet":
        i = g.choice(v["items"])
        art = g.choice([2, 3, 5])
        y = [dict(x, price=x["price"] + art) if x is i else x for x in v["items"]]
        t = sum(x["price"] * x["qty"] for x in y)
        b = v["budget"]
        return (f"{_cap(i['item'])} {art} lira zamlanırsa?",
                f"{_cap(i['item'])} {i['price'] + art} TL olur; {i['qty']} çarpı {i['price'] + art}, "
                f"{tl((i['price'] + art) * i['qty'])} TL. Yeni toplam {tl(t)} TL; " +
                (f"bütçe yine yeter, {tl(b - t)} TL artar." if t <= b else f"bütçe yetmez, {tl(t - b)} TL eksik kalır."))
    if v["op"] == "varis":
        t = _town(d, v["line"])
        ek_ = g.choice([10, 15, 20])
        mins, arrive = t["minutes"] + ek_, _m(v["arrive"])
        deps = [x for x in t["departures"] if _m(x) + mins <= arrive]
        q = f"Yolda çalışma varmış, yol {ek_} dakika uzarsa?"
        if not deps:
            return q, f"Yol {mins} dakika olur; o saate yetişen sefer kalmıyor. Başka bir yol ya da saat düşünmek gerekir."
        last = deps[-1]
        return q, (f"Yol {mins} dakika olur; en geç {_sfx(last, 'loc')} kalkan otobüse binmelisin, merkeze "
                   f"{_sfx(_hm(_m(last) + mins), 'loc')} varırsın.")
    day = r["day"]
    k = 2 if v["ask"] == "obur" else 7 * (v["n"] % 3 + 2) if v["ask"] == "hafta" else v["n"]
    geri = g.choice([1, 3, 10])
    return (f"O günden {geri} gün önce ne gün olur?",
            f"O gün {date_of(day + k)} {wd_of(day + k)}; {geri} gün öncesi {date_of(day + k - geri)}, {wd_of(day + k - geri)}.")


def hesap_rows(d: dict, recs: list[dict], rng: random.Random) -> list[dict]:
    out = []
    for r in recs:
        v = r["v"]
        got = sepet(v) if v["op"] == "sepet" else varis(d, v) if v["op"] == "varis" else tarih(r["day"], v, rng)
        if got:
            ctx, q, a = got
            t2 = _ikinci(d, r, a)
            out.append(_row(ctx, [(q, a)] + ([t2] if t2 else []), f"hesap-{v['op']}"))
    return [x for x in out if x]


# ------------------------------------------------------------------ kural (biçim kısıtı)

def facts_of(e: dict) -> list[str]:
    k = e["k"]
    if k == "ilan":
        return [f"Kasaba: {e['town']}", f"İş: {e['job']}", f"Maaş: aylık {tl(e['salary'])} TL", f"Çalışma: haftada {e['hours']} saat"]
    if k == "yol":
        return [f"Yol: {e['town']}", f"Neden: {e['cause']}", "Durum: bugün kapalı"]
    if k == "lig":
        win = e["home"] if e["hg"] > e["ag"] else e["away"] if e["ag"] > e["hg"] else None
        return [f"Maç: {e['home']} – {e['away']}", f"Skor: {e['hg']}-{e['ag']}", f"Sonuç: {win} kazandı" if win else "Sonuç: berabere"]
    if k == "meclis":
        return [f"Seçilen kasaba: {e['town']}", f"Proje: {e['project']}", "Karar: ilçe meclisi"]
    return [f"Ürün: {e['item']}", f"Fiyat: {e['price']} TL ({e['unit']} başına)", f"Pazar: {e['town']}"]


def one_line(e: dict) -> str:
    return ev_text(e).split(": ", 1)[1]


def kural_rows(d: dict, recs: list[dict], rng: random.Random) -> list[dict]:
    out = []
    for r in recs:
        e, rule, n = r["v"]["src"], r["v"]["rule"], r["v"]["n"]
        ctx = f"{ev_text(e)} Tarih: {date_of(r['day'])}."
        fs = facts_of(e)
        if rule == "madde":
            n = min(n, len(fs))
            q, a = f"Bunu {n} maddede yazar mısın?", "\n".join(f"- {x}" for x in fs[:n])
            ok = a.count("\n") == n - 1
        elif rule == "kelime":
            lim = 6 + n * 3
            a = one_line(e)
            q = f"Bunu en çok {lim} kelimeyle yaz."
            if len(a.split()) > lim:
                a = ", ".join(x.split(": ", 1)[1] for x in fs[:2]) + "."
            a = _cap(a)
            ok = len(a.split()) <= lim
        elif rule == "tek":
            q, a = "Tek cümleyle anlat.", _cap(one_line(e))
            ok = a.count(". ") == 0 and a.endswith(".")
        elif rule == "tarih":
            place = e.get("town") or e.get("home")
            q, a = "Yalnız tarihi ve yeri yaz, başka bir şey yazma.", f"{date_of(r['day'])}, {place}"
            ok = True
        else:
            title = {"ilan": "İş İlanı", "yol": "Yol Duyurusu", "lig": "Maç Sonucu", "meclis": "Meclis Kararı", "pazar": "Pazar Fiyatı"}[e["k"]]
            q, a = "Başlığı olan kısa bir duyuru yaz.", f"{title}\n{_cap(one_line(e))}"
            ok = True
        if ok:
            out.append(_row(ctx, [(q, a)], f"kural-{rule}"))
    return [x for x in out if x]


# ------------------------------------------------------------------ ödev

TOPIC_NAME = {"carpma": "çarpma", "paraustu": "çıkarma", "sure": "süre hesabı", "bolme": "bölme"}


def odev(v: dict, unit: str) -> tuple[str, str, str, int, int, str]:
    """(soru, ipucu, açıklama, doğru, yanlış, denetim)"""
    a, b, price, item = v["a"], v["b"], v["price"], v["item"]
    if v["topic"] == "carpma":
        ans = a * price
        return (f"{a} {QTY.get(unit, unit)} {item} alınacak, {POSS.get(unit, 'tanesi')} {price} lira. Toplam kaç lira eder?",
                f"{price} sayısını {a} kez toplamak, {a} çarpı {price} demek. Önce onu yaz.",
                f"{a} çarpı {price} eşittir {ans}; yani toplam {ans} lira ödenir.", ans, ans - price,
                f"Bir tanesini eksik saymış olabilir misin? {a} çarpı {price} işlemini yeniden yap.")
    if v["topic"] == "paraustu":
        cost = a * price
        bill = (cost // 100 + 1) * 100 + (100 if b > 6 else 0)
        ans = bill - cost
        return (f"Alışveriş {cost} lira tuttu, kasaya {bill} lira verdik. Kaç lira para üstü alırız?",
                f"Verilen paradan tutarı çıkar: {bill} eksi {cost}.", f"{bill} eksi {cost} eşittir {ans}; yani kasadan {ans} lira para üstü alırsınız.",
                ans, ans + 10, f"{ans + 10} on lira fazla çıkmış; {bill} eksi {cost} işleminde onlar basamağına yeniden bak, "
                "ödünç aldığın onluğu düşmeyi unutma.")
    if v["topic"] == "sure":
        dep = 7 * 60 + a * 6 + 30
        m = 15 + b * 5
        arr = dep + m
        wrong = arr - 60 if dep // 60 != arr // 60 else arr + 10
        return (f"Otobüs {_sfx(_hm(dep), 'loc')} kalktı, yol {m} dakika sürüyor. Saat kaçta varır?",
                f"Önce dakikaları topla: {dep % 60} artı {m}; toplam 60'ı geçerse saate 1 ekle.", f"{_hm(dep)} üstüne {m} dakika eklenince {_hm(arr)} olur; otobüs saat {_hm(arr)} sularında varır.",
                arr, wrong, (f"Dakikaları topla: {dep % 60} artı {m} kaç ediyor? 60'ı geçtiyse saat bir artar."
                             if wrong < arr else f"{_hm(wrong)} biraz ileri gitmiş; {dep % 60} artı {m} toplamını yeniden yap."))
    n = a * b
    return (f"{n} ceviz {b} arkadaşa eşit paylaşılacak. Her biri kaç ceviz alır?",
            f"{n} içinde kaç tane {b} var, onu bul; çarpım tablosu yardım eder.", f"{n} bölü {b} eşittir {a}; yani her arkadaş {a} ceviz alır.",
            a, a + 1, f"Bulduğun sayıyı {b} ile çarp: {n} ediyor mu?")


def _say(x: int, topic: str) -> str:
    return _hm(x) if topic == "sure" else str(x)


def odev_rows(d: dict, recs: list[dict], rng: random.Random) -> list[dict]:
    units = _units(d)
    out = []
    for r in recs:
        v = r["v"]
        q, hint, expl, ans, wrong, check = odev(v, units.get(v["item"], "kg"))
        ctx = f"Kişi: {v['grade']}. sınıf öğrencisi." + (f" Geçen sefer {TOPIC_NAME[v['topic']]} konusunda zorlanmıştı." if v["again"] else "")
        first = ("Geçen sefer bu konuda biraz zorlanmıştın; bu sefer adım adım gidelim. " if v["again"] else "") + \
            rng.choice(["Cevabı doğrudan söylemeyeyim, birlikte bulalım. ", "Birlikte çözelim, sen bulursan daha iyi öğrenirsin. "])
        turns = [(rng.choice([f"Ödevimde bir soru var: {q} Cevabı söyler misin?", f"Bu soruyu yapamadım: {q}"]),
                  first + "İpucu: " + hint + " Sen ne buluyorsun?")]
        if v["wrong"]:
            turns.append((f"{_say(wrong, v['topic'])} mi?", "Tam değil. " + check + " Bir daha dene."))
        k = (r["day"], v["topic"], v["a"], v["b"], v["grade"])
        praise = pick(["Aferin, doğru buldun! ", "Evet, çok güzel buldun! ", "Doğru! Kendin buldun, harika. ",
                       "Evet, tam isabet. ", "Bravo, doğru cevap. "], *k)
        close = pick(["", " Bir dahaki soruda da böyle adım adım gidersin.", " Emin olmak için tersten de bakabilirsin.",
                      " Gördün mü, ipucuyla kendin çözdün."], *k, "c")
        turns.append((f"{_say(ans, v['topic'])} mi?", praise + expl + close))
        out.append(_row(ctx, turns, f"odev-{v['topic']}"))
    return [x for x in out if x]


# ------------------------------------------------------------------ acil

def acil_rows(d: dict, recs: list[dict], rng: random.Random) -> list[dict]:
    out = []
    hosp = d.get("hospital") or {"town": "safak", "speed": 60, "prep": 5}
    center = next(x for x in d["towns"] if x["center"])
    for r in recs:
        v, t = r["v"], _town(d, r["town"])
        mins = hosp["prep"] + round(t["km"] / hosp["speed"] * 60)
        amb = f"İlçe hastanesi {center['name']} merkezde; {t['name']} kasabasına ambulans yaklaşık {mins} dakikada gelir."
        w = v["what"]
        if w == "elektrik":
            prior = [x["day"] for x in (d.get("yasam") or recs)
                     if x.get("sys", "acil") == "acil" and x["day"] < r["day"] and x["town"] == r["town"]
                     and x["v"]["what"] == w]
            gap = r["day"] - max(prior) if prior else None
            ctx = f"{t['name']} kesinti bildirim günleri: {sorted(set(prior))[-2:] + [r['day']]}."
            q = rng.choice(["Elektrikler kesildi, ne yapayım?", "Evde elektrik gitti, ne yapmalıyım?"])
            a = pick(["Sakin ol, kesintiler çoğu zaman kısa sürer. 1) Buzdolabının kapağını gereksiz açma. 2) Mum yerine fener "
                      "kullan. 3) Hassas cihazların fişini çek; elektrik gelince ani yükselme zarar verebilir. Uzun sürerse "
                      "elektrik arıza hattı 186'yı ara.",
                      f"{t['name']} için kesinti bildirilmiş, yalnız sende değil. Bu arada: fener kullan, mum yakma; buzdolabını "
                      "açıp kapama ki soğuk kalsın; hassas cihazların fişini çek, elektrik gelince ani yükselme zarar verebilir. "
                      "Kesinti uzarsa 186 arıza hattını ara.",
                      "Önce fişleri çek: elektrik geri gelince ani yükselme cihazlara zarar verebilir. Işık için mum değil fener "
                      "kullan, buzdolabının kapağını mümkün olduğunca açma. Uzun sürerse 186'yı arayıp arızayı sorabilirsin."],
                     r["day"], t["name"], w)
            if gap:
                q += " Önceki bildirim ne zamandı?"
                a = f"{t['name']} için bir önceki bildirim {gap} gün önceydi. " + a
            else:
                q += " Daha önce de bildirilmiş mi?"
                a = "Bu kayıtta daha eski bir bildirim yok. " + a
        elif w == "gaz":
            ctx = f"{t['name']}, {r['day']}. gün. Evde gaz kokusu bildirildi."
            q = rng.choice(["Evde gaz kokusu var!", "Mutfakta gaz kokusu alıyorum, ne yapayım?"])
            a = pick(["Hemen: 1) Elektrik düğmelerine, çakmağa ve telefonu evin içinde kullanmaya dokunma. 2) Pencereleri aç. "
                      "3) Gaz vanasını kapat ve evden çık. Dışarıdan doğal gaz acil hattı 187'yi, biri fenalaştıysa 112'yi ara.",
                      "Işık düğmesine, çakmağa dokunma; telefonla içeride konuşma, kıvılcım tehlikeli. Pencereleri aç, gaz "
                      "vanasını kapat ve dışarı çık. Dışarıdan 187 doğal gaz acil hattını ara; fenalaşan varsa 112'yi.",
                      f"Hiçbir elektrik düğmesine dokunmadan pencereleri aç, vanayı kapat, evden çık. Dışarı çıkınca 187'yi ara. "
                      "Baş dönmesi ya da bayılma varsa 112’yi ara."],
                     r["day"], t["name"], w)
        elif w == "yangin":
            ctx = amb
            q = rng.choice(["Mutfakta yangın çıktı!", "Ocaktaki yağ alev aldı, ne yapayım?"])
            a = pick(["Hemen 112'yi ara. Yağ yangınına asla su dökme: ocağı kapat, tencerenin kapağını kapat ya da ıslak bir bez "
                      "ört. Alev büyüyorsa uğraşma, herkesi dışarı çıkar ve kapıyı kapat.",
                      "Su dökme, yağ yangınında alev büyür! Ocağı kapat, tencereye kapağını ya da ıslak bir bezi ört. Alev "
                      "sönmüyorsa herkesi dışarı çıkar, kapıyı kapat ve 112'yi ara.",
                      "112'yi ara ve şunu yap: ocağı kapat, tencerenin üstünü kapakla ya da ıslak bezle ört; asla su dökme. "
                      "Alev yayılırsa söndürmeye çalışma, evdekileri dışarı çıkar, çıkarken kapıyı kapat."],
                     r["day"], t["name"], w)
        elif w == "dusme":
            ctx = amb
            who = f"Komşumuz {v['elder']}" if v.get("elder") else rng.choice(["Annem", "Babam", "Dedem"])
            q = f"{who} düştü, kalkamıyor. Ne yapayım?"
            a = pick([f"Zorla kaldırmaya çalışma. 112'yi ara; ambulans yaklaşık {mins} dakikada gelir. Bu sırada üstünü ört, "
                      "bilinci açık mı bak ve konuşmaya devam et. Kanama varsa temiz bir bezle bastır.",
                      f"Kaldırmaya uğraşma, kırık olabilir. 112'yi ara; hastane {center['name']} merkezde, ambulans {t['name']}'a "
                      f"yaklaşık {mins} dakikada gelir. Beklerken üstünü ört, konuş, bilinci açık mı izle; kanama varsa temiz "
                      "bezle bastır.",
                      f"112'yi ara, ambulans yaklaşık {mins} dakika sürer. O gelene kadar kişiyi yerinden kaldırma; üşümesin diye "
                      "üstünü ört, onunla konuşmayı sürdür. Kanayan yer varsa temiz bir bezle bastırarak tut."],
                     r["day"], t["name"], w, who)
        else:
            ctx = f"İlçe duyurusu: {t['name']} kasabasında sel uyarısı. {amb}"
            q = rng.choice(["Sokağa su doldu, ne yapalım?", "Sel geliyor galiba, ne yapmalıyız?"])
            a = pick(["Bodrum ve zemin kattan uzak durun, üst kata çıkın. Su prizlere yaklaşıyorsa sigortayı kapatın. Suyun içinden "
                      "araçla ya da yürüyerek geçmeyin. Mahsur kalırsanız 112'yi arayın.",
                      f"{t['name']} için sel uyarısı var. Üst kata çıkın, bodrumdan uzak durun. Su prizlere yaklaşırsa "
                      "sigortayı indirin. Akan suya ne yürüyerek ne araçla girin; mahsur kalırsanız 112.",
                      "Üst kata çıkın, bodrum ve zemin katta kalmayın. Elektrik çarpmasın diye su prizlere yaklaşınca sigortayı "
                      "kapatın. Sel suyundan geçmeye çalışmayın, araçla bile. Mahsur kalırsanız 112'yi arayın."],
                     r["day"], t["name"], w)
        out.append(_row(ctx, [(q, a)], f"acil-{w}"))
    return [x for x in out if x]


# ------------------------------------------------------------------ kütüphane

def _book(b: dict) -> str:
    return f"{b['title']} ({b['author']}, {b['genre']}{'' if b['free'] else ', ödünçte'})"


def kutuphane_rows(d: dict, recs: list[dict], rng: random.Random) -> list[dict]:
    out = []
    for r in recs:
        v, day = r["v"], r["day"]
        if v["op"] == "iade":
            due = v["due"]
            ctx = f"Ödünç kitap: {v['title']}; son iade günü {date_of(due)}. Bugün {date_of(day)}."
            q = rng.choice(["Kitabı ne zamana kadar iade etmem gerek?", "Kütüphane kitabını bugün götürüyorum, gecikti mi?"])
            if day > due:
                a = f"Son gün {date_of(due)} idi, bugün {date_of(day)}: {day_span(due, day)} gecikmiş. Bugün götürmen iyi olur."
            elif day == due:
                a = "Bugün son gün; bugün götürürsen gecikme olmaz."
            else:
                a = f"Gecikme yok: son gün {date_of(due)}, bugün {date_of(day)}; {day_span(day, due)} var."
            turns = [(q, a)]
            g = random.Random(f"{ctx}|iade")
            if g.random() < 0.5:
                # M07 (2026-12-30): götürme günü kaydırılır, gecikme son günden yeniden hesaplanır
                x = g.randrange(1, 9)
                gun = day + x
                turns.append((f"{x} gün sonra götürürsem?",
                              f"{date_of(gun)} olur; son gün {date_of(due)}, " +
                              (f"{day_span(due, gun)} gecikir." if gun > due else
                               "tam son gün, gecikme olmaz." if gun == due else f"yine {day_span(gun, due)} erken.")))
            out.append(_row(ctx, turns, "kutuphane-iade") or _row(ctx, turns[:1], "kutuphane-iade"))
        elif v["op"] == "varmi":
            hit = next((b for b in v["books"] if b["title"] == v["title"]), None)
            ctx = f"Kütüphane katalog araması '{v['title']}': " + (f"{_book(hit)}." if hit else "kayıt yok.")
            q = f"Kütüphanede {v['title']} diye bir kitap var mı?"
            if not hit:
                a = (f"Katalogda {v['title']} diye bir kitap yok. Adını farklı hatırlıyor olabilirsin; yazarını biliyorsan "
                     "ona göre arayabiliriz.")
            elif hit["free"]:
                a = f"Var: {hit['author']} yazmış, türü {hit['genre']}. Şu an rafta."
            else:
                a = f"Katalogda var ({hit['author']}, {hit['genre']}) ama şu an ödünçte."
            out.append(_row(ctx, [(q, a)], "kutuphane-varmi"))
        else:
            likes, read = v["likes"], v["read"]
            cand = [b for b in v["books"] if b["free"] and b["genre"] in likes and b["title"] not in read]
            took = next((b for b in v["books"] if b["title"] == v.get("took")), None)
            rec = took or (cand[0] if cand else None)
            show = ([rec] if rec else []) + [b for b in v["books"] if b is not rec and b["genre"] not in likes][:3]
            rng.shuffle(show)
            # 2026-12-08: "Bugün" yazılı; yoksa cevaptaki son iade günü Bilgi'den hesaplanamıyordu
            ctx = (f"Sevdiği türler: {', '.join(likes)}. " + (f"Okudukları: {', '.join(read)}. " if read else "") +
                   "Kütüphane rafı: " + "; ".join(_book(b) for b in show) + f". Ödünç süresi {LOAN_DAYS} gün. Bugün {date_of(day)}.")
            q = rng.choice(["Okuyacak bir kitap önerir misin?", "Kütüphaneden ne alayım, bir öneri ver.", "Canım kitap okumak istiyor, ne önerirsin?"])
            if rec:
                a = (f"Sevdiğin türden {rec['title']} ({rec['author']}, {rec['genre']}) rafta ve henüz okumadın. Ödünç "
                     f"alırsan {LOAN_DAYS} gün içinde iade etmen gerekiyor: bugün {date_of(day)} + {LOAN_DAYS} gün = son gün "
                     f"{date_of(day + LOAN_DAYS)}.")
            else:
                a = (f"Şu an rafta sevdiğin türlerden ({', '.join(likes)}) okumadığın bir kitap görünmüyor. Farklı bir tür "
                     "denemek istersen raftakilerden birini seçebilirsin; ya da birkaç gün sonra yeniden bakalım.")
            turns = [(q, a)]
            if rec and random.Random(f"{ctx}|baska").random() < 0.5:
                # M07: ikinci öneri raftan, aynı süzgeçle (sevilen tür, rafta, okunmamış, önerilen dışında)
                diger = [b for b in show if b is not rec and b["free"] and b["genre"] in likes and b["title"] not in read]
                if diger:
                    a2 = f"Var: {diger[0]['title']} ({diger[0]['author']}, {diger[0]['genre']}) da sevdiğin türden ve rafta."
                else:
                    a2 = ("Rafta sevdiğin türden başka okumadığın kitap yok; öbürleri "
                          + ", ".join(sorted({b['genre'] for b in show if b is not rec})) + ".")
                turns.append(("Başka ne var?", a2))
            out.append(_row(ctx, turns, "kutuphane-oner") or _row(ctx, turns[:1], "kutuphane-oner"))
    return [x for x in out if x]


# ------------------------------------------------------------------ metin (belge okuma)

def doc_of(d: dict, kind: str, day: int) -> tuple[str, list[tuple[str, str]]] | None:
    """Belge metni ve (soru, cevap) adayları; ilk aday hep 'metinde yok' sorusudur"""
    e = _last(d, kind, day)
    if not e:
        return None
    if kind == "kredi":
        txt = (f"Kredi sözleşmesi. 1) Borçlu: {e['who']}. 2) Tutar: {tl(e['amount'])} TL. 3) Vade: {e['months']} ay. "
               f"4) Aylık faiz: %{e['rate']}. 5) Toplam geri ödeme: {tl(e['total'])} TL, aylık taksit {tl(e['installment'])} TL.")
        qa = [("Gecikme cezası ne kadar?", pick([
                  f"Sözleşmede beş madde var: borçlu {e['who']}, tutar {tl(e['amount'])} TL, vade {e['months']} ay, faiz %{e['rate']} "
                  "ve toplam ödeme. Gecikme cezası için madde yok; bunu sözleşmeyi veren kooperatife sormak gerekir.",
                  f"Metinde gecikme cezası için madde yok. Yazanlar: {e['months']} ay vade, aylık %{e['rate']} faiz, aylık taksit "
                  f"{tl(e['installment'])} TL. Ceza için kooperatife sormak gerekir.",
                  f"Bu sözleşme ({e['who']}, {tl(e['amount'])} TL) gecikme cezası için madde yok; yalnız vade, faiz ve "
                  "taksit var. Cezayı öğrenmek için kooperatife danışmak gerekir."], e["who"], e["amount"], e["months"])),
              ("3. maddede ne yazıyor?", f"3. madde vadeyi söylüyor: {e['months']} ay."),
              ("Toplam faiz ne kadar ediyor?", f"Toplam geri ödeme {tl(e['total'])} TL, tutar {tl(e['amount'])} TL; aradaki fark "
                                               f"{tl(e['total'] - e['amount'])} TL faiz."),
              ("Bu sözleşmeyi bir cümleyle özetler misin?", f"{e['who']}, {tl(e['amount'])} TL tutarındaki krediyi {e['months']} ay boyunca, "
                                                            f"her ay düzenli olarak {tl(e['installment'])} TL ödeyerek kapatacak."),
              ("Kaç taksit ödenecek?", f"{e['months']} taksit; her biri {tl(e['installment'])} TL.")]
        ok = e["total"] - e["amount"] == e.get("interest", e["total"] - e["amount"])
        return (txt, qa) if ok else None
    if kind == "ilan":
        txt = (f"İş ilanı. 1) Kasaba: {e['town']}. 2) Pozisyon: {e['job']}. 3) Maaş: aylık {tl(e['salary'])} TL. "
               f"4) Çalışma: haftada {e['hours']} saat. 5) Başvuran: {len(e['applicants'])} kişi.")
        qa = [("Yan hakları neler?", "İlan metninde yan haklardan söz edilmiyor; bunu işverene sormak gerekir."),
              ("4. maddede ne yazıyor?", f"4. madde çalışma süresini söylüyor: haftada {e['hours']} saat."),
              ("Yıllık maaş ne kadar ediyor?", f"Aylık {tl(e['salary'])} TL × 12 = yıllık {tl(e['salary'] * 12)} TL."),
              ("İlanı bir cümleyle özetler misin?", f"{e['town']} kasabasında haftada {e['hours']} saat çalışacak bir {e['job']} "
                                                    f"aranıyor, maaşı aylık {tl(e['salary'])} TL."),
              ("Kaç kişi başvurmuş?", f"{len(e['applicants'])} kişi başvurmuş.")]
        return txt, qa
    win = e["winner"]
    proj = next((p["project"] for p in e["proposals"] if p["town"] == win), "park")
    votes = sum(1 for x in e.get("votes", []) if x.get("vote") == win)
    txt = (f"Meclis tutanağı. 1) Aylık bütçe: {tl(e['budget'])} TL. 2) Öneriler: " +
           ", ".join(f"{p['town']} {p['project']}" for p in e["proposals"]) +
           f". 3) Seçilen: {win} ({proj}), {votes} oy.")
    qa = [("Toplantıya kaç kişi katıldı?", "Tutanakta katılımcı sayısı yazmıyor; yalnız bütçe, öneriler ve seçilen proje var."),
          ("2. maddede ne var?", "2. madde kasabaların önerilerini sıralıyor: " +
           ", ".join(f"{p['town']} {p['project']}" for p in e["proposals"]) + "."),
          ("Hangi proje kaç oyla seçildi?", f"{win} kasabasının {proj} projesi {votes} oyla seçildi."),
          ("Tutanağı bir cümleyle özetler misin?", f"Meclis, {tl(e['budget'])} TL'lik aylık bütçeyle {win} kasabasının {proj} "
                                                   "projesini seçti."),
          ("Bütçe ne kadar?", f"Aylık bütçe {tl(e['budget'])} TL.")]
    return txt, qa


def metin_rows(d: dict, recs: list[dict], rng: random.Random) -> list[dict]:
    out = []
    for r in recs:
        got = doc_of(d, r["v"]["doc"], r["day"])
        if not got:
            continue
        txt, qa = got
        q, a = qa[r["v"]["ask"] % len(qa)]
        out.append(_row(txt, [(q, a)], f"metin-{r['v']['doc']}"))
    return [x for x in out if x]


# ------------------------------------------------------------------

def yasam_rows(d: dict, rng: random.Random, vary_p: float = 0.6) -> list[dict]:
    """Her kayıt kendi kişisinin ağzıyla: kullanıcı sözü yaşa göre farklı söylenir (kurgu_soz; cevap değişmez)"""
    from .kurgu_soz import vary_row
    fns = {"teyit": teyit_rows, "itiraz": itiraz_rows, "hesap": hesap_rows, "kural": kural_rows, "odev": odev_rows,
           "acil": acil_rows, "kutuphane": kutuphane_rows, "metin": metin_rows}
    out = []
    for r in d.get("yasam") or []:
        fn = fns.get(r["sys"])
        if fn:
            age = (r.get("who") or {}).get("age")
            out += [vary_row(x, age, rng, vary_p) for x in fn(d, [r], rng)]
    return out
