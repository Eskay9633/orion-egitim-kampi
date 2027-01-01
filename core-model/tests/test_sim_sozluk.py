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


# --- orta ayar (sahibin onayı 2027-01-01): orion-bpe sürüm 2, ifade katmanı ---
IFADE = GEL / "egitim/sohbet-sozluk-sim-ifade-v1.json"


def test_ifade_vektorleri_ve_bicim():
    from orion_core import dialog_guard
    b = dialog_guard.checked(IFADE)  # dosya = to_json (gizli alan yok)
    assert b.vocab_size == 19919 and len(b.ifade) == 3000 and len(b.merges) == 16655
    # taban yalnız simülasyondan öğrenilmiş sim-v1'in öneki (V7'den parça yok)
    assert b.merges == bpe_mod.BPE.load(GEL / "egitim/sohbet-sozluk-sim-v1.json").merges[:16655]
    kimlik = json.loads(IFADE.with_suffix(".kimlik.json").read_text(encoding="utf-8"))
    assert kimlik["sozluk_sha256"] == _sha(IFADE) and kimlik["ifade"]["birlestirme"] == 3000
    n = 0
    for satir in (root / "shared/core-model/ifade-sozluk-vektorleri.jsonl").read_text(encoding="utf-8").splitlines():
        o = json.loads(satir)
        ids = b.encode(o["metin"])
        assert ids == o["ids"] and b.decode(ids) == o["metin"] and len(ids) + 2 <= 1024
        n += 1
    assert n == 191
    # hiçbir ifade parçası ikiden çok kelime değil; rakam/satır sonu birleşmez
    import regex
    for i in range(FIRST := 264 + len(b.merges), b.vocab_size):
        parca = b.vocab[i]
        assert len(regex.findall(rb"\S+", parca)) <= 2 and b"\n" not in parca and not regex.search(rb"[0-9]", parca)
    d = json.loads(IFADE.read_text(encoding="utf-8"))
    d["version"] = 1
    with pytest.raises(ValueError):
        bpe_mod.BPE.load(_yaz(d))
    d["version"] = 2; d["ifade"]["harf"] = " ?\\w+"
    with pytest.raises(ValueError):
        bpe_mod.BPE.load(_yaz(d))
    with pytest.raises(ValueError):
        dialog_guard.identity(b, 17408)


def _yaz(d, _n=[0]):
    import tempfile
    p = Path(tempfile.mkdtemp()) / "t.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    return p


def test_ifade_hat_uctan_uca(tmp_path, monkeypatch):
    """prepare (yalnız sim) → eğitim → devam → dışa aktarma, ifade sözlüğüyle."""
    from orion_core import cogexam
    full = cogexam.load_items()
    monkeypatch.setattr(cogexam, "load_items", lambda path=None: full[::40])
    monkeypatch.setenv("ORION_CEVAP_KAYBI", "1")
    src = _sim(tmp_path, n=200)
    data = tmp_path / "d"
    st = chat.prepare(out=data, max_chars=0, vocab=19919, tokenizer=IFADE, open_data=False, yalniz_kendi=True,
                      extra_dialogs=[str(src)], sadece_sim=True, girdi_sha256=[_sha(src)])
    assert st["vocab"] == 19919 and st["tokenizer_sha256"] == _sha(IFADE)
    assert (data / "tokenizer.json").read_bytes() == IFADE.read_bytes()
    run = tmp_path / "r"
    tiny = dict(ctx=64, d_model=32, n_layer=1, n_head=2, d_ff=64)
    assert chat.train(data, run, steps=6, budget_min=5, batch=4, lr=3e-3, dialog_frac=1.0, config=tiny)["done"]
    assert chat.train(data, run, steps=8, budget_min=5, batch=4, lr=3e-3, dialog_frac=1.0, config=tiny)["step"] == 8
    m = chat.export_chat(run, data, tmp_path / "exp")
    assert m["kind"] == "chat" and (tmp_path / "exp" / "tokenizer.json").read_bytes() == IFADE.read_bytes()
    par = json.loads((tmp_path / "exp" / "parity.json").read_text(encoding="utf-8"))
    b = bpe_mod.BPE.load(IFADE)
    assert all(c["prompt_ids"][1:] == b.encode(c["prompt"]) for c in par["cases"])
