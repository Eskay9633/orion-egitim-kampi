"""Ajan gelişim verisi (2026-11-29): uzmanlık okuma, devretme, yöntem; ilke/ret cümlesi yok, yükleyiciden geçer."""
import gzip
import json
import random
import re

from orion_core import ajan_veri, chat, team


def _fake(arts):
    out = {}
    for a in arts:
        t = a.rsplit("/", 1)[-1].replace("_", " ")
        out[a] = f"{t}, alanında önemli bir kavramdır ve uzmanlar tarafından sıkça kullanılır. İkinci cümle burada."
    out[ajan_veri.WIKI + "Bitcoin"] = None  # inmeyen madde atlanır
    return out


def test_three_families_and_loader(tmp_path):
    def _no_fetch(arts):  # 2026-12-26: uzmanlık ailesi Vikipedi'den geliyordu, kaldırıldı; ağa istek gitmemeli
        raise AssertionError("Vikipedi'ye istek gitti")
    rows, st = ajan_veri.build_rows(random.Random(1), fetch=_no_fetch)
    assert st["ajan-uzmanlik"] == 0 and st["ajan-devretme"] > 50 and st["ajan-yontem"] > 30, st
    assert not any(r["source"].startswith("ajan:uzmanlik:") for r in rows)
    assert not any(re.search(r"vikipedi|wikipedia", r["a"] + r["q"] + r.get("bilgi", ""), re.I) for r in rows)
    names = {a["name"] for a in team.agents()} | {"ben bakıyorum"}
    ho = [r for r in rows if r["source"].startswith("ajan:devretme:")]
    assert all(any(n in r["a"] for n in names) and '"' in r["a"] for r in ho)  # ajan adı + çalıştıran cümle
    for r in rows:  # ilke verisine dokunulmaz: ret/yasak cümlesi yok
        assert not re.search(r"\byasa\s+d[ıi]ş|yapamam|reddet|izinsiz", r["a"], re.I), r
    f = tmp_path / "a.jsonl.gz"
    with gzip.open(f, "wt", encoding="utf-8") as g:
        for r in rows:
            g.write(json.dumps(r, ensure_ascii=False) + "\n")
    texts, s = chat.extra_dialogues(str(f), tmp_path / "c")
    assert len(texts) >= len(rows) * 0.9, s
