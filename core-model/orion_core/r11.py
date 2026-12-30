"""Yerel R10 arşivi ve kayıtlı ilçelerle R11 paketleme."""
import hashlib, json, gzip, random, re, sys
from collections import Counter, defaultdict
from pathlib import Path
from . import kurgu, dialogs, kurgu_deney_bag as bag, orion_sesi
from .cesitlilik import turns
from .bpe import BPE


def dump(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=False)


def sha(x):
    return hashlib.sha256(x).hexdigest()


def seal(r):
    r['uretim'] = 'orion-simulasyon-r7'
    r['sim_iz'] = kurgu._iz(r)
    kurgu._dogrula(r)
    return r


def chains(d, hidden=False):
    seed = d['seed']
    o = bag.Ortam(None if hidden else d, hidden, random.Random(f'r11-{seed}'))
    for j in range(80):
        group = bag.zincir3_cift(o)
        if not group:
            continue
        for r in group:
            del r['_k']
            r['olay11'] = f'{seed}/z/{j}'
            if len(group) > 1:
                r.update(ikiz_id=r['olay11'], ikiz_adet=len(group))
        yield [seal(r) for r in orion_sesi.uygula(group)]


def generate(root, out):
    with (out/'chains').open('w') as f:
        for seed in range(1013,1087):
            d = json.loads((root/f'r678/scale/{seed}/i').read_bytes())
            count = 0
            for g in chains(d):
                print(dump(g), file=f)
                count += 1
                if count == 18:
                    break
            print(seed, count, flush=True)


def ledger(record):
    """Görünen fiyatlardan bağımsız tekrar hesapla. Eksik fiyat tahmin edilmez."""
    ts = record['turns']
    prices = dict(re.findall(r'([\w]+) = (\d+) TL', record['bilgi']))
    if len(prices) != 2 or len(ts) != 4:
        return False
    first, second = prices
    try:
        n, money = map(int, re.findall(r'\d+', ts[0][0]))
        fee, = map(int, re.findall(r'\d+', ts[2][0]))
        parts, = map(int, re.findall(r'\d+', ts[3][0]))
        a, b = [sum([int(x)]*n) for x in prices.values()]
        total = b + fee
        share, rest = divmod(total, parts)
    except (ValueError, ZeroDivisionError):
        return False
    return (first in ts[0][0] and second in ts[1][0] and
            [x[1] for x in ts] == [
                f'{first} için {a} TL. Bütçe ' + ('yeter.' if money >= a else 'yetmez.'),
                f'{second} için {b} TL. Aradaki fark {abs(a-b)} TL.',
                f'Teslimatla {total} TL. Bütçe ' + ('yeter.' if money >= total else 'yetmez.'),
                f'Kişi başı {share} TL, kalan {rest} TL.'])


def receipts(d):
    for x in d['log']:
        if x['type'] != 'pazar':
            continue
        for j, v in enumerate(x['prices']):
            w = x['prices'][(j+1) % len(x['prices'])]
            if v['price'] == w['price']:
                continue
            first, second = v['town'], w['town']
            n = 2 + (x['day']+j) % 9
            a, b = n*v['price'], n*w['price']
            fee = 1 + abs(a-b)
            parts = j % 4 + 2
            ident = f"{d['seed']}/p/{x['day']}/{j}"
            group = []
            for money in (a-1, a if j%2 else b+fee):
                total = b+fee
                ts = [[f"{first} için {n} birim alsam {money} TL yeter mi?", f"{first} için {a} TL. Bütçe " + ('yetmez.' if a>money else 'yeter.')],
                      [f"{second} için aynı miktarı hesapla. Fark ne?", f"{second} için {b} TL. Aradaki fark {max(a,b)-min(a,b)} TL."],
                      [f"İkinci yere {fee} TL teslimat ekle. İlk bütçem yeter mi?", f"Teslimatla {total} TL. Bütçe " + ('yetmez.' if total>money else 'yeter.')],
                      [f"Son toplamı {parts} kişiye tam lira olarak paylaştır. Artan ne?", f"Kişi başı {total//parts} TL, kalan {total%parts} TL."]]
                row = dict(kind='aritmetik-bolus' if j%2 else 'aritmetik-carpim',source='kurgu-kasaba',
                           license='orion-kendi',training_allowed=True,ikiz_id=ident,ikiz_adet=2,olay11=ident,
                           bilgi=f"{x['day']}. gün, {x['item']} ({x['unit']} başına). {first} = {v['price']} TL, {second} = {w['price']} TL.",turns=ts)
                if not ledger(row):
                    raise ValueError(ident)
                group.append(seal(row))
            yield group


