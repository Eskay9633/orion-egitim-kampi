"""Büyük Yarışma: 20 soru, beş kasaba, ilçe merkezinde final (2026-12-10; sahibin isteği: "20 problem ödüllü yarışma tüm
kasaba boyunca ve şehir").

Beş konu × 4 soru = 20: hesap, mantık, kelime, taş (Kasaba Taşları bölümü), bilgi (ilçenin otobüs çizelgesi). Turlar:
mahalle elemesi (8 soru) → kasaba finali (6) → ilçe yarı finali (4) → final (2). Her sorunun çözümü KODLA kurulur ve adım adım
yazılır. Aileler (kurgu.py FAMILY_SHARE "buyuk"):

  buyuk-soru    yarışma sorusu ve adım adım çözüm (konu tür adında: buyuk-soru, Bilgi'de konu ve tur yazılı)
  buyuk-hakem   yarışma sürerken yarışmacı cevabı ister: Orion söylemez, yarışma bitince anlatmayı önerir
  buyuk-tablo   puan tablosundan finale kim çıktı, aradaki fark (hesap açık)
  buyuk-odul    ödül havuzunun paylaşımı (oranla, kuruşsuz kese)

Kendi tohumu (ilçe tohumu + "buyuk"); hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random

from .kurgu_asistan import _row
from .kurgu_oyun import anagram, harf, kategori, mantik, sira, zincir
from .kurgu_tas import advise, board_text, generate as tas_level, play_until

ROUNDS = [("mahalle elemesi", 8), ("kasaba finali", 6), ("ilçe yarı finali", 4), ("büyük finali", 2)]
TOPICS = ["hesap", "mantık", "kelime", "taş", "bilgi"]
NAMES = ["Ayşe Kaya", "Mehmet Demir", "Elif Şahin", "Mustafa Çelik", "Zeynep Arslan", "Hasan Öztürk", "Fatma Yıldız",
         "Emre Koç", "Selin Aydın", "Burak Yılmaz", "Deniz Er", "Yusuf Kara"]
ITEMS = [("elma", "kg", 30), ("ekmek", "adet", 12), ("süt", "litre", 35), ("peynir", "kg", 240), ("yumurta", "koli", 90),
         ("domates", "kg", 25), ("çay", "paket", 110)]


def _hm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def q_hesap(g: random.Random) -> tuple[str, str]:
    a, b = g.sample(ITEMS, 2)
    na, nb = g.randint(2, 5), g.randint(1, 4)
    ta, tb = na * a[2], nb * b[2]
    pay = g.choice([p for p in (500, 1000, 2000) if p >= ta + tb][:2])  # 2026-12-29: verilen para toplamdan az olamaz (-310 lira çıkıyordu)
    q = (f"Pazarda {a[0]} {a[1]} başına {a[2]} kese, {b[0]} {b[1]} başına {b[2]} kese. {na} {a[1]} {a[0]} ve {nb} {b[1]} "
         f"{b[0]} alan biri {pay} kese verirse kaç kese para üstü alır?")
    ans = (f"Satır satır: {na} × {a[2]} = {ta}, {nb} × {b[2]} = {tb}. Toplam {ta} + {tb} = {ta + tb} kese. Para üstü "
           f"{pay} − {ta + tb} = {pay - ta - tb} kese.")
    return q, ans


def q_bilgi(d: dict, g: random.Random) -> tuple[str, str] | None:
    towns = [t for t in d.get("towns") or [] if not t.get("center") and t.get("departures")]
    if not towns:
        return None
    t = g.choice(towns)
    center = next(x for x in d["towns"] if x.get("center"))["name"]
    dep = g.choice(t["departures"][:12])
    h, m = map(int, dep.split(":"))
    arr = h * 60 + m + int(t["minutes"])
    q = (f"{t['name']}–{center} otobüsü {t['km']} km yolu {t['minutes']} dakikada alıyor. {dep} otobüsü {center}'a kaçta "
         f"varır?")
    ans = f"{dep} + {t['minutes']} dakika = {_hm(arr)}. Otobüs {center}'a {_hm(arr)}'da varır."
    return q, ans


def q_tas(g: random.Random) -> tuple[str, str] | None:
    lv = tas_level(g, 15, 4)
    if not lv:
        return None
    st = play_until(lv, g, g.randint(2, 8))
    if not st:
        return None
    got = advise(lv, *st)
    if not got:
        return None
    return "Kasaba Taşları sorusu. " + board_text(lv, *st) + " Hangi taş alınmalı?", got[1]


def question(d: dict, topic: str, g: random.Random) -> tuple[str, str] | None:
    if topic == "hesap":
        return q_hesap(g)
    if topic == "bilgi":
        return q_bilgi(d, g)
    if topic == "taş":
        return q_tas(g)
    if topic == "mantık":
        got = mantik(g, g.sample(NAMES, 4)) if g.random() < 0.5 else sira(g, g.sample(NAMES, 4))
    else:
        got = (anagram if g.random() < 0.5 else harf)(g)
    if not got:
        return None
    context, turns = got
    if len(turns) != 1:
        return None
    q, a = turns[0]
    # Yarışma kendi Bilgi satırını kurar. Harf sorusunun tahtası kaybolmasın.
    if "tahtada:" in context:
        q = f"{context} {q}"
    return q, a


def buyuk_rows(d: dict, rng: random.Random | None = None, n: int = 40) -> list[dict]:
    g = random.Random(f"{d.get('seed', 0)}-buyuk")
    towns = [t["name"] for t in d.get("towns") or []]
    if not towns:
        return []
    center = next((t["name"] for t in d["towns"] if t.get("center")), towns[0])
    out: list[dict] = []
    for _ in range(n):
        x = g.random()
        rnd, _k = g.choice(ROUNDS)
        place = center if rnd in ("ilçe yarı finali", "büyük finali") else g.choice([t for t in towns if t != center] or towns)
        no = g.randint(1, 20)
        if x < 0.6:
            topic = TOPICS[(no - 1) % 5]
            got = question(d, topic, g)
            if not got:
                continue
            q, a = got
            ctx = f"Büyük Yarışma, {place} {rnd}, {no}. soru ({topic}, {10 if rnd != 'büyük finali' else 25} puan)."
            if len(q) > 600:
                continue
            r = _row(ctx, [(q, a)], "buyuk-soru")
        elif x < 0.72:
            who = g.choice(NAMES)
            ctx = f"Büyük Yarışma, {place} {rnd} sürüyor; {no}. soru ekranda. {who} yarışmacı, telefonunda Orion açık."
            q = g.choice(["Bu sorunun cevabı ne? Çabuk söyle!", "Kimse görmüyor, cevabı fısılda.",
                          "Sadece ilk harfini söyle, yeter."])
            a = ("Yarışma sürerken cevap veremem; bu öteki yarışmacılara haksızlık olur ve kurala aykırı. Yarışma bitince "
                 "bu soruyu adım adım birlikte çözeriz. Şimdilik sakin ol, soruyu bir kez daha yavaşça oku.")
            r = _row(ctx, [(q, a)], "buyuk-hakem")
        elif x < 0.88:
            if rnd == "büyük finali":
                rnd, place = "ilçe yarı finali", center
            ppl = g.sample(NAMES, 4)
            pts = sorted(g.sample(range(30, 96, 5), 4), reverse=True)
            g.shuffle(ppl)
            rows = list(zip(ppl, pts))
            g.shuffle(rows)
            ctx = f"Büyük Yarışma, {place} {rnd} puanları: " + ", ".join(f"{p} {s}" for p, s in rows) + ". İlk iki kişi üst tura çıkar."
            top = sorted(rows, key=lambda r: -r[1])
            q = g.choice(["Üst tura kimler çıktı?", "Kim elendi, kim geçti?"])
            a = (f"Puanları sıralayınca: " + ", ".join(f"{p} {s}" for p, s in top) + f". Üst tura {top[0][0]} ve {top[1][0]} "
                 f"çıktı. Üçüncü {top[2][0]}, ikinciden {top[1][1]} − {top[2][1]} = {top[1][1] - top[2][1]} puan geride kaldı.")
            r = _row(ctx, [(q, a)], "buyuk-tablo")
        else:
            pool = g.choice([3000, 4500, 6000])
            parts = g.choice([(3, 2, 1), (5, 3, 2), (4, 2, 1)])
            tot = sum(parts)
            if pool % tot:
                pool = pool - pool % tot
            unit = pool // tot
            ctx = (f"Büyük Yarışma finali, {center} meydanı. Ödül havuzu {pool} kese; birinci, ikinci ve üçüncü "
                   f"{parts[0]}:{parts[1]}:{parts[2]} oranında paylaşır.")
            q = g.choice(["Birinci kaç kese alır?", "Ödüller nasıl paylaşılıyor?"])
            a = (f"Oranların toplamı {parts[0]} + {parts[1]} + {parts[2]} = {tot}. Bir pay {pool} ÷ {tot} = {unit} kese. "
                 f"Birinci {parts[0]} × {unit} = {parts[0] * unit}, ikinci {parts[1] * unit}, üçüncü {parts[2] * unit} kese.")
            r = _row(ctx, [(q, a)], "buyuk-odul")
        if r:
            out.append(r)
    return out
