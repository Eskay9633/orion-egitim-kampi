"""Kasaba denetimi (2026-12-05): bulunan hataların geri gelmemesi için"""
import random
import re
from datetime import date, timedelta

from orion_core.kurgu import _asked_names
from orion_core.kurgu_soz import _is_proper, row_names, vary_row
from orion_core.kurgu_yasam import MONTHS, date_of, wd_of


def test_date_of_is_a_real_calendar_date():
    # sim takvimi 30 günlük aylarla "30 Şubat" yazdırıyordu
    for day in range(1, 1500):
        d = date(2024, 1, 1) + timedelta(days=day - 1)
        assert date_of(day) == f"{d.day} {MONTHS[d.month - 1]}"
        assert wd_of(day) == ["pazartesi", "salı", "çarşamba", "perşembe", "cuma", "cumartesi", "pazar"][d.weekday()]
    assert date_of(60) == "29 Şubat" and date_of(61) == "1 Mart"  # 2024 artık yıl
    assert date_of(366 + 59) == "28 Şubat" and date_of(366 + 60) == "1 Mart"  # 2025'te 29 Şubat yok


def test_asked_names_skip_sentence_initial_word():
    # "Tanıkların ifadeleri…" ad sanılıp metinde varken "metinde yok" etiketi basılıyordu
    assert _asked_names("Tanıkların ifadeleri birbirini tutuyor mu?") == []
    assert _asked_names("Emir defteri hangi tarafı destekliyor?") == []
    assert _asked_names("Merve Zengin kaç yaşında?") == ["Merve Zengin"]
    assert "Şafak" in _asked_names("Selin Kaya nerede oturuyor, Şafak mı?")


def test_opener_lowercases_common_word_keeps_names():
    proper = row_names(["Fener Adası rüzgârlıdır.", "Selin Kaya Şafak'ta oturur."])
    assert not _is_proper("Bunu", proper)
    assert not _is_proper("Komşumuz", proper)
    assert _is_proper("Erzurum'a", proper)
    assert _is_proper("TL", proper)
    assert _is_proper("Fener", proper, "Adası")
    assert _is_proper("Selin", proper, "Kaya")
    row = {"bilgi": "Fener Adası rüzgârlıdır.", "turns": [["Bunu en çok 18 kelimeyle yaz.", "Tamam."]]}
    for s in range(200):
        q = vary_row(row, 40, random.Random(s), 1.0)["turns"][0][0]
        assert not re.search(r"^[^,:]+[,:] Bunu\b", q), q


def test_no_placeholder_or_impossible_date_in_rows():
    from orion_core import kurgu_ilce, kurgu_k2  # noqa: F401  (modüller yüklenebilmeli)
    bad = re.compile(r"\bNone\b|\b(30|31) Şubat\b|\.\.(?!\.)")
    for day in range(1, 1500):
        assert not bad.search(date_of(day))


def test_ifade_pick_is_stable_and_gen_harmony():
    # 2026-12-06: söyleyiş satırın olgularıyla seçilir; ortak rastgele akış tüketilmez
    from orion_core.kurgu_ifade import gen, pick
    opts = ["a", "b", "c"]
    assert pick(opts, 3, "Ayşe", 120) == pick(opts, 3, "Ayşe", 120)
    assert len({pick(opts, d, "x") for d in range(60)}) == 3
    assert gen("Ayşe Kaya") == "Ayşe Kaya'nın"
    assert gen("Murat Ateş") == "Murat Ateş'in"
    assert gen("Kerem Uslu") == "Kerem Uslu'nun"
    assert gen("Selin Ilgaz") == "Selin Ilgaz'ın"
    assert gen("Gül") == "Gül'ün"
