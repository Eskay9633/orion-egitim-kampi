"""Kütüphane metinleri (2026-11-30): ağsız ayrıştırma, bölme ve lisans kuralı."""
from orion_core import kutuphane as K

PAGE = """<div class="ws-noexport header">Gezinti: önceki | sonraki</div>
<table><tr><td>künye</td></tr></table>
<p>Kısa satır.</p>
<p>Birinci paragraf: Hasan ile ben aynı evde büyüdük; o benden iki yaş küçüktü ve her şeyi bana sorardı.</p>
<p>İkinci paragraf: Bir sabah ahırda babamın yeni aldığı kaşağıyı gördüm, parlak ve <b>güzel</b>di &amp; yeniydi.</p>
<p>Üçüncü paragraf: Kaşağıyı kırdım, korkudan suçu Hasan'ın üstüne attım ve sustum, kimse bir şey anlamadı.</p>
<p>Dördüncü paragraf: Yıllar geçti, Hasan öldü; ben o yalanı hiç unutamadım ve hep içimde taşıdım.</p>
<p>Beşinci paragraf: Bugün bile o kaşağıyı düşündükçe yüzüm kızarır, çocukluğumun en ağır yükü odur.</p>
<p>Altıncı paragraf: Annem hikâyeyi hiç bilmedi; ben de anlatmaya cesaret edemedim, belki hiç edemem.</p>
<div class="licenseContainer">Bu eser kamu malıdır.</div>"""


def test_paragraphs_strip_navigation_tables_and_short_lines():
    ps = K.paragraphs_from_html(PAGE)
    assert len(ps) == 6
    assert ps[1].endswith("güzeldi & yeniydi.")
    assert all("Gezinti" not in p and "künye" not in p and "kamu malıdır" not in p for p in ps)


def test_split_chapters_gives_three_parts_each():
    ps = K.paragraphs_from_html(PAGE)
    ch = K.split_chapters(ps, 1)
    assert len(ch) == 1 and set(ch[0]["parts"]) == {"baş", "orta", "son"}
    assert sum(len(v) for v in ch[0]["parts"].values()) == 6
    assert ch[0]["parts"]["baş"][0].startswith("Birinci")


def test_pd_rule_uses_death_year_and_requires_text():
    assert K.pd_status(1920, 5000, 2026) == "dogrulandi"
    assert K.pd_status(1955, 5000, 2026) == "dogrulandi"      # 1955 + 70 = 2025 < 2026
    assert K.pd_status(1956, 5000, 2026) == "uygun-degil"     # 2026'da henüz değil
    assert K.pd_status(None, 5000, 2026) == "dogrulanmadi"    # ölüm yılı okunamadı
    assert K.pd_status(1920, 100, 2026) == "dogrulanmadi"     # metin yok
    assert K.pd_status(1920, 5000, 2026, ["Telif_bilgisi_bulunmayan_maddeler"]) == "dogrulanmadi"  # baskı belirsiz
    # sahibin kararı yalnız baskı belirsizliğini kaldırır; ölüm + 70 kuralı yine geçerli
    assert K.pd_status(1920, 5000, 2026, ["Telif_bilgisi_bulunmayan_maddeler"], owner_approved=True) == "dogrulandi"
    assert K.pd_status(1960, 5000, 2026, ["Telif_bilgisi_bulunmayan_maddeler"], owner_approved=True) == "uygun-degil"


def test_died_from_wikidata_claims():
    ent = {"claims": {"P570": [{"mainsnak": {"datavalue": {"value": {"time": "+1920-03-06T00:00:00Z"}}}}]}}
    assert K.died_from_claims(ent) == 1920
    assert K.died_from_claims({}) is None