def contexts(r):
    ctx = r.get('bilgi','')
    for q,a in turns(r):
        yield sha(' '.join((ctx+'\n'+q).split()).encode()), sha(a.encode())
        ctx += '\n'+q+'\n'+a


def family(r):
    return r['kind'].split('-')[0]


def build(root,out):
    old = root/'r10'
    if sha((old/'chosen').read_bytes()) != (out/'input.sha').read_text().strip():
        raise ValueError('R10 girdi özeti')
    ban = {v[0] for v in json.load(open(old/'quarantine.json'))}
    tok = BPE.load(old/'aday-r9-v3.json')
    kept, used, hist, qa, slots, reject = [], {}, Counter(), set(), defaultdict(list), Counter()
    def accept(group):
        local = {}
        for r in group:
            kurgu._dogrula(r)
            for k,v in contexts(r):
                if k in ban or k in used or local.setdefault(k,v)!=v:
                    return False
            if dialogs.zincir(r,tok,reject)[1]:
                return False
        used.update(local)
        return True
    for i,l in enumerate(open(old/'chosen')):
        r=json.loads(l)
        key=sha(dump(turns(r)).encode())
        if r['kind']=='deney-zincir3':
            continue
        if r['kind'] in ('aritmetik-bolus','aritmetik-carpim') and not r.get('ikiz_id'):
            hist[r['kind']]+=1
            continue
        if key in qa and len(turns(r))==1 and not r.get('ikiz_id') and not r.get('olaylar') and family(r) not in ('telefon','kopru','motor','zoe'):
            slots[family(r)].append(len(kept))
        qa.add(key)
        used.update(contexts(r))
        kept.append((f'R10:{i}',l.strip()))
    print('slots',sum(map(len,slots.values())),hist,flush=True)
    for seed in range(1013,1087):
        p=root/f'r678/scale/{seed}'
        for g in receipts(json.load(open(p/'i'))):
            kind=g[0]['kind']
            if hist[kind]>=2 and accept(g):
                hist[kind]-=2
                kept.extend((r['olay11'],dump(r)) for r in g)
        for j,l in enumerate(open(p/'pool')):
            if '"turns"' not in l:continue
            r=json.loads(l); f=family(r)
            if not slots[f] or len(turns(r))<2 or 'ikiz_id' in r or f in ('acil','kavanoz','deney'):continue
            key=sha(dump(turns(r)).encode())
            if key not in qa and accept([r]):
                kept[slots[f].pop()]=(f'pool:{seed}:{j}',l.strip())
                qa.add(key)
    if sum(hist.values())==1:
        for i,l in enumerate(open(old/'chosen')):
            if '"aritmetik-' in l:
                r=json.loads(l)
                if hist[r['kind']] and accept([r]):
                    kept.append((f'R10:{i}',l.strip()));hist[r['kind']]-=1;break
    print('remaining',sum(map(len,slots.values())),hist,flush=True)
    if sum(hist.values()):raise ValueError(hist)
    select_chains(out,kept,accept)
    if len(kept)!=300000:raise ValueError(len(kept))
    random.Random(11011).shuffle(kept)
    with open(out/'chosen','w') as f,open(out/'trace','w') as t:
        for src,line in kept:
            print(line,file=f);print(src,file=t)


