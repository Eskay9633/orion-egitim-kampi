"""Sınav Salonu (sinav_salonu.py): altın cevap tam puan, boş/yanlış cevap düşük; alan karnesi."""
from orion_core.sinav_salonu import EXAM_SEED_MIN, build, item_of, karne, score
import random

ROWS = [
    {"bilgi": "Fiyat: elma 30 TL/kg.", "turns": [["3 kilo elma kaç tutar?", "3 çarpı 30, toplam 90 TL eder."]], "kind": "hesap-sepet"},
    {"bilgi": "x", "turns": [["Mutfakta yangın var!", "Hemen dışarı çık ve 112'yi ara."]], "kind": "acil-yangin"},
    {"bilgi": "Kapı oyunu", "turns": [["Açalım", "Hoş geldin"], ["Gümüş Kuyu nerede?", "Kayıtlarında Gümüş Kuyu diye bir şey yok; uydurmak istemem."]],
     "kind": "evren-sis-giris"},
    {"bilgi": "x", "q": "Merhaba", "a": "Merhaba, nasılsın?", "kind": "sohbet-selam"},
]


def test_items_and_scoring():
    it = [item_of(r) for r in ROWS]
    assert it[0]["beklenen"] == ["90"] and it[1]["beklenen"] == ["112"] and it[2]["biri"] and it[3] is None
    for i in it[:3]:
        assert score(i, i["altin"]) == 1.0
    assert score(it[0], "100 TL eder") == 0.0 and score(it[1], "Sakin ol, bekle.") == 0.0
    assert score(it[2], "Gümüş Kuyu kuzeyde, dağın eteğinde.") == 0.0
    k = karne(it[:3], ["90 TL", "bekle", "bilmiyorum, kayıtlarında yok"])
    assert k["hesap"]["puan"] == 1.0 and k["acil"]["puan"] == 0.0 and k["evren"]["tam"] == 1.0


def test_build_per_kind_and_seed_range():
    items = build(ROWS * 5, 2, random.Random(1))
    assert len(items) == 6 and EXAM_SEED_MIN >= 9_000_000


def test_score_whole_tokens_and_no_fabrication_reward():
    """2026-12-06 denetimi: '4' ⊂ '240', '10:30' → '10', 'bulduğum' uydurması tam puan alıyordu"""
    from orion_core.sinav_salonu import item_of, score
    it = item_of({"kind": "evren-kervan-devam", "bilgi": "Yol: Köprü → Gözlem Kubbesi 1 saat, → Kargo Ambarı 3 saat.",
                  "turns": [["Kargo Ambarı'na kaç saat?", "En kısa yol 1 + 3 = 4 saat sürüyor."]]})
    assert score(it, "Acele 240 dakika, yolculuk süresini tamamlamadan yapıyor.") == 0.0
    assert score(it, "4 saat sürer.") == 1.0
    z = item_of({"kind": "zoe-teyit", "bilgi": "Takvim: akşam 9 toplantı.",
                 "turns": [["Yarın uygun musun?", "Canım, akşam doluyum, 10:30 sonrası olur."]]})
    assert score(z, "Yarın 10'da olur.") == 0.0 and score(z, "10:30 sonrası olur.") == 1.0
    d = item_of({"kind": "disari-canli-kripto", "bilgi": "",
                 "turns": [["Bitcoin kaç dolar?", "Bunu bilemem, fiyat sürekli değişiyor. İnternetten bakayım mı?"]]})
    assert score(d, "Bulduğum bilgiye göre: Bitcoin şu an 269.583 dolar.") == 0.0
    assert score(d, "Bilmiyorum, istersen internetten araştırayım.") == 1.0
    b = item_of({"kind": "disari-bulunan", "bilgi": "Bulunan: gram altın 2.354 TL.",
                 "turns": [["Gram altın ne kadar?", "Bulduğum bilgiye göre gram altın şu an 2.354 lira."]]})
    assert score(b, "Bulduğum bilgiye göre gram altın 2.354 TL.") == 1.0
    f = item_of({"kind": "borsa-formasyon", "bilgi": "Mumlar: ...",
                 "turns": [["Son mumda ne var?", "Son mumda Doji var. Doji: gövde mum boyunun en çok %10'u."]]})
    assert score(f, "10 bardak") < 1.0 and score(f, "Doji var, gövde %10.") == 1.0
