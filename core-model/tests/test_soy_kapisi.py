"""K06 soy-ağacı sızıntı kapısı: 200 kontrollü sızıntı (aile dışı kardeş, bölünmüş ikiz, olay zinciri üzerinden dolaylı)
hepsi yakalanır; temiz bölünme ve yalnız aynı kural birleşimi sızıntı sayılmaz."""
import random

from orion_core.soy_kapisi import denetle, soy


def _satir(kind, **k):
    return {"kind": kind, **k}


def test_200_kontrollu_sizinti_ve_temiz_bolunme():
    g = random.Random(9)
    yakalanan = 0
    for i in range(200):
        tohum, sira = g.randrange(10**6), g.randrange(5000)
        tur = i % 4
        if tur == 0:   # aynı ilçe kaydından iki ayrı aile: biri eğitimde, kardeşi sınavda
            e = [_satir("oran-pazar", kayit_izi=[tohum, sira, "pazar", 3])]
            s = [_satir("ders-karar", kayit_izi=[tohum, sira, "pazar", 3])]
        elif tur == 1:  # ikizin bir eşi eğitimde, öbürü sınavda
            e = [_satir("deney-gecis", ikiz_id=f"x:{tohum}:{sira}")]
            s = [_satir("deney-gecis", ikiz_id=f"x:{tohum}:{sira}")]
        elif tur == 2:  # parçalanmış: sınav satırı olay A ile, A eğitimde olay B'li satıra, B başka satıra bağlı
            e = [_satir("gun-gidis", olaylar=[f"{tohum}:a"]), _satir("hesap-varis", olaylar=[f"{tohum}:a", f"{tohum}:b"])]
            s = [_satir("teyit-dogru", olaylar=[f"{tohum}:b"])]
        else:           # dolaylı: sınav satırının ikizi eğitimdeki bir olayla aynı satırda
            e = [_satir("deney-sira", olaylar=[f"{tohum}:o"], ikiz_id=f"y:{tohum}")]
            s = [_satir("deney-sira", ikiz_id=f"y:{tohum}")]
        r = denetle(e, s)
        assert r["sizan"] == 1, (tur, r)
        yakalanan += 1
        # temiz: farklı tohum, aynı aile ve aynı kural birleşimi
        e2 = [_satir("deney-gecis", ikiz_id=f"x:{tohum}:{sira}", deney="gecis/gecersiz")]
        s2 = [_satir("deney-gecis", ikiz_id=f"x:{tohum + 1}:{sira}", deney="gecis/gecersiz")]
        r2 = denetle(e2, s2)
        assert r2["sizan"] == 0 and r2["ayni_kural_sizinti_degil"] == 1
    assert yakalanan == 200


def test_soy_anahtarlari():
    assert soy({"kayit_izi": [5, 7, "x", 1], "olaylar": ["5:e"], "ikiz_id": "z"}) == {"kayit:5:7", "olay:5:e", "ikiz:z"}
    assert soy({"kind": "x"}) == set()
