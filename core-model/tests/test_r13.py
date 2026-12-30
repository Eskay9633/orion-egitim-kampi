from orion_core import r13 as p
import re


def test_matching(monkeypatch):
    monkeypatch.setattr(p.base.dialogs,'zincir',lambda *args:('',None,1))
    counts=set()
    for i,(_,rows,j,mode,_) in enumerate(p.base.instances({'seed':91632},None,32,True)):
        new=p.contrast(j,rows,mode,i%3)
        if mode=='retry':
            assert rows==new
            continue
        a,b=[r['turns'] for r in new]
        assert a[:5]==b[:5] and a[-1][0]==b[-1][0]
        assert sorted(re.findall(r'\w+',a[5][0]))==sorted(re.findall(r'\w+',b[5][0]))
        for t in (a,b):
            q=t[5][0]
            answer=t[-1][1]
            assert p.resolve(j,t[:6])==answer
            assert p.resolve(j,t[:5])==p.base.STOP
            assert p.resolve(j,[(q.replace('arşivi','tahmini'),'')])==p.base.STOP
            assert p.resolve(j,[(q.replace('Tek imza','İmza yok'),'')])==p.base.STOP
            assert p.resolve(j,t[:6]+[('Bahçede iki ağaç var.','')])==answer
            assert p.resolve(j,t[:6])!=answer+' Çünkü rastgele.'
            counts.add('stop' if answer==p.base.STOP else 'keep' if 'Planı koru.' in answer else 'change')
        assert p.resolve(j,[a[5],b[5]])==p.base.STOP
    assert counts=={'stop','keep','change'}
