"""Kasaba kitaplığı (2026-12-30, sahibin kararı: "kütüphanedeki kamu malı metinleri çıkar, kendi metinlerimizi koy").

Eserler kasabanın kendi kurgu yazarlarınındır (katalog: simülasyon `src/core/domain/library.ts`, kasaba kaydında
`library`). Bir bölümün metni o kasabanın KENDİ olay kaydından kurulur: başı bir sahnenin yeri, günü ve kişileri;
ortası o sahnede söylenen bir söz; sonu aynı sahnenin son sözü ya da aynı kişilerin sonraki buluşması. Dış metin,
dış yazar, ağ yok; aynı kasaba + eser + bölüm her seferinde aynı metni verir (kendi tohumu, ortak akışı tüketmez).
Lisans "orion-kendi". 2026-12-30'a kadar burada Vikikaynak'tan indirilen kamu malı eserler kullanılıyordu; kaldırıldı.
"""
from __future__ import annotations

import random


def _ad_listesi(people: list[str]) -> str:
    if len(people) <= 1:
        return "".join(people)
    return ", ".join(people[:-1]) + " ve " + people[-1]


def _soz(act: dict) -> str:
    """Sözü tırnaksız aktarır (parçalar soruda «» içinde durur; iç içe tırnak olmasın), sonu noktalı"""
    said = (act.get("said") or "").strip().strip("«»\"").replace("«", "").replace("»", "")
    if said and said[-1] not in ".!?":
        said += "."
    if not act.get("to"):  # sahneye katılan ya da herkese konuşan: muhatap yok ("None ile" yazılmaz)
        return f"{act['who']} ({act['act']}): {said}"
    return f"{act['who']}, {act['to']} ile konuşuyor ({act['act']}): {said}"


def _uygun(scene: dict) -> bool:
    acts = [a for a in scene.get("acts") or [] if a.get("said") and a.get("who") and a.get("to") and a.get("act")]
    return bool(scene.get("place") and scene.get("people") and len(acts) >= 2)


def bolum(town: dict, work_id: str, chapter: int) -> dict | None:
    """{"n", "parts": {"baş": [..], "orta": [..], "son": [..]}, "iz": [gün, gün]} ya da uygun sahne yoksa None."""
    scenes = [s for s in town.get("scenes") or [] if _uygun(s)]
    if not scenes:
        return None
    g = random.Random(f"{town.get('seed', 0)}-{work_id}-{chapter}")
    i = g.randrange(len(scenes))
    sc = scenes[i]
    acts = [a for a in sc["acts"] if a.get("said")]
    head = (f"{sc['day']}. gün {sc.get('phase', '')}, {sc['place']}: {_ad_listesi(sc['people'])} "
            f"{sc.get('type', 'buluşma')} için bir araya geldi.").replace("  ", " ")
    mid = _soz(acts[0])
    # Son: aynı kişilerden birinin sonraki sahnedeki sözü; yoksa aynı sahnenin son sözü
    later = next((s for s in scenes[i + 1:] if set(s["people"]) & set(sc["people"]) and s["day"] > sc["day"]), None)
    if later:
        act = next(a for a in later["acts"] if a.get("said"))
        end = f"{later['day']}. gün {later['place']}: " + _soz(act)
        days = [sc["day"], later["day"]]
    else:
        end = "Sahnenin sonunda " + _soz(acts[-1])
        days = [sc["day"], sc["day"]]
    return {"n": chapter, "parts": {"baş": [head], "orta": [mid], "son": [end]}, "iz": days}
