"""Kasaba komutları (2026-12-01, sahibin sorusu: "simülasyon komut beyni eğitimi için de veri sağlar mı?").

AgentTownLab kasabasındaki GERÇEK işlerden (proje toplantıları ve teslimleri, pazar alışverişi, kütüphane eserleri,
kasabalıların adları ve iş yerleri) doğal Türkçe istekler kurar ve protokol komutuna bağlar: takvim, hatırlatıcı,
mesaj cevabı (Zoe), not, araştırma, hesap. Sözlük (`shared/core-model/kasaba-sozluk.json`) simülasyonun dışa
aktarımından çıkarılır (`build_sozluk`); cümleler kod kalıbıyla kurulur, her örnek `validate_request`ten geçer.

AÇMA KAPAMA: payı `KASABA_FRAC` (datagen) belirler ve VARSAYILAN 0'dır: süren Tur 28 eğitiminin veri akışı (rng sırası
dahil) değişmesin. Açmak sahibin kararıdır (yeni tur). Sınav çiti datagen'deki çitlerle aynıdır.
"""
from __future__ import annotations

import gzip
import json
import random
from functools import lru_cache
from pathlib import Path

SOZLUK = Path(__file__).resolve().parents[2] / "shared" / "core-model" / "kasaba-sozluk.json"

DAYS = [("yarın", "d+1"), ("bugün", "d+0"), ("öbür gün", "d+2"), ("pazartesi", "mon"), ("salı günü", "tue"),
        ("çarşamba", "wed"), ("perşembe günü", "thu"), ("cuma", "fri"), ("cumartesi", "sat")]
CLOCK = [("sabah 9'da", "09:00"), ("sabah 10'da", "10:00"), ("öğlen 12'de", "12:00"), ("öğleden sonra 2'de", "14:00"),
         ("öğleden sonra 4'te", "16:00"), ("akşam 6'da", "18:00"), ("sabah 8:30'da", "08:30")]
MINUTES = [("on beş dakikalık", 15), ("yarım saatlik", 30), ("kırk beş dakikalık", 45), ("bir saatlik", 60), ("iki saatlik", 120)]


def build_sozluk(town_jsonl: Path, out: Path) -> dict:
    """Kasaba dışa aktarımından komut sözlüğü: adlar, projeler, iş yerleri, eserler, mallar (yalnız kurgu kasaba verisi)."""
    op = gzip.open if str(town_jsonl).endswith(".gz") else open
    with op(town_jsonl, "rt", encoding="utf-8") as f:
        t = json.loads(f.readline())
    names = sorted({a["name"] for a in t["agents"] if a.get("job") not in (None, "Çocuk") and "Arin" not in a["name"]})
    projects = sorted({(p["title"], p.get("client") or "") for p in t.get("projects", []) if p["type"] == "plan"})
    places = sorted({s["place"] for s in t.get("scenes", []) if s.get("place") and "Arin" not in s["place"]})
    works = sorted({w["title"] for w in t.get("library", [])})
    goods = sorted({(ln["item"], ln["unit"]) for x in t.get("market", []) if x.get("type") == "purchase" for ln in x["lines"]})
    d = {"kaynak": "AgentTownLab kurgu kasaba (sahibin kendi simülasyonu)", "lisans": "orion-kendi",
         "names": names, "projects": [list(p) for p in projects], "places": places, "works": works, "goods": [list(g) for g in goods]}
    out.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return d


@lru_cache(maxsize=1)
def sozluk() -> dict:
    return json.loads(SOZLUK.read_text(encoding="utf-8"))


def _cap(s: str, rng: random.Random) -> str:
    return s[:1].upper() + s[1:] if rng.random() < 0.35 else s


def kasaba_example(rng: random.Random, dat) -> tuple[str, str, dict]:
    """(komut, cümle, argümanlar). `dat`: datagen._dat (ada yönelme eki)."""
    s = sozluk()
    proj, _client = rng.choice(s["projects"])
    p = proj[:1].lower() + proj[1:] if not proj.split()[0].isupper() else proj
    r = rng.random()
    tr_d, code = rng.choice(DAYS)
    clk, hm = rng.choice(CLOCK)
    if r < 0.22:
        if rng.random() < 0.5:
            tr = f"{tr_d} {clk} {p} toplantısını takvime ekle"
            return "calendar.add", _cap(tr, rng), {"title": f"{p} toplantısı", "start": f"{code}@{hm}"}
        mw, mins = rng.choice(MINUTES)
        tr = f"{tr_d} {clk} {mw} bir {p} toplantısı ayarla"
        return "calendar.add", _cap(tr, rng), {"title": f"{p} toplantısı", "start": f"{code}@{hm}", "minutes": mins}
    if r < 0.42:
        tr = f"{tr_d} {clk} {p} teslimi için hatırlatıcı {rng.choice(['kur', 'ekle', 'ayarla'])}"
        return "reminder.set", _cap(tr, rng), {"at": f"{code}@{hm}", "text": f"{p} teslimi"}
    if r < 0.6:
        c = rng.choice(s["names"])
        say = rng.choice([f"{p} {tr_d} teslim edilecek", f"toplantı {tr_d} {clk}",
                          f"{p} için eksik bilgiyi bekliyoruz", "görevi devraldım, merak etme", f"{p} bir gün gecikecek"])
        frame = rng.choice(["{C}'e cevap yaz: {S}", "{C}'e cevap ver: {S}", "Zoe, {C}'e cevap yaz: {S}"])
        return "msg.reply", frame.replace("{C}'e", c + dat(c)).replace("{S}", say), {"contact": c, "say": say}
    if r < 0.74:
        x = rng.choice([f"{p} {rng.choice([2, 3])} gün ertelendi", f"{p} için ihtiyaç analizi bitti",
                        f"{rng.choice(s['names'])} {p} görevini devraldı", f"{p} zamanında teslim edildi"])
        return "note.write", _cap(f"{rng.choice(['not al', 'not et', 'kaydet'])}: {x}", rng), {"text": x}
    if r < 0.86:
        w = rng.choice(s["works"])
        tr = rng.choice([f"{w} hakkında araştırma yap", f"{w} romanını araştır", f"{w} kitabı hakkında araştırma başlat"])
        return "research.start", tr, {"topic": w}
    item, unit = rng.choice(s["goods"])
    q, price = rng.choice([2, 3, 4, 5]), rng.choice([18, 25, 28, 30, 32, 55, 95, 180, 220])
    u = {"kg": "kilo", "adet": "tane", "litre": "litre", "paket": "paket"}[unit]
    per = {"kg": "kilosu", "adet": "tanesi", "litre": "litresi", "paket": "paketi"}[unit]
    tr = f"{q} {u} {item}, {per} {price} liradan kaç eder"
    return "calc.eval", _cap(tr, rng), {"expr": f"{q}*{price}"}
