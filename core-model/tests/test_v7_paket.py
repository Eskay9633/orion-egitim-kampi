"""V7 eğitim paketi (sahibin kararı 2026-12-31: Oturum 12 V7 ile; V7 sözlüğü açık depoya, Orion Lisansı).

Paket tek dosyadır (`format: orion-typed-v7`): V6 tabanı + V7 adayı ham baytlarıyla. Eğitim ve sınav yolları metin kodlar;
`encode(str)` kayıtla (`record`) BİREBİR aynı olmalı, metin kayıpsız geri çözülmeli, devam noktası 17.408'den göçle
büyümeli. Aktif 17.408 dosyası değişmez. Açık depoda paket `egitim/`, özel depoda `tools/gelisim/egitim/` altındadır.
"""
import hashlib
import json
import random
from pathlib import Path

import pytest
import torch

from orion_core import cevap_kaybi as ck
from orion_core import dialog_guard
from orion_core.bpe import BPE
from orion_core.v6_codec import ACTIVE as ACTIVE_SHA
from orion_core.v7_codec import TypedV7, is_v7, kimlik

ROOT = Path(__file__).resolve().parents[2]
PAKET = next((p for p in (ROOT / "tools/gelisim/egitim/sohbet-tokenizer-v7.json", ROOT / "egitim/sohbet-tokenizer-v7.json")
              if p.exists()), None)
ACTIVE = ROOT / "shared/core-model/sohbet-tokenizer.json"
if PAKET is None:
    pytest.skip("V7 paketi yok", allow_module_level=True)


@pytest.fixture(scope="module")
def v7():
    return dialog_guard.checked(PAKET)


def _diyaloglar(n=300, seed=3):
    rng = random.Random(seed)
    soz = ["Merhaba", "yarın", "saat 14:30'da", "pazar", "otobüs", "ilçe merkezi", "12,5 lira", "İş:", "kaç", "Orion",
           "Kullanıcı adı", "\"cmd\"", "çeşme", "Ilgaz", "İzmir", "😀", "45 dk", "ağaç", "öğretmen", "şimdi"]
    out = []
    for _ in range(n):
        turns = [[" ".join(rng.choice(soz) for _ in range(rng.randint(1, 9))) + "?",
                  " ".join(rng.choice(soz) for _ in range(rng.randint(1, 14))) + "."] for _ in range(rng.randint(1, 3))]
        if rng.random() < .2:
            turns[-1][1] += '\nİş: {"cmd":"reminder.set","args":{"text":"su"}}'
        head = "Bilgi: " + " ".join(rng.choice(soz) for _ in range(rng.randint(1, 6))) + "\n" if rng.random() < .5 else ""
        out.append(ck.Dialogue(turns, head))
    return out


def test_paket_yukleniyor_kimlik_ve_aktif_degismedi(v7):
    assert is_v7(v7) and v7.vocab_size == 19919
    assert dialog_guard.identity(v7) == kimlik()
    assert hashlib.sha256(ACTIVE.read_bytes()).hexdigest() == ACTIVE_SHA  # telefonun 17.408 dosyası aynı
    act = BPE.load(ACTIVE)
    assert not is_v7(act) and act.vocab_size == 17408
    # devam: V7'nin 17.408 öneki aktif tokenizer'ın kimliğidir (göç), daha büyük ara boy kabul edilmez
    assert dialog_guard.identity(v7, 17408) == dialog_guard.identity(act)
    with pytest.raises(ValueError):
        dialog_guard.identity(v7, 19785)


def test_paket_bozulursa_reddedilir(tmp_path):
    d = json.loads(PAKET.read_text(encoding="utf-8"))
    for bozuk in ({**d, "rules": "baska"}, {**d, "aday": d["aday"] + " "}, {**d, "fazla": 1}):
        p = tmp_path / "t.json"
        p.write_text(json.dumps(bozuk), encoding="utf-8")
        with pytest.raises(ValueError):
            BPE.load(p)


def test_paket_kaydi_ayni_dosyayi_yazar(v7, tmp_path):
    v7.save(tmp_path / "t.json")
    assert (tmp_path / "t.json").read_bytes() == PAKET.read_bytes()


def test_duz_metin_kayitla_birebir_ve_kayipsiz(v7):
    for d in _diyaloglar():
        ids, mask = v7.record(d.turns, d.head)
        assert v7.metin(str(d)) == (ids, mask)
        assert v7.encode(str(d)) == ids == v7.encode(d)
        assert v7.decode(ids) == str(d)
        assert ck.kodla(v7, str(d)) == (ids, mask)


def test_istem_soru_kaydiyla_ayni(v7):
    from orion_core.chat import prompt_for
    for d in _diyaloglar(80):
        q = d.turns[0][0]
        assert v7.encode(d.head + "Kullanıcı: " + q + "\nOrion:") == v7.record([], d.head, question=q)[0]
    p = prompt_for("Yarın hava nasıl?")
    assert v7.decode(v7.encode(p)) == p and v7.encode(p)[-1] == v7.labels["Orion:"][1]


def test_etiketsiz_metin_tamami_kayipta_ve_geri_donuyor(v7):
    t = "Ankara'da\tsıcaklık 12,5 °C. İŞ yok.\n\nKullanıcı adı: x — 😀 \x01 1.234,56 ₺\nÖğle"
    ids, mask = v7.metin(t)
    assert v7.decode(ids) == t and set(mask) == {1}
    ids2, mask2 = v7.metin("Kullanıcı: soru\nOrion: cevap")
    assert mask2[0] == 0 and mask2[-1] == 1


def test_devam_noktasi_17408den_gocle_buyur(v7, tmp_path):
    from orion_core.grow import extend_state, pad_opt_state
    from orion_core.model import GptConfig, TinyGpt
    act = BPE.load(ACTIVE)
    cfg = GptConfig(vocab_size=17408, ctx=32, d_model=16, n_layer=1, n_head=2, d_ff=32)
    torch.manual_seed(0)
    m = TinyGpt(cfg)
    ck_ = {"config": cfg.to_dict(), "model": m.state_dict(), "tokenizer_sha256": dialog_guard.identity(act)}
    dialog_guard.check_checkpoint(ck_, v7, ACTIVE)  # 17.408 devam noktası V7 ile kabul
    new = [tuple(x) for x in v7.merges[17408 - 264:]]
    sd, c2 = extend_state(m.state_dict(), cfg, new_merges=new)
    assert c2.vocab_size == 19919 and torch.equal(sd["tok.weight"][:17408], m.state_dict()["tok.weight"])
    m2 = TinyGpt(c2)
    m2.load_state_dict(sd)
    opt = torch.optim.AdamW(m.parameters())
    m(torch.tensor([[1, 2, 3]])).sum().backward()
    opt.step()
    opt2 = torch.optim.AdamW(m2.parameters())
    opt2.load_state_dict(opt.state_dict())
    pad_opt_state(opt2)
    m2(torch.tensor([[1, 2, 19900]])).sum().backward()
    opt2.step()  # büyütülmüş durumla adım atılabilir
    # yanlış kimlikli devam noktası reddedilir
    with pytest.raises(ValueError):
        dialog_guard.check_checkpoint({**ck_, "tokenizer_sha256": "0" * 64}, v7, ACTIVE)
