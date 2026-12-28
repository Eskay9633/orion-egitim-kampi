import random
from orion_core import kurgu_problem as p,kurgu,r19
from orion_core.verify19 import check,oracle
def test_calendar():
 row=p._eksik(random.Random(45),'emma','Şafak',True)
 assert 'tablet' not in str(row)
 import re
 a,b=map(int,(re.search(r'\d+',s)[0] for s in [row['bilgi'],row['turns'][1][0]]))
 assert f'{b} ÷ {a} = {len(range(0,b,a))}' in row['turns'][1][1]
def test_evidence():
 seen=set()
 for i in range(100):
  row=p._eksik(random.Random(i),'luna','Şafak',True)
  row['sim_iz']=kurgu._iz(row)
  pair=r19.make(row,19,i)
  if not pair:continue
  a,b=pair
  assert a['turns'][-1][0]==b['turns'][-1][0]
  seen.add(check(a)[0]!=check(b)[0])
  assert oracle(a['bilgi'],[a['turns'][-1][0]]) is None
 assert seen=={True,False}
