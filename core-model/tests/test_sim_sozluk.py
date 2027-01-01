"""Yalnız simülasyondan sözlük (sahibin kararı 2027-01-01): sözlük de bize ait olmalı."""
import gzip
import hashlib
import json
from pathlib import Path

import pytest

from orion_core import bpe as bpe_mod, chat, sim_sozluk
from tests.test_sadece_sim import _sim, _sha

root = Path(__file__).resolve().parents[2]
# özel depoda tools/gelisim altında, açık depoda kökte
GEL = root / "tools/gelisim" if (root / "tools/gelisim").exists() else root


def test_yalniz_egitim_konusmalari(tmp_path, monkeypatch):
    src = _sim(tmp_path, n=400)
    goren = []
    gercek_train = bpe_mod.BPE.train.__func__

    def izle(cls, texts, **k):
        texts = list(texts)
        goren.extend(texts)
        return gercek_train(cls, texts, **k)
    monkeypatch.setattr(bpe_mod.BPE, "train", classmethod(izle))
    b, kimlik = sim_sozluk.ogren(src, _sha(src), boy=400)
    eg, dg, _ = sim_sozluk.egitim_metinleri(src, _sha(src))
    assert kimlik["egitim_konusma"] == 398 and kimlik["dogrulama_konusma"] == 2
    assert set(goren) == set(eg) and not (set(dg) & set(goren))
    # chat.prepare --sadece-sim ile aynı doğrulama ayrımı
    out = tmp_path / "d"
    st = chat.prepare(out=out, max_chars=0, vocab=17408, tokenizer=root / "shared/core-model/sohbet-tokenizer.json",
                      open_data=False, yalniz_kendi=True, extra_dialogs=[str(src)], sadece_sim=True, girdi_sha256=[_sha(src)])
    assert st["sadece_sim"]["dogrulama_konusma"] == 2
    assert b.pattern == bpe_mod.PRETOKENIZE and b.vocab_size <= 400
    x = "Pazarda elma 7 lira. ĞğİıŞş 😀"
    assert b.decode(b.encode(x)) == x


def test_kaynak_ve_ozet(tmp_path):
    src = _sim(tmp_path, n=20)
    with pytest.raises(ValueError, match="sha256"):
        sim_sozluk.ogren(src, "0" * 64)
    p = tmp_path / "karisik.jsonl.gz"
    with gzip.open(p, "wt", encoding="utf-8") as f:
        f.write(json.dumps({"turns": [["Merhaba", "Selam."]], "source": "oasst2", "license": "apache-2.0",
                            "training_allowed": True}) + "\n")
    with pytest.raises(ValueError):
        sim_sozluk.ogren(p, _sha(p))


def test_yayinlanan_sozluk():
    girdi = (GEL / "kaggle/temiz-girdi.txt").read_text(encoding="utf-8").splitlines()
    sha, yol = girdi[1].split()[:2]
    p = GEL / yol
    assert hashlib.sha256(p.read_bytes()).hexdigest() == sha
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["format"] == "orion-bpe" and d["pretokenize"] == bpe_mod.PRETOKENIZE
    b = bpe_mod.BPE.load(p)
    assert type(b) is bpe_mod.BPE and b.vocab_size == 19919
    kimlik = json.loads(p.with_suffix(".kimlik.json").read_text(encoding="utf-8"))
    assert kimlik["paket_sha256"] == girdi[0].split()[0] and kimlik["sozluk_sha256"] == sha
