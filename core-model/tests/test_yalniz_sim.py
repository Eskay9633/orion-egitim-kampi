"""Komut beyni yalnız kendi simülasyonumuzdan, sıfırdan (sahibin kararı 2027-01-01)."""
import subprocess
import sys

import pytest

from orion_core import importer, manifest


def _train(*args):
    return subprocess.run([sys.executable, "-m", "orion_core.train", "--yalniz-sim", *args],
                          capture_output=True, text=True, timeout=120)


@pytest.mark.parametrize("extra", [["--ext-data", "x.jsonl"], ["--tokenizer", "t.json"]])
def test_dis_girdi_reddedilir(tmp_path, extra):
    r = _train("--out", str(tmp_path / "o"), "--steps", "1", *extra)
    assert r.returncode != 0


def test_eski_agirlikla_baslamaz(tmp_path):
    (tmp_path / "ckpt.pt").write_bytes(b"x")
    r = _train("--out", str(tmp_path), "--steps", "1")
    assert r.returncode != 0 and "sıfırdan" in (r.stdout + r.stderr)


def test_manifest_yalniz_sim_isareti():
    src = open(manifest.__file__, encoding="utf-8").read()
    assert '"yalniz_sim"' in src and "seed_rows" in src and "ext_rows" in src


def test_ice_aktarici_komut_kendi_almaz():
    src = open(importer.__file__, encoding="utf-8").read()
    assert src.count('startswith("komut-kendi-")') >= 2
