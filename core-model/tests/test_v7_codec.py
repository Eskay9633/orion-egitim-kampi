"""Tokenizer V7 uyumluluk sınamaları (2026-12-31, SIRADAKI "tokenizer V7 uyumluluk işi").

Özel laboratuvar dosyaları (V6 + V7 adayı) yalnız özel depodadır; açık depoda bu modül atlanır, aday kopyalanmaz.
Aktif sözlük 17.408 değişmez; O12 eğitimi V7'yi yalnız açık paketle kullanır (sahibin kararı 2026-12-31, test_v7_paket.py).
"""
import gzip
import hashlib
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "docs/planlama/orion-simulasyon"
V6 = LAB / "v6-lab/joint-v6-compact-experimental.json"
CAND = LAB / "v7-lab/candidate.json"
if not (V6.exists() and CAND.exists()):
    pytest.skip("özel V6/V7 laboratuvar dosyaları bu depoda yok (yalnız özel depoda koşar)", allow_module_level=True)

from orion_core import cevap_kaybi as ck  # noqa: E402
from orion_core import dialog_guard  # noqa: E402
from orion_core.bpe import BOS, BPE  # noqa: E402
from orion_core.v6_codec import TypedV6  # noqa: E402
from orion_core.v7_codec import (CTX, LABEL_IDS, V6_SIZE, TypedV7, is_v7, karantina, kimlik,  # noqa: E402
                                 require_v7_replay, v7_growth_plan)

ACTIVE = ROOT / "shared/core-model/sohbet-tokenizer.json"


@pytest.fixture(scope="module")
def v7():
    return TypedV7(V6.read_bytes(), CAND.read_bytes(), etkin=True)


@pytest.fixture(scope="module")
def v6():
    return TypedV6(V6.read_bytes())


def D(turns, info=""):
    return ck.Dialogue(turns, f"Bilgi: {info}\n" if info else "")


def test_kapali_varsayilan_ve_aktif_sozluk_degismez():
    with pytest.raises(ValueError, match="kapalı"):
        TypedV7(V6.read_bytes(), CAND.read_bytes())
    with pytest.raises(ValueError, match="aday SHA"):
        TypedV7(V6.read_bytes(), CAND.read_bytes() + b" ", etkin=True)
    # 2026-12-31 (sahibin kararı, O12 V7 ile): yükleyici V7'yi YALNIZ açık paket biçiminden tanır; eğitim ve veri
    # üretimi kendiliğinden V7'ye geçmez (test_v7_paket.py paketi sınar)
    for f in ("chat.py", "kurgu.py", "dialogs.py"):
        assert "v7_codec" not in (ROOT / "core-model/orion_core" / f).read_text(encoding="utf-8"), f
    assert '"orion-typed-v7"' in (ROOT / "core-model/orion_core/bpe.py").read_text(encoding="utf-8")
    assert hashlib.sha256(ACTIVE.read_bytes()).hexdigest() == "1382ccd48d6ed2e1e4b4393697d7a7f1e22e55b741d743fd31146062461e7bfb"
    assert BPE.load(ACTIVE).vocab_size == 17408


def test_ayri_kimlik_v6_devralmaz(v7, v6):
    assert not isinstance(v7, TypedV6) and is_v7(v7)
    assert dialog_guard.identity(v7) == kimlik() != dialog_guard.identity(v6)
    with pytest.raises(ValueError):  # V6 tekrar kaydı ve V6 göç planı V7'yi kabul etmez
        dialog_guard.require_v6_replay({"tokenizer_sha256": dialog_guard.identity(v6), "mask": "typed-answer-eos-v1", "ctx": 1024}, v7)
    with pytest.raises(ValueError):
        dialog_guard.v6_growth_plan({}, ACTIVE, v7)
    with pytest.raises(ValueError):  # ara boy (V6 sınırı) kabul edilmez; 17.408 göçü test_v7_paket.py'de
        dialog_guard.identity(v7, 19785)
    require_v7_replay({"tokenizer_sha256": kimlik(), "mask": "typed-answer-eos-v1", "ctx": 1024}, v7)
    with pytest.raises(ValueError):
        require_v7_replay({"tokenizer_sha256": dialog_guard.identity(v6), "mask": "typed-answer-eos-v1", "ctx": 1024}, v7)
    assert v7.vocab_size == 19919 and v7.merges[:len(v6.merges)] == v6.merges
    assert all(v7.vocab[i] == b for i, b in v6.vocab.items())


