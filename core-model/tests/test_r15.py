from orion_core.r15 import accepted,gold,replay,generate


def test_izin():
    ok=gold('web','Kıyı klinik çizelgesi')
    assert not accepted(gold('note','Kıyı klinik çizelgesi'),ok)
    assert not accepted(gold('web','Kıyı klinik çizelgesi K110'),ok)
    assert not accepted(ok+'\n'+ok,ok)
    assert not accepted(ok,gold('stop',''))
    assert accepted('İlki','İlk liste.')
    assert not accepted('İlk liste. Yok, ikinci.', 'İlk liste.')
    assert not accepted('3. gün. Komşu haklı.', '3. gün. Komşu yanılıyor.')


def test_ikiz():
    for pair in generate(15177,True,18,set(),set()):
        a,b=pair
        assert a['turns'][:2]==b['turns'][:2]
        assert a['turns'][3][0]==b['turns'][3][0]
        for row in pair:
            ts=row['turns']
            assert replay(row,lambda q,h:ts[len(h)][1])==4
            assert replay(row,lambda q,h:ts[0][1])<4
            assert replay(row,lambda q,h:ts[len(h)][1] if len(h)<3 else 'Yer yok. Uydurma.')==3
