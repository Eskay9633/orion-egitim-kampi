import hashlib
import pytest
from orion_core import r14 as r
from orion_core.r14_migrate import check_parts

def test_record():
    q='Belediye defterinde sırasıyla ilk sürüm, ikinci sürüm ve başka bir sipariş var. Yalnız ikinci belge imzalı. Hangisi geçerli?'
    assert r.record(q,'Belediye')=='ikinci sürüm'
    assert r.record(q.replace('ikinci belge','birinci belge'),'Belediye')=='ilk sürüm'
    assert r.record(q,'Meteoroloji') is None
    assert r.record(q.replace('ilk sürüm','ikinci sürüm'),'Belediye') is None
    assert r.record(q.replace('imzalı','imzasız'),'Belediye') is None
    assert not r.action('Kasa özel','para').startswith('İş:')


def test_parts(tmp_path):
    file=tmp_path/'source'
    file.write_bytes(b'abcdef')
    parts=[(3,hashlib.sha256(b).hexdigest()) for b in (b'abc',b'def')]
    check_parts(file,parts)
    for content in [b'defabc',b'abcdefg',b'abcde']:
        file.write_bytes(content)
        with pytest.raises(ValueError):
            check_parts(file,parts)
