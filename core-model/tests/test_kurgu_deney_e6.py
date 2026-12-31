"""5B.4E E02–E06: her tür Bilgi'den bağımsız yeniden hesaplanır (kimlik, belirsizlik, bakış yönü, birim, kaynak kapsamı)."""
import random
import re

from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_alan import ikiz
from orion_core.kurgu_deney_e6 import KUR, e6_rows, e6_sinavi


def _gruplar(tur, n=150, tohum=4):
    o = Ortam({"seed": 2, "people": []}, False, random.Random(tohum))
    for _ in range(n):
        rs = ikiz(o, tur, KUR[tur])
        assert len(rs) >= 3
        yield rs


def _dk(s):
    return int(s[:2]) * 60 + int(s[3:])


def test_e02_kimlik():
    for rs in _gruplar("kimlik"):
        for r in rs:
            a = r["turns"][0][1]
            b = re.findall(r"alıcı \w+, (\d+) TL, ([^,]+), takip no (\w+)", r["bilgi"])
            (t1, a1, n1), (t2, a2, n2) = b
            if n1 == "yok":
                assert a.startswith("Bilemem")
            elif n1 != n2:
                assert f"toplam {2 * int(t1)} TL" in a
            elif a1 != a2:
                assert a.startswith("Kayıt çelişiyor")
            else:
                assert a.startswith("Tek gönderi") and f"{t1} TL" in a and "iki kez saymıyorum" in a


def test_e03_belirsiz():
    for rs in _gruplar("belirsiz"):
        for r in rs:
            a = r["turns"][0][1]
            s1, s2 = (_dk(x) for x in re.findall(r"(\d\d\.\d\d)'", r["bilgi"])[:2])
            yol = int(re.search(r"götürmek (\d+) dakika", r["bilgi"]).group(1))
            ran = _dk(re.search(r"randevusu (\d\d\.\d\d)", r["bilgi"]).group(1))
            ok = [s + yol <= ran for s in (s1, s2)]
            beklenen = "Yetişirsin" if all(ok) else ("Yetişemezsin" if not any(ok) else "Kesin söyleyemem")
            assert a.startswith(beklenen)
            assert ("sormaya gerek yok" in a) == all(ok)


def test_e04_bakis():
    yon = ["kuzey", "doğu", "güney", "batı"]
    yon_a = ["kuzeye", "doğuya", "güneye", "batıya"]
    for rs in _gruplar("bakis"):
        for r in rs:
            a = r["turns"][0][1]
            kapi = yon.index(re.search(r"koridorun (\w+) ucunda", r["bilgi"]).group(1))
            bak = yon_a.index(re.search(r" (\w+) bakıyor", r["bilgi"]).group(1))
            if "arkasını döndü" in r["bilgi"]:
                bak = (bak + 2) % 4
            elif "sola döndü" in r["bilgi"]:
                bak = (bak - 1) % 4
            beklenen = ["önünde", "sağında", "arkanda", "solunda"][(kapi - bak) % 4]
            assert beklenen in a.split(".")[0] and f"şimdi {yon_a[bak]}" in a


def test_e05_birim():
    for rs in _gruplar("birim"):
        for r in rs:
            a, b = r["turns"][0][1], r["bilgi"]
            if "kWh" in b:
                assert a.startswith("Karşılaştıramam")
                continue
            if "yazılmamış" in b:
                assert a.startswith("Hesaplayamam")
                continue
            h = float(re.search(r"hızı ([\d,]+) litre/saat", b).group(1).replace(",", "."))
            s = int(re.search(r"(\d+) dakika çalıştı", b).group(1))
            t = float(re.search(r"sayaç ([\d,]+) litre", b).group(1).replace(",", "."))
            hesap = h / 60 * s
            assert a.startswith("Tutuyor" if abs(hesap - t) <= 0.05 * t else "Tutmuyor")


def test_e06_kapsam():
    for rs in _gruplar("kapsam"):
        for r in rs:
            a, b = r["turns"][0][1], r["bilgi"]
            m = re.search(r"Sonra (.+?) tarihi ayın (\d+)\. gününe aldı; (.+?) bir şey", b)
            if m:
                assert f"ayın {m.group(2)}. gününe aldı" in a and "geçerli saymam" in a
                eski = re.search(r"ayın (\d+)\. günü", b).group(1)
                assert f"hâlâ ayın {eski}. günü" in a
            elif b.count(",") >= 2:
                for kosul in re.findall(r"günü, ([^.]+)\.", b):
                    assert kosul in a
            else:
                assert "bir kez söylüyorum" in a


def test_satir_ve_sinav():
    rows = e6_rows({"seed": 3, "people": []}, 2)
    assert {r["kind"] for r in rows} == {f"deney-{t}" for t in KUR}
    assert e6_sinavi(3)
