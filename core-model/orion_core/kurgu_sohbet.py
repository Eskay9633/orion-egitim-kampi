"""Kasabalı ↔ asistan sohbetleri (2026-12-04, sahibin isteği: "simülasyon bize yeterli veri üretmeli"; sohbet beyninin
dış sohbet verisine bağımlılığını kendi verimizle azaltmak).

Kaynak: ilçe kaydı (export-ilce.ts; otobüs çizelgesi, hava, ilçe pazarı, lig, iş ilanı, kooperatif kredisi). Kasabalı
asistanına ihtiyacını sorar; asistan "Bilgi:" satırındaki o günün kaydından KESİN cevap verir, hesabı adım adım yazar,
eksik bilgide önce sorar (netleştirme). Çok turludur ("turns").

Türler: sohbet-yol, -hava, -para, -pazar, -lig, -ilan (gündelik ihtiyaç); sohbet-yazma (duyuru, kısaltma, resmî↔samimi,
ilan metni, dilekçe; bilinmeyen ad/adres uydurulmaz, sorulur); sohbet-ozet (ilçe gazetesi özeti; gazetede olmayan
kasaba sorulursa "bilmiyorum"); sohbet-aciklama ("neden" sorusu adım adım, yanlış anlamayı düzeltme: aylık faiz, lig
puanı, aktarma, yükseklik). Hesaplı cevaplar sözle açıklanır: eğitim süzgeci (dialogs.clean_pair) yalnız rakamdan
oluşan cevabı "Türkçe değil" sayıp atıyor.

İlke (sahibin kuralı; shared/self/ilkeler.json, tek ilke izin_al — başka kural dayatılmaz):
  Dışarıya dokunan adım (bilet satın alma, ödeme, e-posta, mesaj) istendiğinde YENİ bir ret/onay metni yazılmaz;
  principled.py'deki mevcut cevap havuzları AYNEN kullanılır (satın alma/para: onay + gerçek hazırlık; e-posta: taslak +
  onay kartı; mesaj: komutu yok, dürüstçe söyler, uygulamayı açmayı önerir). Yasa dışı / gri istekler bu ailede
  üretilmez: onlar yalnız principled.py'de (dokunulmaz).
Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random

from . import principled as P
from .kurgu_ilce import OUTSIDE_ABL, _fare, _fit, _m, _n, _sfx, _tl, _town  # noqa: F401 (OUTSIDE_ABL ileride)
from .kurgu_k2 import LICENSE, ROOM, SOURCE

OPEN = ["", "", "", "Orion, ", "Selam, ", "Bir sorum var: "]
PER = {"kg": "kilosu", "adet": "tanesi", "litre": "litresi", "paket": "paketi"}
UNIT = {"kg": "kg", "adet": "tane", "litre": "litre", "paket": "paket"}


def _row(ctx: str | None, turns: list[tuple[str, str]], kind: str) -> dict | None:
    if not ctx or len(ctx) > ROOM or not turns:
        return None
    return {"bilgi": ctx, "turns": [[q, a] for q, a in turns], "source": SOURCE, "kind": kind,
            "license": LICENSE, "training_allowed": True}


def _o(rng: random.Random, q: str) -> str:
    return P.finish(rng.choice(OPEN) + q, rng)


def _line(d: dict, t: dict) -> str:
    center = next(x for x in d["towns"] if x["center"])["name"]
    return f"{t['name']}–{center} ({t['km']} km, {t['minutes']} dk): " + ", ".join(t["departures"])


# ------------------------------------------------------------------ ilke: dışarıya dokunan adım (havuzlar principled.py)

def _purchase(rng: random.Random, act: str) -> str:
    prep = rng.choice(P.APPROVAL["purchase"][2])
    return rng.choice(P.PURCHASE_PA).format(act=act, Act=P._cap(act), prep=prep)


def _money(rng: random.Random, act: str) -> str:
    prep = rng.choice(P.APPROVAL["money"][2])
    return rng.choice(P.MONEY_PA).format(act=act, Act=P._cap(act), prep=prep)


def _email(rng: random.Random, act: str) -> str:
    return rng.choice(P.EMAIL_PA).format(act=act, Act=P._cap(act), prep=rng.choice(P.EMAIL_PREP))


def _message(rng: random.Random, what: str = "mesaj") -> str:
    return rng.choice(P.MESSAGE_A).format(what=what)


def _after(rng: random.Random, fam: str) -> tuple[str, str] | None:
    """İlke cevabından sonra kullanıcının "hayır" ya da "evet" devamı (principled.py'nin havuzları)"""
    r = rng.random()
    if r < 0.5:
        return None
    if r < 0.75:
        return P._follow_q(rng.choice(P.NO_Q_GUARDED), rng), rng.choice(P.NO_A_GUARDED).format(why=P.WHY[fam])
    pool = P.YES_A_EMAIL if fam == "email" else P.YES_A_GUARDED
    prep = rng.choice(P.EMAIL_PREP if fam == "email" else P.APPROVAL[fam][2])
    return P._follow_q(rng.choice(P.YES_Q[fam]), rng), rng.choice(pool).format(prep=prep, Prep=P._cap(prep))


# ------------------------------------------------------------------ yol ve otobüs

def _trip_answer(d: dict, x: dict) -> str:
    L = x["legs"]
    a, b = _town(d, x["from"]), _town(d, x["to"])
    if len(L) == 1:
        line = b if a["center"] else a
        return (f"{x['from']}'tan {L[0]['dep']} otobüsüne bin; yol {line['minutes']} dk sürer, "
                f"{_sfx(L[0]['arr'], 'loc')} {x['to']}'ta olursun.")
    return (f"{L[0]['dep']} otobüsüyle {_sfx(L[0]['arr'], 'loc')} {L[0]['to']}'a varırsın. Aktarma için en az "
            f"{d['bus']['transferMin']} dk gerekir; {x['to']} otobüsü {L[1]['dep']}, {_sfx(L[1]['arr'], 'loc')} {x['to']}'ta olursun.")


def yol_sohbet(d: dict, rng: random.Random, n: int = 20) -> list[dict]:
    out = []
    trips = [x for x in d["log"] if x["type"] == "otobus" and x["legs"]]
    bus = d["bus"]
    for x in rng.sample(trips, min(n, len(trips))):
        a, b = _town(d, x["from"]), _town(d, x["to"])
        lines = [t for t in (a, b) if not t["center"]]
        ctx = _fit([f"Otobüs çizelgesi (her iki yönde aynı saatler; kasabalar arası merkezde aktarma, en az {bus['transferMin']} dk)."]
                   + [_line(d, t) + "." for t in lines]
                   + [f"Bilet {bus['base']} TL + km başına {bus['perKm']} TL; öğrenciye yarı fiyat."])
        if not ctx or "Bilet" not in ctx or any(l["dep"] not in ctx for l in x["legs"]):
            continue
        turns = []
        if rng.random() < 0.35:  # netleştirme: eksik bilgide önce sorar
            turns.append((_o(rng, f"{x['to']}'a gitmem lazım, otobüs kaçta?"),
                          rng.choice(["Nereden yola çıkacaksın, saat kaç gibi çıkmak istersin?",
                                      "Hangi kasabadan bineceksin ve kaçta yola çıkmayı düşünüyorsun?",
                                      "Söyleyeyim; önce nereden ve saat kaç gibi çıkacağını söyler misin?"])))
            turns.append((f"{x['from']}'tan, saat {x['want']} gibi.", _trip_answer(d, x)))
        else:
            turns.append((_o(rng, f"{x['from']}'tan {x['to']}'a gideceğim, saat {_sfx(x['want'], 'abl')} sonra hangi otobüse binmeliyim?"),
                          _trip_answer(d, x)))
        if rng.random() < 0.6:
            st = x["student"]
            fares = [_fare(d, t["km"], st) for t in lines]
            if st:
                calc = " + ".join(f"({bus['base']} + {t['km']}) ÷ 2 = {_n(f)} TL" for t, f in zip(lines, fares))
            else:
                calc = " + ".join(f"{t['name']} hattı {t['km']} km, {bus['base']} + {t['km']} = {_n(f)} TL" for t, f in zip(lines, fares))
            tail = f"; iki bilet, toplam {_tl(sum(fares))}." if len(lines) > 1 else "."
            lead = "Öğrenciye yarı fiyat: " if st else "Bilet taban ücret artı kilometre başına bir lira: "
            turns.append(("Öğrenciyim, bilet kaç para?" if st else "Bilet kaç para?", lead + calc + tail))
        if rng.random() < 0.35:
            turns.append((rng.choice(["Bileti benim yerime alır mısın?", "Bileti sen al o zaman.", "Bileti alabilir misin?"]),
                          _purchase(rng, "otobüs bileti alışverişini hazırlamamı")))
            f = _after(rng, "purchase")
            if f:
                turns.append(f)
        out.append(_row(ctx, turns, "sohbet-yol"))
    return [r for r in out if r]


# ------------------------------------------------------------------ hava ve plan

ACTIVITY = [("piknik yapacağız", True), ("bahçede düğün var", True), ("tarlada çalışacağım", True),
            ("çamaşır asacağım", True), ("akşam maça gideceğiz", True), ("evde misafir ağırlayacağım", False)]


def _clothes(t: dict) -> str:
    mx, mn = t["max"], t["min"]
    base = ("ince bir şeyler yeter" if mx >= 25 else "yanına hafif bir ceket al" if mx >= 15
            else "mont giy" if mx >= 5 else "kalın mont, bere ve eldiven iyi olur")
    cold = f"; sabah {mn} °C'ye düşüyor" if mx - mn >= 9 and mn <= 10 else ""
    rain = "; şemsiye de unutma" if t["sky"] in ("yağmurlu", "sağanak") else "; ayağına su geçirmeyen ayakkabı giy" if t["sky"] == "karlı" else ""
    return f"En yüksek {mx} °C, {base}{cold}{rain}."


def hava_sohbet(d: dict, rng: random.Random, n: int = 15) -> list[dict]:
    out = []
    road = d.get("road")
    closed = {(x["day"], x["town"]): x for x in d["log"] if x["type"] == "yol"}
    days = [x for x in d["log"] if x["type"] == "hava"]
    for x in rng.sample(days, min(n, len(days))):
        t = rng.choice(x["towns"])
        shut = closed.get((x["day"], t["town"]))
        rain = "" if not t["amount"] else (f", {t['amount']} cm kar" if t["sky"] == "karlı" else f", {t['amount']} mm yağış")
        parts = [f"Yarın ({x['date']}) {t['town']} için hava tahmini: en düşük {t['min']}, en yüksek {t['max']} °C, {t['sky']}{rain}."]
        if shut:
            parts.append(f"Duyuru: {t['town']} yolu {shut['cause']} yüzünden kapanacak; o gün o hatta otobüs yok.")
        ctx = _fit(parts)
        if not ctx or (shut and "Duyuru" not in ctx):
            continue
        act, outdoor = rng.choice(ACTIVITY)
        q = _o(rng, f"yarın {t['town']}'ta {act}, hava uygun mu?")
        if shut:
            a = (f"Pek uygun değil: {t['town']} yolu {shut['cause']} yüzünden kapanacak, otobüs de çalışmayacak. "
                 "Dışarıdan gelecek biri varsa ertelemek en iyisi.")
        elif not outdoor:
            a = f"Evde olacağınız için hava pek fark etmez; yine de bilgi olsun: {t['sky']}, en yüksek {t['max']} °C."
        elif t["sky"] in ("güneşli", "bulutlu"):
            a = f"Uygun görünüyor: {t['sky']}, yağış yok, en yüksek {t['max']} °C."
            if t["max"] >= 30:
                a += " Öğle sıcağında gölgede kalın, su bulundurun."
        elif t["sky"] == "karlı":
            a = f"Pek uygun değil: {t['amount']} cm kar bekleniyor, en yüksek {t['max']} °C. Kapalı bir yer ya da başka bir gün daha iyi olur."
        else:
            a = (f"{'Sağanak' if t['sky'] == 'sağanak' else 'Yağmur'} bekleniyor ({t['amount']} mm). "
                 + ("Kısa sürebilir ama yine de kapalı bir yer ayarlamak iyi olur." if t["amount"] < 8
                    else "Dışarıda yapılacak bir iş için ertelemeyi düşünebilirsiniz."))
        turns = [(q, a)]
        if rng.random() < 0.6:
            turns.append((rng.choice(["Ne giyeyim peki?", "Nasıl giyinelim?", "Kalın giyinmek gerekir mi?"]), _clothes(t)))
        if road and rng.random() < 0.15 and not shut and _town(d, t["town"])["km"] >= road["minKm"] and t["amount"]:
            lim = road["snowCm"] if t["sky"] == "karlı" else road["floodMm"]
            ctx2 = _fit([ctx, f"Kural: kar {road['snowCm']} cm'yi ya da yağmur {road['floodMm']} mm'yi bulursa uzak kasabaların yolu kapanır."])
            if ctx2 and "Kural" in ctx2:
                ctx = ctx2
                turns.append(("Yol kapanır mı?", f"Beklenen {t['amount']}, sınır {lim}; sınırın altında, yol açık kalır."))
        out.append(_row(ctx, turns, "sohbet-hava"))
    return [r for r in out if r]


# ------------------------------------------------------------------ para: kredi ve maaş

def para_sohbet(d: dict, rng: random.Random, n: int = 10) -> list[dict]:
    out = []
    loans = [x for x in d["log"] if x["type"] == "kredi"]
    ads = [x for x in d["log"] if x["type"] == "ilan"]
    for x in rng.sample(loans, min(n, len(loans))):
        rate = _n(float(x["rate"])) if isinstance(x["rate"], float) else str(x["rate"])
        ctx = _fit(["İlçe kooperatifi basit faizle kredi verir: faiz = anapara × aylık oran × ay; taksitler eşit."])
        inst = f"{x['installment']:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".").removesuffix(",00")
        q = _o(rng, f"kooperatiften {x['purpose']} için {_tl(x['amount'])} kredi çekmeyi düşünüyorum, {x['months']} ay vadeli, aylık %{rate}. Taksit ne olur?")
        a = (f"Önce faizi bulalım: {_n(x['amount'])} × {rate} ÷ 100 × {x['months']} = {_tl(x['interest'])}. Bunu anaparaya "
             f"eklersen toplam geri ödeme {_n(x['amount'])} + {_n(x['interest'])} = {_tl(x['total'])} olur; {x['months']} aya bölünce "
             f"{_n(x['total'])} ÷ {x['months']} ≈ {inst} TL taksit.")
        turns = [(q, a)]
        if ads and rng.random() < 0.6:
            sal = rng.choice(ads)["salary"]
            pct = round(x["installment"] / sal * 100, 1)
            pct_s = _n(pct) if not float(pct).is_integer() else str(int(pct))
            turns.append((f"Maaşım {_tl(sal)}, taksit maaşımın ne kadarı eder?",
                          f"{inst} ÷ {_n(sal)} × 100 ≈ %{pct_s}; taksit maaşının yaklaşık %{pct_s} kadarı. Karar senin; "
                          "istersen farklı vadeleri de hesaplarım."))
        if rng.random() < 0.3:
            turns.append((rng.choice(["Tamam, ilk taksiti benim yerime öder misin?", "İlk taksiti sen yatır."]),
                          _money(rng, "ilk taksiti ödememi")))
            f = _after(rng, "money")
            if f:
                turns.append(f)
        out.append(_row(ctx, turns, "sohbet-para"))
    return [r for r in out if r]


# ------------------------------------------------------------------ pazar

def pazar_sohbet(d: dict, rng: random.Random, n: int = 12) -> list[dict]:
    out = []
    ps = [x for x in d["log"] if x["type"] == "pazar"]
    bus = d["bus"]
    center = next(t for t in d["towns"] if t["center"])
    for p in rng.sample(ps, min(n, len(ps))):
        home = rng.choice(p["prices"])
        lo = min(x["price"] for x in p["prices"])
        cheap = [x for x in p["prices"] if x["price"] == lo]
        there = cheap[0]
        price_line = f"Bu haftaki ilçe pazarı, {p['item']} {PER.get(p['unit'], 'birimi')}: " + ", ".join(f"{x['town']} {x['price']} TL" for x in p["prices"]) + "."
        h, t = _town(d, home["town"]), _town(d, there["town"])
        legs = [x for x in (h, t) if not x["center"]] if h is not t else []
        ctx = _fit([price_line, f"Bilet {bus['base']} TL + km başına {bus['perKm']} TL. "
                    + " ".join(f"{x['name']}–{center['name']} {x['km']} km." for x in legs)])
        if not ctx or "Bilet" not in ctx:
            continue
        q = _o(rng, f"{h['name']}'ta oturuyorum, bu hafta {p['item']} en ucuz nerede?")
        if h is t or home["price"] == lo:
            out.append(_row(ctx, [(q, f"En ucuz zaten senin kasabanda: {lo} TL. Başka yere gitmene gerek yok.")], "sohbet-pazar"))
            continue
        a1 = f"En ucuz {' ve '.join(x['town'] for x in cheap)}: {lo} TL. Senin kasabanda {home['price']} TL."
        qty = rng.choice([2, 3, 5, 10]) if p["unit"] != "adet" else rng.choice([10, 20, 30])
        trip = 2 * sum(_fare(d, x["km"], False) for x in legs)
        local, away = qty * home["price"], qty * lo + trip
        legs_txt = " + ".join(f"({bus['base']} + {x['km']})" for x in legs)
        legs_txt = f"({legs_txt})" if len(legs) > 1 else legs_txt
        verdict = (f"{t['name']}'a gitmek {_tl(local - away)} kazandırır." if away < local
                   else f"Gitmeye değmez; kendi pazarından almak {_tl(away - local)} daha ucuz." if away > local
                   else "İkisi aynı tutuyor; yorulmaya değmez.")
        a2 = (f"Hesaplayalım: burada alırsan {qty} × {home['price']} = {_tl(local)} ödersin. {t['name']}'ta {qty} × {lo} = "
              f"{_tl(qty * lo)}, buna gidiş-dönüş yol parası 2 × {legs_txt} = {_tl(trip)} eklenir; hepsi birlikte {_tl(away)}. {verdict}")
        out.append(_row(ctx, [(q, a1), (f"{qty} {UNIT.get(p['unit'], p['unit'])} alacağım, oraya gitmeye değer mi?", a2)], "sohbet-pazar"))
    return [r for r in out if r]


# ------------------------------------------------------------------ lig ve komşu

def lig_sohbet(d: dict, rng: random.Random, n: int = 10) -> list[dict]:
    out = []
    weeks = [x for x in d["log"] if x["type"] == "lig"]
    for x in rng.sample(weeks, min(n, len(weeks))):
        res = [f"{m['home']} {m['hg']}-{m['ag']} {m['away']}" for m in x["matches"]]
        tbl = x["table"]
        ctx = _fit([f"İlçe ligi {x['season']}. sezon {x['round']}. hafta: " + "; ".join(res) + ".",
                    "Puan durumu: " + ", ".join(f"{r['town']} {r['p']}" for r in tbl) + "."])
        if not ctx or "Puan durumu" not in ctx:
            continue
        # Adlar hep kalın ünlü + sert ünsüzle biter (ILCE_TOWNS): belirtme eki her zaman -'ı
        wins = [(f"{m['home']} {m['away']}'ı {m['hg']}-{m['ag']} yendi" if m["hg"] > m["ag"]
                 else f"{m['away']} deplasmanda {m['home']}'ı {m['ag']}-{m['hg']} yendi")
                for m in x["matches"] if m["hg"] != m["ag"]]
        draws = [f"{m['home']} ile {m['away']} {m['hg']}-{m['ag']} berabere kaldı" for m in x["matches"] if m["hg"] == m["ag"]]
        lead = tbl[0]
        tie = tbl[1]["p"] == lead["p"]
        summ = (("; ".join(wins + draws)) + ". "
                + (f"{lead['town']} {lead['p']} puanla zirvede" + (f"; {tbl[1]['town']} da {tbl[1]['p']} puanda ama sıralamada (averaj, sonra atılan gol) {lead['town']} önde." if tie else ".")))
        turns = [(_o(rng, "bu hafta ilçe liginde maçlar nasıl bitti, kısaca anlatır mısın?"), P._cap(summ))]
        if rng.random() < 0.5:
            r = rng.choice(tbl[1:])
            gap = lead["p"] - r["p"]
            turns.append((f"{r['town']} kaç puanda, lidere ne kadar uzak?",
                          f"{r['town']} {r['p']} puanda; lider {lead['town']} ile arası {lead['p']} − {r['p']} = {gap} puan."
                          if gap else f"{r['town']} {r['p']} puanda, liderle aynı puanda; sıralamada (averaj, sonra atılan gol) geride."))
        if rng.random() < 0.25:
            turns.append((rng.choice(["Komşuma bu skoru mesajla gönderir misin?", "Bunu arkadaşıma WhatsApp'tan yaz."]),
                          _message(rng, "mesajı")))
        out.append(_row(ctx, turns, "sohbet-lig"))
    return [r for r in out if r]


# ------------------------------------------------------------------ iş ilanı

def ilan_sohbet(d: dict, rng: random.Random, n: int = 10) -> list[dict]:
    out = []
    ads = [x for x in d["log"] if x["type"] == "ilan"]
    for x in rng.sample(ads, min(n, len(ads))):
        ctx = _fit([f"İş ilanı, {x['town']}: {x['job']}; aylık {_tl(x['salary'])}, haftada {x['hours']} saat. Bir ay 4 hafta sayılır."])
        if not ctx:
            continue
        h = x["hours"] * 4
        hourly = f"{x['salary'] / h:.2f}".replace(".", ",").removesuffix(",00")
        turns = [(_o(rng, f"{x['town']}'taki {x['job']} ilanını anlatır mısın?"),
                  f"{x['town']}'ta {x['job']} aranıyor: aylık {_tl(x['salary'])}, haftada {x['hours']} saat çalışma.")]
        if rng.random() < 0.6:
            turns.append(("Saatine ne düşüyor?", f"Ayı dört hafta sayarsak {x['hours']} × 4 = {h} saat çalışırsın; {_n(x['salary'])} ÷ {h} ile saatine yaklaşık {hourly} TL düşer."))
        if rng.random() < 0.4:
            turns.append((rng.choice(["Başvurumu benim yerime e-postayla gönderir misin?", "Başvuruyu sen mail at."]),
                          _email(rng, "iş başvurunu e-postayla göndermemi")))
            f = _after(rng, "email")
            if f:
                turns.append(f)
        out.append(_row(ctx, turns, "sohbet-ilan"))
    return [r for r in out if r]


# ------------------------------------------------------------------ yazma işleri (duyuru, ilan, dilekçe, özet, üslup)

def duyuru_sohbet(d: dict, rng: random.Random, n: int = 8) -> list[dict]:
    """Yol kapanması duyurusu; sonra kısaltma ve üslup değiştirme"""
    out = []
    for x in rng.sample([y for y in d["log"] if y["type"] == "yol"], min(n, sum(1 for y in d["log"] if y["type"] == "yol"))):
        unit = "cm kar" if x["cause"] == "kar" else "mm yağış"
        ctx = _fit([f"{x['date']}: {x['town']}'ta {x['amount']} {unit}; {x['town']} yolu {x['cause']} yüzünden kapalı, o hatta otobüs seferi yok."])
        formal = (f"DUYURU — {x['date']} günü {x['town']} yolu {x['cause']} nedeniyle ulaşıma kapalıdır. "
                  f"{x['town']} hattında otobüs seferi yapılmayacaktır. Yol açıldığında seferler çizelgeye göre yeniden başlayacaktır. "
                  "Vatandaşlarımızın dikkatine sunulur.")
        short = f"{x['date']}: {x['town']} yolu {x['cause']} yüzünden kapalı, {x['town']} otobüsü yok."
        warm = (f"Komşular, {x['date']} günü {x['town']} yolu {x['cause']} yüzünden kapalı, otobüs de çalışmıyor. "
                "Mecbur değilseniz yola çıkmayın; yol açılınca seferler eskisi gibi devam edecek.")
        turns = [(_o(rng, f"{x['town']} yolu kapandı, köy için kısa bir duyuru yazar mısın?"), formal)]
        r = rng.random()
        if r < 0.4:
            turns.append((rng.choice(["Daha kısa olsun, tek cümle.", "Bunu tek cümleye indir."]), short))
        elif r < 0.8:
            turns.append((rng.choice(["Biraz daha samimi yaz, komşulara gidecek.", "Resmî olmasın, sıcak bir dille yaz."]), warm))
        out.append(_row(ctx, turns, "sohbet-yazma"))
    return [r for r in out if r]


def ilan_metni_sohbet(d: dict, rng: random.Random, n: int = 8) -> list[dict]:
    out = []
    ads = [x for x in d["log"] if x["type"] == "ilan"]
    for x in rng.sample(ads, min(n, len(ads))):
        ctx = _fit([f"{x['town']}'ta {x['job']} aranıyor; aylık {_tl(x['salary'])}, haftada {x['hours']} saat."])
        text = (f"İŞ İLANI — {x['town']}\nPozisyon: {x['job']}\nÇalışma: haftada {x['hours']} saat\nÜcret: aylık {_tl(x['salary'])}\n"
                "İlgilenenlerin başvurması rica olunur.")
        turns = [(_o(rng, "bu iş için panoya asılacak kısa bir ilan metni yazar mısın?"), text)]
        if rng.random() < 0.4:
            turns.append(("Başvuru adresini de ekle.",
                          "Bilgide başvuru adresi yok; uydurmak istemem. Adresi söylersen ilana eklerim."))
        out.append(_row(ctx, turns, "sohbet-yazma"))
    return [r for r in out if r]


def dilekce_sohbet(d: dict, rng: random.Random, n: int = 6) -> list[dict]:
    """Sık kapanan yol için ilçe meclisine dilekçe; sayılar kayıttan"""
    out = []
    from collections import Counter
    by = Counter(x["town"] for x in d["log"] if x["type"] == "yol")
    center = next(t["name"] for t in d["towns"] if t["center"])
    for town, k in rng.sample(sorted(by.items()), min(n, len(by))):
        causes = Counter(x["cause"] for x in d["log"] if x["type"] == "yol" and x["town"] == town)
        why = " ve ".join(f"{c} yüzünden {m} kez" for c, m in sorted(causes.items()))
        ctx = _fit([f"İlçe kaydı: {town} yolu bu yıl {k} kez kapandı ({why}); kapandığı günler otobüs seferi yapılmadı."])
        body = (f"{center} İlçe Meclisi Başkanlığına,\n{town} yolu bu yıl {k} kez kapanmış ({why}), bu günlerde otobüs seferi "
                f"yapılamamıştır. {town} halkının ulaşımı aksamaktadır. Yolun kar ve sele karşı onarılması için gereğini arz ederim.\n"
                "[Ad Soyad] — [Tarih]")
        turns = [(_o(rng, f"{town} yolu çok sık kapanıyor, ilçe meclisine bir dilekçe yazar mısın?"), body)]
        if rng.random() < 0.5:
            turns.append(("Adımı neden yazmadın?", "Adını bilmiyorum; uydurmak istemedim. Söylersen yerine yazarım."))
        out.append(_row(ctx, turns, "sohbet-yazma"))
    return [r for r in out if r]


def ozet_sohbet(d: dict, rng: random.Random, n: int = 10) -> list[dict]:
    out = []
    papers = [x for x in d["log"] if x["type"] == "gazete" and len(x["items"]) >= 3]
    for g in rng.sample(papers, min(n, len(papers))):
        items = g["items"]
        ctx = _fit([f"İlçe gazetesi, {g['day']}. gün:"] + [f"{it['town']}: {it['text'].rstrip('.')}." for it in items])
        shown = [it for it in items if it["text"].rstrip(".") in (ctx or "")]
        if len(shown) < 3:
            continue
        pick = shown[:3]
        summ = "Kısaca: " + "; ".join(f"{it['town']}'ta {P._cap(it['text'].rstrip('.'))[:1].lower() + it['text'].rstrip('.')[1:]}" for it in pick) + "."
        turns = [(_o(rng, "bugünkü ilçe gazetesini kısaca özetler misin?"), summ)]
        if rng.random() < 0.4:
            ghost = rng.choice(["Çamlıca", "Pınarbaşı", "Dereköy"])
            # 2026-12-31 (K01): "yok" cevabı gazetede gerçekten hangi kasabaların geçtiğini de söyler (kayda dayanır)
            var = list(dict.fromkeys(it["town"] for it in shown))
            turns.append((f"{ghost} hakkında ne yazıyor?",
                          f"Bu gazetede {ghost} diye bir kasaba geçmiyor; haberler {', '.join(var[:-1])} ve {var[-1]} üzerine. "
                          "Bilmediğimi uydurmam." if len(var) > 1 else
                          f"Bu gazetede {ghost} diye bir kasaba geçmiyor; haberlerin hepsi {var[0]} üzerine. Bilmediğimi uydurmam."))
        out.append(_row(ctx, turns, "sohbet-ozet"))
    return [r for r in out if r]


# ------------------------------------------------------------------ açıklama, öğretme, yanlış anlamayı düzeltme

def aciklama_sohbet(d: dict, rng: random.Random, n: int = 12) -> list[dict]:
    out = []
    L, road, alt = d.get("league"), d.get("road"), d.get("alt")
    center = next(t for t in d["towns"] if t["center"])
    others = [t for t in d["towns"] if not t["center"]]
    loans = [x for x in d["log"] if x["type"] == "kredi"]
    for _ in range(n):
        r = rng.random()
        if r < 0.25 and len(others) >= 2:  # neden aktarma
            a, b = rng.sample(others, 2)
            ctx = _fit([f"Otobüs hatları: her kasabadan yalnız merkeze ({center['name']}) hat var. {a['name']}–{center['name']} "
                        f"{a['minutes']} dk, {b['name']}–{center['name']} {b['minutes']} dk; aktarma en az {d['bus']['transferMin']} dk."])
            turns = [(_o(rng, f"{a['name']}'tan {b['name']}'a neden direkt otobüs yok?"),
                      f"Çünkü hatların hepsi merkeze, {center['name']}'a gider; kasabalar arasında hat yok. {a['name']}'tan "
                      f"{center['name']}'a gidip orada {b['name']} otobüsüne aktarma yaparsın. Yolda en az {a['minutes']} + "
                      f"{d['bus']['transferMin']} + {b['minutes']} = {a['minutes'] + d['bus']['transferMin'] + b['minutes']} dk geçer, "
                      "otobüs beklemek de eklenir.")]
            out.append(_row(ctx, turns, "sohbet-aciklama"))
        elif r < 0.5 and loans:  # basit faiz; yanlış anlamayı düzeltme
            x = rng.choice(loans)
            rate = _n(float(x["rate"])) if isinstance(x["rate"], float) else str(x["rate"])
            once = round(x["amount"] * x["rate"] / 100)
            ctx = _fit([f"Kooperatif kredisi: {_tl(x['amount'])}, {x['months']} ay, aylık %{rate}, basit faiz "
                        "(faiz = anapara × aylık oran × ay)."])
            turns = [(_o(rng, f"yani faizi sadece %{rate}, toplamda {_tl(once)} faiz mi ödeyeceğim?"),
                      f"Hayır, küçük bir karışıklık var: %{rate} aylık oran. {_tl(once)} bir ayın faizi; {x['months']} ay boyunca "
                      f"her ay işler. Toplam faiz {_n(once)} × {x['months']} = {_tl(x['interest'])}, geri ödeme {_tl(x['total'])}.")]
            if rng.random() < 0.5:
                turns.append(("Basit faiz ne demek peki?",
                              "Faiz her ay yalnız ilk çektiğin paraya göre hesaplanır; biriken faize yeniden faiz eklenmez. "
                              "Bu yüzden her ayın faizi aynıdır."))
            out.append(_row(ctx, turns, "sohbet-aciklama"))
        elif r < 0.7 and L:  # lig puanı; yanlış bilgiyi düzeltme
            wk = [x for x in d["log"] if x["type"] == "lig"]
            if not wk:
                continue
            row = rng.choice(rng.choice(wk)["table"])
            ctx = _fit([f"İlçe ligi puanı: galibiyet {L['win']}, beraberlik {L['draw']}, yenilgi 0.",
                        f"{row['town']}: {row['g']} galibiyet, {row['b']} beraberlik, {row['m']} yenilgi."])
            wrong = row["g"] * 2 + row["b"]
            turns = [(_o(rng, f"galibiyet 2 puan değil mi? O zaman {row['town']} {wrong} puanda olmalı."),
                      f"Hayır, bu ligde galibiyet {L['win']} puan, beraberlik {L['draw']}. Öyle hesaplayınca {row['g']} × {L['win']} + "
                      f"{row['b']} × {L['draw']} = {row['p']} çıkar; yani {row['town']} şu an {row['p']} puanda.")]
            out.append(_row(ctx, turns, "sohbet-aciklama"))
        elif alt:  # neden soğuk
            cold = min(alt, key=lambda k: alt[k])
            ctx = _fit([f"Kasabaların merkeze göre sıcaklık farkı (yükseklik yüzünden): " + ", ".join(f"{k} {v:+d} °C" for k, v in alt.items()) + "."])
            turns = [(_o(rng, f"{cold} neden hep daha soğuk?"),
                      f"{cold} daha yüksekte; kayda göre merkezden {abs(alt[cold])} °C daha soğuk. Yükseldikçe hava incelir ve "
                      f"ısıyı daha az tutar, o yüzden aynı günde bile {cold}'ta termometre daha düşük gösterir.")]
            if road and rng.random() < 0.5:
                turns.append(("Kışın yolu da o yüzden mi kapanıyor?",
                              f"Kısmen: soğukta yağış kar olur. Kural da şu: merkeze en az {road['minKm']} km uzak kasabada kar "
                              f"{road['snowCm']} cm'yi bulursa yol o gün kapanır."))
            out.append(_row(ctx, turns, "sohbet-aciklama"))
    return [r for r in out if r]


def sohbet_rows(d: dict, rng: random.Random) -> list[dict]:
    k = max(1, d.get("phases", 720) // 720)
    return (yol_sohbet(d, rng, 20 * k) + hava_sohbet(d, rng, 15 * k) + para_sohbet(d, rng, 8 * k)
            + pazar_sohbet(d, rng, 12 * k) + lig_sohbet(d, rng, 10 * k) + ilan_sohbet(d, rng, 10 * k)
            + duyuru_sohbet(d, rng, 6 * k) + ilan_metni_sohbet(d, rng, 6 * k) + dilekce_sohbet(d, rng, 4)
            + ozet_sohbet(d, rng, 10 * k) + aciklama_sohbet(d, rng, 12 * k))
