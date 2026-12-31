"""K01/E01 ret izi takas ölçüsü ve K04 öğrenim sinyali: yalnız ölçer; maske cevapları birebir çözer."""
from orion_core.kurgu_deney_kesinti import kesinti_rows
from orion_core.kurgu_deney_u6 import u6_rows
from orion_core.ogrenim_sinyali import olc
from orion_core.ret_izi import degis


def test_k04_maske_cevaplari_birebir_cozer():
    rows = kesinti_rows({"seed": 5, "people": []}, 3) + u6_rows({"seed": 5, "people": []}, 1)
    r = olc(rows)
    assert r["maske"]["dogru"] == len(rows) and r["maske"]["uymadi"] == 0
    assert r["cevap_token"] > 0 and r["imza"] >= 1 and "deney" in r["aile"]
    assert r["tur_konumu"]["son"] > 0 and any(k.startswith("ara") for k in r["tur_konumu"])  # iki turlu U satırları


def _s(kind, cev, ikiz):
    return {"kind": kind, "ikiz_id": ikiz, "turns": [["soru?", cev]]}


def test_e01_takas_yalniz_esdeger_yol_varken():
    ortak = "Bu cevap yirmi karakterden uzun bir ortak cümle A."
    ikinci = "Bu cevap da yirmi karakterden uzun ortak cümle B."
    # A iki dolu anahtar tutuyor (iki turunda), aynı tür/imzadan bir eşi daha var; tür nadir değil
    a = {"kind": "x-y", "ikiz_id": "a", "turns": [["s?", ortak], ["t?", ikinci]]}
    es = {"kind": "x-y", "ikiz_id": "e", "turns": [["s?", ortak], ["t?", ikinci]]}
    dolgu = [_s("x-y", f"dolgu satırı {i} yirmi karakterden uzun", f"d{i}") for i in range(6)]
    iz = [{"kind": "x-z", "ayni": [ortak], "kalip": [], "n": 1}, {"kind": "x-w", "ayni": [ikinci], "kalip": [], "n": 1}]
    r = degis([a, es] + dolgu, iz, esik=0.0)
    assert r["takas"] == 1 and r["net_satir_ust_sinir"] == 1 and r["oneri"] == "dene"
    # eşdeğer yol yoksa (tek imza) çıkarılmaz
    assert degis([a] + dolgu, iz, esik=0.0)["takas"] == 0
    # net kazanç seçilenin %1'inin altındaysa vazgeç
    cok = [_s("x-y", f"dolgu satırı {i} yirmi karakterden uzun", f"c{i}") for i in range(300)]
    assert degis([a, es] + cok, iz)["oneri"] == "vazgeç"
