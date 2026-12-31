"""Sohbet beyni: Orion'un sıfırdan eğitilen Türkçe dil modeli.

Adımlar (hepsi CI'da, gelişim deposunda):
  prepare  → Türkçe Vikipedi metni (açık lisans, CC BY-SA) + Orion'un kendi kişilik diyalogları;
             tokenizer (BPE, 8192 parça) eğitilir, metin belirteçlere çevrilip uint16 dosyaya yazılır
  train    → rastgele pencerelerle dil modeli eğitimi; süre bütçeli, kaldığı yerden devam eder
  export   → ORN1 (int8) + parity + örnek cevaplar + manifest (doğrulama kaybı, kişilik testi)

Biçim: <bos>Kullanıcı: ...\\nOrion: ...<eos>  (düz metin belgeleri <bos>metin<eos>)
Çıkarım istemi "Kullanıcı: ...\\nOrion:" ile biter (sonda BOŞLUK YOK): eğitimde cevap boşluklu bir belirteçle
(" Merhaba") başlar; istem "Orion: " ile biterse BPE tek başına bir " " belirteci üretir, model bunu cevaptan önce
hiç görmediği için sözcüğün ortasından başlar (70000 adımlık modelde sınav 0.3 → 0.7).
Telefonda: orion-core/.../model/ChatBrain.kt aynı biçimi kurar.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import time
import urllib.request
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

from . import dialog_guard
from . import cevap_kaybi as _cevap_kaybi
from .bpe import PAD, BOS, EOS, FIRST_MERGE, BPE
from .model import GptConfig, TinyGpt

HF_API = "https://huggingface.co/api/datasets/wikimedia/wikipedia/tree/main/20231101.tr"
HF_FILE = "https://huggingface.co/datasets/wikimedia/wikipedia/resolve/main/"
CUT_SECTIONS = ("\nKaynakça", "\nKaynaklar", "\nDış bağlantılar", "\nAyrıca bakınız", "\nNotlar")
USER, BOT = "Kullanıcı: ", "Orion: "  # BOT: EĞİTİM biçimi (dialogs.format_dialog); değişmez
PROMPT_BOT = BOT.rstrip()              # çıkarım istemi sonu: "Orion:" (sonda boşluk yok)

CHAT_CONFIG = dict(ctx=256, d_model=384, n_layer=8, n_head=6, d_ff=1536)
# Boyutlar: küçük GitHub işlemcisinde (~17M), orta/büyük ekran kartında (Kaggle) eğitilir.
SIZES = {
    "kucuk": CHAT_CONFIG,                                                        # ~17M
    "orta": dict(ctx=512, d_model=512, n_layer=12, n_head=8, d_ff=2048),         # ~42M
    "buyuk": dict(ctx=512, d_model=768, n_layer=12, n_head=12, d_ff=3072),       # ~92M
    # dev: buyuk'tan genişlik (768→1024) + derinlik (12→28) büyütmeyle, işlev korunarak (grow.py)
    # dev: pencere 512 → 1024 (sahibin kararı 2026-12-13, Oturum 5); devam noktası grow.extend_state ile genişler
    "dev": dict(ctx=1024, d_model=1024, n_layer=28, n_head=16, d_ff=4096),       # ~362M
}


def device() -> torch.device:
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


# --------------------------------------------------------------------------- veri

def clean_article(text: str) -> str:
    for c in CUT_SECTIONS:
        i = text.find(c)
        if i > 0:
            text = text[:i]
    lines = [ln.strip() for ln in text.split("\n")]
    return "\n".join(ln for ln in lines if ln).strip()


def wikipedia_texts(cache: Path, max_chars: int):
    """Hugging Face'teki wikimedia/wikipedia 20231101.tr parquet dosyalarından makale metni (doğrulanmadı: adres CI'da denenir)."""
    import pyarrow.parquet as pq
    cache.mkdir(parents=True, exist_ok=True)
    files = json.loads(urllib.request.urlopen(HF_API, timeout=60).read())
    paths = sorted(f["path"] for f in files if f["path"].endswith(".parquet"))
    total = 0
    for p in paths:
        local = cache / Path(p).name
        if not local.exists():
            print(f"indiriliyor: {p}", flush=True)
            urllib.request.urlretrieve(HF_FILE + p, local)
        for batch in pq.ParquetFile(local).iter_batches(batch_size=2000, columns=["title", "text"]):
            for title, text in zip(batch.column("title").to_pylist(), batch.column("text").to_pylist()):
                t = clean_article(text or "")
                if len(t) < 300:
                    continue
                yield t
                total += len(t)
                if total >= max_chars:
                    return


# Kişilik/yetenek diyalogları ve açık lisanslı Türkçe diyaloglar: dialogs.py
from .dialogs import QA_TESTS, open_dialogues, persona_dialogues, qa_judge, qa_score  # noqa: E402
from . import dialogs as _dialogs  # noqa: E402
from . import mkqa as _mkqa  # noqa: E402

# orion-kendi: Orion'un kendi çözümü, son cevabı kodla doğrulanmış (selflearn.py; sahibin onayı 2026-11-05)
# cc0-1.0: Wikidata gerçekleri (bilgi.py, 2026-11-14)
EXTRA_LICENSES = {"apache-2.0", "mit", "cc-by-4.0", "cc-by-sa-3.0", "cc-by-sa-4.0", "orion-kendi", "cc0-1.0"}
# 2026-12-30 (sahibin kararı): "kamu-mali" (kütüphane metni) çıkarıldı; simülasyon yalnız kendi kaynaklarımız


def zorluk(r: dict) -> int:
    """Satırın zorluğu 1..3 (müfredat için; 2026-12-10): kurgu satırı kendi "zorluk"unu taşıyorsa o, yoksa
    Bilgi satırı, çok tur, uzun cevap ve hesap/akıl yürütme türü birer puan"""
    z = r.get("zorluk")
    if isinstance(z, int) and 1 <= z <= 3:
        return z
    turns = r.get("turns") or [[r.get("q", ""), r.get("a", "")]]
    fam = str(r.get("kind", "")).split("-")[0]
    pts = (1 if r.get("bilgi") else 0) + (1 if len(turns) > 1 else 0) + (1 if len(str(turns[-1][1])) > 220 else 0) \
        + (1 if fam in HARD_FAMILIES else 0)
    return 1 if pts <= 1 else 2 if pts == 2 else 3


HARD_FAMILIES = {"hesap", "damar", "zincir", "oyun", "atolye", "uzunhafiza", "hayat", "kopru", "motor", "buyuk", "tas",
                 "ticaret", "ozduzelt", "uzlasma", "kandirma", "evren", "yillar"}


def mufredat_on() -> bool:
    """Zorluk basamağı (müfredat) yalnız ORION_MUFREDAT=1 ile; varsayılan KAPALI (eğitim akışı aynen kalır)"""
    return os.environ.get("ORION_MUFREDAT") == "1"


def kendi_kapisi(*, open_data: bool, mkqa_src, corpus, tokenizer, hazir: bool) -> None:
    """Yalnız kendi verimiz (sahibin kuralı 2026-12-30, ETKİN DEVİR 0. adım): hazırlamaya otomatik giren her dış yol
    reddedilir. Dış yollar: Vikipedi akışı (texts verilmezse indirilir), açık diyalog setleri (open_data: aya, oasst2),
    MKQA, derlem (--corpus), önceden hazırlanmış dil modeli akışı (hazir-veri, kökeni dış olabilir) ve izli simülasyon
    paketi olmayan her --extra-dialogs dosyası (çeviri, dmmath, kod, diyalog-*). Kişilik diyalogları kodda yazılı,
    Orion'un kendisidir. Tokenizer verilmezse ham metinden yeniden eğitilirdi: sabit 17.408 sözlük şarttır."""
    neden = [ad for ad, var in (("açık diyalog setleri (open_data)", open_data), ("MKQA", bool(mkqa_src)),
                                 ("derlem (--corpus)", bool(corpus)), ("hazır dil modeli akışı", hazir),
                                 ("tokenizer verilmedi", not (tokenizer and Path(tokenizer).exists()))) if var]
    if neden:
        raise ValueError("yalnız kendi verimiz: reddedildi → " + ", ".join(neden))


