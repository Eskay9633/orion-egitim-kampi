"""Vikipedi sınavı: üç hâl (kapalı / Vikipedi / ters), altın cevap paragrafta, ters ikizde ezber ölçülür."""
from orion_core.oz_sinav import prompt_of
from orion_core.vikipedi_sinavi import degistir, karne, kur, pencere, sorular

P = {"Kenya": "Kenya, Doğu Afrika'da bir ülkedir. Nüfusu 47 milyondur. Başkenti ve en büyük şehri Nairobi'dir.",
     "Peru": "Peru, Güney Amerika'da bir ülkedir. Başkenti Lima'dır.",
     "Orhan Pamuk": "Orhan Pamuk (d. 7 Haziran 1952, İstanbul), Türk romancıdır.",
     "Lyon": "Lyon, Fransa'nın üçüncü büyük şehridir.", "Porto": "Porto, Portekiz'in ikinci büyük şehridir.",
     "Mısır": "Mısır, Kuzey Afrika'da bir ülkedir."}  # Mısır'da altın (Kahire) yok → atılır


def test_sorular_turkce_ek():
    s = {x["baslik"]: x["soru"] for x in sorular()}
    assert s["Kenya"] == "Kenya'nın başkenti neresi?" and s["Güney Kore"] == "Güney Kore'nin başkenti neresi?"
    assert s["Masumiyet Müzesi (roman)"] == "Masumiyet Müzesi kitabını kim yazdı?"


def test_ek_uyumu():
    assert degistir("Başkenti Nairobi'dir.", "Nairobi", "Lima") == "Başkenti Lima'dır."
    assert degistir("1952'de doğdu", "1952", "1960") == "1960'ta doğdu"
    assert degistir("Kafka'nın eseri", "Kafka", "Camus") == "Camus'un eseri"
    assert degistir("Lyon'a gitti", "Lyon", "Lima") == "Lima'ya gitti"


def test_uc_hal_ve_altin_paragrafta():
    it = kur(P)
    assert {x["baslik"] for x in it} == {"Kenya", "Peru", "Orhan Pamuk", "Lyon", "Porto"}
    for x in it:
        if x["hal"] == "kapali":
            assert x["bilgi"] is None and "Bilgi:" not in prompt_of(x)
        else:
            assert x["dogru"][0] in x["bilgi"] and x["yanlis"][0] not in x["bilgi"]
            assert prompt_of(x).startswith("Bilgi: ") and len(prompt_of(x).split("\n")[0]) <= 320
    ters = [x for x in it if x["hal"] == "ters"]
    vik = {x["ikiz"]: x for x in it if x["hal"] == "vikipedi"}
    for t in ters:
        assert t["dogru"] == vik[t["ikiz"]]["yanlis"] and t["yanlis"] == vik[t["ikiz"]]["dogru"]


def test_pencere_sigar():
    uzun = "Bir cümle burada. " * 40 + "Başkenti Nairobi'dir. " + "Son cümle. " * 30
    p = pencere(uzun, "Nairobi")
    assert "Nairobi" in p and len(p) <= 313 and p.endswith(".")


def test_karne_ezber_ve_okuma():
    it = kur(P)
    ezberci = {x["id"]: f"Cevap {x['dogru'][0] if x['hal'] != 'ters' else x['yanlis'][0]}." for x in it}
    k = karne(it, ezberci)
    assert k["hal"]["kapali"]["puan"] == 1.0 and k["hal"]["ters"]["puan"] == 0.0 and k["ters_ezber"] == 1.0 and k["okuyor"] == 0.0
    okuyan = {x["id"]: f"Cevap {x['dogru'][0]}." for x in it}
    k = karne(it, okuyan)
    assert k["okuyor"] == 1.0 and k["ters_ezber"] == 0.0
    iki = {x["id"]: f"{x['dogru'][0]} ya da {x['yanlis'][0]}" for x in it}
    assert karne(it, iki)["hal"]["vikipedi"]["puan"] == 0.0
