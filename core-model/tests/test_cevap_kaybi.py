"""Yalnız cevaba kayıp (2026-12-30): belirteçleme değişmez, Bilgi ve kullanıcı sözü kayba girmez."""
import numpy as np
import torch

from orion_core import cevap_kaybi as ck
from orion_core.bpe import BPE, BOS, EOS
from orion_core.chat import Windows, encode_to

METIN = ("Bilgi: Karabulak otobüsü 06.20'de kalkar.\nKullanıcı: İlk otobüs kaçta?\nOrion: 06.20'de.\n"
         "Kullanıcı: Teşekkürler.\nOrion: Rica ederim.")


def _bpe():
    return BPE.train([METIN, "Kullanıcı: merhaba\nOrion: merhaba, buyrun."] * 20, vocab_size=400)


def test_parcala_cevap_sinirlari():
    p = ck.parcala(METIN)
    cevap = "".join(t for t, c in p if c)
    assert cevap == " 06.20'de. Rica ederim."
    assert "Bilgi" not in cevap and "Kullanıcı" not in cevap
    assert "".join(t for t, _ in p) == METIN


def test_duz_metin_tamamen_kayipta():
    assert ck.parcala("Sıradan bir paragraf.") == [("Sıradan bir paragraf.", True)]


def test_kodla_belirteclemeyi_degistirmez():
    bpe = _bpe()
    for t in (METIN, "Kullanıcı: x\nOrion: y", "Orion: yalnız cevap", "Kullanıcı: soru  \nOrion:  çift boşluk"):
        ids, m = ck.kodla(bpe, t)
        assert ids == bpe.encode(t)
        assert len(m) == len(ids)


def test_bilgi_ve_soru_maskeli_cevap_acik():
    bpe = _bpe()
    ids, m = ck.kodla(bpe, METIN)
    acik = bpe.decode([i for i, k in zip(ids, m) if k])
    kapali = bpe.decode([i for i, k in zip(ids, m) if not k])
    assert "Rica ederim" in acik and "06.20'de." in acik
    assert "Karabulak" in kapali and "İlk otobüs" in kapali and "Karabulak" not in acik


def test_pencere_yalniz_cevaba_kayip(tmp_path, monkeypatch):
    monkeypatch.setenv("ORION_CEVAP_KAYBI", "1")
    bpe = _bpe()
    say = {}
    n = encode_to(tmp_path / "dialog.bin", bpe, [METIN] * 30, loss_path=tmp_path / "dialog-loss.bin", say=say)
    assert say.get("cevapli") == 30
    encode_to(tmp_path / "train.bin", bpe, ["Sıradan metin satırı."] * 200)
    loss = np.fromfile(tmp_path / "dialog-loss.bin", dtype=np.uint8)
    dia = np.fromfile(tmp_path / "dialog.bin", dtype=np.uint16)
    assert len(loss) == len(dia) == n
    assert loss[dia == BOS].sum() == 0 and loss[dia == EOS].all()  # metin cevapla biter → EOS kayıpta
    w = Windows(tmp_path, 32, 1, 1.0)
    _, y, _ = w.batch_mask(16)
    hedef = y[y != -100]
    assert 0 < len(hedef) < y.numel()
    metin = bpe.decode([int(i) for i in hedef if i >= 3])
    assert "Karabulak" not in metin and "İlk otobüs" not in metin


def test_kapali_eski_usul(tmp_path, monkeypatch):
    monkeypatch.setenv("ORION_CEVAP_KAYBI", "0")
    bpe = _bpe()
    encode_to(tmp_path / "dialog.bin", bpe, [METIN] * 30, loss_path=tmp_path / "dialog-loss.bin")
    encode_to(tmp_path / "train.bin", bpe, ["Sıradan metin satırı."] * 200)
    w = Windows(tmp_path, 32, 1, 1.0)
    assert w.loss is None
    _, y, _ = w.batch_mask(4)
    assert (y != -100).all()