def select_chains(out,kept,accept):
    groups=list(map(json.loads,open(out/'chains')))
    def signature(r):
        p=r['yol']
        return (len(p),len(p[0][3])==1,any(x[0] for x in p[0][3]),tuple(p[2]) if len(p)>1 else ())
    coarse=set()
    paths=set();counts=Counter();want={2:415,1:269}
    for phase in range(3):
        unique = phase < 2
        for group in sorted(groups,key=lambda g:len(g),reverse=True):
            if not want[len(group)]:continue
            keys=[dump(r['yol']) for r in group]
            shapes = {(tuple(r['yol'][0][2]),tuple(b for a,b in r['yol'][0][3])) for r in group}
            if phase == 0 and not (shapes-coarse):continue
            if unique and (paths.intersection(keys) or len(set(keys))!=len(keys)):continue
            if unique and any(counts[signature(r)]>=55 for r in group):continue
            if accept(group):
                coarse.update(shapes)
                paths.update(keys);counts.update(map(signature,group));want[len(group)]-=1
                kept.extend((r['olay11'],dump(r)) for r in group)
    print('chains',want,len(paths),counts,flush=True)


def audit(root,out):
    from . import kurgu_deney as d, kurgu_deney_eko as e
    exam = []
    for fn in (d.deney_sinavi,e.eko_sinavi,bag.enerji_sinavi,bag.okul_sinavi,
               e.gozlem_sinavi,bag.zincir3_sinavi,d.arastir_sinavi,e.eko_arastir_sinavi,
               lambda:bag.bag_arastir_sinavi('enerji'),lambda:bag.bag_arastir_sinavi('okul')):
        exam.extend(fn())
    eq={(x.get('bilgi',''),x['soru']) for x in exam}
    rules={x['deney'] for x in exam if x.get('deney')}
    ban={x[0] for x in json.load(open(root/'r10/quarantine.json'))}
    seen={}; unique=set(); qa=Counter(); twins=Counter(); families=Counter(); depth=Counter()
    ids=[set() for _ in range(5)]
    stats=Counter(); first=Counter(); paths=Counter(); route=Counter()
    def fields(r):
        return (r['dunya'],r['olay11'],dump(r['kural']),dump(r['yol'][0]),r['deney'])
    for line in open(out/'chosen'):
        r=json.loads(line); kurgu._dogrula(r)
        t=turns(r);depth[len(t)]+=1;families[family(r)]+=1
        if 'ikiz_id' in r:twins[r['ikiz_id'],r['ikiz_adet']]+=1
        qa[sha(' '.join(str(t).split()).encode())]+=1
        ctx=r.get('bilgi','')
        unique.add(sha(dump([ctx,t]).encode()))
        stats['rule_overlap']+=r.get('deney') in rules
        for k,v in contexts(r):
            stats['conflict']+=seen.setdefault(k,v)!=v
            stats['quarantine']+=k in ban
        for q,a in t:stats['exam_overlap']+=(ctx,q) in eq
        if r.get('olay11') and family(r)=='aritmetik':
            if not ledger(r):raise ValueError('Altın')
            stats['ledger']+=1
        if r['kind']=='deney-zincir3':
            p=r['yol'];paths[dump(p)]+=1;first[t[0][1]]+=1
            for st,val in zip(ids,fields(r)):st.add(val)
            stats['first_day']+=len(p[0][3])==1
            stats['delayed']+=any(a for a,b in p[0][3])
            if len(p)>1:route[''.join(str(int(x)) for x in p[-1])]+=1
    stats.update(unique=len(unique),qa=len(qa),maxqa=max(qa.values()),twins=len(twins),
                 broken=sum(n!=k[1] for k,n in twins.items()),paths=len(paths),first_repeat=max(first.values()))
    hidden=[];keys=set()
    tok=BPE.load(root/"r10/aday-r9-v3.json")
    for seed in range(90001,90005):
        for g in chains({'seed':seed}, True):
            if any(any(v in s for v,s in zip(fields(r),ids)) or
                   any(k in seen or k in keys for k,_ in contexts(r)) or
                   any((r['bilgi'],q) in eq for q,a in turns(r)) for r in g):
                continue
            if any(dialogs.zincir(r,tok,Counter())[1] for r in g):
                continue
            hidden.extend(g)
            keys.update(k for r in g for k,_ in contexts(r))
            if len(hidden)>=48:break
        if len(hidden)>=48:break
    stats['hidden']=len(hidden)
    report=dict(stats=stats,depth=depth,families=families,route=route,exam=len(exam))
    (out/'audit.json').write_text(dump(report))
    print(stats,depth,route,flush=True)
    if (any(stats[x] for x in ('conflict','quarantine','exam_overlap','rule_overlap','broken'))
            or len(unique)!=300000 or families!=Counter(json.load(open(root/'r10/families.json'))) or not hidden):
        raise ValueError('Denetim')
    (out/'hidden.jsonl').write_text(''.join(dump(r)+'\n' for r in hidden))


