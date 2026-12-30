import random
import re

from orion_core.kurgu_asistan import kavanoz_rows, words
from orion_core.kurgu_yasam import acil_rows
from orion_core.kurgu_yazim import uygula


def test_puanlanan_yanit_yazimla_degisemez():
    recs = [{"day": i, "v": {"lang": "en", "n": 4}, "who": {"name": "Deniz"}} for i in range(1, 15)]
    rows = kavanoz_rows(recs, random.Random(7))
    assert rows
    for r, x in zip(rows, uygula(rows, "r9", 1)):
        assert x["turns"][1:] == r["turns"][1:]
        plan = r["bilgi"].split(": ")[-1].rstrip(".").split(", ")
        assert len(plan) == len(r["turns"]) - 1
        for i, item in enumerate(plan):
            w, box = item.rsplit(" (", 1)
            assert f"'{w}' ne demek?" in r["turns"][i][1]
            q, a = r["turns"][i + 1]
            answer = re.sub(r"^(Sanırım |Bence )| mi\?$", "", q).rstrip(".").replace("İ", "i").lower()
            assert (answer in dict(words()["en"])[w]) == a.startswith("Doğru")
            if "Doğru olsaydı" in a:
                b = int(box[:-1]) if box[:-1].isdigit() else 1
                assert ("çıkacaktı" if b == 5 else f"{b+1}. kutuya") in a


def test_kesinti_yalniz_gecmis_ve_ayni_kasaba():
    d = {"towns": [{"name": "Şafak", "center": True, "km": 0}, {"name": "Kocabaş", "km": 10}]}
    def run(days):
        recs = [{"day": day, "town": town, "v": {"what": "elektrik"}} for day, town in days]
        return acil_rows(dict(d, yasam=recs), recs[:1], random.Random(3))[0]["turns"][0][1]
    current = [(8, "Şafak"), (9, "Şafak"), (7, "Kocabaş")]
    assert "daha eski bir bildirim yok" in run(current)
    assert "5 gün önce" in run(current + [(3, "Şafak")])
    assert "5 gün önce" not in run(current + [(4, "Şafak")])
