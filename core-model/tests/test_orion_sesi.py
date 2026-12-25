"""Tek ses (orion_sesi.py): cevapta uzman etiketi ve adı kalmaz, kasaba parası lira; Bilgi satırı ve veri olan adlar değişmez."""
import random

from orion_core import orion_sesi as O
from orion_core.kurgu_kopru import is_row, takip_row
from orion_core.kurgu_problem import problem_rows


def test_label_and_names_leave_answer_but_not_bilgi():
    r = {"kind": "ortak-x", "bilgi": "Sonuç: Chloe › calc.eval: 2+2 = 4. Bütçe 300 kese.",
         "turns": [["Ne çıktı?", "Mike › Yönetim motoru: 300 kese yeter. Chloe hesapladı, Leo'ya döner."]]}
    O.uygula([r])
    assert r["bilgi"] == "Sonuç: Chloe › calc.eval: 2+2 = 4. Bütçe 300 lira."
    a = r["turns"][0][1]
    assert a == "300 lira yeter. Aracım hesapladı, aracıma döner.", a
    assert not O.adli(a) and "›" not in a


def test_money_suffix_harmony_and_universe_untouched():
    assert O.para("300 keseden 40 keseye, 12 keselik, 5 kesesi") == "300 liradan 40 liraya, 12 liralık, 5 lirası"
    ev = {"kind": "evren-kese", "turns": [["Kesemde ne var?", "Kesende 12 kese altın var."]]}
    assert O.uygula([dict(ev)])[0]["turns"] == ev["turns"]
    oku = {"kind": "ters-ad", "turns": [["Haberleri kim hazırlıyor?", "Haberleri Vera hazırlıyor."]]}
    assert O.uygula([dict(oku)])[0]["turns"] == oku["turns"]


def test_generated_lessons_speak_with_one_voice():
    rows = O.uygula(problem_rows({"seed": 5, "towns": [{"name": "Yenimahalle"}]}, n=2))
    assert len(rows) > 50
    for r in rows:
        if r["kind"].split("-")[0] in O.ATLA:
            continue
        for _, a in r["turns"]:
            assert "›" not in a and not O.adli(a), (r["kind"], a)
            assert "kese" not in a, (r["kind"], a)


def test_bridge_lines_have_no_expert_name():
    r = is_row({"agent": "chloe", "src": "164 ile 72'yi topla, dörde böl", "cmd": "calc.eval",
                "gold": {"args": {"expr": "(164+72)/4"}}})
    assert r and "Chloe" not in r["turns"][0][1] and "motor" not in r["turns"][0][1]
    t = takip_row({"agent": "jack", "cmd": "repo.audit", "reply": "ekip/site denetlendi."}, random.Random(0))
    assert t is None or "Jack" not in t["turns"][0][1]
