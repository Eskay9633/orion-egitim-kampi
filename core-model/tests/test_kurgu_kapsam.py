import random

from orion_core import kurgu


def test_olay_avansi_sinirli_ve_butun():
    rows = [dict(kind="ilce-goc", turns=[[f"Kim geldi {i}?", f"Kişi {i} geldi."]],
                 olaylar=[f"deneme:goc:{i}"] if i < 8 else []) for i in range(80)]
    rows.extend(dict(kind=f"ilce-tur{i}", turns=[[f"Ne zaman {j}?", f"Gün {i} ve {j}."]])
                for i in range(15) for j in range(20))
    for seed in [7, 17]:
        kept, _, families = kurgu.select(rows, 400, random.Random(seed))
        events = [
            e for r in kept for e in r.get("olaylar", ())]
        assert 4 <= len(events) == len(set(events))
        assert families["ilce"] <= 40
        assert kept == kurgu.select(rows, 400, random.Random(seed))[0]
