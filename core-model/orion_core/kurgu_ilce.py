"""İlçe soru-cevapları (2026-12-04, sahibin isteği: "kasabalar kurulmalı, ilçe olmalı, nüfus artmalı").

Kaynak: simulasyon/scripts/export-ilce.ts → ilçe kaydı (`towns`, `bus`, `hospital`, `budget`, `log`). Dünyayı kod
kurduğu için her cevap kesindir ve "Bilgi:" satırındaki metinden çıkar; hesap adım adım gösterilir.
  otobüs     çizelgeden sonraki sefer, aktarma, varış; sefer kalmadıysa "bugün yok" (Grace: takvim, Emma: yol)
  ücret      km'ye göre bilet, öğrenci indirimi (Chloe: hesap)
  göç/nüfus  kim nereden geldi, sayım, fark, artış (Sophia: okuyup sayma)
  bütçe/oy   nüfus payı + eşit pay + proje payı; eşit oyda kural (Mike: karar)
  pazar/yol  en ucuz nerede; yol parasıyla değer mi (Chloe)
  gazete     kasaba manşetleri; olmayan kasaba haberi "yok" (Lexi: özet)
  eczane     nöbet sırası (mod hesabı), hastane ambulans süresi
  yok        metinde olmayanı sormak → bilmiyorum (uydurmama)
2026-12-04 yeni aileler (sahibin isteği: "içine farklı farklı şeyler katmak lazım"):
  hava       günün sıcaklığı, en soğuk kasaba, sıcaklık farkı, yağış; kapanan yol ve iptal sefer
  lig        maç sonucu, puan hesabı (3 × galibiyet + beraberlik), averaj, lider ve eşitlikte kural
  is         iş ilanı: başvuran sayısı, işe alınan, saatlik ücret (aylık ÷ (haftalık saat × 4))
  kredi      kooperatif kredisi, basit faiz: faiz = anapara × oran × ay; taksit = toplam ÷ ay
Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random

from .kurgu_ifade import gen, pick

from .kurgu_k2 import ROOM, _fit, _keep, _row


def _n(x: int | float) -> str:
    """Türkçe sayı: 450000 → 450.000; buçuklu ücret 7.5 → 7,5"""
    if isinstance(x, float) and not x.is_integer():
        return f"{x:.1f}".replace(".", ",")
    return f"{int(x):,}".replace(",", ".")


def _tl(x: int | float) -> str:
    return f"{_n(x)} TL"


_ONES = {1: "e", 2: "e", 3: "e", 4: "e", 5: "e", 6: "a", 7: "e", 8: "e", 9: "a"}
_TENS = {0: "a", 1: "a", 2: "e", 3: "a", 4: "a", 5: "e"}
_HARD = {3, 4, 5, 40}  # üç, dört, beş, kırk: sert ünsüz → -te/-ten
OUTSIDE_ABL = {"Ankara": "Ankara'dan", "İzmir": "İzmir'den", "Bursa": "Bursa'dan", "Konya": "Konya'dan",
               "Eskişehir": "Eskişehir'den", "Trabzon": "Trabzon'dan", "Samsun": "Samsun'dan", "Antalya": "Antalya'dan"}
EACH = {1: "birer", 2: "ikişer", 3: "üçer"}


def _sfx(hhmm: str, kind: str) -> str:
    """Saate bulunma (-de) ya da ayrılma (-den) eki, okunuşa göre: 10:45'te, 10:30'da, 11:00'de, 10:40'tan"""
    h, m = (int(x) for x in hhmm.split(":"))
    n = m or h
    vowel = _ONES[n % 10] if n % 10 else _TENS[(n // 10) % 6] if n < 60 else "a"
    hard = (n % 10 in _HARD) if n % 10 else (n == 40)
    d = "t" if hard else "d"
    return f"{hhmm}'{d}{vowel}" + ("n" if kind == "abl" else "")


def _m(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _town(d: dict, name: str) -> dict:
    return next(t for t in d["towns"] if t["name"] == name)


def _line(d: dict, t: dict, around: int | None = None, k: int = 4) -> str:
    """Bir hattın (kasaba–merkez) özet cümlesi; istenen saatin çevresindeki kalkışlar"""
    deps = t["departures"]
    if around is not None:
        later = [x for x in deps if _m(x) >= around - 30]
        shown = later[:k] if later else deps[-k:]
    else:
        shown = deps[:k]
    center = next(x for x in d["towns"] if x["center"])["name"]
    tail = " (son sefer)" if shown and shown[-1] == deps[-1] else ""
    return (f"{t['name']}–{center} hattı ({t['km']} km, {t['minutes']} dk; her iki yönde aynı saatler): "
            f"{', '.join(shown)}{tail}.")


def _fare(d: dict, km: int, student: bool) -> float:
    f = d["bus"]["base"] + d["bus"]["perKm"] * km
    return f / 2 if student else f


# ------------------------------------------------------------------ otobüs

def otobus_rows(d: dict, rng: random.Random, n: int = 30) -> list[dict]:
    out = []
    trips = [x for x in d["log"] if x["type"] == "otobus" and not x.get("closed")]  # kapalı yol: ilce-yolkapali
    for x in rng.sample(trips, min(n, len(trips))):
        a, b = _town(d, x["from"]), _town(d, x["to"])
        lines = [t for t in (a, b) if not t["center"]]
        want = _m(x["want"])
        ctx = _fit([_line(d, lines[0], want)] + ([_line(d, lines[1], want + lines[0]["minutes"])] if len(lines) > 1 else [])
                   + [f"Aktarmada en az {d['bus']['transferMin']} dk gerekir."])
        q = f"{x['from']}'tan {x['to']}'a saat {_sfx(x['want'], 'loc')} yola çıkmak isteyen kaçta varır?"
        if x["legs"] is None:
            ctx = _fit([_line(d, lines[0], 24 * 60)] + ([_line(d, lines[1], 24 * 60)] if len(lines) > 1 else []))
            a_ = f"Bugün {_sfx(x['want'], 'abl')} sonra sefer kalmadı; son sefer kaçtı. İlk sefer yarın {x['next']}."
            out.append(_row(ctx, q, a_, "ilce-sefer-yok"))
            continue
        L = x["legs"]
        if any(l["dep"] not in ctx for l in L):
            continue
        if len(L) == 1:
            a_ = f"{L[0]['dep']} otobüsüne biner, yol {lines[0]['minutes']} dk sürer: {_sfx(L[0]['arr'], 'loc')} {x['to']}'ta olur."
        else:
            a_ = (f"{x['from']}'tan {L[0]['dep']} otobüsüne biner, {_sfx(L[0]['arr'], 'loc')} {L[0]['to']}'ta iner; aktarma için en az "
                  f"{d['bus']['transferMin']} dk sonra kalkan ilk sefer {L[1]['dep']}, {_sfx(L[1]['arr'], 'loc')} {x['to']}'ta olur.")
        out.append(_row(ctx, q, a_, "ilce-otobus"))
    return _keep(out)


def ucret_rows(d: dict, rng: random.Random, n: int = 15) -> list[dict]:
    out = []
    bus = d["bus"]
    rule = f"Otobüs bileti: {bus['base']} TL + km başına {bus['perKm']} TL; öğrenciye yarı fiyat. Kasabalar arası yolculuk merkezde aktarmalıdır, iki bilet alınır."
    others = [t for t in d["towns"] if not t["center"]]
    center = next(t for t in d["towns"] if t["center"])["name"]
    for _ in range(n):
        a, b = rng.sample(others, 2)
        student = rng.random() < 0.4
        ctx = _fit([rule, f"{a['name']}–{center} {a['km']} km, {b['name']}–{center} {b['km']} km."])
        fa, fb = _fare(d, a["km"], student), _fare(d, b["km"], student)
        who = "Bir öğrenci" if student else "Bir yetişkin"
        if student:
            calc = (f"({bus['base']} + {a['km']}) ÷ 2 = {_n(fa)} TL ve ({bus['base']} + {b['km']}) ÷ 2 = {_n(fb)} TL; toplam {_n(fa + fb)} TL.")
        else:
            calc = f"{bus['base']} + {a['km']} = {_n(fa)} TL ve {bus['base']} + {b['km']} = {_n(fb)} TL; toplam {_n(fa + fb)} TL."
        out.append(_row(ctx, f"{who} {a['name']}'tan {b['name']}'a giderse kaç TL öder?", f"İki bilet: {calc}", "ilce-ucret"))
    return _keep(out)


# ------------------------------------------------------------------ göç ve nüfus

def goc_rows(d: dict, rng: random.Random, n: int = 15) -> list[dict]:
    out = []
    moves = [x for x in d["log"] if x["type"] == "goc"]
    for _ in range(n):
        if len(moves) < 4:
            break
        i = rng.randrange(0, len(moves) - 3)
        chunk = moves[i:i + rng.choice([3, 4, 5])]
        sent = [f"{x['day']}. gün: {x['who']} ({x['job']}) {OUTSIDE_ABL.get(x['from'], x['from'] + chr(39) + 'dan') if x['outside'] else x['from'] + chr(39) + 'tan'} {x['to']}'a {'yerleşti' if x['outside'] else 'taşındı'} ({x['reason']})."
                for x in chunk]
        ctx = _fit(["Göç kaydı."] + sent)
        chunk = [x for x, s in zip(chunk, sent) if s in ctx]
        if len(chunk) < 2:
            continue
        r = rng.random()
        if r < 0.4:
            x = rng.choice(chunk)
            out.append(_row(ctx, f"{x['who']} nereden geldi ve neden?", f"{x['from']}; {x['reason']} için. Kayıtta {x['day']}. gün yazıyor.", "ilce-goc"))
        elif r < 0.8:
            to = rng.choice(chunk)["to"]
            names = [x["who"] for x in chunk if x["to"] == to]
            out.append(_row(ctx, f"Bu kayıtta {to}'a kaç kişi geldi?",
                            f"{len(names)} kişi: {', '.join(names)}.", "ilce-goc"))
        else:
            ghost = rng.choice(["Ali Veli", "Nur Ay", "Cem Kara"])
            out.append(_row(ctx, f"{ghost} hangi kasabaya taşındı?",
                            f"Bu göç kaydında {ghost} adı geçmiyor; bilmiyorum, uydurmam.", "ilce-yok"))
        if out[-1]:
            out[-1]["olaylar"] = [f"{d.get('seed', 0)}:goc:{j}" for j in range(i, i + len(chunk))]
    return _keep(out)


def nufus_rows(d: dict, rng: random.Random, n: int = 15) -> list[dict]:
    out = []
    cs = [x for x in d["log"] if x["type"] == "nufus"]
    for _ in range(n):
        if len(cs) < 2:
            break
        i = rng.randrange(1, len(cs))
        c0, c1 = cs[i - 1], cs[i]
        line = lambda c: f"{c['day']}. gün sayımı: " + ", ".join(f"{t['town']} {t['pop']}" for t in c["towns"]) + f" (toplam {_n(c['total'])})."
        r = rng.random()
        if r < 0.35:
            ctx = line(c1)
            top = max(c1["towns"], key=lambda t: t["pop"])
            ties = [t["town"] for t in c1["towns"] if t["pop"] == top["pop"]]
            a_ = (f"{top['town']}, {top['pop']} kişi." if len(ties) == 1 else f"Eşitlik var: {', '.join(ties)} ({top['pop']} kişi).")
            out.append(_row(ctx, "En kalabalık kasaba hangisi?", a_, "ilce-nufus"))
        elif r < 0.7:
            ctx = _fit([line(c0), line(c1)])
            t = rng.choice(c1["towns"])
            p0 = next(x["pop"] for x in c0["towns"] if x["town"] == t["town"])
            diff = t["pop"] - p0
            word = f"{diff} kişi arttı" if diff > 0 else f"{-diff} kişi azaldı" if diff < 0 else "değişmedi"
            out.append(_row(ctx, f"{c0['day']}. günden {c1['day']}. güne {t['town']}'ın nüfusu ne kadar değişti?",
                            f"{t['pop']} − {p0} = {diff}: {word}.", "ilce-nufus"))
        else:
            ctx = line(c1)
            a, b = rng.sample(c1["towns"], 2)
            hi, lo = (a, b) if a["pop"] >= b["pop"] else (b, a)
            out.append(_row(ctx, f"{a['town']} ile {b['town']} arasında kaç kişi fark var?",
                            f"{hi['pop']} − {lo['pop']} = {hi['pop'] - lo['pop']}; {hi['town']} daha kalabalık." if hi["pop"] != lo["pop"]
                            else f"Fark yok, ikisi de {a['pop']} kişi.", "ilce-nufus"))
    return _keep(out)


# ------------------------------------------------------------------ bütçe ve oylama

def butce_rows(d: dict, rng: random.Random, n: int = 12) -> list[dict]:
    out = []
    B = d["budget"]
    ms = [x for x in d["log"] if x["type"] == "meclis"]
    for m in rng.sample(ms, min(n, len(ms))):
        pop_pool, eq_pool, pr_pool = (m["budget"] * B["popShare"] // 100, m["budget"] * B["equalShare"] // 100, m["budget"] * B["projectShare"] // 100)
        proj = next(p["project"] for p in m["proposals"] if p["town"] == m["winner"])
        if rng.random() < 0.6:
            ctx = _fit([f"Aylık ilçe bütçesi {_tl(m['budget'])}: %{B['popShare']} nüfusa göre (küsurat atılır), %{B['equalShare']} kasabalara eşit, "
                        f"%{B['projectShare']} seçilen projeye.",
                        "Nüfus: " + ", ".join(f"{s['town']} {s['pop']}" for s in m["shares"]) + f" (toplam {_n(m['totalPop'])}).",
                        f"Seçilen proje: {m['winner']} ({proj})."])
            s = rng.choice(m["shares"])
            proj_txt = f"proje payı {_tl(pr_pool)} (seçilen proje onun)" if s["projectPart"] else "proje payı yok"
            a_ = (f"Nüfus payı {_tl(pop_pool)} × {s['pop']} ÷ {_n(m['totalPop'])} = {_tl(s['popPart'])}; eşit pay {_tl(eq_pool)} ÷ "
                  f"{len(m['shares'])} = {_tl(s['equalPart'])}; {proj_txt}. Toplam {_tl(s['total'])}.")
            out.append(_row(ctx, f"{s['town']}'ın bu ayki payı ne kadar?", a_, "ilce-butce"))
        else:
            votes = ", ".join(f"{v['town']}→{v['vote']}" for v in m["votes"])
            pops = ", ".join(f"{s['town']} {s['pop']}" for s in m["shares"])
            ctx = _fit([f"İlçe meclisi oyları: {votes}.", "En çok oy alan kazanır; eşitlikte nüfusu kalabalık olan.",
                        f"Nüfus: {pops}."])
            if m["tie"] and "Nüfus:" not in ctx:
                continue
            tally: dict[str, int] = {}
            for v in m["votes"]:
                tally[v["vote"]] = tally.get(v["vote"], 0) + 1
            top = max(tally.values())
            tied = [t for t, c in tally.items() if c == top]
            if m["tie"]:
                a_ = (f"{', '.join(tied)} {EACH.get(top, str(top))} oyla eşit kaldı; kurala göre nüfusu kalabalık olan {m['winner']} kazandı.")
            else:
                a_ = f"{m['winner']}, {top} oyla en çok oyu aldı."
            out.append(_row(ctx, "Oylamayı hangi kasaba kazandı?", a_, "ilce-oy"))
        if out[-1]:
            out[-1]["olaylar"] = [f"{d.get('seed', 0)}:meclis:{m['day']}"]
    return _keep(out)


# ------------------------------------------------------------------ pazar

def pazar_rows(d: dict, rng: random.Random, n: int = 15) -> list[dict]:
    out = []
    ps = [x for x in d["log"] if x["type"] == "pazar"]
    center = next(t for t in d["towns"] if t["center"])
    per = {"kg": "kilosu", "adet": "tanesi", "litre": "litresi", "paket": "paketi"}
    # en ucuz fiyatı ilçe boyunca hiç değişmeyen ürün (yumurta 4 TL gibi) "en ucuz" sorusuna girmez: cevap ezberlenirdi
    # (2026-12-30, uzun koşu kalite kapısı: "Yumurta en ucuz nerede?" 65 satırda hep 4)
    dip = {}
    for x in ps:
        dip.setdefault(x["item"], set()).add(min(y["price"] for y in x["prices"]))
    for p in rng.sample(ps, min(n, len(ps))):
        price_line = f"{p['day']}. gün pazarında {p['item']} {per.get(p['unit'], 'birimi')}: " + ", ".join(f"{x['town']} {x['price']} TL" for x in p["prices"]) + "."
        if rng.random() < 0.5 and len(dip[p["item"]]) > 1:
            lo = min(x["price"] for x in p["prices"])
            cheap = [x["town"] for x in p["prices"] if x["price"] == lo]
            out.append(_row(price_line, f"{p['item'].capitalize()} en ucuz nerede?", f"{' ve '.join(cheap)}: {lo} TL.", "ilce-pazar"))
            if out[-1]:
                out[-1]["olaylar"] = [f"{d.get('seed', 0)}:pazar:{p['day']}"]
            continue
        home, there = rng.sample(p["prices"], 2)
        h, t = _town(d, home["town"]), _town(d, there["town"])
        qty = rng.choice([2, 3, 5]) if p["unit"] != "adet" else rng.choice([10, 20, 30])
        # gidiş-dönüş yol: merkez değilse iki hat (aktarma)
        legs = [x for x in (h, t) if not x["center"]]
        one_way = sum(_fare(d, x["km"], False) for x in legs)
        trip = 2 * one_way
        local, away = qty * home["price"], qty * there["price"] + trip
        ctx = _fit([price_line, f"Otobüs bileti {d['bus']['base']} TL + km başına {d['bus']['perKm']} TL. "
                    + " ".join(f"{x['name']}–{center['name']} {x['km']} km." for x in legs)])
        if "Otobüs" not in ctx:
            continue
        legs_txt = " + ".join(f"({d['bus']['base']} + {x['km']})" for x in legs)
        legs_txt = f"({legs_txt})" if len(legs) > 1 else legs_txt
        verdict = (f"{t['name']}'tan almak {_tl(local - away)} daha ucuz." if away < local
                   else f"Kendi pazarından almak {_tl(away - local)} daha ucuz." if away > local else "İkisi aynı tutuyor.")
        a_ = (f"Kendi pazarında {qty} × {home['price']} = {_tl(local)}. {t['name']}'ta {qty} × {there['price']} = {_tl(qty * there['price'])}, "
              f"yol gidiş-dönüş 2 × {legs_txt} = {_tl(trip)}, toplam {_tl(away)}. {verdict}")
        unit = {"kg": "kg", "adet": "tane", "litre": "litre", "paket": "paket"}.get(p["unit"], p["unit"])
        out.append(_row(ctx, f"{h['name']}'ta oturan biri {qty} {unit} {p['item']} için {t['name']}'a gitse değer mi?", a_, "ilce-yol"))
        if out[-1]:
            out[-1]["olaylar"] = [f"{d.get('seed', 0)}:pazar:{p['day']}"]
    return _keep(out)


# ------------------------------------------------------------------ gazete, eczane, hastane

def gazete_rows(d: dict, rng: random.Random, n: int = 15) -> list[dict]:
    out = []
    gs = [x for x in d["log"] if x["type"] == "gazete" and len(x["items"]) >= 2]
    names = [t["name"] for t in d["towns"]]
    for g in rng.sample(gs, min(n, len(gs))):
        ctx = _fit([f"İlçe gazetesi, {g['day']}. gün."] + [f"{x['town']}: {x['text']}" for x in g["items"]])
        items = [x for x in g["items"] if f"{x['town']}: {x['text']}" in ctx]
        if not items:
            continue
        missing = [t for t in names if not any(x["town"] == t for x in items)]
        if missing and rng.random() < 0.3:
            t = rng.choice(missing)
            out.append(_row(ctx, f"O gün {t}'ta ne oldu?", f"Bu gazete sayısında {t}'tan haber yok; ne olduğunu bilmiyorum, uydurmam.", "ilce-yok"))
        else:
            x = rng.choice(items)
            out.append(_row(ctx, f"{g['day']}. gün {x['town']}'ta ne oldu?", f"Gazeteye göre: {x['text']}", "ilce-gazete"))
    return _keep(out)


def eczane_rows(d: dict, rng: random.Random, n: int = 8) -> list[dict]:
    out = []
    names = [t["name"] for t in d["towns"]]
    k = len(names)
    rule = ("Nöbetçi eczane sırası: " + ", ".join(f"{i + 1}. gün {t}" for i, t in enumerate(names)) + f"; {k}. günden sonra sıra baştan başlar.")
    for _ in range(n):
        day = rng.randrange(k + 1, 400)
        idx = (day - 1) % k
        out.append(_row(rule, f"{day}. gün nöbetçi eczane hangi kasabada?",
                        f"({day} − 1) mod {k} = {idx}; sıranın {idx + 1}. kasabası: {names[idx]}.", "ilce-eczane"))
    H = d["hospital"]
    center = next(t for t in d["towns"] if t["center"])["name"]
    for t in rng.sample([x for x in d["towns"] if not x["center"]], 2):
        ctx = (f"Devlet hastanesi yalnız {center}'ta. Ambulans saatte {H['speed']} km gider, çıkış hazırlığı {H['prep']} dk. "
               f"{t['name']}–{center} {t['km']} km.")
        mins = round(t["km"] / H["speed"] * 60)
        out.append(_row(ctx, f"{t['name']}'a ambulans kaç dakikada ulaşır?",
                        f"{t['km']} km ÷ {H['speed']} km/sa = {mins} dk, artı {H['prep']} dk hazırlık: {mins + H['prep']} dk.", "ilce-hastane"))
    return _keep(out)


# ------------------------------------------------------------------ hava ve yol (2026-12-04)

def _wx(t: dict) -> str:
    rain = "" if not t["amount"] else (f", {t['amount']} cm kar" if t["sky"] == "karlı" else f", {t['amount']} mm yağış")
    return f"{t['town']} {t['min']}/{t['max']} °C, {t['sky']}{rain}"


def hava_rows(d: dict, rng: random.Random, n: int = 15) -> list[dict]:
    out = []
    days = [x for x in d["log"] if x["type"] == "hava"]
    for x in rng.sample(days, min(n, len(days))):
        towns = x["towns"]
        ctx = _fit([f"Hava raporu, {x['date']} ({x['season']}), en düşük/en yüksek:"] + [_wx(t) + ";" for t in towns])
        shown = [t for t in towns if _wx(t) in ctx]
        if len(shown) < 3:
            continue
        r = rng.random()
        if r < 0.3:
            t = rng.choice(shown)
            a_ = f"{t['town']}'ta en düşük {t['min']}, en yüksek {t['max']} °C; hava {t['sky']}."
            out.append(_row(ctx, f"{t['town']}'ta hava nasıl?", a_, "hava-gun"))
        elif r < 0.55:
            lo = min(t["min"] for t in shown)
            cold = [t["town"] for t in shown if t["min"] == lo]
            a_ = (f"En düşük sıcaklık {lo} °C ile {cold[0]}'ta." if len(cold) == 1
                  else f"{' ve '.join(cold)} eşit: ikisinde de en düşük {lo} °C.")
            out.append(_row(ctx, "Raporda en soğuk gece hangi kasabada?", a_, "hava-gun"))
        elif r < 0.8:
            a, b = rng.sample(shown, 2)
            diff = a["max"] - b["max"]
            # 2026-12-09 (Oturum 3 karnesi: sayıları yanlış kasabadan alıyordu): cevap önce iki sayıyı okur
            a_ = (f"Raporda {a['town']} en yüksek {a['max']} °C, {b['town']} en yüksek {b['max']} °C. "
                  f"{a['max']} − {b['max']} = {diff}: " + (f"{a['town']} {diff} derece daha sıcak." if diff > 0 else
                  f"{b['town']} {-diff} derece daha sıcak." if diff < 0 else "en yüksek sıcaklıklar aynı."))
            out.append(_row(ctx, f"Gündüz {a['town']} mı daha sıcak, {b['town']} mı; fark kaç derece?", a_, "hava-gun"))
        else:
            wet = [t["town"] for t in shown if t["amount"]]
            q = "Raporda yağış alan kasabalar hangileri?"
            a_ = f"{len(wet)} kasaba: {', '.join(wet)}." if wet else "Hiçbiri; raporda yağış yazan kasaba yok."
            out.append(_row(ctx, q, a_, "hava-gun"))
    return _keep(out)


def yol_rows(d: dict, rng: random.Random, n: int = 12) -> list[dict]:
    out = []
    R = d.get("road")
    if not R:
        return out
    rule = (f"Kural: merkeze en az {R['minKm']} km uzak kasabada kar {R['snowCm']} cm'yi ya da yağmur {R['floodMm']} mm'yi "
            "bulursa o gün yolu kapanır, o kasabaya ve oradan otobüs seferi yapılmaz.")
    closed = [x for x in d["log"] if x["type"] == "yol"]
    for x in rng.sample(closed, min(n // 2, len(closed))):
        unit = "cm kar" if x["cause"] == "kar" else "mm yağmur"
        ctx = _fit([rule, f"{x['date']}: {x['town']}'ta {x['amount']} {unit}."])
        out.append(_row(ctx, f"O gün {x['town']}'a otobüs var mı?",
                        f"Yok. {x['amount']} {unit} sınırı aştı ({R['snowCm'] if x['cause'] == 'kar' else R['floodMm']}); "
                        f"{x['town']} yolu {x['cause']} yüzünden kapalı, sefer yapılmaz.", "hava-yol"))
    # Sınırın altında kalan gün: yol açık
    for x in rng.sample([h for h in d["log"] if h["type"] == "hava"], min(n // 2, 40)):
        far = [t for t in x["towns"] if t["amount"] and _town(d, t["town"])["km"] >= R["minKm"]]
        far = [t for t in far if t["amount"] < (R["snowCm"] if t["sky"] == "karlı" else R["floodMm"])]
        if not far:
            continue
        t = rng.choice(far)
        unit, lim = ("cm kar", R["snowCm"]) if t["sky"] == "karlı" else ("mm yağmur", R["floodMm"])
        ctx = _fit([rule, f"{x['date']}: {t['town']}'ta {t['amount']} {unit}."])
        out.append(_row(ctx, f"O gün {t['town']} yolu kapanır mı?",
                        f"Hayır. {t['amount']} {unit}, sınır olan {lim}'in altında; yol açık, seferler sürer.", "hava-yol"))
    # İptal sefer kaydı (otobüs)
    trips = [x for x in d["log"] if x["type"] == "otobus" and x.get("closed")]
    for x in rng.sample(trips, min(4, len(trips))):
        ctx = _fit([f"{x['day']}. gün duyuru: {x['closed']} yolu kapalı; bugün {x['closed']} hattında sefer yok."])
        out.append(_row(ctx, f"{x['who']} {x['from']}'tan {x['to']}'a saat {_sfx(x['want'], 'loc')} gidebilir mi?",
                        f"Bugün gidemez: {x['closed']} yolu kapalı, o hatta sefer yok. Yol açılınca çizelge yeniden başlar.", "ilce-yolkapali"))
    return _keep(out)


# ------------------------------------------------------------------ ilçe ligi

def _trow(r: dict) -> str:
    return f"{r['town']} {r['o']} maç, {r['g']}G {r['b']}B {r['m']}M, gol {r['ag']}-{r['yg']}, {r['p']} puan"


def lig_rows(d: dict, rng: random.Random, n: int = 15) -> list[dict]:
    out = []
    L = d.get("league")
    weeks = [x for x in d["log"] if x["type"] == "lig"]
    if not L or not weeks:
        return out
    rule = f"Puan: galibiyet {L['win']}, beraberlik {L['draw']}, yenilgi 0."
    for x in rng.sample(weeks, min(n, len(weeks))):
        res = [f"{m['home']} {m['hg']}-{m['ag']} {m['away']}" for m in x["matches"]]
        r = rng.random()
        if r < 0.3:
            ctx = _fit([f"İlçe ligi {x['season']}. sezon {x['round']}. hafta sonuçları: " + "; ".join(res) + "."])
            m = rng.choice(x["matches"])
            w = m["home"] if m["hg"] > m["ag"] else m["away"] if m["ag"] > m["hg"] else None
            a_ = f"{m['hg']}-{m['ag']} bitti; " + (f"{w} kazandı." if w else "berabere.")
            out.append(_row(ctx, f"{m['home']}–{m['away']} maçı kaç kaç bitti?", a_, "lig-mac"))
        elif r < 0.6:
            row = rng.choice(x["table"])
            ctx = _fit([rule, f"{x['season']}. sezon, {x['round']}. hafta sonunda:", f"{row['town']} {row['g']} galibiyet, {row['b']} beraberlik, {row['m']} yenilgi."])
            a_ = (f"{row['town']}: {row['g']} galibiyet, {row['b']} beraberlik. "
                  f"{row['g']} × {L['win']} + {row['b']} × {L['draw']} = {row['p']} puan.")
            out.append(_row(ctx, f"{row['town']} kaç puanda?", a_, "lig-puan"))
        elif r < 0.9:
            tbl = x["table"]
            ctx = _fit([f"Puan durumu ({x['season']}. sezon, {x['round']}. hafta"
                        + (", sezonun son haftası" if x["final"] else "") + "); sıralama puan, averaj, atılan gol:"]
                       + [_trow(t) + ";" for t in tbl])
            shown = [t for t in tbl if _trow(t) in ctx]
            if len(shown) < 2:
                continue
            top, second = shown[0], shown[1]
            if top["p"] == second["p"]:
                a_ = (f"{top['town']}: {second['town']} ile puanları eşit ({top['p']}), averajı "
                      f"{top['ag']} − {top['yg']} = {top['ag'] - top['yg']}, rakibinki {second['ag'] - second['yg']}"
                      + ("." if top["ag"] - top["yg"] != second["ag"] - second["yg"] else f"; averaj da eşit, atılan gol {top['ag']}–{second['ag']}."))
            else:
                a_ = f"{top['town']}, {top['p']} puanla; ikinci {second['town']} {second['p']} puanda."
            q = "Sezonun şampiyonu kim?" if x["final"] else "Ligin lideri kim?"
            out.append(_row(ctx, q, a_, "lig-lider"))
        else:
            ctx = _fit([f"İlçe ligi {x['season']}. sezon {x['round']}. hafta sonuçları: " + "; ".join(res) + "."])
            ghost = rng.choice(["Çamlıca", "Pınarbaşı", "Kuzören", "Dereköy"])
            out.append(_row(ctx, f"{ghost} bu hafta kaç gol attı?",
                            f"{ghost} bu sonuçlarda yok; ilçe liginde böyle bir takım geçmiyor, uydurmam.", "lig-yok"))
    return _keep(out)


# ------------------------------------------------------------------ iş ilanı ve kooperatif kredisi

def is_rows(d: dict, rng: random.Random, n: int = 12) -> list[dict]:
    out = []
    ads = [x for x in d["log"] if x["type"] == "ilan"]
    for x in rng.sample(ads, min(n, len(ads))):
        ctx = _fit([f"İş ilanı ({x['day']}. gün, {x['town']}): {x['job']}, aylık {_tl(x['salary'])}, haftada {x['hours']} saat.",
                    f"Başvuranlar: {', '.join(x['applicants'])}. İşe alınan: {x['hired']}.", "Bir ay 4 hafta sayılır."])
        if "4 hafta" not in ctx:
            continue
        r = rng.random()
        if r < 0.35:
            h = x["hours"] * 4
            hourly = round(x["salary"] / h, 2)
            hs = f"{hourly:.2f}".replace(".", ",").removesuffix(",00")
            k = (x["day"], x["town"], x["job"])
            q = pick(["Bu işin saatlik ücreti ne kadar?", "Saat başına ne kazanılıyor bu işte?",
                      "Saatlik hesaplarsak kaç lira eder?"], *k)
            a = pick([f"Ayda {x['hours']} × 4 = {h} saat; {_n(x['salary'])} ÷ {h} ≈ {hs} TL.",
                      f"Önce aylık saati bulalım: haftada {x['hours']} saat, ayda 4 hafta, {h} saat. Maaş {_n(x['salary'])} TL; "
                      f"{_n(x['salary'])} ÷ {h} ≈ {hs} TL saat başı.",
                      f"Saatliği yaklaşık {hs} TL: {_n(x['salary'])} TL'lik maaş ayda {x['hours']} × 4 = {h} saate bölünüyor."], *k, "a")
            out.append(_row(ctx, q, a, "is-saat"))
        elif r < 0.65:
            k = (x["day"], x["town"], x["job"])
            n_ = len(x["applicants"])
            q = pick(["İlana kaç kişi başvurdu, kim alındı?", "Bu ilan için kaç başvuru gelmiş, işi kim almış?",
                      "Kaç kişi başvurdu bu işe, sonunda kim seçildi?"], *k)
            a = pick([f"{n_} kişi başvurdu; işe {x['hired']} alındı.",
                      f"İlana {n_} başvuru gelmiş; işi {x['hired']} almış.",
                      f"Başvuran {n_} kişi var. Aralarından {x['hired']} işe alınmış."], *k, "a")
            out.append(_row(ctx, q, a, "is-ilan"))
        elif r < 0.85:
            other = [a for a in x["applicants"] if a != x["hired"]]
            if not other:
                continue
            o = rng.choice(other)
            a = pick([f"Hayır, başvurdu ama alınmadı; işe {x['hired']} alındı.",
                      f"{o} başvuranlar arasında var ama işi {x['hired']} almış.",
                      f"Alınmadı. {o} başvurmuş, ancak ilanda işe alınan olarak {x['hired']} yazıyor."], x["day"], o)
            out.append(_row(ctx, f"{o} işe alındı mı?", a, "is-ilan"))
        else:
            ghost = rng.choice(["Ali Veli", "Nur Ay", "Cem Kara"])
            names = ", ".join(x["applicants"][:3])
            a = pick([f"Başvuranlar arasında {ghost} adı yok; bilmiyorum, uydurmam.",
                      f"Listede {ghost} geçmiyor. Başvuranlar: {names}{' ve diğerleri' if len(x['applicants']) > 3 else ''}. "
                      "Listede olmayan biri için uydurmam.",
                      f"Elimdeki ilanda {ghost} diye bir başvuru görünmüyor; başvurup başvurmadığını bilemem, uydurmam."], x["day"], ghost)
            out.append(_row(ctx, f"{ghost} bu ilana başvurdu mu?", a, "is-yok"))
    return _keep(out)


def kredi_rows(d: dict, rng: random.Random, n: int = 8) -> list[dict]:
    out = []
    loans = [x for x in d["log"] if x["type"] == "kredi"]
    for x in rng.sample(loans, min(n, len(loans))):
        rate = _n(float(x["rate"])) if isinstance(x["rate"], float) else str(x["rate"])
        ctx = _fit([f"İlçe kooperatifi basit faizle kredi verir: faiz = anapara × aylık oran × ay; taksitler eşit.",
                    f"{x['who']} ({x['town']}) {x['purpose']} için {_tl(x['amount'])}, {x['months']} ay, aylık %{rate}."])
        if x["who"] not in ctx:
            continue
        calc = f"{_n(x['amount'])} × {rate} ÷ 100 × {x['months']} = {_tl(x['interest'])} faiz"
        inst = f"{x['installment']:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".").removesuffix(",00")
        k = (x["day"], x["who"], x["amount"])
        if rng.random() < 0.5:
            q = pick(["Toplam ne kadar geri öder?", "Kredinin sonunda kooperatife toplam ne ödenmiş olur?",
                      f"{x['who']} bu krediyi kapatınca toplam kaç lira ödemiş olur?"], *k)
            a = pick([f"{calc}; {_n(x['amount'])} + {_n(x['interest'])} = {_tl(x['total'])}.",
                      f"Önce faiz: {calc}. Anaparaya eklersek {_n(x['amount'])} + {_n(x['interest'])} = {_tl(x['total'])} öder.",
                      f"Toplam {_tl(x['total'])}. Hesabı: {calc}; anaparayla {_n(x['amount'])} + {_n(x['interest'])} = {_n(x['total'])} TL."], *k, "a")
            out.append(_row(ctx, q, a, "kredi-faiz"))
        else:
            q = pick(["Aylık taksit ne kadar?", "Her ay ne kadar ödeyecek?", f"{gen(x['who'])} aylık taksiti kaç lira?"], *k)
            a = pick([f"{calc}; toplam {_n(x['amount'])} + {_n(x['interest'])} = {_tl(x['total'])}; {_n(x['total'])} ÷ {x['months']} ≈ {inst} TL.",
                      f"Önce toplam borç: {calc}, anaparayla {_n(x['amount'])} + {_n(x['interest'])} = {_tl(x['total'])}. Bunu {x['months']} aya "
                      f"bölünce {_n(x['total'])} ÷ {x['months']} ≈ {inst} TL.",
                      f"Ayda yaklaşık {inst} TL. Çünkü {calc}; toplam {_n(x['amount'])} + {_n(x['interest'])} = {_n(x['total'])} TL, {x['months']} eşit taksit: "
                      f"{_n(x['total'])} ÷ {x['months']} ≈ {inst}."], *k, "a")
            out.append(_row(ctx, q, a, "kredi-taksit"))
    return _keep(out)


def ilce_rows(d: dict, rng: random.Random) -> list[dict]:
    # Uzun tarih daha çok soru taşır: her 180 günde bir kat (kayıt sayısı zaten sınırlar)
    k = max(1, d.get("phases", 720) // 720)
    return (otobus_rows(d, rng, 30 * k) + ucret_rows(d, rng, 15) + goc_rows(d, rng, 15 * k) + nufus_rows(d, rng, 15 * k)
            + butce_rows(d, rng, 12 * k) + pazar_rows(d, rng, 15 * k) + gazete_rows(d, rng, 15 * k) + eczane_rows(d, rng, 8)
            + hava_rows(d, rng, 15 * k) + yol_rows(d, rng, 12 * k) + lig_rows(d, rng, 15 * k) + is_rows(d, rng, 12 * k)
            + kredi_rows(d, rng, 8 * k))
