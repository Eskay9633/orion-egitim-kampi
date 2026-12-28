from orion_core import r19,kurgu,verify19
import random

def test_pipeline_plan():
    d={'seed':314,'towns':[{'name':'Örnek'}],'log':[{'type':'hava','day':6,'towns':[{'town':'Örnek','amount':3,'sky':'yağmurlu'}]}]}
    base=kurgu.problem_rows(d)
    rows=list(r19.district(d,base))
    assert rows and rows==list(r19.district(d,base))
    assert not list(r19.district(dict(d,log=[]),base))
    group=rows[:4]
    assert r19.valid_block(group)
    assert not r19.valid_block(group[:-1])
    assert not r19.valid_block([group[0],group[0],*group[2:]])
    assert not kurgu.select(group[:3],1000,random.Random(1))[0]
    assert len(kurgu.select(group,1000,random.Random(1))[0])==4
    for r in group:
        kurgu._dogrula(r)
        verify19.check(r)
        qs=[q for q,a in r['turns']]
        assert verify19.oracle(r['bilgi'],qs[-1:]) is None