def inputs(root,base):
    files=[root/'r10'/x for x in ('chosen','quarantine.json','families.json','aday-r9-v3.json','sources')]
    files += [root/f'r678/scale/{i}/{x}' for i in range(1013,1087) for x in ('i','pool')]
    files += [root/'bpe-r3/aday-1024.json']
    return {**{str(p.relative_to(root)):sha(p.read_bytes()) for p in files},'base':sha(base.read_bytes())}


def pack(out):
    n,stats,gate,groups,twins,broken,bad=json.loads((out/'full.json').read_text())
    if (n!=300000 or gate['tam']!=n or bad or broken or any(z['over'] for z in stats)
            or groups!={'telefon':78000,'okuma':96000,'kasaba':60000,'sohbet':66000}):
        raise ValueError('Pencere veya grup')
    report=json.loads((out/'audit.json').read_text())
    if report['stats']['unique']!=n or twins!=report['stats']['twins']:
        raise ValueError('Seçim')
    with open(out/'orion-r11.jsonl.gz','wb') as file:
        with gzip.GzipFile(filename='',mode='wb',fileobj=file,mtime=0,compresslevel=5) as gz:
            with open(out/'chosen','rb') as src:
                for line in src:gz.write(line)
    names=['chosen','trace','chains','hidden.jsonl','audit.json','full.json','inputs.json','orion-r11.jsonl.gz']
    (out/'outputs.json').write_text(dump({name:sha((out/name).read_bytes()) for name in names}))


def validate(root,out,base):
    models=[BPE.load(p) for p in (base,root/'bpe-r3/aday-1024.json',root/'r10/aday-r9-v3.json')]
    stats=[Counter() for _ in models];gate=Counter();groups=Counter();twins=Counter()
    for n,l in enumerate(open(out/'chosen'),1):
        r=json.loads(l);g=kurgu.GRUP[family(r)];groups[g]+=1
        if 'ikiz_id' in r:twins[r['ikiz_id'],r['ikiz_adet']]+=1
        t,why,size=dialogs.zincir(r,models[2],gate)
        if why:raise ValueError((n,why))
        for model,z in zip(models,stats):
            ids=model.encode(t);h=len(ids)+2
            if model.decode(ids)!=t or h>1024:raise ValueError((n,h))
            z['tokens']+=h;z[g]+=h;z['max']=max(z['max'],h);z['over']+=0;z['lost']+=0
        if n%10000==0:
            (out/'full.json').write_text(json.dumps([n,stats,gate,groups,len(twins),sum(v!=k[1] for k,v in twins.items()),[]]))


def main(root,out,base):
    out.mkdir(parents=True,exist_ok=False)
    manifest=inputs(root,base)
    if sha(dump(manifest).encode()) != '6327b97796880733e5257066f0154ecf05d536955ec82fc47545d5d4ae7ab175':
        raise ValueError('Sabit R11 kaynakları değişmiş')
    (out/'inputs.json').write_text(dump(manifest))
    (out/'input.sha').write_text('f066caebf937cd5ba953a059f41ef646a94932fc89931abee1ad74298728bf4f')
    generate(root,out)
    build(root,out)
    audit(root,out)
    validate(root,out,base)
    pack(out)


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
