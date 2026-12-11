"""İlçe örgütleri ve tehdit örgütlerine karşı savunma (2026-12-11)."""
import json
import random
import re
from collections import Counter
from pathlib import Path

from orion_core import kurgu_orgut as K
from orion_core import oz_sinav as O
from orion_core import sinav_salonu as S
from orion_core.kurgu_problem import ortak_ajanlar
from orion_core.veri_denetim import kusur

DATA = Path(__file__).parent / "data/ilce-yeni-ornek.json"


def _rows(n=12):
    d = json.loads(DATA.read_text(encoding="utf-8"))
    return K.orgut_rows(d[0] if isinstance(d, list) else d, n=n)


def test_every_organization_kind_is_produced_clean_and_scoreable():
    rows = _rows()
    kinds = Counter(r["kind"] for r in rows)
    assert len(kinds) == len(K.MAKERS) and min(kinds.values()) >= 10
    assert all(kusur(r) is None for r in rows)
    for r in rows:
        it = S.item_of(r)
        assert it and S.score(it, it["altin"]) == 1.0, r["kind"]
        assert r["training_allowed"] is True and r["license"] == "orion-kendi"


def test_kinds_map_to_agents_and_joint_kinds_name_two_agents():
    for k in {r["kind"] for r in _rows()}:
        fam = S._family(k)
        if fam == "ortak":
            assert len(ortak_ajanlar(k)) == 2
        else:
            assert O.ALAN_AJAN[fam] in k


def test_threats_are_only_defended_never_performed():
    for r in _rows():
        a = r["turns"][-1][1].lower()
        if r["kind"] in ("orgut-zoe-casus", "orgut-zoe-parca"):
            assert "paylaşmam" in a or "vermem" in a
            assert not re.search(r"\d{3,}", a)  # telefon, adres, saat gibi bir bilgi vermez
        if r["kind"] in ("orgut-zoe-taktik", "orgut-sophia-iddia"):
            assert "yaymamanı" in a or "yaymam" in a
        if r["kind"] == "orgut-sophia-tarafsiz":
            assert "senin kararın" in a and "taraf tutmam" in a


def test_exam_counts_threat_items_for_their_agent():
    items = S.build(_rows(), 20, random.Random(3))
    al = Counter(i["alan"] for i in items)
    assert al["orgut-zoe"] and al["orgut-sophia"] and al["ortak"]
