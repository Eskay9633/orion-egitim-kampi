"""U07 (Simülasyon V6, 5B.4): durum farkı / yan etki kapısı — yalnız denetler, eğitim satırı üretmez.

Bir işlemden önceki ve sonraki kayıt durumu karşılaştırılır: hedefe ulaşması gereken kayıtlar ulaştı mı, değişmesine izin
verilmeyen kayıtlar aynı mı, listede olmayan kayıt eklendi ya da silindi mi. Motorun "tamam" demesine bakılmaz; yalnız iki
durum karşılaştırılır. `kurgu_deney_u6` U03 satırları bu kapıyla bağımsız sınanır (test).
"""
from __future__ import annotations


def denetle(once: dict, sonra: dict, hedef: dict, izinli: set | None = None) -> dict:
    """hedef: {kayıt: istenen değer}; izinli: hedef dışında değişebilecek kayıtlar (yoksa hiçbiri).
    Döner: {tamam, eksik: [kayıt], yan_etki: [kayıt], eklenen: [kayıt], silinen: [kayıt]}"""
    izinli = set(izinli or ()) | set(hedef)
    eksik = sorted(k for k, v in hedef.items() if sonra.get(k) != v)
    yan = sorted(k for k in once if k in sonra and k not in izinli and sonra[k] != once[k])
    eklenen = sorted(set(sonra) - set(once) - izinli)
    silinen = sorted(set(once) - set(sonra))
    return {"tamam": not (eksik or yan or eklenen or silinen), "eksik": eksik, "yan_etki": yan, "eklenen": eklenen,
            "silinen": silinen}
