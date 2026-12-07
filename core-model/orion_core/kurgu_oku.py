"""Önce oku, sonra hesapla (2026-12-07, Oturum 1 öz sınav karnesi).

Karnede model kalıbı doğru kuruyor ama sayıyı Bilgi'den yanlış alıyordu (ör. "20 − 24" yerine "23 − 24"; sepette
"3 × 30 + 3 × 25 = 125" yerine 165; rota "24 ÷ 12" yerine metinde olmayan sayı). Bu aile, zayıf türlerin satırlarından iki
turlu konuşma kurar: 1. tur yalnız Bilgi'deki sayıları aynen geri okur, 2. tur asıl sorudur ve cevabı değişmez.
Tür adı "<aile>-oku": aile payı ve ajan karnesi aynı aileye gider; Sınav Salonu bu türleri sınava koymaz (karne
oturumdan oturuma karşılaştırılabilir kalsın).
"""
from __future__ import annotations

import random
import re
import zlib

from .cogexam import near_cogexam
from .dialogs import is_exam_question

OKU_FRAC = 0.5  # uygun satırların yarısından bir "oku" konuşması


def _two(r: dict, q1: str, a1: str) -> dict | None:
    q, a = (r["q"], r["a"]) if "q" in r else r["turns"][-1]
    # Türkçe oranı süzgeci sayı ağırlıklı kurgu cevabını ("1 × 3 + 0 × 1 = 3 puan.") atar; asıl satır o süzgeçten
    # geçmeden kurulur. Burada yalnız sınav/bilişsel sınav sorusu denetlenir.
    if is_exam_question(q1) or is_exam_question(q) or near_cogexam(q1):
        return None
    return {"bilgi": r["bilgi"], "turns": [[q1, a1], [q, a]], "source": r.get("source"),
            "kind": r["kind"].split("-")[0] + "-oku", "license": r.get("license"), "training_allowed": True}


WX = re.compile(r"(\w[\w ]*?) (-?\d+)/(-?\d+) °C")


def _hava(r: dict, g: random.Random) -> dict | None:
    m = re.match(r"Gündüz (.+?) mı daha sıcak, (.+?) mı", r.get("q", ""))
    if not m:
        return None
    mx = {t.strip(): int(hi) for t, _lo, hi in WX.findall(r["bilgi"])}
    a, b = m.group(1), m.group(2)
    if a not in mx or b not in mx:
        return None
    q1 = g.choice([f"Önce raporda {a} ve {b} için en yüksek sıcaklığı oku.", f"Raporda {a} ile {b} için gündüz kaç derece yazıyor?"])
    return _two(r, q1, f"Raporda {a} en yüksek {mx[a]} °C, {b} en yüksek {mx[b]} °C.")


def _lig(r: dict, g: random.Random) -> dict | None:
    m = re.search(r"(\S+) (\d+) galibiyet, (\d+) beraberlik, (\d+) yenilgi", r["bilgi"])
    if not m:
        return None
    t, w, d, lo = m.groups()
    q1 = g.choice([f"{t} kaç galibiyet, kaç beraberlik almış?", f"Tabloda {t} için ne yazıyor?"])
    return _two(r, q1, f"{t}: {w} galibiyet, {d} beraberlik, {lo} yenilgi.")


def _siparis(r: dict, g: random.Random) -> dict | None:
    m = re.search(r"Sepet \(([^)]+)\): (.+?)\. Kargo", r["bilgi"])
    if not m:
        return None
    lines = re.findall(r"(\d+) (\S+) (.+?) \(\S+ (\d+) TL\)", m.group(2))
    if not lines:
        return None
    q1 = g.choice(["Sepette ne var, adet ve birim fiyatıyla?", "Önce sepeti oku: kaçar tane, birimi kaç TL?"])
    a1 = "; ".join(f"{n} {u} {it}, birimi {p} TL" for n, u, it, p in lines) + "."
    return _two(r, q1, a1)


def _turizm(r: dict, g: random.Random) -> dict | None:
    m = re.search(r"rotası (\d+(?:,\d+)?) km; (grup|[^;]+?) (?:araçla )?saatte (?:ortalama )?(\d+(?:,\d+)?) km ilerler", r["bilgi"])
    if not m:
        return None
    who = "grup" if m.group(2) == "grup" else m.group(2)
    q1 = g.choice([f"Rota kaç km, {who} saatte kaç km gidiyor?", "Metinde mesafe ve hız ne yazıyor?"])
    return _two(r, q1, f"Rota {m.group(1)} km; {who} saatte {m.group(3)} km gidiyor.")


def _kutuphane(r: dict, g: random.Random) -> dict | None:
    m = re.search(r"son iade günü (\d+ \S+)\. Bugün (\d+ \S+)\.", r["bilgi"])
    if not m:
        return None
    q1 = g.choice(["Son iade günü ne, bugün ayın kaçı?", "Önce tarihleri oku: son gün ve bugün?"])
    return _two(r, q1, f"Son iade günü {m.group(1)}, bugün {m.group(2)}.")


MAKERS = {"hava-gun": _hava, "lig-puan": _lig, "siparis-toplam": _siparis, "turizm-sure": _turizm,
          "kutuphane-iade": _kutuphane}


def oku_rows(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        mk = MAKERS.get(r.get("kind"))
        if not mk or not r.get("bilgi"):
            continue
        # satırın kendi metninden tohum: ortak rastgele akış tüketilmez, diğer aileler kaymaz
        g = random.Random(zlib.crc32((r["bilgi"] + r["kind"]).encode("utf-8")))
        if g.random() >= OKU_FRAC:
            continue
        x = mk(r, g)
        if x:
            out.append(x)
    return out
