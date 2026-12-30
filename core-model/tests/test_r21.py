from orion_core import kurgu_deney_bag as bag
import random,re

def test_school_causal():
    s = dict(yagis={1:8,2:10,3:11,4:15,5:16,6:3},bayram=2)
    def days(rule):
        return bag.sim_okul(dict(t=rule,e=('jenerator',{}),s=('belediye',{})),s)['acik']
    snow=('kar',{'R':10})
    assert days(snow)==[1,2]
    assert days(('kar',{'R':15}))==[1,2,3,4]
    s['yagis'][6]=40
    assert days(snow)==[1,2]
    s['yagis'][1]=12
    assert days(snow)==[2]
    assert days(('bayram',{}))==[1,4,5]
    s['bayram']=4
    assert days(('bayram',{}))==[1,2,3]

def test_calendar_pair():
    o=bag.Ortam({'seed':21000,'towns':[{'name':'Göl'}]},False,random.Random(123))
    for change in (True,False):
        a,b=next(p for _ in range(120) if (p:=bag.threshold_pair(o,change)))
        assert a['turns'][0][0]==b['turns'][0][0]
        assert (a['yol'][0][0]!=b['yol'][0][0])==change
        for r in (a,b):
            q,answer=r['turns'][0]
            limit=int(re.search(r"Yağış (\d+) mm'yi",r['bilgi'])[1])
            days=[int(i) for i,v in re.findall(r'(\d+)\. gün (\d+) mm',q) if 1<=int(i)<=5 and int(v)<=limit]
            assert days==list(map(int,re.findall(r'\d+',answer.split('Sonuç:')[-1])))

def test_distinct_first():
    from orion_core.kurgu import _sirala
    a=dict(kind='test',q='Hangisi?',a='A')
    b=dict(a,bilgi='İlgisiz')
    c=dict(a,a='B')
    assert {r['a'] for r in _sirala([a,b,c],True)[:2]}=={'A','B'}

def test_leap_day():
    from orion_core.kurgu_oku import _span, MONTHS
    feb = MONTHS[1]
    assert _span((27,feb,None),(29,feb,None),2)
    assert _span((27,feb,None),(29,feb,None),3) is None
    assert _span((27,feb,2025),(29,feb,2025),2) is None
    assert _span((29,feb,2025),(1,MONTHS[2],2025),1) is None

def test_calendar_versions():
    import json,hashlib
    assert len(bag.zincir3_sinavi())==93
    live=bag.zincir3_sinavi(surum=4)
    assert len(live)==103
    assert hashlib.sha256(json.dumps(live,sort_keys=True).encode()).hexdigest()=='3499c38f6c26c9e3e539d19d60e0926f19dcb03919c3583c87e34f01b4142f93'

def test_keep_both_calendar_outcomes():
    from orion_core.kurgu import _sirala
    pairs=[dict(kind='deney-zincir3',ikiz_id=str(i),calendar21=effect,q='Açık mı?',a='Açık.') for i,effect in enumerate(('contrast','contrast','control')) for _ in range(2)]
    first=_sirala(pairs)[:4]
    assert {r['calendar21'] for r in first}=={'control','contrast'}
    assert len({r['ikiz_id'] for r in first})==2

def test_interval_endpoints():
    from orion_core.r20 import explain
    assert 'Üst sınır bile karşılanıyor' in explain(8,5,8,'kg',False,0)
    assert 'Alt sınır karşılanıyor ama' in explain(5,5,8,'kg',False,3)
    assert 'En az gereken miktar bile' in explain(4,5,8,'kg',True,3)
    assert 'İade edilen pay' in explain(4,5,8,'kg',True,3,True)
