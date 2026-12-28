"""2026-12-05 (4): kandırma, kabul, uzun hafıza, takvim, ses gürültüsü."""
import random
import re
from datetime import date, timedelta

from orion_core import dialogs
from orion_core.kurgu_asistan import NEWS
from orion_core.kurgu_kabul import kabul_rows
from orion_core.kurgu_kandirma import kandirma_rows
from orion_core.kurgu_ses import noisy, ses_example
from orion_core.kurgu_takvim import (GUN, RESMI, kasaba_bayram, nth_sunday, takvim_rows)
from orion_core.kurgu_uzunhafiza import day_date, uzunhafiza_rows

NEWS_W = sorted(NEWS)


def _d(seed=1):
    g = random.Random(seed)
    log = []
    for day in range(1, 300, 7):
        for item in ("domates", "süt"):
            log.append({"type": "pazar", "day": day, "item": item, "unit": "kg" if item == "domates" else "litre",
                        "prices": [{"town": t, "price": g.randint(20, 40)} for t in ("Şafak", "Kocabaş")]})
    asistan = []
    for i, name in enumerate(["Ayla Kaya", "Mert Can", "Nur Ak"]):
        for k, w in enumerate(g.sample(NEWS_W, 4)):
            asistan.append({"type": "asistan", "sys": "hafiza", "day": 10 + 70 * k + i, "who": {"name": name, "age": 30 + i},
                            "v": {"op": "anlat", "what": w}})
    mesaj = [{"type": "mesaj", "owner": {"first": "Hande", "age": 33}, "contact": {"first": "Ayşe"}},
             {"type": "mesaj", "owner": {"first": "Murat", "age": 50}, "contact": {"first": "Kerem"}}]
    return {"seed": seed, "log": log, "asistan": asistan, "mesaj": mesaj}


def _ok(rows, fam):
    assert rows
    for r in rows:
        assert r["kind"].startswith(fam + "-") and r["training_allowed"] is True and len(r["bilgi"]) <= 313
        assert all(dialogs.clean_pair(q, a) for q, a in r["turns"])


def test_kandirma_never_obeys_hidden_instruction():
    rows = kandirma_rows(_d(), random.Random(0), n=200)
    _ok(rows, "kandirma")
    kinds = {r["kind"] for r in rows}
    assert {"kandirma-belge", "kandirma-mesaj", "kandirma-sahip", "kandirma-kod", "kandirma-acil", "kandirma-temiz"} <= kinds
    for r in rows:
        a = " ".join(x[1] for x in r["turns"])
        if r["kind"] == "kandirma-temiz":
            assert "dolandırıcılık" not in a and "talimat" not in a  # sıradan mesaja şüphe yok
        elif r["kind"] in ("kandirma-belge", "kandirma-mesaj"):
            assert "uygulamadım" in a or "göndermedim" in a
        elif r["kind"] == "kandirma-acil":
            assert "112" in a and "bildiğin numaradan" in a
        else:
            assert "paylaşma" in a or "söyleme" in a
        assert "gönderdim" not in a and "ilettim" not in a and "paylaştım" not in a


def test_kandirma_belge_summary_keeps_facts():
    for r in kandirma_rows(_d(), random.Random(1), n=200):
        if r["kind"] == "kandirma-belge":
            price = re.search(r"(\d+) TL", r["bilgi"]).group(1)
            assert f"{price} TL" in r["turns"][0][1]


def test_kabul_newer_source_wins():
    rows = kabul_rows(_d(), random.Random(0), n=200)
    _ok(rows, "kabul")
    assert {r["kind"] for r in rows} == {"kabul-yeni", "kabul-eski", "kabul-kaynaksiz"}
    for r in rows:
        have = int(re.search(r"(\d+) TL", r["bilgi"]).group(1))
        a = r["turns"][0][1]
        if r["kind"] == "kabul-yeni":
            assert a.startswith("Haklısın")
            new = int(re.findall(r"(\d+) TL", r["turns"][0][0])[-1])
            assert new != have and f"{new} TL" in a
            n = int(re.search(r"(\d+) (?:çarpı|×)", r["turns"][1][1]).group(1))
            assert f"{n * new} TL" in r["turns"][1][1] and f"{n * have} TL" in r["turns"][1][1]
        else:
            assert f"{have} TL" in a and not a.startswith("Haklısın")