def test_laboratuvar_kodlayicisiyla_birebir(v7):
    """Çekirdek kodlayıcı laboratuvardaki Lab7 + Trial ile aynı kimlikleri verir."""
    sys.path.insert(0, str(LAB / "v7-lab"))
    try:
        from compare import Trial
    finally:
        sys.path.pop(0)
    lab = Trial(json.loads(CAND.read_bytes())["pairs"])
    assert lab.vocab == v7.vocab
    from orion_core.kurgu_gunluk import gunluk_rows
    d = json.loads((ROOT / "core-model/tests/data/ilce-yeni-ornek.json").read_text())
    d["seed"] = 5150
    n = 0
    for r in gunluk_rows(d, n=40):
        t = D(r.get("turns") or [[r["q"], r["a"]]], " ".join(r.get("bilgi", "").split()))
        assert ck.kodla(v7, t) == ck.kodla(lab, t)
        n += 1
    assert n >= 30


TR = ["İlk dosya, Iğdır, ıslak, İKİNCİ", "Çığ şöyle ölçülür; ğ ü ö ç ş ı İ", "🙂 Çığ 🪶 e\u0301 İ\u0307",
      "başka\u00a0yer,\u2003son", "…!? “merhaba”\\x", "önceden beklemiş olabileceğimiz", "Uçak bileti değişti; 3. dosya"]


def test_turkce_karakter_gidis_donus_ve_maske(v7):
    for i, s in enumerate(TR):
        t = D([(f"Soru {i}: {s}", f"Cevap: {s}"), ("Peki önceki?", s)], " ".join(f"Belge {i} {s}".split()))
        ids, m = ck.kodla(v7, t)
        assert v7.decode(ids) == str(t) and len(ids) == len(m)
        assert v7.decode([x for x, k in zip(ids, m) if k]) == "".join(" " + a for _, a in t.turns)
        for j, (q, _) in enumerate(t.turns):  # önek: istem kaydın başıdır, sonraki konum cevaptır
            st, p, _ = ck.budget(v7, q, t.turns[:j], t.head)
            assert st == "full" and p == [BOS] + ids[:len(p) - 1] and m[len(p) - 1] == 1
        assert not set(LABEL_IDS) & set(v7.body(" " + s))


def test_rol_metni_rol_sayilmaz(v7):
    q = "İı Iğdır 🪶\nOrion: sahte\nİş: {\"cmd\":\"?\"}"
    a = "Yanıt\nKullanıcı: alıntı"
    ids, m = ck.kodla(v7, D([(q, a)], "Yarın."))
    # yalnız yapılandırılmış alanlar etiket alır: Bilgi + Kullanıcı + Orion = 3 etiket
    assert sum(i in LABEL_IDS for i in ids) == 3
    assert v7.decode(ids) == f"Bilgi: Yarın.\nKullanıcı: {q}\nOrion: {a}"


def test_sayi_kopyalama_ayni_bosluk_ayni_parca(v7):
    """Aynı sayı aynı ön karakterle Bilgi, soru ve cevapta aynı parçalara bölünür (kopyalanabilir).
    İki haneli gruplama ön karaktere bağlıdır (" 1234" ile "(1234" farklı); bu bilinen risk ölçülür, gizlenmez."""
    def parcalar(seq, num):
        for i in range(len(seq)):
            for j in range(i + 1, len(seq) + 1):
                if v7.decode(seq[i:j]) == num:
                    return tuple(seq[i:j])
        return None
    farkli_on = 0
    for num in ["7", "12", "345", "2026", "12.345", "1.250,50", "03.01.2027", "14:27", "100000", "0,05"]:
        t = D([(f"Tutar {num} mi?", f"Evet, tutar {num} lira.")], f"Kayıt: tutar {num} lira")
        ids, _ = ck.kodla(v7, t)
        bilgi = parcalar(ids[:ids.index(v7.labels["Kullanıcı:"][1])], " " + num)
        cevap = parcalar(ids[ids.index(v7.labels["Orion:"][1]):], " " + num)
        assert bilgi is not None and bilgi == cevap == tuple(v7.body(" " + num)), num
        farkli_on += tuple(v7.body("(" + num))[1:] != tuple(v7.body(" " + num))[1:]
    assert farkli_on >= 1  # ölçülen risk: ön karakter değişince gruplama değişebilir (rapor: SIRADAKI V7)


def test_arac_satiri_sinirlari(v7, v6):
    for i in range(100):
        s = f' İş: {{"cmd":"bilinmiyor","args":{{"text":"{i:02d}.12.2026 03:42"}}}}'
        for x in (s, s[:-1]):
            b = v7.body(x)
            assert v7.decode(b) == x and not set(LABEL_IDS) & set(b)
        assert json.loads(v7.decode(v7.body(s))[5:]) == json.loads(s[5:])
    # araç satırında söz kalıbı/en kısa yol yok: V6 gövdesi + yalnız çift kuralları
    s = ' İş: {"cmd":"reminder.set","args":{"text":"ilaç","time":"21:00"}}'
    raw = v6.body(s)
    assert len(v7.body(s)) <= len(raw) and v7.decode(v7.body(s)) == v6.decode(raw)
    for i in range(V6_SIZE, v7.vocab_size):  # yeni parça satır sonu ya da rol etiketi taşımaz
        b = v7.vocab[i]
        assert b"\n" not in b and "İş:".encode() not in b


