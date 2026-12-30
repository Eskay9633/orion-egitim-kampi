from collections import Counter
import pytest
from orion_core import r17,kurgu


def test_group_limit(monkeypatch):
    monkeypatch.setattr(kurgu,'AYNI_CEVAP_SINIR',2)
    msg='Bu hafta okul beş gün açık.'
    group=[dict(turns=[['Soru',msg]])]*2
    counts=Counter({msg:1})
    assert not r17.reserve(counts,group) and counts[msg]==1
    counts.clear()
    assert r17.reserve(counts,group) and counts[msg]==2


def test_whole_group():
    key='deney-zincir3 | 1 | Hangi gün?'
    a=dict(kind='deney-zincir3',kural=['normal'],turns=[['Hangi gün?','a']],ikiz_id='g',sim_iz='a')
    b=dict(a,turns=[['Başka?','b']],kural=['kar'],sim_iz='b')
    assert r17.slots([a,b],{key})==[[0,1]]
    with pytest.raises(ValueError):r17.slots([dict(a,kural=['kar']),b],{key})
