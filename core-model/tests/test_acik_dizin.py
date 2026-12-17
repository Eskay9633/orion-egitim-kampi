"""2026-12-17 Orion Açık Dizini: parçalı statik dizin kurucusu; kökler telefonla aynı (ortak vektörler)."""
import gzip
import json
from pathlib import Path

from orion_core.acik_dizin import TITLE_SHARDS, build, shard_of, snippet, title_key, tokens

VEC = json.loads((Path(__file__).parents[2] / "shared/web/acik-dizin-vektorleri.json").read_text(encoding="utf-8"))


def test_shared_vectors():
    for v in VEC["metinler"]:
        assert tokens(v["metin"]) == v["kokler"], v
    for v in VEC.get("basliklar", []):
        assert title_key(v["metin"]) == v["anahtar"], v
    for p in VEC["parcalar"]:
        assert shard_of(p["kok"], p["shards"]) == p["parca"], p


def _recs():
    body = " Bu madde ansiklopedik bir açıklamadır ve yeterince uzun olsun diye birkaç cümle daha içerir." * 3
    yield {"title": "Kara delik", "text": "Kara delik, kütleçekimi ışığın bile kaçamayacağı kadar güçlü olan bölgedir." + body}
    yield {"title": "Galatasaray", "text": "Galatasaray, İstanbul merkezli bir spor kulübüdür, 1905'te kuruldu." + body}
    yield {"title": "Delik (anlam ayrımı)", "text": "Delik şunları ifade edebilir." + body}
    yield {"title": "Kısa", "text": "çok kısa"}
    for i in range(30):
        yield {"title": f"Madde {i}", "text": f"Sıradan konu {i} hakkında yazı." + body}


def test_build_and_lookup(tmp_path):
    meta = build(_recs(), tmp_path, shards=8, per_doc_shard=10, k=5)
    assert meta["docs"] == 32 and meta["shards"] == 8
    assert sorted(p.name for p in tmp_path.glob("d-*.json.gz")) == ["d-0000.json.gz", "d-0001.json.gz", "d-0002.json.gz",
                                                                     "d-0003.json.gz"]
    docs = []
    for i in range(4):
        docs += json.loads(gzip.open(tmp_path / f"d-{i:04d}.json.gz", "rt", encoding="utf-8").read())
    assert docs[0][0] == "Kara delik" and all("anlam ayrımı" not in d[0] for d in docs)
    stem = tokens("delik")[0]
    shard = json.loads(gzip.open(tmp_path / f"t-{shard_of(stem, 8):03d}.json.gz", "rt", encoding="utf-8").read())
    assert shard[stem][0][0] == 0  # kara delik ilk sırada
    common = tokens("sıradan")[0]
    sh = json.loads(gzip.open(tmp_path / f"t-{shard_of(common, 8):03d}.json.gz", "rt", encoding="utf-8").read())
    assert len(sh[common]) == 5  # kök başına en çok k belge
    assert all(p[1] >= 1 for p in sh[common])


def test_snippet_cuts_at_sentence():
    s = snippet("Birinci cümle burada biter. " * 20, 100)
    assert s.endswith(".") and len(s) <= 100


def test_title_shards(tmp_path):
    build(_recs(), tmp_path, shards=8, per_doc_shard=10, k=5)
    key = title_key("Kara delik")
    t = json.loads(gzip.open(tmp_path / f"b-{shard_of(key, TITLE_SHARDS):02d}.json.gz", "rt", encoding="utf-8").read())
    assert t[key] == 0


def test_redirects_from_sql_dump(tmp_path):
    from orion_core.acik_dizin import redirect_pairs
    page = ["-- yorum\n",
            "INSERT INTO `page` VALUES (1,0,'Kara_delik',0,0,0.5,'20231101','20231101',1,100,'wikitext',NULL),"
            "(2,0,'Kara_delikler',1,0,0.5,'20231101','20231101',2,30,'wikitext',NULL),"
            "(3,4,'Vikipedi:Yardım',1,0,0.5,'x','x',3,3,'wikitext',NULL),"
            "(4,0,'O\\'Neill',1,0,0.5,'x','x',4,3,'wikitext',NULL);\n"]
    red = ["INSERT INTO `redirect` VALUES (2,0,'Kara_delik','',''),(3,4,'Yardım','',''),(4,0,'Kara_delik','','');\n"]
    pairs = list(redirect_pairs(page, red))
    assert pairs == [("Kara delikler", "Kara delik"), ("O'Neill", "Kara delik")]
    # eski biçim: page_restrictions sütunu
    old = ["INSERT INTO `page` VALUES (2,0,'Kara_delikler','',1,0,0.5,'x','x',2,30,'wikitext',NULL);\n"]
    assert list(redirect_pairs(old, red[:1])) == [("Kara delikler", "Kara delik")]
    meta = build(_recs(), tmp_path, shards=8, per_doc_shard=10, k=5,
                 redirects=[("Kara delikler", "Kara delik"), ("Yok", "Olmayan madde"), ("Galatasaray", "Kara delik")])
    assert meta["redirects"] == 1  # olmayan hedef ve var olan başlık atlanır
    key = title_key("Kara delikler")
    t = json.loads(gzip.open(tmp_path / f"b-{shard_of(key, TITLE_SHARDS):02d}.json.gz", "rt", encoding="utf-8").read())
    assert t[key] == 0


def test_redirects_from_row_per_line_dump():
    # MariaDB 10.11 dökümü: "INSERT INTO `page` VALUES" ayrı satır, her kayıt kendi satırında
    page = ["INSERT INTO `page` VALUES\n",
            "(1,0,'Amerika_Birleşik_Devletleri',0,0,0.5,'x','x',1,100,'wikitext',NULL),\n",
            "(2,0,'ABD',1,0,0.5,'x','x',2,30,'wikitext',NULL);\n"]
    red = ["INSERT INTO `redirect` VALUES\n", "(2,0,'Amerika_Birleşik_Devletleri','','');\n"]
    from orion_core.acik_dizin import redirect_pairs
    assert list(redirect_pairs(page, red)) == [("ABD", "Amerika Birleşik Devletleri")]
