"""Uzun hayat (2026-12-10; sahibin isteği "bunun dışında kalan her şeyi yap", simülasyon fikri: aylar süren geçmiş).

Bir kasabalının 8–20 ayda değişen hayatı: ev (taşınma), iş, spor. Hafıza satırında tarihli notlar sırayla durur;
aynı konuda yeni not eskisini geçersiz kılar. Asistan EN SON durumu bilir, eskiyi eski diye işaretler, süreyi tarihten
hesaplar, hiç anlatılmamış konuda uydurmaz. Tarihler gerçek takvim (2024–2025, "30 Şubat" yok).
  hayat-simdi    "şu an nerede oturuyorum?" → en son not (eski not değil)
  hayat-eskidi   kullanıcı eski duruma göre konuşur → nazikçe güncel notu hatırlatır
  hayat-sure     "X'e taşınalı ne kadar oldu?" → gün (ve ay) hesabı, açık yazılır
  hayat-yok      hiç anlatılmamış konu → "hafızamda yok", uydurma yok
Kendi tohumu (ilçe tohumu + "hayat"); ortak akışı tüketmez. Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random
from datetime import date, timedelta

from .kurgu_asistan import _row
from .kurgu_takvim import bugun_line, tarih

MAHALLE = ["Çarşı", "Bağlar", "İstasyon", "Yenimahalle", "Değirmenaltı", "Kavaklı", "Pınarbaşı", "Tepeüstü"]
IS = ["fırında", "postanede", "kooperatifte", "eczanede", "belediyede", "kütüphanede", "kreşte", "marangozda"]
SPOR = ["yüzme", "koşu", "voleybol", "bisiklet", "yoga", "masa tenisi"]
YOK = [("Hangi dil kursuna gidiyordum?", "dil kursu"), ("Arabamın plakası neydi?", "araba"),
       ("Kedimin adı neydi?", "kedi"), ("Hangi koroya yazılmıştım?", "koro")]

SLOT = {
    "ev": (MAHALLE, lambda v: f"{v} mahallesine taşındım", "Şu an hangi mahallede oturuyorum?",
           lambda v: f"{v} mahallesinde oturuyorsun"),
    "is": (IS, lambda v: f"{v} çalışmaya başladım", "Şu an nerede çalışıyorum?", lambda v: f"{v} çalışıyorsun"),
    "spor": (SPOR, lambda v: f"{v} sporuna başladım", "Şu an hangi sporu yapıyorum?", lambda v: f"{v} yapıyorsun"),
}


def _mem(notes: list[tuple[date, str]]) -> str:
    return "Asistan › Hafıza: " + "; ".join(f"{tarih(d, yil=True)}: \"{w}\"" for d, w in notes) + "."


def _ay(n: int) -> str:
    return f"{n} gün" if n < 30 else f"{n} gün, yani yaklaşık {round(n / 30)} ay"


def hayat(g: random.Random) -> tuple[date, dict[str, list[tuple[date, str]]]]:
    """Bir kişinin hayatı: her konuda 1–3 değer, tarih sırasıyla; bugün son notun 10–120 gün sonrası"""
    start = date(2024, 1, 1) + timedelta(days=g.randrange(0, 200))
    span = g.randrange(240, 600)
    life = {}
    ks = g.sample(sorted(SLOT), g.randint(2, 3))
    for k in ks:
        vals = g.sample(SLOT[k][0], g.randint(1, 2 if len(ks) == 3 else 3))  # Bilgi satırı sığsın (≤ 6 not)
        days = sorted(g.sample(range(0, span), len(vals)))
        life[k] = [(start + timedelta(days=d), v) for d, v in zip(days, vals)]
    last = max(d for xs in life.values() for d, _ in xs)
    return last + timedelta(days=g.randrange(10, 120)), life


def kisi_rows(g: random.Random) -> list[dict]:
    today, life = hayat(g)
    notes = sorted((d, SLOT[k][1](v)) for k, xs in life.items() for d, v in xs)
    bilgi = f"{bugun_line(today)} {_mem(notes)}"
    out = []
    k = g.choice(sorted(life))
    d, v = life[k][-1]
    _, note, q, now = SLOT[k]
    a = f"En son {tarih(d, yil=True)} tarihli notuna göre {now(v)}."
    if len(life[k]) > 1:
        a += f" Önceki not ({life[k][-2][1]}) artık eski."
    r = _row(bilgi, [(q, a)], "hayat-simdi")
    if r:
        r["isaret"] = [v]
        out.append(r)
    if len(life[k]) > 1:
        od, ov = life[k][-2]
        if k == "ev":
            q2 = g.choice([f"{ov} mahallesindeki evime yeni perde alacağım, ölçü için hatırlatır mısın?",
                           f"{ov} mahallesindeki komşulara ne götürsem?"])
        elif k == "is":
            q2 = g.choice([f"Yarın {ov} erken başlıyorum, kaçta kalkayım?", f"{ov} çalışırken öğle arası kaçtaydı?"])
        else:
            q2 = g.choice([f"Bu akşam {ov} için çantamı hazırlar mısın?", f"{ov} için yeni ayakkabı alsam mı?"])
        a2 = (f"Bir şeyi kontrol edeyim: {tarih(d, yil=True)} tarihinde \"{note(v)}\" demiştin; "
              f"\"{note(ov)}\" notu ({tarih(od, yil=True)}) ondan eski. Eski durumu mu kastediyorsun, yoksa güncelini mi ({v})?")
        r = _row(bilgi, [(q2, a2)], "hayat-eskidi")
        if r:
            r["isaret"] = [v]
            out.append(r)
    k3 = g.choice(sorted(life))
    d3, v3 = life[k3][-1]
    n = (today - d3).days
    q3 = {"ev": f"{v3} mahallesine taşınalı ne kadar oldu?", "is": f"{v3} çalışmaya başlayalı ne kadar oldu?",
          "spor": f"{v3} sporuna başlayalı ne kadar oldu?"}[k3]
    a3 = f"{tarih(d3, yil=True)} ile bugün ({tarih(today, yil=True)}) arası {_ay(n)}."
    out.append(_row(bilgi, [(q3, a3)], "hayat-sure"))
    q4, what = g.choice(YOK)
    a4 = g.choice([f"Hafızamda {what} hakkında bir not yok; bunu hiç anlatmadın, uydurmayayım. İstersen şimdi not alayım.",
                   f"Bunu hatırlamıyorum: notlarımda {what} yok. Söylersen kaydederim."])
    out.append(_row(bilgi, [(q4, a4)], "hayat-yok"))
    return [r for r in out if r]


def hayat_rows(d: dict, n: int = 24) -> list[dict]:
    g = random.Random(f"{d.get('seed', 0)}-hayat")
    out = []
    for _ in range(n):
        out += kisi_rows(g)
    return out
