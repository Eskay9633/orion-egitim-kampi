"""Veri seti v2: yalnız eğitime girer, sınav kümeleri değişmez; argüman sözcükleri bozulmaz."""
import pytest
import json
import random

from orion_core import datagen, komut_v2
from orion_core.protocol import validate_request


def test_roughen_keeps_arguments():
    rng = random.Random(3)
    for _ in range(300):
        src = "yarın 10'da annemi aramayı hatırlat"
        out = komut_v2.roughen(rng, src, {"text": "annemi aramayı", "at": "d+1@10:00"})
        assert "annemi aramayı" in out


def test_new_patterns_valid_and_grammatical():
    rng = random.Random(1)
    for _ in range(200):
        cmd, src, args = komut_v2.new_pattern(rng)
        validate_request({"v": 1, "id": "t", "cmd": cmd, "args": args})
        assert "Babam'e" not in src and "Mustafa'e" not in src
    assert komut_v2._dat("Babam") == "Babam'a" and komut_v2._gen("Mustafa") == "Mustafa'nın"


def test_train_stream_has_v2():
    ex = datagen.generate(3000, "train", seed=9)
    assert any(json.loads(e["tgt"]).get("args", {}).get("action") == "auto" for e in ex if e["task"] == "t2c")


def test_agent_families_valid_and_fenced():
    """Ajan aileleri (2026-11-28): geçerli komut, düzgün ek, sınav cümlesi birebir veriye girmez."""
    rng = random.Random(7)
    keys = komut_v2._exam_keys()
    assert len(keys) > 300
    cmds = set()
    for _ in range(2000):
        cmd, src, args = komut_v2.agent_pattern(rng)
        validate_request({"v": 1, "id": "t", "cmd": cmd, "args": args})
        assert komut_v2._key(src) not in keys
        assert "Babam'e" not in src and "Arkadaşım'ın" not in src and "'tan" not in src
        cmds.add(cmd)
    assert {"msg.reply", "agent.hire", "self.status", "skill.learn", "seo.audit", "work.check", "calc.eval"} <= cmds
    assert komut_v2._kin_dat("Dayım") == "dayıma" and komut_v2._kin_gen("Annem") == "annemin" and komut_v2._q("groq") == "mu"


def test_plan_examples_fit_and_are_valid():
    """Cümle → plan (2026-11-28): her aile üretilir, adımlar geçerli, bağlam 192 jetonu aşmaz, eval cümlesi veriye girmez."""
    from pathlib import Path
    from orion_core import bpe, plan_data
    tok_path = Path(__file__).resolve().parents[2] / "shared" / "core-model" / "tokenizer.json"
    if not tok_path.exists():  # açık eğitim deposunda uygulamanın sözlüğü yok
        pytest.skip("shared/core-model/tokenizer.json yok")
    tok = bpe.BPE.load(tok_path)
    evals = {json.loads(x)["src"] for x in (Path(__file__).resolve().parents[2] / "shared" / "core-model" / "plan-eval.jsonl")
             .read_text(encoding="utf-8").splitlines() if x.strip()}
    rng = random.Random(2)
    kinds = set()
    for _ in range(1500):
        e = plan_data.plan_example(rng)
        plan = json.loads(e["tgt"])["plan"]
        assert len(tok.encode(e["src"])) + len(tok.encode(e["tgt"])) + 4 < 192
        assert e["src"] not in evals
        for st in plan:
            kinds.add(st.get("use", {}).get("kind") or (("cond:" + st["cond"]["kind"]) if "cond" in st else "") or
                      ("ref" if "{onceki}" in json.dumps(st["args"], ensure_ascii=False) else "plain"))
    assert {"alert", "calc", "ref", "plain", "cond:above", "cond:down", "cond:has", "cond:none"} <= kinds
    # Eğitim akışında plan payı ~%6 × t2c
    ex = datagen.generate(4000, "train", seed=3)
    share = sum(1 for e in ex if e["task"] == "t2c" and "plan" in json.loads(e["tgt"])) / len(ex)
    assert 0.02 < share < 0.08, share


def test_copy_marks_plan_step_args():
    from pathlib import Path
    from orion_core import bpe, copy
    tok_path = Path(__file__).resolve().parents[2] / "shared" / "core-model" / "tokenizer.json"
    if not tok_path.exists():  # açık eğitim deposunda uygulamanın sözlüğü yok
        pytest.skip("shared/core-model/tokenizer.json yok")
    tok = bpe.BPE.load(tok_path)
    src = "yarın 9'da diş fırçası almayı hatırlat ve not al: süt bitti"
    tgt = '{"plan":[{"args":{"at":"d+1@09:00","text":"diş fırçası almayı"},"cmd":"reminder.set"},{"args":{"text":"süt bitti"},"cmd":"note.write"}]}'
    out = copy.mark_target(tok, tok.encode(src), tgt)
    assert "diş fırçası almayı" not in out and "süt bitti" not in out