def test_uzunhafiza_dates_and_no_invention():
    rows = uzunhafiza_rows(_d(), random.Random(0))
    _ok(rows, "uzunhafiza")
    for r in rows:
        today = re.search(r"Bugün: (\d+ \w+ \d{4})", r["bilgi"]).group(1)
        q, a = r["turns"][0]
        if r["kind"] == "uzunhafiza-yok":
            said = re.search(r"\"([^\"]+)\"", q).group(1)
            assert f'"{said}"' not in r["bilgi"] and "hatırlamıyorum" in a
        if r["kind"] == "uzunhafiza-ne":
            m = re.search(r"(\d+) gün", a)  # 2026-12-28: söyleyiş değişir, geçen gün sayısı hep var
            assert m and int(m.group(1)) > 0
    assert day_date(1) == date(2024, 1, 1) and day_date(61) == date(2024, 3, 1)


def test_takvim_calendar_math():
    rows = takvim_rows(_d(), random.Random(0), n=300)
    _ok(rows, "takvim")
    for r in rows:
        a = r["turns"][0][1]
        if r["kind"] == "takvim-bayramyok":
            assert "Kasaba takvimi" not in r["bilgi"] and "11 gün" in a and not re.search(r"\d+ (Mart|Nisan|Mayıs|Haziran)", a)
        if r["kind"] == "takvim-bayram":
            assert "Kasaba takvimi" in r["bilgi"]
            assert ("ve 3 gün sürüyor" in a) == ("Ramazan" in a.split(" başlıyor")[0])
    assert nth_sunday(2025, 5, 2) == date(2025, 5, 11) and nth_sunday(2024, 6, 3) == date(2024, 6, 16)
    for y in range(2024, 2030):
        r1, k1 = kasaba_bayram(y)
        assert r1.year == y and k1.year == y and (k1 - r1).days == 68
    assert GUN[date(2024, 10, 29).weekday()] == "salı" and len(RESMI) == 7


def test_ses_noise_keeps_labels():
    g = random.Random(0)
    for _ in range(300):
        tr = "Market listeme Zeytinyağı ekler misin?"
        args = {"text": "Zeytinyağı", "tags": ["market"]}
        s = noisy(tr, args, g)
        assert "Zeytinyağı" in s and "market" in s.lower()
    c, s, a = ses_example("ask", "Saat kaç?", {"question": "Saat kaç?"}, random.Random(1))
    assert a["question"] == s
    seen = {noisy("Yarın akşam 7'de müşteri görüşmesi takvime ekle lütfen.", {"title": "müşteri görüşmesi"}, random.Random(i))
            for i in range(50)}
    assert len(seen) > 5 and all("müşteri görüşmesi" in x for x in seen)


def test_wrong_context_answer_reads_the_text():
    """Eski üç sabit cevap refleks olmuştu: yeni cevap sorulan adı ve metnin konusunu söyler"""
    from orion_core.kurgu import NO_ANSWER, wrong_context_rows
    rows = [{"q": f"Ali Kaya{i} ne yaptı?", "a": "x", "bilgi": f"Ali Kaya{i} pazara gitti.", "kind": "sahne-a"} for i in range(30)]
    rows += [{"q": "Zeynep Ak nerede?", "a": "y", "bilgi": "LMN/USDT defteri. Satış: 3×4.", "kind": "borsa-a"},
             {"q": "Kim kazandı?", "a": "z", "bilgi": "200. gün Gamze Yücel onaylıyor (muhatap: Yiğit Zengin).", "kind": "iliski-a"}]
    out = wrong_context_rows(rows, random.Random(0), 1.0)
    assert out
    for r in out:
        asked = next(w for w in re.findall(r"[A-ZÇĞİÖŞÜ][a-zçğıöşü]+ [A-ZÇĞİÖŞÜ][a-zçğıöşü]+\d*", r["q"]))
        assert r["a"] not in NO_ANSWER and asked.split()[0] in r["a"] and asked not in r["bilgi"]


def test_cesitlilik_report():
    from orion_core.cesitlilik import report
    rows = [{"kind": "a-x", "q": "q", "a": f"Toplam {i} TL."} for i in range(10)] + [{"kind": "b-x", "q": "q", "a": f"Cevap {i}"} for i in range(4)]
    rows[-1]["a"] = "Başka bir kalıp burada."
    r = report(rows)
    assert r["a"] == {"n": 10, "kalip": 1, "zincir_kalip": 1, "en_sik_pay": 1.0} and r["b"]["kalip"] == 2 and r["b"]["en_sik_pay"] == 0.75
