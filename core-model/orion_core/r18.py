"""Whole-unit refinement after kurgu.select, using only screened candidates."""
from collections import Counter,defaultdict
from . import kurgu as k,r11
from .cesitlilik import turns,skel
import re

def refine(rows,pool,rare):
    def fam(r):return r['kind'].split('-')[0]
    def key(r):return tuple(map(tuple,turns(r)))
    def form(r):return str(turns(r))
    def shape(r):return [(fam(r),skel(a)) for q,a in turns(r)]
    seen=set();legacy=set();slots=defaultdict(list);answers=Counter();patterns=Counter()
    counts=Counter(r['kind'] for r in rows);totals=Counter(map(fam,rows))
    def free(r):
        return not any(x in r for x in ('ikiz_id','olaylar','olay11','deney','yol')) and len(turns(r))==1 and not turns(r)[0][1].startswith('İş:') and fam(r) not in ('borsa','deney','aritmetik')
    for i,r in enumerate(rows):
        answers.update(k._cevaplar(r));patterns.update(shape(r))
        kind=r['kind']
        if (key(r) in seen and form(r) in legacy and free(r) and kind not in rare
                and len(slots[kind])<counts[kind]//5):
            slots[kind].append(i)
        seen.add(key(r));legacy.add(form(r))
    options=defaultdict(list);pairs=defaultdict(list);used={r.get('ikiz_id') for r in rows}
    stats=Counter();available=Counter()
    for seed,r in pool:
        kind=r['kind'];stats["pool"]+=1;available[fam(r)]+=1
        if 'ikiz_id' in r:
            if r['ikiz_id'] not in used:pairs[r['ikiz_id']].append((seed,r))
            continue
        if not (kind in rare or slots.get(kind)) or not free(r) or key(r) in seen:continue
        q,a=key(r)[0]
        # Require a numeric observation in the evidence and the answer.
        evidence=set(re.findall(r'\d+',r.get('bilgi','')))
        if not evidence.intersection(re.findall(r'\d+',a)):continue
        options[kind].append((seed,r))
    stats['remaining_groups']=len(pairs)
    changes={}
    def place(batch,donor):
        size=len(batch);rs=[r for seed,r in batch]
        if len(slots[donor])<size or len(set(map(key,rs))-seen)!=size:return False
        old=[rows[i] for i in slots[donor][-size:]]
        if any(k.GRUP[fam(r)]!=k.GRUP[fam(old[0])] for r in rs):return False
        if donor!=rs[0]['kind'] and counts[donor]-size<300:return False
        for f,n in Counter(map(fam,rs)).items():
            if f!=fam(old[0]) and totals[f]+n>int(len(rows)*k.FAMILY_SHARE.get(f,1)):return False
        for fn,counter,is_shape in [(k._cevaplar,answers,False),(shape,patterns,True)]:
            diff=Counter(a for r in rs for a in fn(r));diff.subtract(a for r in old for a in fn(r))
            for a,n in diff.items():
                if n<=0:continue
                if is_shape:
                    if len(a[1].replace('«T»','').strip())<20:continue
                    cap=max(k.KALIP_EN_AZ,int(min(available[a[0]],int(len(rows)*k.FAMILY_SHARE.get(a[0],1)))*k.KALIP_PAY))
                else:cap=k.AYNI_CEVAP_SINIR
                if counter[a]+n>cap:return False
        for seed,r in batch:
            k._dogrula(r)
            i=slots[donor].pop();before=rows[i]
            for fn,c in [(shape,patterns),(k._cevaplar,answers)]:
                c.subtract(fn(before));c.update(fn(r))
            totals[fam(before)]-=1;totals[fam(r)]+=1
            counts[donor]-=1;counts[r['kind']]+=1
            changes[i]=(seed,r);seen.add(key(r))
        return True
    for pair in pairs.values():
        if len(pair)!=2 or not all(r.get('ikiz_adet')==2 and fam(r)=='aritmetik' and r.get('olay11') and r11.ledger(r) for _,r in pair):continue
        stats['ledger_pairs']+=1
        for d in sorted(slots,key=lambda x:-len(slots[x])):
            if place(pair,d):
                stats['added_pairs']+=1;break
    for kind in sorted(options,key=lambda x:x not in rare):
        for item in options[kind]:
            if kind in rare:
                if counts[kind]>=rare[kind]['kardes_ortanca']//2:break
                donors=[d for d in slots if d.split('-')[0]==kind.split('-')[0]]
            else:donors=[kind]
            for d in sorted(donors,key=lambda x:-len(slots[x])):
                if place([item],d):
                    stats['rare' if kind in rare else 'same']+=1;break
    # Apply only whole reviewed families. Recheck global caps after reverting other proposals.
    reviewed=set("aritmetik problem belge ortak sahne koy ofis siparis gunluk hesap buyume orgut hava".split())
    changes={i:v for i,v in changes.items() if fam(v[1]) in reviewed}
    stats["accepted"]=len(changes)
    return changes,stats
