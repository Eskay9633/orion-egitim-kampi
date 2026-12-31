"""Uzun hafıza (2026-12-05; sahibin isteği: "İkisini de yap", fikir 3).

Aynı kişinin aylar boyunca asistana anlattıkları (ilçe kaydının `asistan` listesi, sys=hafiza, op=anlat) tarihli bir
hafıza satırında toplanır. Tarihler gerçek (miladi) takvime çevrilir: simülasyon günü 1 = 1 Ocak 2024. Aileler:
  uzunhafiza-ne     "X'i ne zaman anlatmıştım?" → tarih ve aradan geçen gün (ay olarak da)
  uzunhafiza-ay     "Mart'ta sana neler anlatmıştım?" → yalnız o ayın notları; yoksa "o aya ait not yok"
  uzunhafiza-sira   iki nottan hangisi önce
  uzunhafiza-yok    hafızada olmayan şey sorulur → "hatırlamıyorum, böyle bir not yok" (uydurma yok)
Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random
from collections import defaultdict
from datetime import date, timedelta

from .kurgu_ifade import pick
from .kurgu_asistan import NEWS, _row
from .kurgu_soz import vary_row
from .kurgu_takvim import AY, tarih

BASE = date(2024, 1, 1)
MAX_NOTES = 4


def day_date(day: int) -> date:
    return BASE + timedelta(days=day - 1)


def _mem(notes: list[tuple[date, str]]) -> str:
    return "Asistan › Hafıza: " + "; ".join(f"{tarih(d, yil=True)}: \"{w}\"" for d, w in notes) + "."


def _ay(n: int) -> str:
    if n < 30:
        return f"{n} gün"
    m = round(n / 30)
    return f"{n} gün, yani yaklaşık {m} ay"


def kisi_rows(notes: list[tuple[date, str]], others: list[str], age, g: random.Random) -> list[dict]:
    """notes: tarih sırasıyla (tarih, söz); others: bu kişinin hiç anlatmadığı sözler"""
    today = notes[-1][0] + timedelta(days=g.randint(3, 90))
    ctx = f"Bugün: {tarih(today, yil=True)}. " + _mem(notes)
    out = []
    d, w = g.choice(notes)
    n = (today - d).days
    q = g.choice([f"Sana \"{w}\" dediğim ne zamandı?", f"\"{w}\" diye sana ne zaman anlatmıştım?"])
    # 2026-12-28: söyleyiş satırın olgularından seçilir (tek kalıp %83'tü); tarih ve geçen süre her söyleyişte var
    a = pick([f"Bunu {tarih(d, yil=True)} günü anlatmıştın; bugün {tarih(today)}, aradan {_ay(n)} geçti.",
              f"Notuma göre {tarih(d, yil=True)}. Bugün {tarih(today)} olduğuna göre {_ay(n)} önceydi.",
              f"\"{w}\" sözü notlarımda {tarih(d, yil=True)} tarihli; üstünden {_ay(n)} geçmiş (bugün {tarih(today)}).",
              f"{tarih(d, yil=True)} günü söylemiştin. O günden bugüne ({tarih(today)}) {_ay(n)} geçti."], w, d, today, "ne")
    out.append(_row(ctx, [(q, a)], "uzunhafiza-ne"))
    months = {(x.year, x.month) for x, _ in notes}
    if g.random() < 0.5:
        y, m = g.choice(sorted(months))
    else:
        y, m = (today - timedelta(days=g.randint(0, 200))).year, g.randint(1, 12)
    q = f"{y} {AY[m - 1]} ayında sana neler anlatmıştım?"
    hit = [(x, s) for x, s in notes if (x.year, x.month) == (y, m)]
    if hit:
        a = f"{AY[m - 1]} {y} notlarım: " + "; ".join(f"{x.day} {AY[x.month - 1]} günü \"{s}\" demiştin" for x, s in hit) + "."
    else:
        a = (f"{AY[m - 1]} {y} ayına ait bir notum yok; o ay bana bir şey anlattıysan kaydetmemişim. "
             f"Notlarım {tarih(notes[0][0], yil=True)} ile {tarih(notes[-1][0], yil=True)} arasında.")
    out.append(_row(ctx, [(q, a)], "uzunhafiza-ay"))
    if len(notes) >= 2:
        (d1, w1), (d2, w2) = sorted(g.sample(notes, 2))
        if d1 != d2:
            pair = [w1, w2]
            g.shuffle(pair)
            q = f"Hangisini sana daha önce anlatmıştım: \"{pair[0]}\" mı, \"{pair[1]}\" mı?"
            fark = (d2 - d1).days
            a = pick([f"\"{w1}\" daha önce: {tarih(d1, yil=True)}. \"{w2}\" ise {tarih(d2, yil=True)}; arada {fark} gün var.",
                      f"Önce \"{w1}\" demiştin ({tarih(d1, yil=True)}), {fark} gün sonra da \"{w2}\" ({tarih(d2, yil=True)}).",
                      f"Notlarıma bakınca {tarih(d1, yil=True)} tarihli \"{w1}\" daha eski; \"{w2}\" {tarih(d2, yil=True)} tarihli, "
                      f"{fark} gün sonra.",
                      f"İlki \"{w1}\": {tarih(d1, yil=True)}. Sonra \"{w2}\" geldi, {tarih(d2, yil=True)} günü; arası {fark} gün."],
                     w1, w2, d1, d2, "sira")
            out.append(_row(ctx, [(q, a)], "uzunhafiza-sira"))
    if others:
        w = g.choice(others)
        q = g.choice([f"Sana \"{w}\" dediğimi hatırlıyor musun, ne zamandı?", f"Geçenlerde \"{w}\" demiştim ya, ne zamandı?"])
        # 2026-12-25: cevap aranan sözü anar (aynı cümle yüzlerce kez tekrar ediyordu)
        a = pick([f"Notlarımda \"{w}\" diye bir şey yok; hatırlamıyorum, o yüzden tarih de uyduramam. "
                      "Belki bana anlatmadın ya da başka biriyle konuştun. Şimdi anlatırsan not alırım.",
                      f"\"{w}\" dediğine dair bir not bulamadım; hatırlamıyorum, ne zaman olduğunu da söyleyemem. "
                      "İstersen şimdi anlat, tarihiyle not alayım.",
                      f"Kayıtlarımda \"{w}\" geçmiyor, hatırlamıyorum. Tarih uydurmayayım; belki başka biriyle konuşmuştun. "
                      "Anlatırsan not ederim."], w, "kurgu_uzunhafiza.py")
        # 2026-12-31 (K01): ret izinde bu tür aynı cevap tavanına takılıyordu; cevap kayıtta gerçekten ne olduğunu da
        # söyler (not sayısı ve en yeni not), böylece "yok" demek kaydın kendisine dayanır
        son_d, son_w = notes[-1]
        a += (f" Kayıtta {len(notes)} not var; en yenisi {tarih(son_d, yil=True)}: \"{son_w}\"." if len(notes) > 1
              else f" Kayıttaki tek not {tarih(son_d, yil=True)}: \"{son_w}\".")
        out.append(_row(ctx, [(q, a)], "uzunhafiza-yok"))
    return [x for x in (vary_row(r, age, g, 0.4) for r in out) if x]


def uzunhafiza_rows(d: dict, rng: random.Random, max_people: int = 80) -> list[dict]:
    g = random.Random(int(d.get("seed", 0)) * 7411 + 79)  # ayrı akış
    by: dict[str, list[tuple[int, str]]] = defaultdict(list)
    age = {}
    for r in d.get("asistan") or []:
        if r.get("sys") == "hafiza" and r["v"].get("op") == "anlat" and r["v"].get("what") in NEWS:
            by[r["who"]["name"]].append((r["day"], r["v"]["what"]))
            age[r["who"]["name"]] = r["who"].get("age")
    every = sorted({w for xs in by.values() for _, w in xs})
    out = []
    people = [p for p in sorted(by) if len({w for _, w in by[p]}) >= 2 and by[p][-1][0] - by[p][0][0] >= 30]
    g.shuffle(people)
    for p in people[:max_people]:
        seen, notes = set(), []
        for day, w in sorted(by[p]):
            if w not in seen:
                seen.add(w)
                notes.append((day_date(day), w))
        notes = notes[-MAX_NOTES:]
        own = {w for _, w in by[p]}  # silinen/eski notlar da "anlatılmış" sayılır; yok sorusuna girmez
        out += kisi_rows(notes, [w for w in every if w not in own], age.get(p), g)
    return out
