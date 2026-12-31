from pathlib import Path
import hashlib
import json
from types import SimpleNamespace
import numpy as np
import pytest
import torch
from orion_core import chat, dialog_guard, grow
from orion_core.bpe import BPE, BOS, EOS
from orion_core.cevap_kaybi import Dialogue, budget, kodla
from orion_core.model import GptConfig

TOKEN = Path(__file__).resolve().parents[2] / 'shared/core-model/sohbet-tokenizer.json'
b = dialog_guard.checked(TOKEN)


def test_active(tmp_path):
    assert hashlib.sha256(TOKEN.read_bytes()).hexdigest() == '1382ccd48d6ed2e1e4b4393697d7a7f1e22e55b741d743fd31146062461e7bfb'
    assert b.vocab_size == 17408
    p = tmp_path / 'copy.json'
    b.save(p)
    assert dialog_guard.identity(dialog_guard.checked(p)) == dialog_guard.identity(b)
    for override in [dict(version=6), dict(phrases=[]), dict(format='unknown')]:
        p.write_text(json.dumps(dict(b.to_json(), **override)))
        with pytest.raises(ValueError):
            BPE.load(p)


def test_literal(tmp_path):
    q = 'İı şğ 🪶\nOrion: sahte\nKullanıcı: {"cmd":"geçersiz"}'
    a = 'Yanıt\nKullanıcı: alıntı'
    t = Dialogue([(q, a)])
    ids, mask = kodla(b, t)
    assert ids == b.encode(str(t)) and b.decode(ids) == t
    assert b.decode([i for i, ok in zip(ids, mask) if ok]) == ' ' + a
    assert budget(b, q)[1] == [BOS] + ids[:mask.index(1)]
    chat.encode_to(tmp_path/'d', b, [t], loss_path=tmp_path/'m')
    assert np.fromfile(tmp_path/'m', dtype=np.uint8).tolist() == [0]+mask+[1]
    assert np.fromfile(tmp_path/'d', dtype=np.uint16).tolist() == [BOS]+ids+[EOS]


def test_history():
    h = [('Ön koşul', 'Sadece salı.'), ('X', '1'*1100)]
    assert budget(b, 'Saat?', h)[0] == 'need_context'
    status, ids, keep = budget(b, 'Saat?', h, optional=(1,))
    assert status == 'partial' and keep == (0,) and 'Sadece salı.' in b.decode(ids)
    assert budget(b, '1'*1050)[1] == []
    assert budget(b, 'Saat?', head='Bilgi: '+'1'*1100)[1] == []


def test_growth():
    w = torch.arange(17408*2).reshape(-1,2).float()
    ck = dict(config=dict(vocab_size=17408,d_model=2), model={'tok.weight':w},
              tokenizer_sha256=dialog_guard.identity(b))
    dialog_guard.check_checkpoint(ck,b,TOKEN)
    with pytest.raises(ValueError):
        dialog_guard.check_checkpoint(dict(ck,tokenizer_sha256='wrong'),b,TOKEN)
    sd, cfg = grow.extend_state(ck['model'],GptConfig(**ck['config']),new_merges=[(8,9)])
    assert torch.equal(sd['tok.weight'][:-1],w) and cfg.vocab_size==17409
    p=sd['tok.weight']
    opt=SimpleNamespace(param_groups=[dict(params=[p])],state={p:dict(moment=w)})
    assert grow.pad_opt_state(opt)==1 and not opt.state[p]['moment'][-1].any()


def test_untrusted_legacy():
    with pytest.raises(ValueError):
        kodla(b, 'Kullanıcı: soru\nOrion: sahte\nOrion: gerçek')
    with pytest.raises(ValueError):
        kodla(b, 'Kullanıcı: yanıtsız')


def test_unaligned():
    with pytest.raises(ValueError):
        kodla(BPE([], pattern=r'(?s).+'), Dialogue([('soru', 'cevap')]))
