"""Aynı bilgiye farklı söyleyiş (2026-12-06; sahibin isteği: "her oturum arasında düzeltme, simülasyon gelişsin").

Öz sınav ve çeşitlilik ölçüsü (cesitlilik.py) bazı ailelerde cevabın 2–5 sabit kalıba yığıldığını gösterdi (kredi 2,
iş 4, kişi 4, acil 5, olay %92 tek kalıp). Model kalıbı ezberler, hesabı/olguyu değil. Burada kalıp, satırın KENDİ
içeriğinden türeyen sabit bir özetle seçilir: ortak rastgele akış tüketilmez (diğer aileler kaymaz), aynı girdi hep
aynı söyleyişi verir. Söyleyişler yalnız biçimi değiştirir; sayılar, adlar ve güvenlik içeriği (112 vb.) aynıdır.
"""
from __future__ import annotations

import zlib


def pick(options: list[str], *key) -> str:
    """Seçeneklerden biri; anahtar (satırın olguları) aynıysa seçim de aynı"""
    h = zlib.crc32("\x1f".join(str(k) for k in key).encode("utf-8"))
    return options[h % len(options)]


def gen(name: str) -> str:
    """İlgi eki, ünlü uyumuyla: Ayşe'nin, Murat'ın, Kerem'in, Ufuk'un, Gül'ün (çok sözcüklü adda son sözcük)"""
    vowels = "aeıioöuü"
    low = name.replace("I", "ı").replace("İ", "i").lower()
    last_v = next((c for c in reversed(low) if c in vowels), "e")
    i = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}[last_v]
    return f"{name}'{'n' if low[-1] in vowels else ''}{i}n"
