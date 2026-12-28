"""İzli simülasyon bütçesi ve bağlam kontrolleri."""
import hashlib, json, re
from . import kurgu
from .cesitlilik import turns


def dump(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=False)


def sha(x):
    return hashlib.sha256(x).hexdigest()


def seal(r):
    r['uretim'] = 'orion-simulasyon-r7'
    r['sim_iz'] = kurgu._iz(r)
    kurgu._dogrula(r)
    return r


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
