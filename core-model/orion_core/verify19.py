"""Only context and user turns enter the independent calculation."""
import re
def oracle(ctx,questions):
 if len(questions)!=4 or not all(questions[:3]):return None
 a,limit=map(int,re.findall(r'\d+',ctx)[:2])
 rule=ctx.split('imza: ')[1].split('.')[0]
 count=int(re.search(r'\d+',questions[1])[0])
 divide=any(x in ctx for x in ['sığıyor','kişiye gidiyor','çuval dolduruyor','dosya işleniyor'])
 need=len(range(0,count,a)) if divide else sum([a]*count)
 amt=int(re.search(r'\d+',questions[2])[0])
 s=set(questions[2].split('İmza: ')[1].split('.')[0].split(' ve '))&{'kurul','müdür'}
 if 'aksi halde' in rule:
  rule=re.findall(r'kurul|müdür',rule)[int(amt>4)]
 authorized={'ikisi de':len(s)==2,'herhangi biri':bool(s)}.get(rule,rule in s)
 new=limit
 if authorized:new+=amt*(-1 if 'kesinti' in questions[2] else 1)
 return need,limit,new,authorized
def check(row):
 qs,ans=zip(*row['turns']);ctx=row['bilgi']
 n,old,new,ok=oracle(ctx,qs)
 for i,v in [(1,old),(3,new)]:
  assert list(map(int,re.findall(r'\d+',ans[i])))[-2:]==[n,v]
  assert ans[i].endswith('Yeterli.' if n<=v else 'Yetersiz.')
 assert ('sağlandı.' in ans[2])==ok and int(re.findall(r'\d+',ans[2])[-1])==new
 assert oracle(ctx,qs[-1:]) is None
 for i in (1,2):
  masked=list(qs);masked[i]='';assert oracle(ctx,masked) is None
 assert oracle(ctx.split(', ',1)[-1],qs)==oracle(ctx,qs)
 return n<=new,ok
