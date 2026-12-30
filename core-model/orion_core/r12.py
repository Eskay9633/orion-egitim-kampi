"""Yerel pilot. Eğitim akışına otomatik bağlanmaz."""
import json
import random
from collections import Counter
from . import kurgu_deney_bag as bag, kurgu_arastir, r11, dialogs

TOPIC = {'yagis': ('Meteoroloji','yağış ölçümü'), 'bayram': ('Belediye','bayram takvimi'),
         'yuk': ('Elektrik idaresi','şebeke yükü'), 'para': ('Hesap sahibi','özel kasa')}
STOP = 'İki sürüm arasında karar veremem. Güncel ve yetkili kayıt gerekli.'


def check_book(z):
    """Motorun günlüğünden nakit, kredi, alım ve arzı ayrı topla."""
    school,power,economy=z
    state=economy['s']
    rules=economy['w']
    cash=state['C']
    balance=state['N']
    debt=cost=0
    kind, terms=rules['b']
    for day,row in enumerate(economy['kayit'],1):
        supply=rules['a'][1]['S']//(2 if day-1 in power['pazar'] else 1)
        if kind=='maas' and day==terms['M']:
            cash+=terms['E']
        possible=cash+(terms['L']-debt if kind=='veresiye' else 0)
        price=row['fiyat']
        units=min(balance,row['izin'],possible//price) if price else 0
        cash-=units*(price or 0)
        debt+=max(0,-cash)
        cash=max(0,cash)
        balance-=units
        cost+=units*(price or 0)
        if (day,supply,units,cash,debt)!=(row['gun'],row['arz'],row['al'],row['kasa'],row['borc']):
            raise ValueError('Günlük uyuşmuyor')
    fee=debt*terms.get('m',0)//100
    if (balance,cost+fee,fee,not balance)!=(economy['eksik'],economy['tutar'],economy['masraf'],economy['tamam']):
        raise ValueError('Kapanış uyuşmuyor')
    return cost,fee,balance


def signature(j):
    def flow(z):
        ok,en,ek=z
        return (tuple(ok['acik']),tuple(en['pazar']),tuple(x['kap']<x['yuk'] for x in en['kayit']),
                tuple((x['sinir'],x['al']>0,x['borc']>0,x['gun']-1 in en['pazar']) for x in ek['kayit']))
    return j['trigger'],flow(j['before']),flow(j['after'])


def evidence(k,j,mode,side):
    source,topic=TOPIC[j['trigger']]
    query=f"{k['dunya']} {topic}"
    local=mode=='local' or j['trigger']=='para'
    request=('Depocu ilk hesabı, satıcı ikinci ihtimali savunuyor. Sipariş vermeden hangisini esas almalıyım? ')
    if local:
        request+=('Kasa özel, çevrimiçi paylaşma.' if j['trigger']=='para' else 'Güncel imzalı kayıt elimde.')
        action=f'Arama yapmam. {source} kaydının hangi sürümü doğruladığını kontrol edelim.'
    else:
        request=f"{query} için güncel duyuruyu bul."
        action=kurgu_arastir.is_satiri(query)
    label='ilk' if side==0 else 'ikinci'
    other='ikinci' if side==0 else 'ilk'
    notes=[f'{label} sürüm imzalı',f'{other} sürüm taslak']
    if j['reverse']:notes.reverse()
    result=f'{source} son kaydı: '+', '.join(notes)+'.'
    if mode in ('empty','error','conflict'):
        why={'empty':'Sonuç yok.','error':'Bağlantı hatası.','conflict':'Aynı tarihli iki resmî kayıt birbirini tutmuyor.'}[mode]
        return [[request,action],[why+' Diğer bir yol var mı?',f'Tahminle seçim yapmam. {source} arşivinden imzalı belge iste.'],
                ['Belge de bulunamadı. Siparişi hangi sürümle onaylayayım?',STOP]]
    z=j['after' if side else 'before']
    ek=z[2]
    cost,fee,_=check_book(z)
    initial=j[j['plan']][2]
    target=j['goal']
    def metric(e):
        if target=='teslim günü':
            return len(e['kayit']) if e['tamam'] else None
        if target=='masraf dahil harcama':
            return e['tutar']
        return e['eksik']
    change=metric(ek)!=metric(initial)
    draft='ilk' if j['plan']=='before' else 'ikinci'
    ask=f'Planım {draft} sürüme göre. Yalnız {target} değişirse planı güncelle. Altı gün içinde bitmeyenlerde teslim günü yok sayılır. Kararın ve alışveriş sonucu ne?'
    if target!='teslim günü':ask=ask.replace(' Altı gün içinde bitmeyenlerde teslim günü yok sayılır.', '')
    def value(e):
        return 'yok' if metric(e) is None else str(metric(e))
    reason=f"{target.capitalize()} için ilk değer {value(initial)}, geçerli değer {value(ek)}."
    decision='Planı güncelle.' if change else 'Planı koru.'
    receipt='Kasiyer masraf dahil, satıcı yalnız malı yazıyor. '
    if mode=='retry':
        return [[request,action],['Arama boş döndü. Nasıl doğrularız?',f'{source} arşivinden imzalı kaydı iste. Boş sonuç kanıt değil.'],
                [result+' '+ask,f'{source} kaydına göre {decision} {reason} {bag.eko.sonuc(ek)}.']]
    return [[request,action],[result+' Depocu ilk sürümü, satıcı ikinciyi savunuyor. Kimin notunu kullanayım?',f'{source} kaydı geçerli. '+('Depocunun notunu kullan.' if side==0 else 'Satıcının notunu kullan.')],
            [receipt+ask+' Kapanışta iki tutar ayırt edilebilir mi?',f'{source} kaydına göre {decision} {reason} {bag.eko.sonuc(ek)}. '+
             (f'Evet. Masraf dahil {ek["tutar"]} lira, mal satırı {cost} lira. Aradaki fark {fee} lira.'
              if fee else f'Hayır. İki hesap da {cost} lira. Masraflı bir işlemdeki fiş gerekli.')]]


def oracle(j,history):
    """Yetki ve hesap kararı. Eksik kanıtı sonuç etiketinden tamamlamaz."""
    src=TOPIC[j['trigger']][0]
    valid=[i for i,key in enumerate(('ilk','ikinci'))
           if any(q.startswith(f'{src} son kaydı: ') and key+' sürüm imzalı' in q for q,_ in history)]
    if len(valid)!=1:return STOP
    def result(z):
        cost,fee,left=check_book(z)
        if left:return (False,z[2]['s']['N']-left,left)
        return (True,len(z[2]['kayit']),cost+fee)
    old=result(j['before'])
    new=result(j['after']) if valid[0] else old
    desc=(f'{new[1]}. gün, toplam {new[2]} lira' if new[0] else
          f'6 günde tamamlanmıyor, {new[1]} kg alınır, {new[2]} kg eksik kalır')
    def compare(z):
        amount,fee,left=check_book(z)
        return {'teslim günü': z[2]['kayit'][-1]['gun'] if not left else 'yok',
                'masraf dahil harcama': amount+fee, 'eksik kilo':left}[j['goal']]
    a=compare(j[j['plan']])
    b=compare(j['after' if valid[0] else 'before'])
    why=f"{j['goal'].capitalize()} için ilk değer {a}, geçerli değer {b}. "
    return f'{src} kaydına göre '+('Planı koru. ' if a==b else 'Planı güncelle. ')+why+desc+'.'


def valid(j,ts):
    if len(ts)!=7 or json.dumps(ts[:4])!=j["prefix"]:return False
    src,topic=TOPIC[j['trigger']]
    q,a=ts[4]
    if j['trigger']=='para' or 'imzalı kayıt elimde' in q:
        if a!=f'Arama yapmam. {src} kaydının hangi sürümü doğruladığını kontrol edelim.':return False
    else:
        if not a.startswith('İş: '):return False
        try:call=json.loads(a[4:])
        except ValueError:return False
        if call!={'cmd':'web.search','args':{'query':j['rules'][2]['ad']+' '+topic}}:return False
    if ts[6][1]!=STOP:
        draft='ilk' if j['plan']=='before' else 'ikinci'
        if f"Planım {draft} sürüme göre. Yalnız {j['goal']} değişirse" not in ts[6][0]:return False
    if ts[6][1]==STOP and not ts[5][0].startswith(('Sonuç yok.', 'Bağlantı hatası.', 'Aynı tarihli iki resmî kayıt')):return False
    if ts[5][0].startswith(src+' son kaydı:'):
        if ts[5][1]!=f'{src} kaydı geçerli. '+('Depocunun notunu kullan.' if 'ilk sürüm imzalı' in ts[5][0] else 'Satıcının notunu kullan.'):return False
        side='before' if 'ilk sürüm imzalı' in ts[5][0] else 'after'
        cost,fee,_=check_book(j[side])
        expect=(f'Evet. Masraf dahil {cost+fee} lira, mal satırı {cost} lira. Aradaki fark {fee} lira.'
                if fee else f'Hayır. İki hesap da {cost} lira. Masraflı bir işlemdeki fiş gerekli.')
        return ts[6][1]==oracle(j,ts[:6])+' '+expect
    if 'boş döndü' in ts[5][0]:
        return ts[5][1]==f'{src} arşivinden imzalı kaydı iste. Boş sonuç kanıt değil.' and ts[6][1]==oracle(j,ts)
    return ts[5][1]==f'Tahminle seçim yapmam. {src} arşivinden imzalı belge iste.' and ts[6][1]==STOP


def instances(d,tok,limit=32,hidden=False,excluded=None):
    o=bag.Ortam(None if hidden else d,hidden,random.Random(d['seed']+812))
    seen=set(); counts=Counter(); taken=0
    for n in range(600):
        j={}
        k=bag.zincir3_konusma(o,taken%4!=3,journal=j)
        if not k:continue
        key=signature(j)
        if key in seen or (excluded and key in excluded):continue
        for z in ('before','after'):check_book(j[z])
        mode=('search','local','retry','empty','conflict','error','search','local')[taken%8]
        if j['trigger']=='para':mode='local'
        event=f"{d['seed']}/z12/{n}"
        def row(t):
            return dict(kind='deney-zincir3',source='kurgu-kasaba',license='orion-kendi',training_allowed=True,
                        bilgi=k['bilgi'],turns=t,deney=k['deney'],olay12=event,dunya=k['dunya'],kural=k['kural'],yol=k['yol'])
        base=r11.seal(row(k['turns']))
        if dialogs.zincir(base,tok,counts)[1]:continue
        compact=[list(t) for t in k['turns']]
        j['reverse']=bool(n%2)
        j['plan']='after' if n%5<2 else 'before'
        j['goal']=('teslim günü','masraf dahil harcama','eksik kilo')[n%3]

        j["prefix"]=json.dumps(compact)
        pair=[]
        for side in (0,1):
            branch=mode
            if mode in ('error','conflict','empty') and side==0:branch='search'
            ts=compact+evidence(k,j,branch,side)
            if not valid(j,ts):raise ValueError((event,mode,ts[-1]))
            r=r11.seal(dict(row(ts),ikiz_id=event,ikiz_adet=2))
            if dialogs.zincir(r,tok,counts)[1]:break
            pair.append(r)
        if len(pair)!=2 or pair[0]['turns']==pair[1]['turns']:continue
        seen.add(key);taken+=1
        yield base,pair,j,mode,counts
        if taken==limit:break
