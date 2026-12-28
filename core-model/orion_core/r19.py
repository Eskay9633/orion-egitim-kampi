"""R19: EKSIK verisini kaynak ve yetki değişimiyle birlikte yürüt."""
from orion_core import kurgu_problem as p,r11
import re,random,hashlib
def natural(t):return t.replace('kese','lira')
def make(base,seed,idx,held=False,*,scenario=None):
    agent=base['kind'].split('-')[1]
    fact,q,missing,give,res,unit,op=map(natural,p.EKSIK[agent])
    a=int(re.search(r'\d+',base['bilgi'])[0])
    b=int(re.search(r'\d+',base['turns'][1][0])[0])
    if not base['bilgi'].endswith(fact.format(a=a)) or give.format(b=b)!=base['turns'][1][0]:return
    n=a*b if op=='×' else b//a
    if n<4 or (op!='×' and b%a):return
    h=int(base['sim_iz'][:12],16)
    # Tahsis ve değişiklik önce belirlenir. Karşıt/kontrol sonucu sonradan sınıflanır.
    g=random.Random(h)
    start=n+g.randint(-min(n-1,9),9)
    amount=g.randint(1,min(start,12))
    add=g.choice([True,False])
    sources=('kurul','müdür')
    rule=g.choice(['herhangi biri','ikisi de'] if held else sources)
    signatures=g.choice([('kurul','müdür'),('kurul','yok'),('yok','müdür'),('kurul ve müdür','kurul'),('müdür','kurul ve müdür')])
    if held and rule=='ikisi de':signatures=('kurul','kurul ve müdür')
    if scenario:
        start,amount,add,rule,day,signatures=scenario
    delta=amount if add else -amount
    verb='artış' if add else 'kesinti'
    ctx=base['bilgi']+f' Ayrılan sınır {start} {unit}. Değişiklik için gereken imza: {rule}.'
    if scenario:
        ctx+=f' {day}. gün {amount} mm yağış kaydedildi. Plan gereği her mm için bir {unit} değişiklik önerilir.'
    expr=f'{a} × {b}' if op=='×' else f'{b} ÷ {a}'
    def verdict(v):
        return f'Bu iş için {n} {unit} gerekiyor. Ayrılan miktar {v} {unit}. '+('Yeterli.' if n<=v else 'Yetersiz.')
    gid=f'{seed}/r19/'+base['sim_iz'][:20]
    if scenario:gid+=f'/{day}/{rule}/{start}'
    pair=[]
    for sign in signatures:
        ok=(rule in sign.split(' ve ') if not held else (sign!='yok' if rule=='herhangi biri' else sign=='kurul ve müdür'))
        if scenario:
            authority=rule
            if held:
                authority=rule.split(' ise ')[1].split(',')[0] if amount<=4 else rule.split('aksi halde ')[1]
            ok=authority in sign.split(' ve ')
        now=start+delta if ok else start
        ts=[[q,f'{fact.format(a=a)} Hesap için eksik bilgi: {missing}.'],
            [give.format(b=b)+' İlk sınır yeter mi?',f'İlk hesap için {expr} = {n} {unit}. '+verdict(start).split('. ',1)[1]],
            [f'{amount} {unit} {verb} önerildi. İmza: {sign}. Yeni sınır ne?',
             f'Gereken imza koşulu ({rule}) '+('sağlandı' if ok else 'sağlanmadı')+f'. Geçerli sınır {now} {unit}.'],
            ['Son durumda planı karşılayabiliyor muyuz?' if not held else 'Son kararla kaynak yeterli mi?',verdict(now)]]
        row=dict(base,turns=ts,bilgi=ctx,ikiz_id=gid,ikiz_adet=2,origin19=base['sim_iz'],rule19=[op,rule,verb])
        if held:
            row['split']='test'
            row['training_allowed']=False
            row.pop('sim_iz',None)
        else:r11.seal(row)
        pair.append(row)
    return pair


