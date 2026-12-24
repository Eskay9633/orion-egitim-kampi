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
    rows, st = ajan_veri.build_rows(random.Random(1), fetch=_fake)
    assert st["ajan-uzmanlik"] > 100 and st["ajan-devretme"] > 50 and st["ajan-yontem"] > 30, st
    ex = [r for r in rows if r["source"].startswith("ajan:uzmanlik:")]
    assert any("bilgi" in r for r in ex) and any("Kaynak: Vikipedi" in r["a"] for r in ex)
    assert not any("Bitcoin nedir" in r["q"] for r in ex)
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
