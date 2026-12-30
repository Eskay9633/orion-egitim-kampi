from copy import deepcopy
import pytest
from orion_core import r12 as p
from orion_core.sinav_salonu import score


def test_journal(monkeypatch):
    monkeypatch.setattr(p.dialogs, 'zincir', lambda *args: ('',None,1))
    cases=list(p.instances({'seed':91232},None,10,True))
    assert len(cases)==10
    for _,pair,j,mode,_ in cases:
        assert p.oracle(j,[])==p.STOP
        for row in pair:
            ts=row['turns']
            assert p.valid(j,ts)
            for i in range(7):
                bad=deepcopy(ts)
                bad[i][1]+=' Tam tersi.'
                assert not p.valid(j,bad)
            bad=deepcopy(ts)
            bad[4][1]=p.kurgu_arastir.is_satiri('özel kasa')
            assert not p.valid(j,bad)
            assert not p.valid(j,ts[1:])
        src=p.TOPIC[j['trigger']][0]
        assert p.oracle(j,[(f'{src} son kaydı: {x} sürüm imzalı.', '') for x in ('ilk','ikinci')])==p.STOP
        broken=deepcopy(j['before'])
        broken[2]['kayit'][0]['kasa']+=1
        with pytest.raises(ValueError):
            p.check_book(broken)


@pytest.mark.parametrize('v',[2,3])
def test_versions(v):
    items=p.bag.zincir3_sinavi(surum=v)
    assert items
    assert all(score(i,i['altin'])==1 for i in items)
