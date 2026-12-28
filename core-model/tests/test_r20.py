import random
from orion_core import kurgu,r20
def test_eksik():
 d={'seed':2000,'towns':[{'name':'Örnek'}]}
 rows=kurgu.problem_rows(d)
 pairs=list(r20.generate(d,rows))
 assert pairs and pairs==list(r20.generate(d,rows))
 assert not kurgu.select(pairs[:1],1000,random.Random(1))[0]
 assert len(kurgu.select(pairs[:2],1000,random.Random(1))[0])==2
 assert all(not r['training_allowed'] for r in r20.generate(d,rows,True))
 for a,b in zip(pairs[::2],pairs[1::2]):
  assert a['ikiz_id']==b['ikiz_id'] and a['turns'][2][0]==b['turns'][2][0]
  kurgu._dogrula(a);kurgu._dogrula(b)
