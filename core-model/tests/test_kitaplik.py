"""Kasaba kitaplığı (2026-12-30, sahibin kararı): yalnız kendi eserlerimiz, metin kasabanın kendi olay kaydından"""
import random
import re
from pathlib import Path

from orion_core import kitaplik, kurgu

ROOT = Path(__file__).resolve().parents[2]
LIB = next(p for p in (ROOT / "tools/gelisim/simulasyon/src/core/domain/library.ts",
                       ROOT / "simulasyon/src/core/domain/library.ts") if p.exists())
# Eski katalogdaki dış (kamu malı) yazarlar: hiçbiri geri gelmemeli
DIS_YAZAR = ["Ömer Seyfettin", "Sabahattin Ali", "Halit Ziya", "Mehmet Rauf", "Namık Kemal", "Ziya Gökalp",
             "Sait Faik", "Reşat Nuri", "Tevfik Fikret", "Yahya Kemal"]


def _acts(people, n):
    return [{"who": people[i % len(people)], "to": people[(i + 1) % len(people)], "act": "soruyor", "kind": "Ask",
             "said": f"Bugün {i}. kez soruyorum, depo ne zaman açılacak?"} for i in range(n)]


def _town(seed=7):
    ppl = [["Ayla Demir", "Kerem Uçar"], ["Kerem Uçar", "Sena Kılıç"], ["Ayla Demir", "Sena Kılıç", "Kerem Uçar"]]
    scenes = [{"day": d, "phase": "sabah", "type": "pazar sohbeti", "place": "Çarşı Meydanı", "people": ppl[d % 3],
               "acts": _acts(ppl[d % 3], 3)} for d in range(1, 30)]
    library = [{"id": "ky-carsi-sozu", "title": "Çarşıdaki Söz", "author": "Saniye Dereli", "kind": "öykü",
                "chapters": 3, "level": 1}]
    school = []
    for a in range(1, 13):
        school.append({"type": "lesson", "day": a, "assignId": a, "workId": "ky-carsi-sozu", "chapter": 1 + a % 3,
                       "teacher": "Nesrin Aydemir", "students": ["Ece Yalçın"]})
        school.append({"type": "summary", "day": a + 1, "agent": "Ece Yalçın", "assignId": a, "read": True,
                       "parts": ["baş", "son"] if a % 2 else ["baş", "orta", "son"]})
    return {"town": "ŞAFAK", "seed": seed, "scenes": scenes, "library": library, "school": school}


def test_catalog_is_ours_only():
    src = LIB.read_text(encoding="utf-8")
    entries = re.findall(r"w\('([^']+)', '([^']+)', '([^']+)'", src)
    assert len(entries) >= 12
    assert all(wid.startswith("ky-") for wid, _, _ in entries)
    assert not any(a in src for a in DIS_YAZAR)
    assert "sourcePage" not in src and "Vikikaynak'ta" not in src


def test_chapter_text_comes_from_the_towns_own_scenes():
    t = _town()
    ch = kitaplik.bolum(t, "ky-carsi-sozu", 2)
    assert ch and set(ch["parts"]) == {"baş", "orta", "son"}
    said = {a["said"] for s in t["scenes"] for a in s["acts"]}
    assert any(x in ch["parts"]["orta"][0] for x in said)
    assert "Çarşı Meydanı" in ch["parts"]["baş"][0]
    assert ch == kitaplik.bolum(t, "ky-carsi-sozu", 2)  # aynı kasaba + eser + bölüm aynı metin
    assert kitaplik.bolum({"seed": 1, "scenes": []}, "ky-carsi-sozu", 1) is None


def test_lesson_rows_are_own_licensed_and_traceable():
    rows = kurgu.lesson_rows(_town(), {}, random.Random(3), 60)
    kinds = {r["kind"] for r in rows}
    assert kinds <= {"ders-ozet", "ders-sira", "ders-eksik"} and len(kinds) >= 2
    for r in rows:
        assert r["source"] == kurgu.SOURCE and r["license"] == "orion-kendi" and r["training_allowed"] is True
        assert r.get("kayit_izi") and "eser" not in r
        assert "«Çarşıdaki Söz» (Saniye Dereli)" in r["q"]
        assert not any(a in r["q"] + r["a"] for a in DIS_YAZAR)
        r2 = dict(r, uretim="orion-simulasyon-r7")
        assert kurgu._sim_satiri(r2)


def test_muhatapsiz_soz_none_yazmaz():
    """Sahneye katılan kişinin sözünde muhatap yok: "None ile konuşuyor" yazılmaz (2026-12-30 kalite kapısı bulgusu)"""
    t = _town()
    for s in t["scenes"]:
        s["acts"][0] = {"who": s["people"][0], "to": None, "act": "sahneye katılıyor", "kind": "Join",
                        "said": "Ben de buradayım; neyi konuşuyoruz?"}
    from orion_core.kalite_kapisi import BOZUK
    metin = " ".join(x for c in range(1, 4) for xs in kitaplik.bolum(t, "ky-carsi-sozu", c)["parts"].values() for x in xs)
    assert "Ben de buradayım" in metin and not BOZUK.search(metin)
