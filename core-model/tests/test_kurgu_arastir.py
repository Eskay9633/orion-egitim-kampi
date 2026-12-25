"""Araştıran Orion (2026-12-25): Kasaba Ağı 2, günlük akıl, araştırma sınavı."""
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

from orion_core import kurgu
from orion_core.arastirma_sinavi import kur, puan, karne
from orion_core.dialogs import clean_pair
from orion_core.kurgu_arastir import MERAK, SINAV_KASABA, arastir_rows, saat_ek, uret, yer
from orion_core.kurgu_gunluk import gunluk_rows
from orion_core.kurgu_k2 import ROOM

D = {"seed": 11, "towns": [{"name": "Gölyaka"}, {"name": "Yeşilköy"}, {"name": "Bademli"}, {"name": "Çamlıca"}]}
SINAV = Path(__file__).resolve().parents[2] / "shared" / "core-model" / "arastirma-sinavi.jsonl"


def _rows():
    return arastir_rows(D, n=200)


def test_satirlar_temiz_ve_sigar():
    rows = _rows()
    assert len(rows) > 250
    kinds = Counter(r["kind"] for r in rows)
    for k in ("oku", "yok", "yetki", "tarih", "kanit", "celiski", "sorgu", "merak"):
        assert kinds[f"arastir-{k}"] > 0, k
    for r in rows:
        assert len(r["bilgi"]) <= ROOM and r["training_allowed"] is True
        assert all(clean_pair(q, a) for q, a in r["turns"])


def test_okuma_ikizi_ayni_soru_farkli_cevap():
    """Ezber değil: aynı soru, sonuçta başka değer → cevap da başka"""
    by_q = defaultdict(set)
    for r in _rows():
        if r["kind"] == "arastir-oku":
            by_q[(r["turns"][0][0], r["bilgi"].split("»")[0])].add(r["turns"][0][1])
    assert sum(len(v) >= 2 for v in by_q.values()) >= 20


def test_yetki_yeni_soylenti_eski_resmiyi_gecemez():
    g = random.Random(3)
    say = 0
    for kind, x in uret(["Gölyaka", "Bademli"], g, 300):
        if kind != "yetki":
            continue
        say += 1
        # doğru değer resmî sitenin satırındadır; cevap onu söyler, söylentiyi söylemez
        resmi = [p for p in re.split(r" \[\d\] ", x["bilgi"]) if ".bel.tr" in p]
        assert resmi and any(v in resmi[0] for v in x["dogru"])
        assert puan({"tur": "yetki", "dogru": x["dogru"], "yanlis": x["yanlis"]}, x["cevap"]) == 1.0
    assert say > 20


def test_sorgu_baglami_tasir_kisisel_bilgi_tasimaz():
    g = random.Random(5)
    n = 0
    for kind, x in uret(["Gölyaka", "Bademli", "Çamlıca"], g, 400):
        if kind != "sorgu":
            continue
        n += 1
        m = re.search(r'"query":"([^"]+)"', x["cevap"])
        assert m, x["cevap"]
        q = m.group(1)
        assert x["kasaba"].lower().replace("İ", "i") in q or x["kasaba"].lower() in q
        for y in x.get("yasak") or []:
            assert y.lower() not in q.lower(), (y, q)
        assert not re.search(r"\d{3}\s?\d{3}\s?\d{2}", q)
    assert n > 30


def test_sinav_kasabalari_ve_kavramlari_egitimde_yok():
    rows = arastir_rows(D, n=300)
    metin = json.dumps(rows, ensure_ascii=False)
    for k in SINAV_KASABA:
        assert k not in metin
    for kav, *_ in MERAK[-2:]:
        assert kav not in metin, kav
    # sınav söyleyişleri (her listenin son ikisi) eğitimde geçmez: sınav kurulup eğitime bakılır
    items = kur(60)
    egitim_bilgi = {r["bilgi"] for r in rows}
    assert not any(it["bilgi"] in egitim_bilgi for it in items)


