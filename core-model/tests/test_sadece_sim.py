"""Yalnız simülasyon hattı (sahibin kuralı 2026-12-31: "eğitim verisi yalnızca kendi simülasyonumuzdan gelmeli").
Dış kaynak, eski karışık hazır veri ve önbellek prepare'e sızamaz; eğitim öğretmensiz ve yalnız diyalogdur."""
import gzip
import hashlib
import json
from pathlib import Path

import pytest

from orion_core import chat, kurgu

root = Path(__file__).resolve().parents[2]
TOK = root / "shared/core-model/sohbet-tokenizer.json"


def _sim(tmp_path, n=40, name="kurgu.jsonl.gz"):
    p = tmp_path / name
    with gzip.open(p, "wt", encoding="utf-8") as f:
        for i in range(n):
            r = kurgu._row(f"Pazarda elma {i + 3} lira.", "Elma kaç lira?", f"{i + 3} lira.", "ilce-pazar")
            r.update(uretim="orion-simulasyon-r7")
            r["sim_iz"] = kurgu._iz(r)
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return p


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _kw(out, src, **k):
    d = dict(out=out, max_chars=0, vocab=17408, tokenizer=TOK, open_data=False, yalniz_kendi=True,
             extra_dialogs=[str(src)], sadece_sim=True)
    d.update(k)
    return d


@pytest.fixture(autouse=True)
def _dis_yok(monkeypatch):
    def yasak(*a, **k):
        pytest.fail("dış kaynağa erişim")
    monkeypatch.setattr(chat, "wikipedia_texts", yasak)
    monkeypatch.setattr(chat, "open_dialogues", yasak)
    monkeypatch.setattr(chat, "persona_dialogues", yasak)
    monkeypatch.setenv("ORION_CEVAP_KAYBI", "1")


def test_temiz_hat(tmp_path):
    src = _sim(tmp_path)
    out = tmp_path / "d"
    st = chat.prepare(**_kw(out, src, girdi_sha256=[_sha(src)]))
    assert st["persona_dialogs"] == 0 and st["open_dialogs"] == {} and "derlem" not in st and "mkqa" not in st
    assert st["source"] == "Orion simülasyonu (kurgu-kasaba)"
    assert st["sadece_sim"]["girdi"] == {src.name: _sha(src)}
    assert st["sadece_sim"]["egitim_konusma"] + st["sadece_sim"]["dogrulama_konusma"] == 40
    assert set(st["ceviri"]["kaynaklar"]) == {"kurgu-kasaba"}
    assert (out / "train.bin").stat().st_size == 0 and (out / "val.bin").stat().st_size > 0
    assert not (out / "lm-hazir.json").exists() and not (out / "hf").exists() and not (out / "hf-dialog").exists()
    with pytest.raises(ValueError, match="dialog_frac"):
        chat.Windows(out, 1024, 1, 0.75)
    w = chat.Windows(out, 1024, 1, 1.0)
    assert w.train is None
    with pytest.raises(ValueError, match="öğretmen"):
        chat.train(out, tmp_path / "r", 1, 1, 1, 1e-3, 1.0, teacher=tmp_path)
    with pytest.raises(ValueError, match="öğretmen"):
        chat.train(out, tmp_path / "r", 1, 1, 1, 1e-3, 1.0, init_grown_from=tmp_path)
    with pytest.raises(ValueError, match="dialog_frac"):
        chat.train(out, tmp_path / "r", 1, 1, 1, 1e-3, 0.75)


@pytest.mark.parametrize("kalinti", ["raw.txt", "lm-hazir.json", "train.bin", "tokenizer.json", "hf-dialog/x",
                                     "extra/extra-dialogs.jsonl.gz"])
def test_onbellek_reddedilir(tmp_path, kalinti):
    src = _sim(tmp_path)
    out = tmp_path / "d"
    (out / kalinti).parent.mkdir(parents=True, exist_ok=True)
    (out / kalinti).write_text("eski karışık veri")
    with pytest.raises(ValueError):
        chat.prepare(**_kw(out, src))


@pytest.mark.parametrize("ek", [dict(open_data=True), dict(mkqa_src="auto"), dict(corpus=["https://x/derlem"]),
                                dict(yalniz_kendi=False), dict(texts=["dış metin"]), dict(tokenizer=None),
                                dict(extra_dialogs=["https://github.com/x/kurgu.jsonl.gz"]), dict(extra_dialogs=[]),
                                dict(girdi_sha256=["0" * 64])])
def test_dis_yol_reddedilir(tmp_path, ek):
    src = _sim(tmp_path)
    with pytest.raises(ValueError):
        chat.prepare(**_kw(tmp_path / "d", src, **ek))


def test_simulasyon_olmayan_ek_reddedilir(tmp_path):
    src = tmp_path / "ceviri.jsonl"
    src.write_text(json.dumps({"source": "oasst2", "license": "apache-2.0", "training_allowed": True,
                               "q": "Merhaba?", "a": "Merhaba, nasılsın?"}) + "\n")
    with pytest.raises(ValueError, match="simülasyon"):
        chat.prepare(**_kw(tmp_path / "d", src))
    karisik = _sim(tmp_path, 5, "k.jsonl.gz")
    with gzip.open(karisik, "at", encoding="utf-8") as f:
        f.write(src.read_text())
    with pytest.raises(ValueError):
        chat.prepare(**_kw(tmp_path / "d2", karisik))


def test_v7_ile(tmp_path):
    v7 = next((p for p in (root / "egitim/sohbet-tokenizer-v7.json",
                           root / "tools/gelisim/egitim/sohbet-tokenizer-v7.json") if p.exists()), None)
    if v7 is None:
        pytest.skip("V7 paketi bu depoda yok")
    src = _sim(tmp_path)
    st = chat.prepare(**_kw(tmp_path / "d", src, tokenizer=v7, vocab=19919))
    assert st["vocab"] == 19919 and st["tokenizer_sha256"] == _sha(v7)
