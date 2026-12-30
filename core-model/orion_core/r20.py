"""Eksik miktar: kesin bir sayı uydurmadan güvenli karar aralığı."""
from . import kurgu_problem as p,orion_sesi,r11
import random,re
from collections import Counter

def explain(cap, low, high, unit, strict, reserved, held=False):
    # Hangi kaynak kısıtı uygulanır ve hangi uç sonuca karar verir?
    if strict and reserved:
        rule = 'Başka işe ayrılan pay ve artması gereken birim çıkınca'
    elif strict:
        rule = 'Bir birim artması gerektiğinden'
    elif reserved:
        rule = 'Diğer işin payını düşersek'
    else:
        rule = 'Sınırın tamamı kullanılabildiğinden'
    if held:
        rule = 'İade edilen pay da hesaba katılınca'
    if high <= cap:
        reason = 'Üst sınır bile karşılanıyor.'
    elif low > cap:
        reason = 'En az gereken miktar bile sınırı aşıyor.'
    else:
        reason = 'Alt sınır karşılanıyor ama üst sınır karşılanamıyor.'
    return f'{rule} {cap} {unit} kullanılabilir. İhtiyaç {low}–{high} {unit}. {reason} '


def generate(d,problems,held=False):
    seen=Counter()
    for parent in orion_sesi.uygula([dict(r) for r in problems if r['kind'].endswith('-tamamla')]):
        agent=parent['kind'].split('-')[1]
        if agent in ('ekbot','lexi'):continue
        fact,q,need,give,_,unit,op=[x.replace('kese','lira') for x in p.EKSIK[agent]]
        rate=int(re.search(r'\d+',parent['bilgi'])[0])
        qty=int(re.search(r'\d+',parent['turns'][1][0])[0])
        if qty<5 or not parent['bilgi'].endswith(fact.format(a=rate)):continue
        r11.seal(parent)
        g=random.Random(str(d['seed'])+parent['sim_iz'])
        def value(n):return n*rate if op=='×' else (n+rate-1)//rate
        width=g.randint(2,qty//2)
        intervals=[(qty-width,qty),(qty,qty+width)]
        g.shuffle(intervals)
        total=value(qty)+g.randint(-2,4)
        reserve=g.randint(0,3)
        if total<=reserve:continue
        strict=g.choice([True,False])
        if held:reserve=max(2,reserve)
        cap=total-reserve-int(strict)+(reserve//2 if held else 0)
        if cap<0:continue
        kind=f'problem-{agent}-eksik'
        prefix=parent['bilgi']+' '+('Son kısım tam dolmasa da bir birim sayılır. ' if op!='×' else '')
        ctx=prefix+f'Toplam sınır {total} {unit}. Bunun {reserve} kadarı başka işe ayrıldı. '+('Kalanın tamamı kullanılamaz, en az bir birim artmalı.' if strict else 'Kalanın tamamı kullanılabilir.')
        if held:ctx+=' Ayrılan payın yarısı aşağı yuvarlanıp bu işe geri verildi.'
        if agent=='mike':ctx+=' Tek kişi çalışacak.'
        pair=[];outcomes=[]
        for side,(lo,hi) in enumerate(intervals):
            a,b=value(lo),value(hi)
            verdict='Kesin yeter.' if b<=cap else 'Kesin yetmez.' if a>cap else 'Miktar netleşmeden bilinemez.'
            outcomes.append(verdict)
            ask='Kesin miktar henüz yok. İki tahmin var: '+', '.join(f'{x}–{y}' for x,y in intervals)+'. '+('İlk' if not side else 'İkinci')+' aralık geçerli. En az ve en çok ne gerekir?'
            ts=[[q,f'{fact.format(a=rate)} Eksik olan: {need}.'],
                [ask,f'Geçerli aralık {lo}–{hi}. Gereksinim en az {a}, en çok {b} {unit}.'],
                ['Bu bilgilerle ayrılan payın yeteceği kesin mi?',explain(cap,a,b,unit,strict,reserve,held)+verdict]]
            r=dict(parent,kind=kind,bilgi=ctx,turns=ts,ikiz_id=f"{d['seed']}/aralik/{parent['sim_iz']}",ikiz_adet=2,origin20=parent['sim_iz'],rule20=[op,strict,reserve>0])
            if held:
                r.update(training_allowed=False,split='test')
                r.pop('sim_iz')
            else:r11.seal(r)
            pair.append(r)
        key=kind,outcomes[0]!=outcomes[1]
        if seen[key]>=2:continue
        seen[key]+=1
        yield from pair
