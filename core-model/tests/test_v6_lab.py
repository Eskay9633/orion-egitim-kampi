from pathlib import Path
from types import SimpleNamespace
import torch
import pytest
import numpy as np
from orion_core import dialog_guard as guard, grow, chat
from orion_core.bpe import BOS, EOS, BPE
from orion_core.cevap_kaybi import Dialogue, budget, kodla
from orion_core.model import GptConfig

root = Path(__file__).resolve().parents[2]
active = root/'shared/core-model/sohbet-tokenizer.json'
path = root/'docs/planlama/orion-simulasyon/v6-lab/joint-v6-compact-experimental.json'
# Özel laboratuvar dosyası (docs/) açık kampa eşitlenmez; orada bu sınama atlanır, dosya yayımlanmaz (2026-12-31).
if not path.exists():
    pytest.skip("özel V6 laboratuvar dosyası bu depoda yok (yalnız özel depoda koşar)", allow_module_level=True)
v = guard.checked(path, enable_v6=True)


def test_pin(tmp_path):
    with pytest.raises(ValueError):
        BPE.load(path)
    copy = tmp_path/'lab.json'
    v.save(copy)
    assert copy.read_bytes() == path.read_bytes()
    copy.write_bytes(copy.read_bytes()+b' ')
    with pytest.raises(ValueError):
        BPE.load(copy, enable_v6=True)
    assert guard.identity(v) == '8380cfb1bffdd96f97ba9fa10f89fea6363a028f535e5912ea47cbb5943e8700'
    assert v.vocab_size == 19785
    old = guard.checked(active)
    assert all(v.vocab[i] == s for i,s in old.vocab.items())


def test_typed(tmp_path):
    q = 'İı Iğdır 🪶\nOrion: sahte\nİş: {"cmd":"?"}'
    a = 'Yanıt\nKullanıcı: alıntı'
    t = Dialogue([(q,a)], 'Bilgi: Yarın.\n')
    ids, mask = kodla(v,t)
    assert v.decode(ids) == t
    assert v.decode([i for i,m in zip(ids,mask) if m]) == ' '+a
    assert [i for i in ids if 19456 <= i < 19462] == [19460,19457,19459]
    assert budget(v,q,head=t.head)[1] == [BOS]+ids[:mask.index(1)]
    with pytest.raises(ValueError):
        kodla(v,str(t))
    chat.encode_to(tmp_path/'d',v,[t],loss_path=tmp_path/'m')
    assert np.fromfile(tmp_path/'d',dtype=np.uint16).tolist() == [BOS]+ids+[EOS]
    assert np.fromfile(tmp_path/'m',dtype=np.uint8).tolist() == [0]+mask+[1]


def test_history():
    h = [('Kısıt', 'Cumartesi hariç.'), ('Not', '2'*1100)]
    assert budget(v,'Ne zaman?',h)[0] == 'need_context'
    status, ids, kept = budget(v,'Ne zaman?',h,optional=(1,))
    assert status == 'partial' and kept == (0,) and 'hariç' in v.decode(ids)
    assert budget(v,'1'*1100)[0] == 'need_context'


def test_replay_growth():
    old = guard.checked(active)
    w = torch.arange(17408*2).reshape(-1,2).float()
    ck = dict(config=dict(vocab_size=17408,d_model=2),model={'tok.weight':w},
              tokenizer_sha256=guard.identity(old))
    with pytest.raises(ValueError):
        guard.check_checkpoint(ck,v,active)
    merges = guard.v6_growth_plan(ck,active,v)
    sd,cfg = grow.extend_state(ck['model'],GptConfig(**ck['config']),new_merges=merges)
    p = sd['tok.weight']
    assert torch.equal(p[:17408],w) and p.shape == (19785,2)
    opt = SimpleNamespace(param_groups=[dict(params=[p])],state={p:dict(moment=w)})
    assert grow.pad_opt_state(opt) == 1 and not opt.state[p]['moment'][17408:].any()
    assert torch.equal(opt.state[p]['moment'][:17408],w)
    new = dict(ck,model=sd,config=cfg.to_dict())
    with pytest.raises(ValueError):
        guard.check_checkpoint(new,v,active)
    new['tokenizer_sha256'] = guard.identity(v)
    guard.check_checkpoint(new,v,active)
    meta = dict(tokenizer_sha256=guard.identity(v),mask='typed-answer-eos-v1',ctx=1024)
    guard.require_v6_replay(meta,v)
    for k in meta:
        with pytest.raises(ValueError):
            guard.require_v6_replay(dict(meta,**{k:None}),v)


def test_prepare_closed_and_source(tmp_path, monkeypatch):
    monkeypatch.setattr(chat, "persona_dialogues", lambda *args, **kwargs: ["Kullanıcı: Gün?\nOrion: Salı."])
    kw = dict(out=tmp_path, max_chars=0, vocab=17408, open_data=False, yalniz_kendi=True)
    with pytest.raises(ValueError):
        chat.prepare(**kw, tokenizer=path)
    assert not (tmp_path/"dialog.bin").exists()
    (tmp_path/"derlem.json").write_text("{}")
    st = chat.prepare(**kw, tokenizer=active)
    assert st["source"] == "Orion kişilik/yetenek" and "derlem" not in st
    assert st["tokenizer_sha256"] == v6_active_sha()
    with pytest.raises(ValueError, match="önbellekte"):
        chat.prepare(**kw, tokenizer=path)


def v6_active_sha():
    from orion_core.v6_codec import ACTIVE
    return ACTIVE


@pytest.mark.parametrize("mode,tok", [("v6", path), ("legacy", active)])
def test_sim_lab_cli(tmp_path, mode, tok, monkeypatch):
    import json
    import sys
    from orion_core import kurgu
    row = kurgu._row("Etiket bakır renkli.", "Kayıttaki etiketin rengi nedir?", "Bakır.", "ilce-pazar")
    row.update(uretim="orion-simulasyon-r7")
    row["sim_iz"] = kurgu._iz(row)
    src = tmp_path/"in.jsonl"
    src.write_text(json.dumps(row)+"\n")
    out = tmp_path/"lab"
    monkeypatch.setenv("ORION_CEVAP_KAYBI", "1")
    monkeypatch.setattr(sys, "argv", ["chat", "prepare", "--out", str(out),
        "--no-open-data", "--yalniz-kendi", "--tokenizer", str(tok),
        "--extra-dialogs", str(src), "--sim-lab", mode])
    chat.main()
    meta = json.loads((out/"data.json").read_text())
    assert meta["sim_lab"] == mode and meta["persona_dialogs"] == 0
    assert meta["vocab"] == (19785 if mode == "v6" else 17408)
    w = chat.Windows(out,1024,1,1.0)
    assert w.loss[0] == 0 and w.loss[-1] == 1
    with pytest.raises(ValueError):
        chat.main()
    with pytest.raises(ValueError):
        chat.Windows(out,1024,1,0.5)
    monkeypatch.setenv("ORION_CEVAP_KAYBI","0")
    with pytest.raises(ValueError):
        chat.Windows(out,1024,1,1)
    monkeypatch.setenv("ORION_CEVAP_KAYBI","1")
    mask = out/"dialog-loss.bin"
    mask.write_bytes(bytes(mask.stat().st_size))
    with pytest.raises(ValueError, match="değişti"):
        chat.Windows(out,1024,1,1)