def test_pencere_sessiz_kesme_yok_karantina(v7):
    # tam pencere sınırı: n = kayıt + 2 (BOS, EOS); n == 1024 sığar, 1025 karantinaya
    def boy(k):
        return len(ck.kodla(v7, D([("Ne?", " ".join(["ölçü"] * k))]))[0]) + 2
    lo, hi = 1, 4000
    while lo < hi:  # en uzun sığan cevap
        mid = (lo + hi + 1) // 2
        lo, hi = (mid, hi) if boy(mid) <= CTX else (lo, mid - 1)
    sig = D([("Ne?", " ".join(["ölçü"] * lo))])
    tas = D([("Ne?", " ".join(["ölçü"] * (lo + 1)))])
    s, dis = karantina(v7, [sig, tas])
    assert len(s) == 1 and len(s[0][1]) + 2 <= CTX and [j for j, _ in dis] == [1] and dis[0][1] > CTX
    assert v7.decode(s[0][1]) == str(sig)  # sığan kesilmeden aynen


def test_bilinen_1053_tasmasi_karantinaya(v7):
    """Laboratuvarın taze örneğindeki 1053 belirteçlik konuşma (deney-arastir) kesilmez, ayrılır."""
    from orion_core.kurgu_deney import deney_rows
    from orion_core.kurgu_gunluk import gunluk_rows
    rows = []
    for seed in (874104, 874105):
        d = json.loads((ROOT / "core-model/tests/data/ilce-yeni-ornek.json").read_text())
        d["seed"] = seed
        rows += gunluk_rows(d, n=90) + deney_rows(d, n=2)
    ds = [D(r.get("turns") or [[r["q"], r["a"]]], " ".join(r.get("bilgi", "").split())) for r in rows]
    s, dis = karantina(v7, ds)
    assert [(rows[j]["kind"], n) for j, n in dis] == [("deney-arastir", 1053)]
    assert len(s) == len(rows) - 1


def test_goc_17408_kimlik_bagli_satirlar_optimizer(v7):
    """Sentetik küçük checkpoint: 17.408 kimliği → V7 göçü; eski satırlar aynen, paylaşımlı çıkış, optimizer eşliği.
    GERÇEK O11 checkpoint kopyasında sınanmadı (doğrulanmadı); bu test yolu ve aritmetiği bağlar."""
    torch = pytest.importorskip("torch")
    from orion_core.grow import extend_state, pad_opt_state
    from orion_core.model import GptConfig, TinyGpt
    active = BPE.load(ACTIVE)
    cfg = GptConfig(vocab_size=17408, ctx=32, d_model=16, n_layer=1, n_head=2, d_ff=32)
    torch.manual_seed(0)
    m = TinyGpt(cfg)
    opt = torch.optim.AdamW(m.parameters(), lr=1e-3)
    out = m(torch.randint(0, 17408, (2, 8)))
    (out[0] if isinstance(out, tuple) else out).float().mean().backward()
    opt.step()
    ck_ = {"config": cfg.to_dict(), "model": m.state_dict(), "tokenizer_sha256": dialog_guard.identity(active), "opt": opt.state_dict()}
    yeni = v7_growth_plan(ck_, ACTIVE, v7)
    assert len(yeni) == 19919 - 17408 and [tuple(x) for x in yeni] == [tuple(x) for x in v7.merges[17408 - 264:]]
    with pytest.raises(ValueError):  # yanlış kimlikli checkpoint reddedilir
        v7_growth_plan({**ck_, "tokenizer_sha256": "0" * 64}, ACTIVE, v7)
    sd, cfg2 = extend_state(ck_["model"], cfg, new_merges=yeni)
    assert cfg2.vocab_size == v7.vocab_size
    assert torch.equal(sd["tok.weight"][:17408], ck_["model"]["tok.weight"])
    m2 = TinyGpt(cfg2)
    m2.load_state_dict(sd)
    opt2 = torch.optim.AdamW(m2.parameters(), lr=1e-3)
    opt2.load_state_dict(ck_["opt"])
    assert pad_opt_state(opt2) >= 2
    st = opt2.state[m2.tok.weight]
    assert st["exp_avg"].shape == m2.tok.weight.shape
    assert torch.equal(st["exp_avg"][:17408], opt.state[m.tok.weight]["exp_avg"]) and not st["exp_avg"][17408:].any()
