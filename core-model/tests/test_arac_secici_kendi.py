"""2027-01-01 sahibin kararı: araç seçici yalnız kendi simülasyon verimizden, sıfırdan; sınav cümleleri eğitime girmez."""
import json
import struct

import pytest

from orion_core import arac_secici as a
from orion_core import kurgu_isler as ki
from orion_core.arac_secici import SHARED


def test_telefondaki_arac_secici_dis_veri_tasimaz():
    f = SHARED / "core-model" / "arac-secici.bin"
    if not f.exists():
        pytest.skip("açık depoda araç seçici dosyası yok")
    d = f.read_bytes()
    n = struct.unpack("<I", d[4:8])[0]
    kaynak = json.loads(d[8:8 + n])["kaynak"]
    assert kaynak and all(k["license"] == "orion-kendi" for k in kaynak)
    assert not any("massive" in json.dumps(k).lower() for k in kaynak)


def test_sinav_cumleleri_egitime_girmez():
    sinav = ki.sinav_cumleleri()
    rows = a.ornekler(3, 20, None)
    assert rows and not [q for q, _, _ in rows if ki._norm(q) in sinav]
    # işlem sınavının cümleleri sınav kümesinde
    src = [json.loads(x)["src"] for x in (SHARED / "core-model" / "islem-sinavi.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    assert all(ki._norm(x) in sinav for x in src if len(ki._norm(x)) >= 6)


def test_karsit_dersler_var():
    """Sınavda şaşan üç türün karşıt dersleri: vazgeçme (iş yok), not derdi (iş yok), konusuz hatırlatıcı (soru)"""
    laflar = [x[0] for x in ki.DEGIL_E["iptal"] + ki.DEGIL_E["dert"]]
    assert any("vazgeç" in x for x in laflar) and any("not tutmayı" in x for x in laflar)
    assert sum(1 for q, soru in ki.EKSIK_E if "Neyi, ne zaman" in soru) >= 3
    assert len(ki.EKSIK_E) == len(a.EKSIK)
