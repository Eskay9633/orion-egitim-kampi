"""Replace only reviewed fixed-calendar groups with logged weather/holiday groups."""
from collections import defaultdict
from . import r11, dialogs, veri_denetim, kalite_kapisi
from .cesitlilik import skel
from collections import Counter


def slots(rows, flagged):
    groups=defaultdict(list)
    rejected=set()
    for i,r in enumerate(rows):
        if r['kind']!='deney-zincir3':
            continue
        key=r.get('ikiz_id',r['sim_iz'])
        groups[key].append(i)
        if f"deney-zincir3 | 1 | {skel(r['turns'][0][0])}" in flagged:
            if r['kural'][0]!='normal':
                raise ValueError('İncelenmemiş takvim')
            rejected.add(key)
    return [v for k,v in groups.items() if k in rejected]


def alternatives(d,tokenizer,paths,ban):
    for group in r11.chains(d):
        keys={r11.dump(r['yol']) for r in group}
        if len(keys)!=len(group) or keys & paths:
            continue
        if any(r['kural'][0] not in ('kar','bayram') or not 0<len(r['yol'][0][0])<5
               or veri_denetim.kusur(r) or kalite_kapisi._bozuk(r)
               or dialogs.zincir(r,tokenizer,Counter())[1]
               or any(k in ban for k,v in r11.contexts(r)) for r in group):
            continue
        yield group


def reserve(counts,group):
    """Check all turns atomically against the existing exact-answer limit."""
    from .kurgu import _cevaplar, AYNI_CEVAP_SINIR
    extra=Counter(a for row in group for a in _cevaplar(row))
    if AYNI_CEVAP_SINIR>0 and any(counts[a]+n>AYNI_CEVAP_SINIR for a,n in extra.items()):
        return False
    counts.update(extra)
    return True
