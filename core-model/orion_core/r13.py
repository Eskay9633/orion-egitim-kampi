"""R12 üzerinde yerel eşlenik kanıt deneyi. Paket seçimine otomatik girmez."""
import re
from . import r12 as base

KEYS=('ilk','ikinci','ilgisiz')
FAIL={'empty':'Sonuç yok.', 'error':'Bağlantı hatası.', 'conflict':'İki kayıt birbirini tutmuyor.'}
METHOD='Yalnız imzalı ve ilgili kaydı kullanırım. Yoksa yeniden belge isterim.'
ASK=('Karar için hangi belge gerekli?', 'Hangisini esas alırsın?', 'Nasıl kontrol edersin?')


def resolve(j, history):
    """Yalnız yetkili arşivdeki sıra ile mührü eşleştir."""
    source=base.TOPIC[j['trigger']][0]
    found=set()
    for q,_ in history:
        if not any(q.startswith((prefix+' '+source+' arşivi: ').strip()) for prefix in ('', *FAIL.values())):
            continue
        body=q.split(source+' arşivi: ',1)[1]
        m=re.fullmatch(r'A=(\w+), B=(\w+), C=(\w+)\. Tek imza ([ABC])\. (.*)',body)
        if not m or set(m.groups()[:3])!=set(KEYS) or m[5] not in ASK:
            return base.STOP
        found.add(m['ABC'.index(m[4])+1])
    if len(found)!=1 or 'ilgisiz' in found:
        return base.STOP
    key=found.pop()
    return base.oracle(j,[(f'{source} son kaydı: {key} sürüm imzalı.', '')])


def contrast(j, pair, mode, form, *, focus=True):
    if mode=='retry':
        return pair
    src=base.TOPIC[j['trigger']][0]
    # Fark yaratmayan ölçütleri her olaydan silme. Karşılaştırılabilir
    # harcama farkı varsa bazı olaylarda bunu araştır.
    if focus and j['before'][2]['tutar']!=j['after'][2]['tutar'] and j['goal']!='masraf dahil harcama':
        if j['before'][2]['eksik']==j['after'][2]['eksik'] or j['goal']=='teslim günü' and not any(j[k][2]['tamam'] for k in ('before','after')):
            j['goal']='masraf dahil harcama'
    draft='ilk' if j['plan']=='before' else 'ikinci'
    goal=j['goal']
    question=(f'Planım {draft} sürüme göre. Yalnız {goal} değişirse güncelle. '
              + ('Bitmezse teslim günü yok. ' if goal=='teslim günü' else '')
              + ('Karar ve sonuç?', 'Ne yapayım, sonuç ne?', 'Sonuçla birlikte kararını ver.')[form])
    idx=(sum(ord(c) for c in pair[0]['dunya'])+form)%3
    result=[]
    for side,r in enumerate(pair):
        key='ilgisiz' if side and mode in FAIL else KEYS[side]
        order=list(KEYS)
        if j['reverse']:order.reverse()
        i=order.index(key)
        order[i],order[idx]=order[idx],order[i]
        q=(FAIL.get(mode,'')+' '+src+f' arşivi: A={order[0]}, B={order[1]}, C={order[2]}. Tek imza {"ABC"[idx]}. '+ASK[form]).strip()
        if key=='ilgisiz':
            answer=base.STOP
        else:
            raw=base.evidence(r,j,'local' if mode=='local' else 'search',side)
            answer=raw[-1][1].split('. Evet.')[0].split('. Hayır.')[0]+'.'
        ts=r['turns'][:5]+[[q,METHOD],[question,answer]]
        if resolve(j,ts[:6])!=answer:
            raise ValueError('Karar doğrulanmadı')
        result.append(base.r11.seal(dict(r,turns=ts)))
    return result