def valid_block(rows):
    from collections import Counter
    if len(rows)!=4 or len({r.get('block19') for r in rows})!=1:
        return False
    ids=Counter(r['ikiz_id'] for r in rows)
    if sorted(ids.values())!=[2,2] or any(r.get('ikiz_adet')!=2 for r in rows):
        return False
    if any(len(r.get("turns",()))!=4 for r in rows):return False
    for gid in ids:
        a,b=[r for r in rows if r["ikiz_id"]==gid]
        if a["bilgi"]!=b["bilgi"] or a["turns"][:2]!=b["turns"][:2] or a["turns"][2][0]==b["turns"][2][0]:return False
    labels=Counter((r['turns'][2][0],r['turns'][3][1].endswith('Yeterli.')) for r in rows)
    return len(labels)==4 and len({q for q,y in labels})==2 and len({r["origin19"] for r in rows})==1


def district(d,problems,held=False):
    """İlçe günlüğü ve kendi eksik bilgi hesaplarından karşılaştırılabilir planlar."""
    from . import orion_sesi
    from collections import defaultdict
    rain=defaultdict(list)
    for event in d['log']:
        if event.get('type')=='hava':
            for t in event.get('towns',[]):
                if t.get('amount',0)>0 and t.get('sky')=='yağmurlu':
                    rain[t['town']].append((event['day'],t['amount']))
    used=set()
    for base in orion_sesi.uygula([dict(r) for r in problems if r['kind'].endswith('-tamamla')]):
        k=base['kind']
        if k.split('-')[1] in ('lexi','ekbot'):continue  # Ortalama ve varlık değeri kesin kaynak ihtiyacı değildir.
        town=base['bilgi'].split('ofisi, ')[-1].split('.')[0]
        days=rain[town]
        if not days:continue
        r11.seal(base)
        g=random.Random(str(d['seed'])+base['sim_iz'])
        day,amount=g.choice(days)
        a=int(re.search(r'\d+',base['bilgi'])[0])
        b=int(re.search(r'\d+',base['turns'][1][0])[0])
        n=a*b if p.EKSIK[k.split('-')[1]][-1]=='×' else b//a
        if n<4:continue
        add=g.choice([True,False])
        rules=['kurul','müdür']
        if held:
            rules=['yağış en çok 4 mm ise kurul, aksi halde müdür',
                   'yağış en çok 4 mm ise müdür, aksi halde kurul']
        # İlk tahsis sabit veya değişken, başvurunun iki imza alternatifi.
        margin=g.randint(1,amount)
        near=n-margin if add else n+margin-1
        low=n-amount-margin if add else n-margin
        high=n+margin if add else n+amount+margin
        control=g.choice([True,False])
        starts=(low,high) if control else (near,near)
        if min(starts)<(1 if add else amount):continue
        if (k,control) in used:continue
        g.shuffle(rules)
        block=[]
        for rule,start in zip(rules,starts):
            sc=(start,amount,add,rule,day,('kurul','müdür'))
            pair=make(base,d['seed'],0,held,scenario=sc)
            if not pair:break
            for row in pair:
                row.update(block19=f"{d['seed']}/plan/{base['sim_iz']}",day19=day,town19=town)
                if not held:r11.seal(row)
            block.extend(pair)
        if valid_block(block):
            used.add((k,control))
            yield from block


def distribute(by_kind):
    """Dört satırlık birimlerin kendi yuvalarında seyrek etkiyi öncele."""
    from collections import Counter,defaultdict
    totals=Counter()
    for kind in sorted(by_kind):
        xs=by_kind[kind]
        slots=[i for i,x in enumerate(xs) if x.get('block19')]
        if not slots:continue
        blocks=defaultdict(list)
        for i in slots:blocks[xs[i]['block19']].append(xs[i])
        buckets=defaultdict(list)
        for key,block in blocks.items():
            if not valid_block(block):continue
            pair=[r for r in block if r['ikiz_id']==block[0]['ikiz_id']]
            effect=len({r['turns'][-1][-1].endswith('Yeterli.') for r in pair})==2
            buckets[effect].append(key)
        for keys in buckets.values():keys.reverse()
        priority={}
        while any(buckets.values()):
            effect=min((e for e in buckets if buckets[e]),key=lambda e:totals[e])
            priority[buckets[effect].pop()]=len(priority)
            if len(priority)==1:totals[effect]+=1
        ranked=sorted((xs[i] for i in slots),key=lambda r:priority.get(r['block19'],len(priority)))
        for i,r in zip(slots,ranked):xs[i]=r
