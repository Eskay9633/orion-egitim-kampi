"""Lumo'nun sözü (2026-12-17; sahibin onayı "beşini de uygula": Lumo'nun sözlerini model yazsın, denetçi süzsün).

Telefonda Lumo gerçek bir olaydan (takvim, hatırlatma, oyun, kavanoz, Vera) tek söz söyler; söz artık sohbet modelinden
gelir, `LumoFriend.polished` denetler (sayı ve özel ad kalıptakiyle aynı, tırnaklı başlık aynen, ciddi konu eklenmez),
geçmezse kalıp söylenir. Bu aile aynı işi öğretir:
  Bilgi: "Olay: <kalıp cümle>"   soru: LUMO_Q (telefondaki LumoFriend.POLISH_Q ile birebir)
  cevap: olayı kendi sözüyle, sıcak ve kısa; olayda olmayan sayı, ad, bilgi YOK.
Ciddi olaylar (acil, sağlık, para, sinyal, kayıp) modele verilmez; bu ailede de yoktur. Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random

from .kurgu_asistan import _row
from .kurgu_ifade import pick

LUMO_Q = "Lumo olarak bu olayı sahibine tek kısa, sıcak bir cümleyle söyle. Yeni bilgi ekleme."

GAMES = ["Kasaba Taşları", "Kelime Zinciri", "Harf Avı"]
MEETINGS = ["Kooperatif toplantısı", "Veli toplantısı", "Proje görüşmesi", "Diş kontrolü öncesi hazırlık", "Pazar alışverişi",
            "Kütüphane buluşması", "Bisiklet tamiri", "Bahçe sulama"]
REMIND = ["tohum siparişini ver", "çamaşırları as", "kitabı iade et", "faturayı kontrol et", "kediye mama al",
          "ödevi teslim et", "bitkileri sula", "anneni ara"]
LEADS = ["Kasabaya yeni kütüphane açılıyor", "Ilık bir hafta bekleniyor", "Gençlik ligi başlıyor", "Kooperatifte hasat şenliği",
         "Yeni otobüs hattı deneniyor"]
# Telefondaki para/sağlık sözcükleri modele gitmez (Ciddi); simülasyon hatırlatmalarında da olmasın
SERIOUS = ("fatura", "ilaç", "doktor", "para", "kredi", "banka")


def _game(g: random.Random, k: tuple) -> tuple[str, str, list[str]]:
    game, lvl = g.choice(GAMES), g.randint(2, 60)
    ek = "'da" if game.endswith(("ı", "a", "u", "o")) else "'de"
    tpl = f"{game}{ek} {lvl}. bölümü geçtin! Seninle gurur duydum."
    a = pick([f"Vay be, {game}{ek} {lvl}. bölüm de bitti; harikasın!",
              f"{lvl}. bölümü de geçtin, {game} artık seni tanıyor galiba!",
              f"Bravo! {game}{ek} {lvl}. bölümü aştın, gurur duydum."], *k, lvl)
    return tpl, a, [str(lvl)]


def _cal(g: random.Random, k: tuple) -> tuple[str, str, list[str]]:
    title, m = g.choice(MEETINGS), g.choice([5, 10, 15, 20, 30, 45])
    tpl = f"\"{title}\" {m} dakika sonra; hazır mısın?"
    a = pick([f"\"{title}\" için {m} dakikan kaldı; hazırlanalım mı?",
              f"Haber vereyim: \"{title}\" {m} dakika sonra başlıyor.",
              f"{m} dakika sonra \"{title}\" var, hazır olalım!"], *k, m)
    return tpl, a, [f"\"{title}\"", str(m)]


def _remind(g: random.Random, k: tuple) -> tuple[str, str, list[str]]:
    text = g.choice([r for r in REMIND if not any(w in r for w in SERIOUS)])
    m = g.choice([5, 10, 15, 20, 30])
    tpl = f"Unutma: \"{text}\" ({m} dk sonra)."
    a = pick([f"Küçük bir not: {m} dakika sonra \"{text}\" zamanı.",
              f"Hatırlatayım, {m} dakikaya \"{text}\" var.",
              f"\"{text}\" için {m} dakika kaldı, unutmayalım!"], *k, m)
    return tpl, a, [f"\"{text}\"", str(m)]


def _jar(g: random.Random, k: tuple) -> tuple[str, str, list[str]]:
    today, total = g.randint(1, 12), g.randint(20, 400)
    tpl = f"Kelime kavanozuna bugün {today} kelime girdi; toplam {total} oldu."
    a = pick([f"Bugün kavanoza {today} kelime daha attın, toplam {total} oldu!",
              f"Kavanoz büyüyor: bugün {today} kelime, toplamda {total}.",
              f"{today} yeni kelimeyle kavanozda {total} kelime var artık."], *k, today)
    return tpl, a, [str(today), str(total)]


def _vera(g: random.Random, k: tuple) -> tuple[str, str, list[str]]:
    no, lead = g.randint(2, 300), g.choice(LEADS)
    tpl = f"Vera'nın {no}. sayısı çıktı. Manşet: \"{lead}\". Birlikte okuyalım mı?"
    a = pick([f"Vera'nın {no}. sayısı geldi; manşette \"{lead}\" var, bakalım mı?",
              f"Yeni Vera çıktı, {no}. sayı! Manşet \"{lead}\"; birlikte okuyalım.",
              f"{no}. sayı hazır: \"{lead}\". Vera bu sefer ne yazmış, okuyalım mı?"], *k, no)
    return tpl, a, [str(no), f"\"{lead}\""]


MAKERS = {"oyun": _game, "takvim": _cal, "hatirlatma": _remind, "kavanoz": _jar, "vera": _vera}


def lumo_rows(d: dict, rng: random.Random | None = None, n: int = 30) -> list[dict]:
    g = random.Random(int(d.get("seed", 0)) * 7741 + 29)  # ayrı akış
    out = []
    for i in range(n):
        kind = sorted(MAKERS)[i % len(MAKERS)]
        tpl, a, marks = MAKERS[kind](g, (int(d.get("seed", 0)), i, kind))
        row = _row(f"Olay: {tpl}", [(LUMO_Q, a)], f"lumo-soz-{kind}")
        if row:
            row["isaret"] = marks
            out.append(row)
    return out