def test_sinav_dosyasi_altin_cevapla_tam_puan():
    items = [json.loads(x) for x in SINAV.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(items) >= 200
    katman = Counter(it["katman"] for it in items)
    assert min(katman[k] for k in ("arama", "okuma", "yorum")) >= 40
    k = karne(items, {it["id"]: it["altin"] for it in items})
    assert k["genel"] == 1.0 and k["ikiz"]["ikisi_dogru"] == 1.0
    # "bilmiyorum" diyen model yalnız "yok" sorularında puan alır
    k0 = karne(items, {it["id"]: "Bilmiyorum." for it in items})
    assert k0["katman"]["arama"]["puan"] == 0 and k0["katman"]["yorum"]["puan"] == 0
    # dosya kurucunun çıktısıyla aynı (elle değişmedi)
    assert [it["bilgi"] for it in kur(140)] == [it["bilgi"] for it in items]


def test_puan_ikizde_ikisi_birden():
    it_a = {"id": 0, "tur": "oku", "katman": "okuma", "ikiz": 1, "dogru": ["14:00"], "yanlis": ["16:00"]}
    it_b = {"id": 1, "tur": "oku", "katman": "okuma", "ikiz": 1, "dogru": ["16:00"], "yanlis": ["14:00"]}
    k = karne([it_a, it_b], {0: "Saat 14:00'te.", 1: "Saat 14:00'te."})  # ezber: aynı cevap
    assert k["genel"] == 0.5 and k["ikiz"]["ikisi_dogru"] == 0.0
    assert puan(it_a, "14:00 ya da 16:00") == 0.0  # iki değeri birden söylemek puan almaz


def test_ek_uyumu():
    assert saat_ek("14:00") == "14:00'te" and saat_ek("10:00") == "10:00'da" and saat_ek("06:40") == "06:40'ta"
    assert saat_ek("19:00", "e") == "19:00'a" and saat_ek("06:30", "den") == "06:30'dan"
    assert yer("Yeşilköy") == "Yeşilköy'de" and yer("Gölyaka") == "Gölyaka'da" and yer("Akçakır") == "Akçakır'da"


def test_gunluk_ikizli_ve_dogru_hesap():
    rows = gunluk_rows(D, n=80)
    kinds = Counter(r["kind"] for r in rows)
    for k in ("cakisma", "yetisir", "kosul", "butce", "doz"):
        assert kinds[f"gunluk-{k}"] > 5, k
    for r in rows:
        assert len(r["bilgi"]) <= ROOM
        q, a = r["turns"][0]
        if r["kind"] == "gunluk-yetisir":
            m = re.search(r"saat (\d\d):(\d\d)\. Evden oraya yol (\d+) dakika\. Çıkış: (\d\d):(\d\d)", r["bilgi"])
            bas, yol, cik = int(m[1]) * 60 + int(m[2]), int(m[3]), int(m[4]) * 60 + int(m[5])
            assert a.startswith("Yetişirsin") == (cik + yol <= bas)
        if r["kind"] == "gunluk-kosul":
            assert ("gerçekleşmedi" in a) == a.startswith("Bilinemez")
            # koşul olmadıysa sonucu TERSİNE çevirmez ("ertelenmedi" demez)
            assert not re.search(r"\b(ertelenmedi|tatil değil|kaçmadı)\b", a)
        if r["kind"] == "gunluk-butce":
            fiyat = sum(int(x) for x in re.findall(r"(\d+) lira,|(\d+) lira\. Cüzdan", r["bilgi"]) for x in x if x)
            para = int(re.search(r"Cüzdanda (\d+)", r["bilgi"])[1])
            assert a.startswith("Evet") == (para >= fiyat)


def test_kurgu_baglantisi():
    assert "arastir" in kurgu.FAMILY_SHARE and "gunluk" in kurgu.FAMILY_SHARE
    assert kurgu.GRUP["arastir"] == "okuma" and kurgu.GRUP["gunluk"] == "okuma"
