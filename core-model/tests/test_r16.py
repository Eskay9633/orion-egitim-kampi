import pytest
from orion_core import kurgu, dialogs, r15


def test_held_gate():
    pairs=list(r15.generate(96871,True,18,set(),set()))
    assert len(pairs)==18
    seen=set()
    for a,b in pairs:
        assert not dialogs.kurgu_izinli(a)
        with pytest.raises(ValueError):
            kurgu._dogrula(a)
        assert a['turns'][-1][0]==b['turns'][-1][0]
        flip=a['turns'][-1][1]!=b['turns'][-1][1]
        assert flip==a['contrast']==b['contrast']
        seen.add((a['mode'],flip))
    assert len(seen)==18


def test_balanced_pairs():
    rows=[r for pair in r15.generate(96743,True,36,set(),set()) for r in pair]
    # select consumes the whole pair on its first occurrence.
    priority=list({r["ikiz_id"]:r for r in kurgu._sirala(rows)}.values())[:18]
    assert len({(r['mode'],r['contrast']) for r in priority})==18


def test_quarantine():
    from orion_core.r11 import contexts
    a=dict(ikiz_id='a',turns=[['ilk','bir'],['son','iki']])
    b=dict(ikiz_id='a',turns=[['ikinci','üç']])
    c=dict(turns=[['ilk','bir'],['son','başka']])
    d=dict(turns=[['farklı','dört']])
    assert kurgu._karantina([a,b,c,d],set())==[d]
    assert kurgu._karantina([a,b,d],{next(contexts(b))[0]})==[d]
    assert kurgu._karantina([a,b,d],set())==[a,b,d]