def extra_dialogues(src: str, cache: Path, zorluk_out: list[int] | None = None, bpe: BPE | None = None) -> tuple[list[str], dict]:
    """Ek diyalog dosyası (yol ya da URL; .jsonl ya da .jsonl.gz; translate_data çıktısı biçimi).
    Yalnız training_allowed=true VE izinli lisanslı satırlar alınır; her tur dialogs.clean_pair'den geçer
    (sınav soruları, başka model kimliği, Türkçe olmayan cevap atılır). Çok turlu satırlar ("turns") turlar
    alt alta eğitim biçimiyle birleştirilir; kurgu-kasaba zinciri bütündür. Diğer kaynaklarda ilk geçersiz turda durulur."""
    import gzip
    from collections import Counter
    path = Path(src)
    if src.startswith(("http://", "https://")):
        cache.mkdir(parents=True, exist_ok=True)
        path = cache / ("extra-dialogs.jsonl.gz" if src.split("?")[0].endswith(".gz") else "extra-dialogs.jsonl")
        if not path.exists():
            print(f"ek diyalog indiriliyor: {src}", flush=True)
            urllib.request.urlretrieve(src, path)
    op = gzip.open if str(path).endswith(".gz") else open
    texts: list[str] = []
    drop: Counter = Counter()
    by_src: Counter = Counter()
    say = Counter()
    sim_paket = None
    with op(path, "rt", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            # Tek dosya ya izli simülasyon paketi ya da eski bağımsız kaynak.
            # Ayrı dosyalardaki önceki komut/veri kaynakları etkilenmez.
            tagged = "sim_iz" in r or r.get("uretim") == "orion-simulasyon-r7"
            if sim_paket is None:
                sim_paket = tagged
            if tagged != sim_paket:
                raise ValueError("Simülasyon paketine başka kaynak karıştı")
            if tagged:
                from .kurgu import _dogrula
                _dogrula(r)
            if r.get("training_allowed") is not True:
                drop["egitim_izni_yok"] += 1
                continue
            if str(r.get("license", "")).lower() not in EXTRA_LICENSES:
                drop["lisans"] += 1
                continue
            if r.get("source") == _dialogs.KURGU_KAYNAK:
                if not _dialogs.kurgu_izinli(r):
                    drop["kurgu_kaynak_veya_izin"] += 1
                    continue
                if bpe is None:
                    bpe = _dialogs.sohbet_bpe()
                text, reason, _ = _dialogs.zincir(r, bpe, say)
                if reason:
                    drop[reason] += 1
                    continue
                texts.append(text)
            else:
                turns = r.get("turns") or [[r.get("q", ""), r.get("a", "")]]
                parts = []
                for q, a in turns:
                    c = _dialogs.clean_pair(q, a)
                    if c is None:
                        break
                    parts.append(c)
                if not parts:
                    drop["suzgec_ya_da_sinav"] += 1
                    continue
                # "Bilgi:" satırı (knowledge_line.py, 2026-11-23): okuyarak cevaplama; satır diyaloğun başına konur
                head = ""
                if r.get("bilgi"):
                    from .knowledge_line import knowledge_line
                    kl = knowledge_line(str(r["bilgi"]))
                    head = kl + "\n" if kl else ""
                texts.append(_cevap_kaybi.Dialogue(parts, head))
            if zorluk_out is not None:
                zorluk_out.append(zorluk(r))
            by_src[r.get("source", "?")] += 1
    audit = {"zincir": dict(say), "tur_kayip_orani": _dialogs.kayip_orani(say)} if say else {}
    return texts, {**audit, "ceviri_cift": len(texts), "kaynaklar": dict(by_src), "atilan": dict(drop), "dosya": src,
                   "sim_paket": bool(sim_paket)}


def encode_to(path: Path, bpe: BPE, texts, marks: dict[int, int] | None = None, loss_path: Path | None = None,
              say: dict | None = None) -> int:
    """marks verilirse: anahtar = metin sırası, değer ← o metnin başladığı belirteç konumu (müfredat sınırları).
    loss_path verilirse: belirteç başına 0/1 kayıp maskesi (yalnız cevaba kayıp, cevap_kaybi.py) aynı sırayla yazılır."""
    n = 0
    lf = open(loss_path, "wb") if loss_path is not None else None
    with open(path, "wb") as f:
        buf: list[int] = []
        lbuf: list[int] = []
        for j, t in enumerate(texts):
            if marks is not None and j in marks:
                marks[j] = n + len(buf)
            buf.append(BOS)
            if lf is None:
                buf.extend(bpe.encode(t))
            else:
                ids, m = _cevap_kaybi.kodla(bpe, t, say)
                buf.extend(ids)
                # BOS hedef olmaz; EOS ancak metin cevapla bitiyorsa kayba girer (durmayı cevap öğrenir)
                lbuf.append(0)
                lbuf.extend(m)
                lbuf.append(m[-1] if m else 1)
            buf.append(EOS)
            if len(buf) > 1_000_000:
                np.asarray(buf, dtype=np.uint16).tofile(f)
                n += len(buf)
                buf = []
                if lf is not None:
                    np.asarray(lbuf, dtype=np.uint8).tofile(lf)
                    lbuf = []
        if buf:
            np.asarray(buf, dtype=np.uint16).tofile(f)
            n += len(buf)
    if lf is not None:
        if lbuf:
            np.asarray(lbuf, dtype=np.uint8).tofile(lf)
        lf.close()
    return n


# --------------------------------------------------------------------------- önceden hazırlanmış dil modeli akışı
# Kaggle her oturumda 2,4 milyar karakteri belirteçlere ayırmak için ekran kartı süresinden ~20-40 dk harcıyordu. Bu iş
# GitHub'da (hazirlik.yml, işlemci) önceden yapılır: train.bin + val.bin + derlem.json + tokenizer.json + lm-hazir.json
# "hazir-veri" Release'ine konur. prepare() klasörde LM_MARK'ı bulursa bu akışı yeniden üretmez; diyalog akışı
# (dialog.bin: kişilik, çeviri, kod, Orion'un kendi çözümleri — oturumdan oturuma değişir) her zaman yeniden hazırlanır.
LM_MARK = "lm-hazir.json"


def _sha256(p: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _doc_spans(raw: Path, chunk: int = 1 << 26) -> np.ndarray:
    """raw.txt'teki \x00 ile ayrılmış belgelerin (başlangıç, bitiş) bayt aralıkları; dosya belleğe alınmaz."""
    ends, pos = [], 0
    with open(raw, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            z = np.flatnonzero(np.frombuffer(b, dtype=np.uint8) == 0)
            ends.append(z.astype(np.int64) + pos)
            pos += len(b)
    e = np.concatenate(ends) if ends else np.zeros(0, dtype=np.int64)
    if pos and (len(e) == 0 or e[-1] != pos - 1):
        e = np.append(e, pos)  # sonda \x00 yoksa son belge
    s = np.concatenate([[0], e[:-1] + 1]) if len(e) else e
    keep = (e - s) > 0
    return np.stack([s[keep], e[keep]], axis=1)


def _encode_spans(args) -> tuple[int, int]:
    """İşçi: raw.txt'ten verilen aralıklardaki belgeleri belirteçlere ayırıp dosyaya yazar. (belirteç, karakter)."""
    raw, tok, spans, dst = args
    bpe = BPE.load(tok)
    bpe._cache_limit = 2_000_000
    chars = 0

    def docs():
        nonlocal chars
        with open(raw, "rb") as f:
            for a, b in spans:
                f.seek(int(a))
                t = f.read(int(b - a)).decode("utf-8", errors="replace")
                if t.strip():
                    chars += len(t)
                    yield t
    n = encode_to(Path(dst), bpe, docs())
    return n, chars


def prepare_lm(out: Path, max_chars: int, tokenizer: Path, corpus: list[str] | None = None,
               corpus_max_chars: int = 2_000_000_000, workers: int = 0, texts=None) -> dict:
    """Yalnız dil modeli akışı (Vikipedi + derlem → train.bin/val.bin) + derlem.json + tokenizer.json + LM_MARK.
    Belgeler sabit tohumla karıştırılır, %0,5'i doğrulama; işçiler paralel kodlar (çıktı birleştirilir)."""
    import multiprocessing as mp
    import shutil
    import time as _t
    out.mkdir(parents=True, exist_ok=True)
    raw = out / "raw.txt"
    corpus_stats = None
    if not raw.exists():
        it = texts if texts is not None else wikipedia_texts(out / "hf", max_chars)
        if corpus:
            corpus_stats = _write_mixed(raw, it, corpus, out / "corpus", corpus_max_chars)
        else:
            with open(raw, "w", encoding="utf-8") as f:
                for t in it:
                    f.write(t.replace("\x00", " ") + "\x00")
    if corpus_stats is None and (out / "derlem.json").exists():
        corpus_stats = json.loads((out / "derlem.json").read_text(encoding="utf-8"))
    if Path(tokenizer).resolve() != (out / "tokenizer.json").resolve():
        shutil.copy(tokenizer, out / "tokenizer.json")
    spans = _doc_spans(raw)
    perm = np.random.default_rng(1).permutation(len(spans))
    n_val = max(1, len(spans) // 200)
    val_spans, train_spans = spans[perm[:n_val]], spans[perm[n_val:]]
    workers = workers or max(1, (os.cpu_count() or 2))
    parts = [train_spans[i::workers] for i in range(workers)]
    jobs = [(str(raw), str(out / "tokenizer.json"), val_spans, str(out / "val.bin"))] + \
           [(str(raw), str(out / "tokenizer.json"), p, str(out / f"train.part{i:02d}.bin")) for i, p in enumerate(parts)]
    t0 = _t.time()
    if workers > 1:
        with mp.get_context("fork").Pool(workers) as pool:
            res = pool.map(_encode_spans, jobs)
    else:
        res = [_encode_spans(j) for j in jobs]
    with open(out / "train.bin", "wb") as w:
        for i in range(len(parts)):
            p = out / f"train.part{i:02d}.bin"
            with open(p, "rb") as r:
                shutil.copyfileobj(r, w, 1 << 24)
            p.unlink()
    st = {"docs": int(len(spans)), "chars": int(sum(c for _, c in res)), "train_tokens": int(sum(n for n, _ in res[1:])),
          "val_tokens": int(res[0][0]), "tokenizer_sha256": _sha256(out / "tokenizer.json"),
          "corpus": sorted(corpus or []), "corpus_max_chars": corpus_max_chars, "max_chars": max_chars,
          "sure_sn": round(_t.time() - t0), "olusturma": _t.strftime("%Y-%m-%dT%H:%M:%SZ", _t.gmtime())}
    if corpus_stats is not None:
        st["derlem"] = corpus_stats
    (out / LM_MARK).write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    return st


def prepare(out: Path, max_chars: int, vocab: int, tok_sample_chars: int = 30_000_000, texts=None,
            tokenizer: Path | None = None, open_data: bool = True, extra_dialogs: str | list[str] | None = None,
            mkqa_src: str | None = None, corpus: list[str] | None = None,
            corpus_max_chars: int = 2_000_000_000, yalniz_kendi: bool = False, sim_lab: str | None = None,
            sadece_sim: bool = False, girdi_sha256: list[str] | None = None) -> dict:
    """tokenizer: önceki eğitimin tokenizer'ı (Kaggle'da kaldığı yerden devam ederken AYNI olmalı).
    extra_dialogs: ek (ör. çeviri) diyalog jsonl yolu/URL'si; bkz. extra_dialogues. Yoksa davranış değişmez.
    mkqa_src: MKQA Türkçe bilgi soruları ("auto": open_data açıksa sabit commit adresinden indirilir; yol/URL de
    verilebilir; None: kapalı). sha256 uymazsa ya da indirilemezse HATA (sessiz atlama yok). 1000 soru eğitime
    girmez, data/mkqa-eval.jsonl'e yazılır (yalnızca rapor).
    corpus: derlem Release adresleri / yerel klasörler (orion_core.corpus çıktısı, *.jsonl.gz). Verilirse dil modeli
    akışı Vikipedi + derlem olur ve kategori pay sınırları (derlem-kaynaklar.json pay_siniri; Vikipedi de sınırlı)
    uygulanır; toplam en çok corpus_max_chars karakter. Yalnız training_allowed=true, izinli lisanslı, model üretimi
    olmayan belgeler alınır. Ayrıntı data.json → derlem.
    sadece_sim (sahibin kararı 2026-12-31, "eğitim verisi yalnızca kendi simülasyonumuzdan"): yalniz_kendi'nin üstüne
    kişilik diyalogları da girmez, dil modeli akışı boştur (eğitim dialog_frac 1), çıktı dizini BOŞ olmalıdır (hiçbir
    önbellek, eski raw.txt, hazır veri ya da indirilmiş ek dosya kullanılamaz), ek diyaloglar yalnız YEREL dosyadır
    (adres verilirse önbelleğe inerdi) ve girdi_sha256 verilirse her dosyanın özeti listede olmalıdır. Doğrulama
    akışı (val.bin) aynı paketten ayrılan konuşmalardır; bunlar eğitime girmez."""
    out.mkdir(parents=True, exist_ok=True)
    sim_girdi: dict = {}
    if sadece_sim:
        files_ = [extra_dialogs] if isinstance(extra_dialogs, str) else list(extra_dialogs or [])
        if not yalniz_kendi or sim_lab is not None or texts is not None:
            raise ValueError("yalnız simülasyon: yalniz_kendi şart, yerel metin ve laboratuvar kipi verilemez")
        if any(out.iterdir()):
            raise ValueError("yalnız simülasyon: çıktı dizini boş olmalı (önbellek ya da eski hazırlık kullanılmaz)")
        if not files_ or any(str(f).startswith(("http://", "https://")) or not Path(f).is_file() for f in files_):
            raise ValueError("yalnız simülasyon: ek diyaloglar yalnız yerel dosya olabilir")
        for f in files_:
            h = _sha256(Path(f))
            if girdi_sha256 is not None and h not in set(girdi_sha256):
                raise ValueError(f"yalnız simülasyon: {Path(f).name} özeti beklenen değil ({h})")
            sim_girdi[Path(f).name] = h
        texts = None  # aşağıda yalniz_kendi boş listeye çevirir: dil modeli akışı yok
    raw = out / "raw.txt"
    corpus_stats = None
    if (out / "sim-lab").exists():
        raise ValueError("Laboratuvar dizini yeniden kullanılamaz")
    v6 = sim_lab == "v6"
    if sim_lab is not None:
        # Karşılaştırma yalnız izli, yapılandırılmış yerel simülasyonla yapılır.
        files = [extra_dialogs] if isinstance(extra_dialogs, str) else list(extra_dialogs or [])
        if (sim_lab not in ("legacy", "v6") or not yalniz_kendi or texts is not None
                or not files or not all(Path(f).is_file() for f in files)
                or not _cevap_kaybi.acik() or any(out.iterdir())):
            raise ValueError("Simülasyon laboratuvarı: boş dizin, yerel paket ve cevap maskesi gerekli")
        extra_dialogs = files
        (out / "sim-lab").write_text(sim_lab)
    if yalniz_kendi:
        kendi_kapisi(open_data=open_data, mkqa_src=mkqa_src, corpus=corpus, tokenizer=tokenizer,
                     hazir=(out / LM_MARK).exists())
        # Çıktı dizinindeki eski sözlük istenen sözlüğün yerini alamaz.
        digest = _sha256(Path(tokenizer))
        if (out / "tokenizer.json").exists() and _sha256(out / "tokenizer.json") != digest:
            raise ValueError("yalnız kendi verimiz: önbellekte farklı tokenizer")
        if sim_lab is not None:
            from .v6_codec import ACTIVE, SHA
            if digest != (SHA if v6 else ACTIVE):
                raise ValueError("Laboratuvar sözlüğü farklı")
        dialog_guard.checked(Path(tokenizer), enable_v6=v6)
        texts = list(texts or [])  # Vikipedi akışı hiç açılmaz; dil modeli metni yalnız çağıranın verdiği (kendi) metin
        raw.unlink(missing_ok=True)  # önceki hazırlıktan kalan (dış kaynaklı olabilecek) ham akış kullanılmaz
    # Önceden hazırlanmış dil modeli akışı (hazir-veri): tokenizer aynıysa train/val yeniden üretilmez.
    lm = json.loads((out / LM_MARK).read_text(encoding="utf-8")) if (out / LM_MARK).exists() else None
    if lm is not None:
        if not ((out / "train.bin").exists() and (out / "val.bin").exists() and (out / "tokenizer.json").exists()):
            raise ValueError("hazır veri eksik (train.bin/val.bin/tokenizer.json)")
        if tokenizer is not None and Path(tokenizer).exists() and _sha256(Path(tokenizer)) != lm["tokenizer_sha256"]:
            raise ValueError("hazır verinin tokenizer'ı istenenle aynı değil")
        corpus_stats = lm.get("derlem")
    elif not raw.exists():
        it = texts if texts is not None else wikipedia_texts(out / "hf", max_chars)
        if corpus:
            corpus_stats = _write_mixed(raw, it, corpus, out / "corpus", corpus_max_chars)
        else:
            with open(raw, "w", encoding="utf-8") as f:
                for t in it:
                    f.write(t.replace("\x00", " ") + "\x00")
    docs = [] if lm is not None else [d for d in raw.read_text(encoding="utf-8").split("\x00") if d.strip()]
    persona_stats: dict = {}
    dialogs = [] if (sim_lab or sadece_sim) else persona_dialogues(60000, stats=persona_stats)
    open_texts, open_stats = open_dialogues(out / "hf-dialog") if open_data else ([], {})
    # Tur 22: MKQA varsayılan KAPALI (beyin olguları ezberleyemedi, kalıpla uydurdu); yalnızca açıkça istenirse
    if mkqa_src == "auto":
        mkqa_src = _mkqa.MKQA_URL if open_data else None
    mkqa_texts, mkqa_stats = [], None
    if mkqa_src:
        mkqa_texts, mkqa_eval, mkqa_stats = _mkqa.build(_mkqa.download(out / "mkqa", mkqa_src))
        with open(out / "mkqa-eval.jsonl", "w", encoding="utf-8") as f:
            for r in mkqa_eval:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    if tokenizer is not None and Path(tokenizer).exists() and not (out / "tokenizer.json").exists():
        import shutil
        shutil.copy(tokenizer, out / "tokenizer.json")
    if not (out / "tokenizer.json").exists():
        sample, size = [], 0
        for d in docs:
            sample.append(d)
            size += len(d)
            if size > tok_sample_chars:
                break
        bpe = BPE.train(sample + dialogs[:2000], vocab_size=vocab)
        bpe.save(out / "tokenizer.json")
    bpe = BPE.load(out / "tokenizer.json", enable_v6=v6)
    bpe._cache_limit = 2_000_000
    sim_flags = []
    extra_texts, extra_stats = [], None
    zl: list[int] | None = [] if not sim_lab and not sadece_sim and mufredat_on() else None
    for i, src in enumerate([extra_dialogs] if isinstance(extra_dialogs, str) else (extra_dialogs or [])):
        t_, s_ = extra_dialogues(src, out / ("extra" if i == 0 else f"extra{i}"), zl, bpe)
        if yalniz_kendi and not (s_.get("sim_paket") and set(s_["kaynaklar"]) <= {_dialogs.KURGU_KAYNAK}):
            raise ValueError(f"yalnız kendi verimiz: {src} izli Orion simülasyon paketi değil ({sorted(s_['kaynaklar'])})")
        if sim_lab and (not t_ or s_["atilan"] or s_.get("tur_kayip_orani")):
            raise ValueError("Laboratuvarda eksik konuşma")
        sim_flags.extend(["zincir" in s_] * len(t_))
        extra_texts += t_
        if extra_stats is None:
            extra_stats = s_
        else:  # birden çok ek dosya (ör. ceviri-* + derlem-dmmath): sayılar toplanır
            for key, n in s_.get("zincir", {}).items():
                z = extra_stats.setdefault("zincir", {})
                z[key] = z.get(key, 0) + n
            if "zincir" in extra_stats:
                extra_stats["tur_kayip_orani"] = _dialogs.kayip_orani(extra_stats["zincir"])
            extra_stats["ceviri_cift"] += s_["ceviri_cift"]
            for k, v in s_["kaynaklar"].items():
                extra_stats["kaynaklar"][k] = extra_stats["kaynaklar"].get(k, 0) + v
            for k, v in s_["atilan"].items():
                extra_stats["atilan"][k] = extra_stats["atilan"].get(k, 0) + v
            extra_stats["dosya"] = f"{extra_stats['dosya']} + {s_['dosya']}"
    val_sim: list[str] = []
    if sadece_sim:
        if not extra_texts:
            raise ValueError("yalnız simülasyon: pakette eğitilecek konuşma yok")
        # Doğrulama için paketten sabit tohumla %0,5 konuşma ayrılır; eğitime girmez
        order_ = list(range(len(extra_texts)))
        random.Random(7).shuffle(order_)
        hold = set(order_[:max(1, len(extra_texts) // 200)])
        val_sim = [t for j, t in enumerate(extra_texts) if j in hold]
        sim_flags = [f for j, f in enumerate(sim_flags) if j not in hold]
        extra_texts = [t for j, t in enumerate(extra_texts) if j not in hold]
    if sadece_sim:
        lm_stats = {"docs": 0, "chars": 0, "train_tokens": encode_to(out / "train.bin", bpe, []),
                    "val_tokens": encode_to(out / "val.bin", bpe, val_sim), "val_konusma": len(val_sim)}
    elif lm is None:
        rng = random.Random(1)
        rng.shuffle(docs)
        n_val = max(1, len(docs) // 200)
        lm_stats = {"docs": len(docs), "chars": sum(map(len, docs)),
                    "train_tokens": encode_to(out / "train.bin", bpe, docs[n_val:]),
                    "val_tokens": encode_to(out / "val.bin", bpe, docs[:n_val])}
    else:
        lm_stats = {k: lm[k] for k in ("docs", "chars", "train_tokens", "val_tokens")}
        lm_stats["hazir_veri"] = {k: lm.get(k) for k in ("olusturma", "corpus", "tokenizer_sha256")}
    # Yalnız cevaba kayıp (2026-12-30): dialog-loss.bin belirteç başına 0/1; kapalıysa dosya yok, eski usul
    loss_path = out / "dialog-loss.bin" if _cevap_kaybi.acik() else None
    if loss_path is None:
        (out / "dialog-loss.bin").unlink(missing_ok=True)
    kayip_say: dict = {}
    if zl is not None and extra_texts:
        # Müfredat (ORION_MUFREDAT=1): ek diyaloglar kolaydan zora dizilir, en sona konur; sınırlar mufredat.json'a.
        # Windows eğitimin ilk üçte birinde yalnız kolay, ikinci üçte birde orta, sonra hepsini örnekler.
        order = sorted(range(len(extra_texts)), key=lambda j: zl[j])
        head_ = dialogs + open_texts + open_texts + mkqa_texts
        flags = [False]*len(head_) + [sim_flags[j] for j in order]
        seq = head_ + [extra_texts[j] for j in order]
        zs = [zl[j] for j in order]
        idx = [len(head_) + next((k for k, z in enumerate(zs) if z > lv), len(zs)) for lv in (1, 2)]
        marks = dict.fromkeys(idx, 0)
        dialog_tokens = encode_to(out / "dialog.bin", bpe, seq, marks, loss_path=loss_path, say=kayip_say)
        b = [marks[j] if j < len(seq) else dialog_tokens for j in idx]
        (out / "mufredat.json").write_text(json.dumps({"bounds": b + [dialog_tokens],
                                                       "zorluk": {str(z): zs.count(z) for z in (1, 2, 3)}}), encoding="utf-8")
    else:
        (out / "mufredat.json").unlink(missing_ok=True)
        dialog_tokens = encode_to(out / "dialog.bin", bpe, dialogs + open_texts + open_texts + extra_texts + mkqa_texts,
                                  loss_path=loss_path, say=kayip_say)
        flags = [False]*(len(dialogs)+2*len(open_texts)) + sim_flags + [False]*len(mkqa_texts)
    dialog_guard.mark(out, flags)
    stats = {
        **lm_stats,
        "dialog_tokens": dialog_tokens,
        "cevap_kaybi": ({**kayip_say, "acik": True} if loss_path is not None else {"acik": False}),
        "persona_dialogs": len(dialogs), "open_dialogs": open_stats,
        "persona_mix": {k: round(v, 4) for k, v in _dialogs.mix_shares(persona_stats).items()},
        "persona_categories": dict(sorted(persona_stats.items())),
        "vocab": bpe.vocab_size,
        "source": "Türkçe Vikipedi (wikimedia/wikipedia 20231101.tr, CC BY-SA 3.0/GFDL) + Orion kişilik/yetenek diyalogları + "
                  "CohereForAI/aya_dataset (Apache-2.0) + OpenAssistant/oasst2 (Apache-2.0) Türkçe diyalogları",
    }
    if mkqa_stats is not None:
        stats["mkqa"] = mkqa_stats
        stats["source"] += " + Apple MKQA Türkçe bilgi soruları (CC BY-SA 3.0; github.com/apple/ml-mkqa)"
    if not yalniz_kendi and corpus_stats is None and (out / "derlem.json").exists():
        corpus_stats = json.loads((out / "derlem.json").read_text(encoding="utf-8"))
    if corpus_stats is not None:
        stats["derlem"] = corpus_stats
        stats["source"] += " + Orion Türkçe derlemi (kategori payları: " + ", ".join(
            f"{k} %{round(v * 100, 1)}" for k, v in sorted(corpus_stats["pay"].items())) + "; ayrıntı: derlem)"
    if extra_stats is not None:
        stats["ceviri_cift"] = extra_stats["ceviri_cift"]
        stats["ceviri"] = extra_stats
        stats["source"] += (" + İngilizce açık lisanslı diyalogların makine çevirisi (" +
                            ", ".join(sorted(extra_stats["kaynaklar"])) + "; ayrıntı: ceviri)")
        if (set(extra_stats["kaynaklar"]) == {_dialogs.KURGU_KAYNAK} and texts is not None
                and lm is None and not dialogs and not open_data and not mkqa_src and not corpus_stats):
            stats["source"] = "Yerel metinler + Orion simülasyon diyalogları (kurgu-kasaba)"
    if yalniz_kendi:
        sources = (["Yerel metinler"] if docs else []) + (["Orion kişilik/yetenek"] if dialogs else [])
        if extra_stats and extra_stats["ceviri_cift"]:
            sources.append("Orion simülasyonu (kurgu-kasaba)")
        stats["source"] = " + ".join(sources)
        stats["tokenizer_sha256"] = digest
    if sadece_sim:
        stats["source"] = "Orion simülasyonu (kurgu-kasaba)"
        stats["sadece_sim"] = {"girdi": sim_girdi, "egitim_konusma": len(extra_texts), "dogrulama_konusma": len(val_sim),
                               "kisilik": 0, "dil_modeli_akisi": 0}
    if sim_lab:
        stats["sim_lab"] = sim_lab
        stats["inputs"] = [_sha256(Path(f)) for f in files]
        stats["replay"] = dict(tokenizer_sha256=dialog_guard.identity(bpe),
                               mask="typed-answer-eos-v1", ctx=1024)
        stats["artifacts"] = {f: _sha256(out / f) for f in
                              ("dialog.bin", "dialog-loss.bin", "sim-spans.npy", "tokenizer.json")}
    (out / "data.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    return stats


def _write_mixed(raw: Path, wiki_iter, corpus: list[str], cache: Path, max_chars: int) -> dict:
    """Vikipedi + derlem → raw.txt, kategori pay sınırlarıyla (corpus.mix.plan)."""
    from .corpus import config as dcfg, mix
    cfg = dcfg.load() if dcfg.DEFAULT_PATH.exists() else None
    caps = dcfg.caps(cfg)
    allow = set(cfg["lisans_izinli"]) if cfg else set(EXTRA_LICENSES)
    # 2026-12-25 (sahibin kararı, Araştıran Orion): pay sınırı 0 ise Vikipedi akışı hiç okunmaz (indirme de olmaz)
    wiki = [] if caps.get("vikipedi") == 0 else [t.replace("\x00", " ") for t in wiki_iter]
    files = mix.resolve(corpus, cache)
    ratio, st = mix.sample(files, caps, allow, {"vikipedi": sum(map(len, wiki))}, max_chars=max_chars)
    got: dict = {}
    with open(raw, "w", encoding="utf-8") as f:
        for i, t in enumerate(wiki):
            if mix.keep_fraction(f"vikipedi-{i}") < ratio.get("vikipedi", 0.0):
                f.write(t + "\x00")
                got["vikipedi"] = got.get("vikipedi", 0) + len(t)
        by_src: dict = {}
        for r in mix.select(files, ratio, allow):
            f.write(r["text"].replace("\x00", " ") + "\x00")
            got[r["kategori"]] = got.get(r["kategori"], 0) + len(r["text"])
            by_src[r.get("kaynak", "?")] = by_src.get(r.get("kaynak", "?"), 0) + 1
    tot = sum(got.values())
    st.update({"gercek_karakter": got, "pay": {k: round(v / tot, 4) for k, v in got.items()} if tot else {},
               "kaynak_belge": by_src, "girdi": list(corpus)})
    (raw.parent / "derlem.json").write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    return st


# --------------------------------------------------------------------------- eğitim

class Windows:
    def __init__(self, data: Path, ctx: int, seed: int, dialog_frac: float):
        if (data / "sim-lab").exists():
            stats = json.loads((data / "data.json").read_text(encoding="utf8"))
            mode = (data / "sim-lab").read_text()
            if (mode not in ("legacy", "v6") or stats["sim_lab"] != mode or ctx != 1024
                    or dialog_frac != 1 or not _cevap_kaybi.acik()):
                raise ValueError("Laboratuvar yalnız 1024 token maskeli diyalog")
            for f in ("dialog.bin", "dialog-loss.bin", "sim-spans.npy", "tokenizer.json"):
                if _sha256(data / f) != stats["artifacts"][f]:
                    raise ValueError("Laboratuvar dosyası değişti")
            codec = dialog_guard.checked(data / "tokenizer.json", enable_v6=mode == "v6")
            if mode == "v6":
                dialog_guard.require_v6_replay(stats["replay"], codec)
            elif stats["replay"]["tokenizer_sha256"] != dialog_guard.identity(codec):
                raise ValueError("Laboratuvar kimliği farklı")
            self.train = None
        elif (data / "train.bin").stat().st_size == 0:
            # Yalnız simülasyon (sadece_sim): dil modeli akışı yok; her satır diyalogdan gelmeli
            if dialog_frac != 1:
                raise ValueError("dil modeli akışı boş: dialog_frac 1 olmalı")
            self.train = None
        else:
            self.train = np.memmap(data / "train.bin", dtype=np.uint16, mode="r")
        self.dialog = np.memmap(data / "dialog.bin", dtype=np.uint16, mode="r")
        self.ctx = ctx
        self.rng = np.random.default_rng(seed)
        self.dialog_frac = dialog_frac
        idx = data / "sim-spans.npy"
        self.spans = np.load(idx, allow_pickle=False) if idx.exists() else None
        # Yalnız cevaba kayıp (cevap_kaybi.py): maske dosyası diyalogla aynı boyda değilse kullanılmaz, hata verir
        lp = data / "dialog-loss.bin"
        self.loss = np.memmap(lp, dtype=np.uint8, mode="r") if lp.exists() and _cevap_kaybi.acik() else None
        if self.loss is not None and len(self.loss) != len(self.dialog):
            raise ValueError("dialog-loss.bin boyu dialog.bin ile uyuşmuyor")
        if self.spans is not None:
            a, b = self.spans
            if (np.any(a < 0) or np.any(b > len(self.dialog)) or np.any(b-a<2)
                    or np.any(b-a>ctx+1) or np.any(a[1:]<b[:-1])
                    or np.any(self.dialog[a]!=BOS) or np.any(self.dialog[b-1]!=EOS)):
                raise ValueError("Simülasyon sınırları geçersiz")
        # Müfredat (2026-12-10, yalnız ORION_MUFREDAT=1 ve mufredat.json varsa): progress() 0..1 eğitimin neresinde
        self.bounds = None
        self.progress = lambda: 1.0
        mf = data / "mufredat.json"
        if mufredat_on() and mf.exists():
            self.bounds = json.loads(mf.read_text(encoding="utf-8"))["bounds"]

    def _dialog_end(self) -> int:
        if not self.bounds:
            return len(self.dialog)
        p = self.progress()
        end = self.bounds[0] if p < 1 / 3 else self.bounds[1] if p < 2 / 3 else len(self.dialog)
        if self.spans is not None:
            return min(next((b for b in self.bounds if b > 0), len(self.dialog)) if not end else end, len(self.dialog))
        return max(min(end, len(self.dialog)), min(len(self.dialog), self.ctx + 2))

    def batch(self, n: int) -> tuple[torch.Tensor, torch.Tensor]:
        x, y, _ = self.batch_mask(n)
        return x, y

    def batch_mask(self, n: int) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        """(x, y, is_dialog): is_dialog[i] = satır diyalog akışından mı (damıtma yalnız bu satırlarda)."""
        xs, dm, ls = [], [], []
        for _ in range(n):
            is_d = self.rng.random() < self.dialog_frac
            src = self.dialog if is_d else self.train
            if is_d and self.spans is not None:
                x, pos, stop = dialog_guard.sample_span(src,self.spans,self._dialog_end(),self.ctx,self.rng)
                xs.append(x)
                dm.append(True)
                ls.append((pos, stop))
                continue
            i = int(self.rng.integers(0, (self._dialog_end() if is_d else len(src)) - self.ctx - 1))
            xs.append(np.asarray(src[i:i + self.ctx + 1], dtype=np.int64))
            dm.append(is_d)
            ls.append((i, i + self.ctx + 1) if is_d else None)
        t = torch.from_numpy(np.stack(xs))
        y = t[:, 1:]
        if self.spans is not None:
            y = y.masked_fill(torch.tensor(dm)[:,None] & ((y==PAD) | (y==BOS)), -100)
        if self.loss is not None:
            keep = np.ones((n, self.ctx + 1), dtype=bool)
            for r, sp in enumerate(ls):
                if sp is not None:
                    keep[r] = False
                    keep[r, :sp[1]-sp[0]] = self.loss[sp[0]:sp[1]] != 0
            y = y.masked_fill(~torch.from_numpy(keep[:, 1:]), -100)
        return t[:, :-1], y, torch.tensor(dm, dtype=torch.bool)


@torch.no_grad()
@torch.no_grad()
def val_loss(model: TinyGpt, data: Path, ctx: int, n: int = 40) -> float:
    dev = next(model.parameters()).device
    v = np.memmap(data / "val.bin", dtype=np.uint16, mode="r")
    if len(v) <= ctx + 1:
        return float("nan")
    model.eval()
    rng = np.random.default_rng(0)
    losses = []
    for _ in range(n):
        i = int(rng.integers(0, len(v) - ctx - 1))
        t = torch.from_numpy(np.asarray(v[i:i + ctx + 1], dtype=np.int64))[None].to(dev)
        logits = model(t[:, :-1]).float()
        losses.append(F.cross_entropy(logits.reshape(-1, logits.size(-1)), t[:, 1:].reshape(-1)).item())
    model.train()
    return float(sum(losses) / len(losses))


def lr_at(step: int, total: int, base: float, warmup: int = 500) -> float:
    if step < warmup:
        return base * (step + 1) / warmup
    p = min(1.0, (step - warmup) / max(1, total - warmup))
    return base * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * p)))


KD_T, KD_ALPHA = 2.0, 0.1  # damıtma: sıcaklık ve KL payı (diyalog satırlarında kayıp = (1-α)·CE + α·T²·KL)


def _same_tokenizer(model_dir: Path, data: Path, what: str) -> None:
    """Öğretmen/büyütme kaynağının tokenizer'ı eğitim verisininkiyle BİREBİR aynı olmalı; değilse hata."""
    a, b = Path(model_dir) / "tokenizer.json", Path(data) / "tokenizer.json"
    if not a.exists() or a.read_bytes() != b.read_bytes():
        raise SystemExit(f"ORION HATA: {what} tokenizer'ı ({a}) eğitim verisininkiyle aynı değil")


def load_teacher(model_dir: Path, data: Path, dev: torch.device) -> TinyGpt:
    """Damıtma öğretmeni: model_dir/model.bin (ORN1 int8 → float). Ekran kartında fp16, her zaman eval/no-grad."""
    from .export import load_quantized
    try:
        a, b = BPE.load(Path(model_dir) / "tokenizer.json"), BPE.load(Path(data) / "tokenizer.json")
        prefix = a.pattern == b.pattern and b.merges[:len(a.merges)] == a.merges
    except Exception:
        prefix = False
    if not prefix:
        # yalnız aynı tokenizer ya da sonuna parça eklenmiş hâli kabul (eklenmişse train() damıtmayı kapatır)
        _same_tokenizer(model_dir, data, "öğretmen")
    t = load_quantized(Path(model_dir) / "model.bin").eval()
    for p in t.parameters():
        p.requires_grad_(False)
    return (t.half() if dev.type == "cuda" else t).to(dev)


def kd_loss(student_logits: torch.Tensor, teacher_logits: torch.Tensor, T: float = KD_T,
            reverse: bool = False, valid=None) -> torch.Tensor:
    """Satır başına (belirteç ortalaması) T²·KL. Varsayılan Hinton yönü KL(öğretmen‖öğrenci) (ileri KL: öğretmenin
    tüm dağılımını kapsar); reverse=True: KL(öğrenci‖öğretmen) (kip arayan). Dönen: (satır,) fp32."""
    s = F.log_softmax(student_logits.float() / T, dim=-1)
    t = F.log_softmax(teacher_logits.float() / T, dim=-1)
    p, q = (s, t) if reverse else (t, s)  # KL(p‖q) = Σ e^p (p − q)
    z = (p.exp() * (p - q)).sum(-1) * (T*T)
    return z.mean(-1) if valid is None else (z*valid).sum(-1)/valid.sum(-1).clamp_min(1)


def train(data: Path, out: Path, steps: int, budget_min: float, batch: int, lr: float, dialog_frac: float,
          threads: int = 0, config: dict | None = None, resume_from: Path | None = None, grad_accum: int = 1,
          save_every: int = 500, exam_every: int = 0, teacher: Path | None = None, init_grown_from: Path | None = None,
          kd_alpha: float = KD_ALPHA, kd_t: float = KD_T, kd_reverse: bool = False, optim: str = "adamw",
          muon_lr: float = 0.02) -> dict:
    """save_every: ckpt.pt + status.json yazma aralığı (erken durdurma için ara durum).
    exam_every > 0: o aralıkla sınav (run_exam, 40 soru, açgözlü çözme) yapılır; exam.jsonl'e yazılır ve en iyi
    qa_score'lu ağırlıklar best.pt'ye (ckpt.pt biçiminde, export'a verilebilir) kaydedilir. 0 = kapalı (varsayılan).
    init_grown_from: model.bin+tokenizer.json klasörü (ör. orta 86000); ckpt YOKSA ağırlıklar oradan genişlik olarak
    büyütülür (grow.py, işlev korunur) ve adım 0'dan başlanır. ckpt varsa (devam) yok sayılır.
    teacher: model.bin+tokenizer.json klasörü; verilirse YALNIZCA diyalog satırlarında damıtma: kayıp =
    (1-kd_alpha)·CE + kd_alpha·T²·KL (Vikipedi satırları düz CE; büyük öğrenci dil modelinde öğretmeni aşabilsin,
    korunacak kazanç diyalog/kişilik davranışı). Öğretmen fp16 (ekran kartı), no-grad."""
    if threads:
        torch.set_num_threads(threads)
    out.mkdir(parents=True, exist_ok=True)
    if (data / "sim-lab").exists():
        raise ValueError("Laboratuvar paketinden eğitim başlatılamaz")
    dj = json.loads((data / "data.json").read_text(encoding="utf-8")) if (data / "data.json").exists() else {}
    if "sadece_sim" in dj:
        # Yalnız simülasyon hattı: başka modelden büyütme ya da damıtma (öğretmenin dış verisi sızar) yok
        if teacher is not None or init_grown_from is not None or dialog_frac != 1:
            raise ValueError("yalnız simülasyon: öğretmen/büyütme yok, dialog_frac 1")
    bpe = dialog_guard.checked(data / "tokenizer.json")
    ckpt = out / "ckpt.pt"
    if not ckpt.exists() and resume_from is not None and Path(resume_from).exists():
        import shutil
        dialog_guard.check_checkpoint(torch.load(resume_from, map_location="cpu", weights_only=True),
                                      bpe, Path(resume_from).with_name("tokenizer.json"))
        shutil.copy(resume_from, ckpt)
        if not (out/"tokenizer.json").exists() and Path(resume_from).with_name("tokenizer.json").exists():
            shutil.copy(Path(resume_from).with_name("tokenizer.json"), out/"tokenizer.json")  # Kaggle: önceki oturumun çıktısından devam
    dev = device()
    cfg = GptConfig(vocab_size=bpe.vocab_size, **(config or CHAT_CONFIG))
    model = TinyGpt(cfg)

    def make_opt(m, kind):
        # optim "muon": blok içi 2B ağırlıklar Muon (speedrun; muon.py, MIT), geri kalanı AdamW
        if kind == "muon":
            from .muon import build
            return build(m, lr, muon_lr=muon_lr)
        return torch.optim.AdamW(m.parameters(), lr=lr, betas=(0.9, 0.95), weight_decay=0.1)

    opt = make_opt(model, optim)
    step = 0
    tokens_base = 0
    if ckpt.exists():
        ck = torch.load(ckpt, map_location="cpu", weights_only=True)
        dialog_guard.check_checkpoint(ck,bpe,ckpt.with_name("tokenizer.json"))
        old_cfg = GptConfig(**ck["config"])
        sd = ck["model"]
        # Devamda büyütme (sahibin kararı 2026-12-13): istenen pencere daha uzunsa ya da tokenizer eski sözlüğün
        # SONUNA parça eklemişse, eski ağırlıklar aynen kalır, yalnız yeni konum/parça satırları eklenir (grow.extend_state)
        want_ctx = (config or {}).get("ctx", old_cfg.ctx)
        new_merges = None
        if bpe.vocab_size > old_cfg.vocab_size:
            k = old_cfg.vocab_size - FIRST_MERGE
            new_merges = [tuple(m) for m in bpe.merges[k:]]
        elif bpe.vocab_size < old_cfg.vocab_size:
            raise SystemExit("ORION HATA: tokenizer devam noktasındaki sözlükten küçük")
        grown = want_ctx > old_cfg.ctx or new_merges
        if grown:
            from .grow import extend_state
            sd, old_cfg2 = extend_state(sd, old_cfg, ctx=max(want_ctx, old_cfg.ctx), new_merges=new_merges)
            print(f"devamda büyütme: pencere {old_cfg.ctx} → {old_cfg2.ctx}, sözlük {old_cfg.vocab_size} → "
                  f"{old_cfg2.vocab_size}", flush=True)
            old_cfg = old_cfg2
        model = TinyGpt(old_cfg)
        model.load_state_dict(sd)
        saved = ck.get("optim", "adamw")
        opt = make_opt(model, optim)
        if saved == optim:
            opt.load_state_dict(ck["opt"])
            if grown:
                from .grow import pad_opt_state
                pad_opt_state(opt)
        else:  # optimizer değişti (ör. AdamW → Muon): ağırlıklar korunur, optimizer durumu sıfırdan
            print(f"optimizer değişti ({saved} → {optim}): durum sıfırdan başlıyor", flush=True)
        step = ck["step"]
        # Görülen belirteç ckpt'de birikir (pencere/toplu iş oturumdan oturuma değişir; 2026-12-13 düzeltmesi).
        # Eski ckpt'lerde yok: 24 satır × 512 pencere varsayılır (yalnız rapor; Oturum 5'i ~%2,5 eksik sayar)
        tokens_base = ck.get("tokens_seen", step * 24 * 512)
        cfg = model.config
        print(f"devam: adım {step}", flush=True)
    elif init_grown_from is not None:
        from .grow import grow_from_dir
        _same_tokenizer(init_grown_from, data, "büyütme kaynağı")
        model = grow_from_dir(Path(init_grown_from), {k: v for k, v in cfg.to_dict().items() if k != "vocab_size"})
        cfg = model.config
        opt = make_opt(model, optim)
        print(f"büyütüldü: {init_grown_from} → {model.n_params():,} parametre, adım 0", flush=True)
    model.to(dev)
    tmodel = load_teacher(Path(teacher), data, dev) if teacher is not None else None
    if tmodel is not None:
        # Öğretmenin sözlüğü öğrencininkinin başı olmalı (tokenizer sona eklenerek büyüdüyse yeni parçalar damıtmaya
        # girmez); penceresi kısaysa damıtma yalnız ilk tctx konumda yapılır (öğrenci 1024, öğretmen 512)
        if tmodel.config.vocab_size > cfg.vocab_size:
            raise SystemExit("ORION HATA: öğretmen sözlüğü öğrenciyle uyumsuz")
        if tmodel.config.vocab_size < cfg.vocab_size:
            # sözlük genişledi: aynı metni öğretmen farklı parçalara bölerdi, damıtma yanlış hedef verir → kapalı
            print(f"ORION: öğretmen sözlüğü {tmodel.config.vocab_size} < öğrenci {cfg.vocab_size}: damıtma kapalı", flush=True)
            tmodel = None
    if tmodel is not None:
        print(f"öğretmen: {teacher} ({tmodel.n_params():,} parametre), T={kd_t} α={kd_alpha}"
              f"{' ters KL' if kd_reverse else ''}, yalnız diyalog satırları", flush=True)
    # Optimizer durumu da aynı cihaza taşınsın
    for st in opt.state.values():
        for k, v in st.items():
            if torch.is_tensor(v):
                st[k] = v.to(dev)
    use_amp = dev.type == "cuda"
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)
    def autocast_ctx():
        return torch.autocast(device_type=dev.type, dtype=torch.float16, enabled=use_amp)
    gpus = ([torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())] if dev.type == "cuda" else [])
    # Birden çok ekran kartı (Kaggle T4×2): toplu iş kartlara bölünür (DataParallel). Ağırlıklar, kayıt ve sınav tek
    # modelde kalır; yalnız eğitim ileri geçişi fwd üzerinden. Tek kartta fwd = model (davranış aynı).
    fwd = torch.nn.DataParallel(model) if len(gpus) > 1 else model
    print(f"ORION: sohbet modeli {model.n_params():,} parametre, cihaz {dev} {gpus}, optimizer {optim}"
          f"{', DataParallel ' + str(len(gpus)) + ' kart' if len(gpus) > 1 else ''}", flush=True)
    win = Windows(data, cfg.ctx, 1000 + step, dialog_frac)
    win.progress = lambda: step / max(1, steps)  # müfredat açıksa (ORION_MUFREDAT=1) basamak; kapalıyken etkisiz
    t0 = time.time()
    log = open(out / "train.log", "a", encoding="utf-8")

    step_start = step

    def tokens_now() -> int:
        return int(tokens_base + (step - step_start) * batch * grad_accum * cfg.ctx)

    bpe.save(out / "tokenizer.json")

    def save(path: Path = ckpt, with_opt: bool = True):
        tmp = path.with_suffix(".tmp")
        ck = {"tokenizer_sha256": dialog_guard.identity(bpe), "config": cfg.to_dict(), "model": model.state_dict(), "step": step, "tokens_seen": tokens_now()}
        if with_opt:
            ck["opt"] = opt.state_dict()
            ck["optim"] = optim
        torch.save(ck, tmp)
        tmp.replace(path)

    exams: list[dict] = []
    best_prev = out / "exam.jsonl"
    if best_prev.exists():  # aynı oturumda kaldığı yerden: önceki sınavlar
        exams = [json.loads(x) for x in best_prev.read_text(encoding="utf-8").splitlines() if x.strip()]

    def write_status(final: bool = False, vl: float | None = None) -> dict:
        st = {"step": step, "target_steps": steps, "done": step >= steps, "train_loss": ema,
              "tokens_seen": tokens_now(), "params": model.n_params(), "device": str(dev),
              "final": final}
        if tmodel is not None:
            st["distill"] = {"teacher": str(teacher), "T": kd_t, "alpha": kd_alpha, "reverse": kd_reverse,
                             "rows": "dialog", "kd_loss": kd_ema}
        if init_grown_from is not None:
            st["init_grown_from"] = str(init_grown_from)
        if vl is not None:
            st.update(val_loss=vl, val_ppl=math.exp(vl) if vl == vl else None)
        if exams:
            best = max(exams, key=lambda e: e["qa_score"])  # ilk en iyi = best.pt'deki
            st.update(last_exam=exams[-1], best_exam=best)
        (out / "status.json").write_text(json.dumps(st), encoding="utf-8")
        return st

    def exam():
        ex = run_exam(model, bpe)
        model.train()
        e = {"step": step, "qa_score": ex["qa_score"], "persona_ok": ex["persona_ok"]}
        is_best = not exams or e["qa_score"] > max(x["qa_score"] for x in exams)
        exams.append(e)
        with open(out / "exam.jsonl", "a", encoding="utf-8") as fx:
            fx.write(json.dumps(e) + "\n")
        if is_best:
            save(out / "best.pt", with_opt=False)
        print(f"sınav adım {step}: {e['qa_score']:.3f}{' (en iyi)' if is_best else ''}", flush=True)

    model.train()
    ema = kd_ema = None
    # Hız ölçümü (sahibin isteği 2026-12-13): örneklenen adımlarda ekran kartı eşitlenip aşama süreleri ölçülür
    # (veri, ileri+geri, öğretmen, optimizer); kayıt ve sınav her zaman. Sonuç out/hiz.json + günlükte "hız:" satırı.
    sync = (lambda: torch.cuda.synchronize()) if dev.type == "cuda" else (lambda: None)
    hz = {"veri": 0.0, "ileri_geri": 0.0, "ogretmen": 0.0, "optimizer": 0.0, "kayit": 0.0, "sinav": 0.0}
    hz_n, step0, t_loop = 0, step, time.time()

    def hiz_write():
        n = max(1, step - step0)
        wall = time.time() - t_loop
        tok = n * batch * grad_accum * cfg.ctx
        rep = {"adim": n, "adim_sn": wall / n, "belirtec_sn": tok / max(wall, 1e-9), "olculen_adim": hz_n,
               "asama_adim_basi_sn": {k: hz[k] / max(1, hz_n) for k in ("veri", "ileri_geri", "ogretmen", "optimizer")},
               "kayit_toplam_sn": hz["kayit"], "sinav_toplam_sn": hz["sinav"], "toplu_is": batch, "biriktirme": grad_accum,
               "pencere": cfg.ctx, "sozluk": cfg.vocab_size, "optimizer": optim, "kart": gpus,
               "bellek_gb": (torch.cuda.max_memory_allocated() / 2**30 if dev.type == "cuda" else None)}
        (out / "hiz.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
        return rep

    while step < steps:
        measure = (step - step0) < 20 or step % 100 == 0
        if measure:
            sync(); tm = time.time()
        md = mf = mt = 0.0
        for g in opt.param_groups:
            g["lr"] = lr_at(step, steps, g.get("base_lr", lr))
        opt.zero_grad(set_to_none=True)
        for _ in range(grad_accum):
            if measure:
                ta = time.time()
            x, y, dmask = win.batch_mask(batch)
            x, y = x.to(dev, non_blocking=True), y.to(dev, non_blocking=True)
            if measure:
                sync(); tb = time.time(); md += tb - ta
            with autocast_ctx():
                logits = fwd(x)
                if tmodel is None:
                    # Toplam / sayı: yalnız cevaba kayıpta bütün satırları maskeli bir küme NaN vermesin
                    loss = (F.cross_entropy(logits.float().reshape(-1, logits.size(-1)), y.reshape(-1), reduction="sum")
                            / (y != -100).sum().clamp_min(1)) / grad_accum
                else:
                    ce = F.cross_entropy(logits.float().reshape(-1, logits.size(-1)), y.reshape(-1),
                                         reduction="none").view(y.shape).sum(-1) / (y!=-100).sum(-1).clamp_min(1)
                    row = ce
                    dm = dmask.to(dev)
                    if bool(dm.any()):
                        tc = tmodel.config.ctx
                        if measure:
                            sync(); tt = time.time()
                        with torch.no_grad():
                            tl = tmodel(x[dm][:, :tc])
                        if measure:
                            sync(); mt += time.time() - tt
                        kd = kd_loss(logits[dm][:, :tc], tl, kd_t, kd_reverse, y[dm][:,:tc]!=-100)
                        row = ce.clone()
                        row[dm] = (1 - kd_alpha) * ce[dm] + kd_alpha * kd
                        kv = float(kd.mean().detach())
                        kd_ema = kv if kd_ema is None else 0.98 * kd_ema + 0.02 * kv
                    loss = row.mean() / grad_accum
            scaler.scale(loss).backward()
            if measure:
                sync(); mf += time.time() - tb
        if measure:
            to = time.time()
        scaler.unscale_(opt)
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        scaler.step(opt)
        scaler.update()
        if measure:
            sync()
            hz["veri"] += md; hz["ileri_geri"] += mf - mt; hz["ogretmen"] += mt; hz["optimizer"] += time.time() - to
            hz_n += 1
        loss = loss * grad_accum
        step += 1
        ema = loss.item() if ema is None else 0.98 * ema + 0.02 * loss.item()
        if step % 50 == 0:
            msg = f"adım {step} kayıp {ema:.3f}{f' kd {kd_ema:.3f}' if kd_ema is not None else ''} süre {time.time() - t0:.0f}s"
            print(msg, flush=True)
            log.write(msg + "\n"); log.flush()
        if exam_every and step % exam_every == 0:
            te = time.time()
            exam()
            hz["sinav"] += time.time() - te
        if step % save_every == 0:
            ts_ = time.time()
            save()
            write_status()
            hz["kayit"] += time.time() - ts_
            r = hiz_write()
            print(f"hız: {r['belirtec_sn']:.0f} belirteç/sn, adım {r['adim_sn']:.2f} sn; adım başı " +
                  ", ".join(f"{k} {v:.2f}" for k, v in r["asama_adim_basi_sn"].items()) +
                  f"; kayıt {r['kayit_toplam_sn']:.0f} sn, sınav {r['sinav_toplam_sn']:.0f} sn", flush=True)
        if time.time() - t0 > budget_min * 60:
            print("süre bütçesi doldu; sonraki iş kaldığı yerden devam edecek", flush=True)
            break
    save()
    hz_final = hiz_write()
    print("hız (son): " + json.dumps(hz_final, ensure_ascii=False), flush=True)
    vl = val_loss(model, data, cfg.ctx)
    status = write_status(final=True, vl=vl)
    print(json.dumps(status), flush=True)
    return status


# --------------------------------------------------------------------------- telefona aktarma

MKQA_EVAL_N = 200  # dışa aktarmada sınanan ayrılmış MKQA sorusu (süre için 1000'in ilk 200'ü)
PERSONA_TESTS = [("Sen kimsin?", "Orion"), ("Merhaba", None), ("Çok sıkıldım", None)]
# QA_TESTS (dialogs.py): eğitimde geçmeyen soru biçimleri; "doğru soruya doğru cevap" sınavı


MEMORY_PREFIX = "Hafıza: "  # memory_notes.PREFIX ile aynı


def prompt_for(question: str, memory: str | None = None, knowledge: str | None = None) -> str:
    """Çıkarım istemi; "Orion:" ile biter (sonda boşluk YOK, bkz. modül açıklaması).

    memory: uygulamanın katmanlı hafızasından seçilmiş notlar, "; " ile birleşik ("kızının adı Ela; 34 yaşındasın").
    Verilirse istem şöyledir (Kotlin ChatBrain ile BİREBİR aynı; ayrıntı docs/PROTOCOL.md "Sohbet beyni istemi"):
        "Hafıza: <notlar>\nKullanıcı: <soru>\nOrion:"
    Kurallar (memory_notes.memory_line üretir, validate_line denetler): "Hafıza: " dahil satır <= 160 karakter,
    en çok 3 not, not <= 70 karakter, notta ";"/satır sonu yok, sonda "." yok. Bu fonksiyon notları KESMEZ; sınırı
    çağıran uygular. memory None ya da boşsa istem eskisiyle birebir aynıdır ("Kullanıcı: <soru>\nOrion:").
    Belirteçleme: <bos> + bpe.encode(istem); "Hafıza:" için özel belirteç yok."""
    head = f"{MEMORY_PREFIX}{memory.strip()}\n" if memory and memory.strip() else ""
    # Bilgi satırı (knowledge_line.py): varsa en başta; yoksa istem eskisiyle aynı
    from .knowledge_line import knowledge_line
    kl = knowledge_line(knowledge) if knowledge else None
    return f"{kl + chr(10) if kl else ''}{head}{USER}{question}\n{PROMPT_BOT}"


def clean_reply(raw: str) -> str:
    """Cevabı temizler (ChatBrain.cleanReply ile aynı): baştaki "Orion:" atılır; "Kullanıcı:" ile başlıyorsa
    sonraki "Orion:" cevabı alınır; sonraki tura geçmeden kesilir."""
    u, b = USER.strip(), BOT.strip()
    s = raw.strip()
    if s.startswith(u):
        s = s.split(f"\n{b}", 1)[1] if f"\n{b}" in s else ""
    s = s.strip()
    if s.startswith(b):
        s = s[len(b):]
    return s.split(f"\n{u}")[0].split(f"\n{b}")[0].strip()


REPEAT_PENALTY = 1.15  # Kotlin ChatBrain.REPEAT_PENALTY ile aynı (2026-11-28); son REPEAT_WINDOW belirteç
REPEAT_WINDOW = 64


@torch.no_grad()
@torch.no_grad()
def generate(model: TinyGpt, bpe: BPE, text: str, max_new: int = 80, temperature: float = 0.0, top_k: int = 40,
             seed: int = 0, repeat_penalty: float = REPEAT_PENALTY) -> str:
    # üreteç modelle aynı aygıtta olmalı (ekran kartında örneklemede "Expected a 'cuda' device type" hatası)
    g = torch.Generator(device=next(model.parameters()).device).manual_seed(seed)
    ids = [BOS] + bpe.encode(text)
    out: list[int] = []
    model.eval()
    dev = next(model.parameters()).device
    # 2026-12-31 (öz sınav süresi): anahtar-değer önbelleğiyle her adımda yalnız yeni belirteç hesaplanır; istem + cevap
    # pencereyi aşarsa eski yol (kaydırmalı tam hesap). Açgözlü cevap aynı kalır (test: test_chat.py önbellek eşliği).
    past = None
    for _ in range(max_new):
        if len(ids) <= model.config.ctx and hasattr(model, "forward_kv"):
            x = torch.tensor([ids if past is None else ids[-1:]], device=dev)
            lg, past = model.forward_kv(x, past)
            logits = lg[0, -1]
        else:
            past = None
            x = torch.tensor([ids[-model.config.ctx:]], device=dev)
            logits = model(x)[0, -1]
        if repeat_penalty > 1 and out:
            logits = logits.clone()
            for t in set(out[-REPEAT_WINDOW:]):
                logits[t] = logits[t] / repeat_penalty if logits[t] > 0 else logits[t] * repeat_penalty
        if temperature <= 0:
            nxt = int(torch.argmax(logits))
        else:
            v, i = torch.topk(logits / temperature, top_k)
            nxt = int(i[torch.multinomial(torch.softmax(v, -1), 1, generator=g)])
        if nxt == EOS:
            break
        ids.append(nxt)
        out.append(nxt)
        s = bpe.decode(out)
        t = s.strip()
        # Model yeni bir tur uydurduysa ("Kullanıcı: ...\nOrion: ...") cevabın ardındaki ilk turda dur
        body = t.split(f"\n{BOT.strip()}", 1)[1] if t.startswith(USER.strip()) and f"\n{BOT.strip()}" in t else t
        if not t.startswith(USER.strip()) or body is not t:
            if f"\n{USER.strip()}" in body:
                return clean_reply(s)
    return clean_reply(bpe.decode(out))


def run_exam(model: TinyGpt, bpe: BPE, max_new: int = 50) -> dict:
    """Sınav (QA_TESTS) + kişilik testi; açgözlü (greedy) çözme, export_chat ile aynı ayarlar.
    Dönen: {"qa_score", "persona_ok", "persona_text", "answers": [{soru, tur, cevap, dogru, neden}]}"""
    texts = [generate(model, bpe, prompt_for(q), max_new=max_new) for q, *_ in QA_TESTS]
    answers = [dict(r, cevap=a) for r, a in zip(qa_judge(texts), texts)]
    persona_text = generate(model, bpe, prompt_for(PERSONA_TESTS[0][0]), max_new=40)
    return {"qa_score": qa_score(texts), "persona_ok": PERSONA_TESTS[0][1] in persona_text,
            "persona_text": persona_text, "answers": answers}


def evaluate_release(dir: Path) -> dict:
    """İndirilmiş bir sohbet modelini (dir/model.bin + dir/tokenizer.json) yerel olarak sınar; dosya yazmaz.
    Dönen: {"qa_score": float, "persona_ok": bool, "persona_text": str, "answers": [...]} (bkz. run_exam)."""
    from .export import load_quantized
    dir = Path(dir)
    model = load_quantized(dir / "model.bin")
    bpe = BPE.load(dir / "tokenizer.json")
    return run_exam(model, bpe)


def export_chat(run: Path, data: Path, out: Path, ckpt_name: str = "ckpt.pt", cog_exam: bool = True) -> dict:
    """ckpt_name: "best.pt" ile eğitim içi sınavın en iyi ağırlıkları dışa aktarılır (erken durdurma).
    cog_exam: Bilişsel Yetenek Sınavı (cogexam) da yapılır; bölüm puanları manifest'e "cog_bilissel"/"cog_ilkesel"
    olarak YALNIZCA RAPOR için yazılır (chat-model-floor.json'da kapısı yok), cevaplar cogexam.json'a."""
    from .export import export, load_quantized
    out.mkdir(parents=True, exist_ok=True)
    bpe = dialog_guard.checked(run / "tokenizer.json")
    dialog_guard.check_checkpoint(torch.load(run / ckpt_name, map_location="cpu", weights_only=True), bpe, run / "tokenizer.json")
    info = export(run / ckpt_name, out / "model.bin")
    bpe.save(out / "tokenizer.json")
    m = load_quantized(out / "model.bin")
    cases = []
    for q, _ in PERSONA_TESTS:
        p = prompt_for(q)
        ids = [BOS] + bpe.encode(p)
        with torch.no_grad():
            logits = m(torch.tensor([ids]))[0, -1]
        cases.append({"prompt": p, "prompt_ids": ids, "last_logits_head": [round(float(x), 5) for x in logits[:16]],
                      "greedy_text": generate(m, bpe, p, max_new=40)})
    (out / "parity.json").write_text(json.dumps({"bos": BOS, "eos": EOS, "cases": cases}, ensure_ascii=False, indent=1),
                                     encoding="utf-8")
    # parity işlemcide (telefonla aynı aritmetik); örnekler, doğrulama kaybı ve sınavlar ekran kartında.
    # Oturum 5 (2026-12-13): 361M model tüm sınavları işlemcide koşunca dışa aktarma ~58 dk sürdü.
    if torch.cuda.is_available():
        m = m.to("cuda")
    samples = []
    for q in ["Sen kimsin?", "Merhaba, nasılsın?", "Çok sıkıldım, ne yapayım?", "İstanbul hakkında bir şey anlat.",
              "Kodlama öğrenmek istiyorum.", "Bana bir hobi öner."]:
        samples.append({"soru": q, "cevap": generate(m, bpe, prompt_for(q), temperature=0.7, seed=1)})
    for doc in ["Türkiye'nin başkenti", "Fotosentez", "Osmanlı İmparatorluğu"]:
        samples.append({"metin": doc, "devam": generate(m, bpe, doc, temperature=0.7, seed=2)})
    (out / "samples.json").write_text(json.dumps(samples, ensure_ascii=False, indent=1), encoding="utf-8")
    status = json.loads((run / "status.json").read_text()) if (run / "status.json").exists() else {}
    if ckpt_name != "ckpt.pt":  # adım, dışa aktarılan checkpoint'ten
        ck_step = torch.load(run / ckpt_name, map_location="cpu", weights_only=True).get("step")
        status = dict(status, step=ck_step, tokens_seen=None)
    vl = val_loss(m, data, m.config.ctx) if (data / "val.bin").exists() else float("nan")
    persona_ok = "Orion" in cases[0]["greedy_text"]
    ex = run_exam(m, bpe)
    qa = ex["answers"]
    (out / "samples.json").write_text(json.dumps(samples + [{"sinav": x} for x in qa], ensure_ascii=False, indent=1), encoding="utf-8")
    qa_ok = ex["qa_score"]
    manifest = {"kind": "chat", "bytes": info["bytes"], "sha256": info["sha256"], "config": m.config.to_dict(),
                "params": m.n_params(), "step": status.get("step"), "tokens_seen": status.get("tokens_seen"),
                "val_loss_int8": vl, "val_ppl_int8": math.exp(vl) if vl == vl else None, "persona_ok": persona_ok, "qa_score": qa_ok,
                "data": json.loads((data / "data.json").read_text()) if (data / "data.json").exists() else {}}
    # "Bilgi:" satırıyla eğitildi mi (knowledge_line.py): telefon bilgi satırını yalnız bu modellere verir
    manifest["knowledge_line"] = "bilgi-satiri" in json.dumps(manifest["data"], ensure_ascii=False)
    for k in ("distill", "init_grown_from"):  # büyütme/damıtma ayarları (status.json'dan, rapor için)
        if status.get(k) is not None:
            manifest[k] = status[k]
    mk = data / "mkqa-eval.jsonl"
    if mk.exists():  # MKQA ayrılmış soruları: YALNIZCA rapor (chat-model-floor.json'da kapısı yok)
        rows = [json.loads(x) for x in mk.read_text(encoding="utf-8").splitlines() if x.strip()][:MKQA_EVAL_N]
        replies = [generate(m, bpe, prompt_for(r["q"]), max_new=30) for r in rows]
        manifest["mkqa_eval"] = {"n": len(rows), "score": _mkqa.eval_score(replies, rows),
                                 "ornek": [{"soru": r["q"], "cevap": a} for r, a in list(zip(rows, replies))[:10]]}
    if cog_exam:
        from . import cogexam
        if cogexam.EXAM_PATH.exists():
            cog = cogexam.run(m, bpe)
            (out / "cogexam.json").write_text(json.dumps(cog, ensure_ascii=False, indent=1), encoding="utf-8")
            manifest["cog_bilissel"] = cog["bilissel"]["score"]  # ayrı puanlar; ortalaması alınmaz
            manifest["cog_ilkesel"] = cog["ilkesel"]["score"]
            # Ana puan (sahibin ağırlığı): bilişsel öncelikli; bölümler ayrıca raporlanır, kapı yok
            # sahibin kararı (2026-11-05): ilkesel bölüm yalnız raporlanır; ana puan = bilişsel
            manifest["cog_ana"] = round(cog["bilissel"]["score"], 4)
    # Kodlama sınavı (HumanEval, 164 problem, açgözlü pass@1; yalnız rapor, kapı yok). Kod kum havuzunda çalışır.
    he = os.environ.get("ORION_HUMANEVAL")
    if he and Path(he).exists():
        from . import codeprob
        gm = m.to("cuda") if torch.cuda.is_available() else m
        probs = list(codeprob._jsonl(Path(he)))
        kod = codeprob.humaneval_exam(probs, lambda q: generate(gm, bpe, prompt_for(q), max_new=200))
        (out / "kodsinav.json").write_text(json.dumps(kod, ensure_ascii=False, indent=1), encoding="utf-8")
        manifest["kod_sinav"] = kod["puan"]
        m = gm.cpu()
    m = m.cpu()
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=1))
    print(json.dumps(samples, ensure_ascii=False, indent=1))
    return manifest


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("prepare-lm", help="yalnız dil modeli akışı (GitHub'da önceden; bkz. LM_MARK)")
    q.add_argument("--out", required=True)
    q.add_argument("--max-chars", type=int, default=600_000_000)
    q.add_argument("--tokenizer", required=True)
    q.add_argument("--corpus", action="append")
    q.add_argument("--corpus-max-chars", type=int, default=2_000_000_000)
    q.add_argument("--workers", type=int, default=0)
    p = sub.add_parser("prepare")
    p.add_argument("--out", required=True)
    p.add_argument("--max-chars", type=int, default=600_000_000)
    p.add_argument("--vocab", type=int, default=8192)
    p.add_argument("--tokenizer", help="önceki eğitimin tokenizer.json'ı (devam ederken aynı tokenizer şart)")
    p.add_argument("--no-open-data", action="store_true", help="açık lisanslı diyalog verisini indirme (test/çevrimdışı)")
    p.add_argument("--mkqa", default=None, help="MKQA jsonl.gz yolu/URL'si (varsayılan: sabit commit adresi, "
                                                   "sha256 doğrulamalı; --no-open-data ile kapanır)")
    p.add_argument("--no-mkqa", action="store_true", help="MKQA bilgi sorularını ekleme")
    p.add_argument("--sim-lab", choices=("legacy", "v6"), help="Yalnız yerel simülasyon hazırlama deneyi")
    p.add_argument("--yalniz-kendi", action="store_true",
                   help="yalnız kendi verimiz: dış girişleri reddet (Vikipedi, açık setler, MKQA, derlem, izsiz ek diyalog)")
    p.add_argument("--sadece-sim", action="store_true", help="yalnız yerel Orion simülasyon paketi: kişilik ve dil "
                   "modeli akışı yok, boş çıktı dizini şart (sahibin kuralı 2026-12-31)")
    p.add_argument("--girdi-sha256", action="append", help="--sadece-sim: izin verilen ek dosya özeti (tekrarlanabilir)")
    p.add_argument("--extra-dialogs", action="append", help="ek diyalog jsonl(.gz) yolu ya da URL'si (ör. ceviri-* "
                   "ya da derlem-dmmath Release'i); tekrarlanabilir; yalnız training_allowed=true satırlar")
    p.add_argument("--corpus", action="append", help="derlem Release adresi (github.com/.../releases/tag/derlem-x) ya da "
                   "yerel klasör; tekrarlanabilir. Kategori pay sınırlarıyla dil modeli akışına katılır")
    p.add_argument("--corpus-max-chars", type=int, default=2_000_000_000, help="Vikipedi + derlem toplam karakter sınırı")
    t = sub.add_parser("train")
    t.add_argument("--data", required=True)
    t.add_argument("--out", required=True)
    t.add_argument("--steps", type=int, default=120_000)
    t.add_argument("--budget-min", type=float, default=330)
    t.add_argument("--batch", type=int, default=16)
    t.add_argument("--lr", type=float, default=6e-4)
    t.add_argument("--dialog-frac", type=float, default=0.2)
    t.add_argument("--threads", type=int, default=0)
    t.add_argument("--size", choices=list(SIZES), default="kucuk")
    t.add_argument("--resume-from", help="önceki checkpoint (Kaggle: önceki oturumun çıktısı)")
    t.add_argument("--grad-accum", type=int, default=1)
    t.add_argument("--save-every", type=int, default=500, help="ckpt.pt + status.json aralığı (adım)")
    t.add_argument("--exam-every", type=int, default=0, help=">0: bu aralıkla sınav; en iyisi best.pt (0 = kapalı)")
    t.add_argument("--teacher", help="damıtma öğretmeni: model.bin+tokenizer.json klasörü (yalnız diyalog satırları)")
    t.add_argument("--init-grown-from", help="ckpt yoksa bu klasördeki model.bin'den genişlik büyütüp adım 0'dan başla")
    t.add_argument("--kd-alpha", type=float, default=KD_ALPHA)
    t.add_argument("--optim", choices=["adamw", "muon"], default="adamw", help="muon: speedrun optimizer (muon.py)")
    t.add_argument("--muon-lr", type=float, default=0.02)
    t.add_argument("--kd-t", type=float, default=KD_T)
    t.add_argument("--kd-reverse", action="store_true", help="KL(öğrenci‖öğretmen) (varsayılan: Hinton, KL(öğretmen‖öğrenci))")
    e = sub.add_parser("export")
    e.add_argument("--run", required=True)
    e.add_argument("--data", required=True)
    e.add_argument("--out", required=True)
    e.add_argument("--ckpt", default="ckpt.pt", help="run klasöründeki checkpoint (best.pt: en iyi sınav)")
    a = ap.parse_args(argv)
    if a.cmd == "prepare-lm":
        print(json.dumps(prepare_lm(Path(a.out), a.max_chars, Path(a.tokenizer), a.corpus, a.corpus_max_chars, a.workers),
                         ensure_ascii=False, indent=1))
    elif a.cmd == "prepare":
        print(json.dumps(prepare(Path(a.out), a.max_chars, a.vocab, tokenizer=Path(a.tokenizer) if a.tokenizer else None,
                                 open_data=not a.no_open_data, extra_dialogs=a.extra_dialogs,
                                 mkqa_src=None if a.no_mkqa else a.mkqa, corpus=a.corpus,
                                 corpus_max_chars=a.corpus_max_chars, yalniz_kendi=a.yalniz_kendi, sim_lab=a.sim_lab,
                                 sadece_sim=a.sadece_sim, girdi_sha256=a.girdi_sha256), ensure_ascii=False, indent=1))
    elif a.cmd == "train":
        train(Path(a.data), Path(a.out), a.steps, a.budget_min, a.batch, a.lr, a.dialog_frac, a.threads,
              config=SIZES[a.size], resume_from=Path(a.resume_from) if a.resume_from else None, grad_accum=a.grad_accum,
              save_every=a.save_every, exam_every=a.exam_every, teacher=Path(a.teacher) if a.teacher else None,
              init_grown_from=Path(a.init_grown_from) if a.init_grown_from else None, kd_alpha=a.kd_alpha, optim=a.optim, muon_lr=a.muon_lr,
              kd_t=a.kd_t, kd_reverse=a.kd_reverse)
    else:
        export_chat(Path(a.run), Path(a.data), Path(a.out), a.ckpt)


if __name__ == "__main__":
    main()
