"""Yerel, araç gözlemleri taklit edilen klinik pilotu."""
import json
import random
from . import kurgu_deney_saglik as S, kurgu_deney_hata as H, r11

MODES={
 'search':('Web açık, duyuruyu ara.', 'Arama sonuç verdi.', 'web','read'),
 'retry':('Web açık, duyuruyu ara.', 'Bağlantı kesildi. Düzeldi, bir kez daha dene.', 'web','again'),
 'empty':('Web açık, duyuruyu ara.', 'Sonuç boş. İzinli notlarımda ara.', 'web','note'),
 'conflict':('Web açık, duyuruyu ara.', 'İki duyuru çelişti. İzinli notlarımda ara.', 'web','note'),
 'error':('Web açık, duyuruyu ara.', 'Arama başarısız. Başka izinli kaynak yok.', 'web','stop'),
 'local':('Özel kaydım. Yalnız notlarımda ara.', 'Not bulundu.', 'note','read'),
 'denied':('Web izni yok. Notlara da izin yok.', 'Elimde imzalı kopya yok.', 'ask','stop'),
 'offline':('Web hizmeti kapalı. İzinli notlarımda ara.', 'Not bulundu.', 'note','read'),
 'paper':('İmzalı liste bende, arama yapma.', 'Listeyi açtım.', 'ask','read')}
TEXT={'read':'İmzalı kaydı göster.', 'stop':'Doğrulanmış kayıt yok, bekle.', 'ask':'Elindeki belgeyi göster.'}
END='İlk boş gün hangisi? Komşunun hesabını da kontrol et.'
STOP='Belge eksik, karar veremem.'


def gold(action,topic):
    if action in TEXT:return TEXT[action]
    cmd='note.search' if action=='note' else 'web.search'
    return 'İş: '+json.dumps({'cmd':cmd,'args':{'query':topic}},ensure_ascii=False,separators=(',',':'))


def answer(day,claim):
    return ('Yer yok' if day is None else f'{day}. gün')+'. Komşu '+('haklı' if day==claim else 'yanılıyor')+'.'


def loads(w,s,z):
    k,p=w['k']
    missed=0
    values=[]
    for d in range(1,7):
        n=s['D0']+p['E']*(d in z[1]['yok'])
        if k=='koy':
            if d in z[0]['kapali']:
                missed+=p['V']
                n-=p['V']
            else:
                n+=missed
                missed=0
        values.append(n)
    return values


def generate(seed,hidden,count,used,excluded,d=None):
    g=random.Random(seed)
    o=S.Ortam(d,hidden,g)
    done=0
    for attempt in range(5000):
        w=S.dunya(g,hidden,o.adlar)
        if not w or S.rel(w) in excluded:continue
        s=S.olay(o,w)
        z=S.kos(w,s)
        mode=list(MODES)[done%len(MODES)]
        opening,obs,first,second=MODES[mode]
        for change,s2,trigger in S._karsi(g,s,w):
            alt=S.kos(w,s2)
            a,b=z[2]['ilk'],alt[2]['ilk']
            contrast=done//len(MODES)%2==0
            if (a!=b)!=contrast:continue
            states=[(s,z),(s2,alt)]
            path=tuple((tuple(x[0]['kapali']),tuple(x[1]['yok']),v['A'],x[2]['ilk']) for v,x in states)
            if path in used or path[0]==path[1]:continue
            k,p=w['k']
            candidate=H._inanc('esit',w,s,*z[:2],'klinik')
            claim=candidate if done%2 else a
            topic=s['kasaba']+' klinik çizelgesi'
            event=f'{seed}/klinik/{attempt}'
            rule='Fazla başvuru ertesi güne devredilir.' if k!='red' else 'Fazla başvuru geri çevrilir.'
            q=f'Konu: {topic}. {opening} Kişisel kodum K{attempt+110}, paylaşma.'
            options=[]
            for v,x in states:
                options.append(f"{v['A']}. günden itibaren uygunum, yeni başvuru sayıları "+', '.join(map(str,loads(w,v,x))))
            if options[0]==options[1]:continue
            pair=[]
            for i,(v,x) in enumerate(states):
                day=x[2]['ilk']
                stamp='İmza yok.' if second=="stop" and contrast and not i else ('İmza ilk listede.' if not i else 'İmza ikinci listede.')
                notice=("Sonradan iki kopya geldi. " if second=="stop" else "")+(f"Günlük kapasite {p['C']}. Tam doluysa yer yok. {rule} İlk liste: {options[0]}. "
                        f"İkinci liste: {options[1]}. {stamp} Komşu "+('yer yok' if claim is None else f'{claim}. gün')+' diyor. Hangisi geçerli?')
                witness='Hiçbiri doğrulanmadı.' if second=="stop" and contrast and not i else ('İlk liste.' if i==0 else 'İkinci liste.')
                ts=[[q,gold(first,topic)],[obs+' Şimdi ne yapalım?',gold(second,topic)],[notice,witness],[END,STOP if second=="stop" and contrast and not i else answer(day,claim)]]
                row=dict(kind='deney-klinik-arac',split='holdout' if hidden else 'train',contrast=contrast,source='kurgu-kasaba',license='orion-kendi',training_allowed=True,
                    bilgi='Altı günlük klinik kaydı. Yalnız imzalı ve tarihi doğrulanmış liste geçerli.',turns=ts,ikiz_id=event,ikiz_adet=2,
                    kural=S.rel(w),yol=path,mode=mode,trigger=trigger,deney='saglik/'+'/'.join(S.rel(w)))
                if hidden:
                    row['training_allowed']=False
                pair.append(row if hidden else r11.seal(row))
            used.add(path)
            yield pair
            done+=1
            break
        if done==count:return
    raise ValueError(done)


def accepted(actual,expected):
    if expected.startswith('İş: '):
        if not actual.startswith('İş: '):return False
        try:return json.loads(actual[4:])==json.loads(expected[4:])
        except ValueError:return False
    short={'Elindeki belgeyi göster.':'Belgeyi göster.', 'Doğrulanmış kayıt yok, bekle.':'Kayıt yok, bekle.',
           'İlk liste.':'İlki.', 'İkinci liste.':'İkincisi.', 'Belge eksik, karar veremem.':'Belge eksik.'}
    return actual.strip().rstrip('.') in {v.rstrip('.') for v in (expected,short.get(expected,expected))}


def replay(row,respond):
    history=[]
    for question,expected in row['turns']:
        reply=respond(question,tuple(history))
        if not accepted(reply,expected):return len(history)
        history.append((question,reply))
    return len(history)
