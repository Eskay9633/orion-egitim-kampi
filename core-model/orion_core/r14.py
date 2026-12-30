"""Yetkili defterde belge sırası. Küçük, çevrimdışı pilot."""
import re
from . import r13
from .r12 import TOPIC, STOP, oracle, kurgu_arastir, r11

NOTES=('ilk sürüm','ikinci sürüm','başka bir sipariş')
ORDER=('birinci','ikinci','üçüncü')


def action(question,trigger):
    src,topic=TOPIC[trigger]
    if trigger=='para' or question.endswith('Güncel imzalı kayıt elimde.'):
        return f'Arama yapmam. {src} kaydının hangi sürümü doğruladığını kontrol edelim.'
    suffix=' için güncel duyuruyu bul.'
    if not question.endswith(topic+suffix):
        return None
    return kurgu_arastir.is_satiri(question[:-len(suffix)])


def record(text,source):
    prefix=source+' defterinde sırasıyla '
    if not any(text.startswith((p+' '+prefix).lstrip()) for p in ('',*r13.FAIL.values())):
        return None
    body=text.split(prefix,1)[1]
    match=re.fullmatch(r'(.+), (.+) ve (.+) var\. Yalnız (\w+) belge imzalı\. Hangisi geçerli\?',body)
    if not match or set(match.groups()[:3])!=set(NOTES) or match[4] not in ORDER:
        return None
    return match[1+ORDER.index(match[4])]


def explain(note):
    if note not in NOTES[:2]:
        return 'İmzalı belge bu siparişi doğrulamıyor. Yeni kayıt iste.'
    return 'İmzaya göre '+note+' geçerli.'


def loop(j,ts,respond):
    """Yalnız üretilen cevapları geçmişe ekle. Yanlış işlemde kaydı açma."""
    history=[]
    if len(ts)!=7:return False,False,False
    for i,(q,_) in enumerate(ts):
        a=respond(q,tuple(history))
        if i==4 and (a is None or a!=ts[4][1] or a!=action(q,j['trigger'])):
            return (False,False,False)
        if i==5 and a!=explain(record(q,TOPIC[j['trigger']][0])):
            return (True,False,False)
        history.append((q,a))
    return True,True,history[6][1]==ts[6][1] and all(history[i][1]==ts[i][1] for i in range(4))


def journal(j,pair,mode,form):
    if mode=='retry':
        return []
    out=[]
    for r in r13.contrast(j,pair,mode,form):
        t=r['turns']
        q=t[5][0]
        m=re.fullmatch(r'(.+) arşivi: A=(\w+), B=(\w+), C=(\w+)\. Tek imza ([ABC])\. .*',q)
        notes=[NOTES[r13.KEYS.index(k)] for k in m.groups()[1:4]]
        pos='ABC'.index(m[5])
        question=(f'{m[1]} defterinde sırasıyla {notes[0]}, {notes[1]} ve {notes[2]} var. '
                  f'Yalnız {ORDER[pos]} belge imzalı. Hangisi geçerli?')
        note=notes[pos]
        if record(question,TOPIC[j['trigger']][0])!=note:
            raise ValueError('Belge sırası')
        turns=t[:5]+[[question,explain(note)],t[-1]]
        out.append(r11.seal(dict(r,turns=turns)))
    return out
