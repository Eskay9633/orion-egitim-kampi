# Orion sohbet beyni — Kaggle ekran kartı (GPU) oturumu.
# GitHub iş akışı (kaggle.yml) bu dosyadaki __AYAR__ değerlerini doldurup Kaggle'a gönderir.
# Oturum: kodu halka açık depodan alır → Vikipedi verisini hazırlar → önceki oturumun checkpoint'inden devam eder →
# süre bütçesi kadar eğitir → telefona gidecek int8 modeli dışa aktarır. Çıktı /kaggle/working/out altında.
import glob
import json
import os
import shutil
import subprocess
import sys
import urllib.request

SIZE = "__SIZE__"
STEPS = "__STEPS__"
BATCH = "__BATCH__"
BUDGET_MIN = "__BUDGET__"
REPO = "https://github.com/Eskay9633/orion-egitim-kampi.git"
CKPT_URL = "https://github.com/Eskay9633/orion-egitim-kampi/releases/download/kaggle-devam-__SIZE__/ckpt.pt"
TOK_URL = "__TOK__"  # önceki eğitimin tokenizer'ı (devam ederken aynısı şart); boşsa ilk eğitim
EXTRA_URL = "__EXTRA__"  # isteğe bağlı çeviri verisi (en son ceviri-* Release'indeki ceviri.jsonl.gz); boşsa yok
CORPUS_URLS = "__CORPUS__"  # boşlukla ayrılmış derlem-* Release adresleri (Türkçe derlem + kod + çeviri metin); boşsa yok
DMMATH_URL = "__DMMATH__"  # kodla üretilen matematik (derlem-dmmath); boşsa yok
KOD_DIYALOG_URL = "__KODD__"  # MBPP + APPS insan çözümleri (derlem-kodprob); boşsa yok
KOD_SINAV_URL = "__KODS__"  # HumanEval (yalnız sınav, dışa aktarmada); boşsa yok
KOD_PROBLEM_URL = "__KODP__"  # testli kod problemleri (kodla kendi kendine öğrenme); boşsa yok
KOD_SELF_MIN = 15
CORPUS_MAX_CHARS = "2400000000"
HAZIR_URL = "__HAZIR__"  # GitHub'da önceden hazırlanmış dil modeli akışı (hazir-veri Release klasörü); boşsa yok
DIY_URLS = "__DIY__"  # diyalog-* Release'leri (bilgi.yml: Wikidata gerçekleri + okuduğunu anlama); boşsa yok
OZ_URLS = "__OZ__"  # Orion'un önceki oturumlarda kendi çözüp doğrulanan cevapları (orion-ozogrenme Release); boşsa yok
# KOMUT BEYNİ (sahibin kararı 2026-11-21: tek oturumda komut + sohbet beyni). Oturumun başında komut beyni ekran
# kartında, CI'dakinden büyük modelle sıfırdan eğitilir; aynı veri katmanı (üretici + MASSIVE + CLINC150/dış veri
# Release'leri, hepsi training_allowed=true) ve aynı güvenlik tabanı. Çıktı out/komut-export; yayınlamayı kaggle.yml
# toplama adımı yapar (taban geçtiyse). Hata olursa sohbet beyni yine eğitilir. Boş = aşama yok.
KOMUT_MIN = "__KOMUTMIN__"  # komut beyni eğitim süresi (dk)
KOMUT_EXT = "__KOMUTEXT__"
# Devam (sahibin kararı 2026-11-22): önceki oturumun komut checkpoint'i (kaggle-devam-komut Release'i); boşsa sıfırdan
KOMUT_CKPT = "__KOMUTCKPT__"  # boşlukla ayrılmış clinc-tr / dis-tr .jsonl.gz adresleri
KOMUT_ARCH = ["--d-model", "256", "--n-layer", "6", "--n-head", "4", "--d-ff", "1024", "--batch", "96", "--lr", "1.5e-3"]
SELF_MIN = 20  # oturum sonunda kendi kendine öğrenmeye ayrılan dakika
# Kaggle bir oturumu 12 saatte (720 dk) keser; kesilen oturumun çıktısı kaydedilmeyebilir (2026-11-14: eğitim + iki dışa
# aktarma + kendi kendine öğrenme 12 saati aştı, oturum "hata" ile bitti). Her adım kalan süreye göre kısaltılır.
import time as _time
SESSION_START = _time.time()
# Sahibin kararı (2026-11-14): oturum ~9,5 saat; haftalık 30 saatlik kotaya 3 tam oturum sığar (Kaggle'ın kendi
# sınırı 12 saat). Eğitim süresi kalan zamandan kendiliğinden hesaplanır.
SESSION_LIMIT_MIN = 570
SAFETY_MIN = 30  # dışa aktarma ve çıktı yazımı için pay


def minutes_left() -> float:
    return SESSION_LIMIT_MIN - (_time.time() - SESSION_START) / 60  # Vikipedi + derlem toplamı (pay sınırları derlem-kaynaklar.json)
# İNCE AYAR (yalnız ek veri varsa): diyalog payı 0.75, taban lr 1.5e-4. lr_at kosinüs takvimi toplam hedef adıma
# göre hesaplanır: 70000→90000 devamında etkin lr ~3e-5'ten ~1.5e-5'e iner (5e-4 tabanla ~1e-4'e SIÇRARDI).
# Ek veri varken her 2000 adımda sınav (40 soru, açgözlü; ekran kartında tahmini <1 dk, doğrulanmadı) yapılır,
# en iyi ağırlıklar best.pt'ye yazılır ve ayrıca chat-export-best olarak dışa aktarılır (erken durdurma).
FT_LR, FT_DIALOG_FRAC, FT_EXAM_EVERY = "1.5e-4", "0.75", "2000"  # Tur 23: Vikipedi payı 0.15 → 0.25 geri
# BÜYÜK beyin (Tur 23): orta 86000 modelinden genişlik büyütülür (grow.py, işlev korunur) ve aynı model ÖĞRETMEN olarak
# damıtılır (yalnız diyalog satırları, T=2, α=0.5). Öğretmen her oturumda bu sabit Release'ten iner; dosyalar sha256 ile
# doğrulanır (model.bin: Release manifest'i + sabit değer; tokenizer.json: sabit değer). Uymazsa ya da inemezse HATA.
# Tokenizer daima öğretmeninki (devam noktasındaki de birebir aynı olmalı). Adım sayısı yeni modelin adımıdır (0'dan).
TEACHER_TAG = "sohbet-kaggle-orta-0086000"
TEACHER_URL = "https://github.com/Eskay9633/orion-egitim-kampi/releases/download/" + TEACHER_TAG + "/"
TEACHER_SHA = {"model.bin": "8a580f8c3c38599e90b0cc5f45ffc079773984974fa099790efbc70ddc0a739a",
               "tokenizer.json": "bbb70d528167b52b9b8d160b66e33ee017a5cdb6b70c77aa8aee82201cfd4c0f"}


def sh(*a):
    print("+", " ".join(a), flush=True)
    t = _time.time()
    try:
        subprocess.run(a, check=True)
    finally:
        # Hız ölçümü (2026-12-13): her aşamanın süresi ve oturumun toplam dakikası günlükte
        name = " ".join(x for x in a[1:4] if not x.startswith("/"))
        print(f"ORION: süre {name}: {(_time.time() - t) / 60:.1f} dk (oturum {(_time.time() - SESSION_START) / 60:.0f} dk)", flush=True)


def sha256(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def teacher_spec():
    """(etiket, {dosya: sha256}). buyuk: sabit orta-86000. dev (~361M): shared/core-model/dev-ogretmen.json'da sahibin
    seçtiği buyuk sürümü (etiket + model.bin/tokenizer.json sha256); dosya yoksa ya da eksikse oturum DURUR."""
    global TEACHER_TAG, TEACHER_URL
    if SIZE != "dev":
        return TEACHER_TAG, TEACHER_SHA
    import json
    path = "/kaggle/working/src/shared/core-model/dev-ogretmen.json"
    if not os.path.exists(path):
        raise SystemExit("ORION HATA: dev için öğretmen seçilmedi (shared/core-model/dev-ogretmen.json yok)")
    c = json.load(open(path, encoding="utf-8"))
    if not (c.get("etiket") and c.get("model_sha256") and c.get("tokenizer_sha256")):
        raise SystemExit("ORION HATA: dev-ogretmen.json eksik (etiket, model_sha256, tokenizer_sha256)")
    TEACHER_TAG = c["etiket"]
    TEACHER_URL = "https://github.com/Eskay9633/orion-egitim-kampi/releases/download/" + TEACHER_TAG + "/"
    return TEACHER_TAG, {"model.bin": c["model_sha256"], "tokenizer.json": c["tokenizer_sha256"]}


def fetch_teacher(dst):
    """Öğretmen dosyalarını indirir ve sha256 ile doğrular; her hata oturumu DURDURUR (sessiz geri dönüş yok).
    buyuk: orta 86000; dev: dev-ogretmen.json'daki buyuk sürümü."""
    import json
    import time
    tag, shas = teacher_spec()
    shas = dict(shas)  # buyuk'ta teacher_spec TEACHER_SHA'nın kendisini döner: kopyalamadan clear() onu da boşaltırdı
    TEACHER_SHA.clear()
    TEACHER_SHA.update(shas)
    os.makedirs(dst, exist_ok=True)
    for name in ("manifest.json", "model.bin", "tokenizer.json"):
        err = None
        for attempt in range(1, 4):
            try:
                urllib.request.urlretrieve(TEACHER_URL + name, f"{dst}/{name}")
                err = None
                break
            except Exception as e:
                err = e
                print(f"ORION: öğretmen {name} indirilemedi (deneme {attempt}/3): {e!r}", flush=True)
                time.sleep(10 * attempt)
        if err is not None:
            raise SystemExit(f"ORION HATA: öğretmen {name} indirilemedi: {err!r}")
    man = json.load(open(f"{dst}/manifest.json", encoding="utf-8"))
    if man.get("sha256") != TEACHER_SHA["model.bin"]:
        raise SystemExit(f"ORION HATA: öğretmen manifest sha256 beklenenden farklı: {man.get('sha256')}")
    for name, want in TEACHER_SHA.items():
        got = sha256(f"{dst}/{name}")
        if got != want:
            raise SystemExit(f"ORION HATA: öğretmen {name} sha256 uymuyor: {got} != {want}")
    print(f"ORION: öğretmen {TEACHER_TAG} indirildi ve doğrulandı (adım {man.get('step')}, ppl {man.get('val_ppl_int8')})",
          flush=True)
    return dst


sh("git", "clone", "--depth", "1", REPO, "/kaggle/working/src")
sh(sys.executable, "-m", "pip", "install", "-q", "pyarrow", "regex")
os.chdir("/kaggle/working/src/core-model")
data, out = "/kaggle/tmp/chat-data", "/kaggle/working/out"
os.makedirs(out, exist_ok=True)
# Kaggle'ın yeni görüntüsünde /kaggle/tmp hazır gelmiyor (29 Eki: tüm indirmeler FileNotFoundError verdi).
os.makedirs("/kaggle/tmp", exist_ok=True)
prev = "/kaggle/tmp/prev-ckpt.pt"


def komut_phase():
    """Komut beyni: hazırla → eğit (GPU) → dışa aktar → manifest (sızıntı raporu dahil) → güvenlik tabanı."""
    import gzip
    # Çalışma klasörü çıktıda: checkpoint toplanır ve sonraki oturum kaldığı yerden devam eder
    ext, run, exp = "/kaggle/tmp/komut-ext", f"{out}/komut-run", f"{out}/komut-export"
    os.makedirs(run, exist_ok=True)
    if KOMUT_CKPT.startswith("http") and not os.path.exists(f"{run}/ckpt.pt"):
        try:
            urllib.request.urlretrieve(KOMUT_CKPT + "ckpt.pt", f"{run}/ckpt.pt")
            urllib.request.urlretrieve(KOMUT_CKPT + "tokenizer.json", f"{run}/tokenizer.json")
            print("ORION: komut beyni önceki checkpoint'ten devam ediyor", flush=True)
        except Exception as e:  # inemezse sıfırdan (yarım dosya bırakılmaz)
            for f in ("ckpt.pt", "tokenizer.json"):
                if os.path.exists(f"{run}/{f}"):
                    os.remove(f"{run}/{f}")
            print(f"ORION: komut checkpoint'i inemedi, sıfırdan: {e!r}", flush=True)
    sh(sys.executable, "-m", "orion_core.massive", "prepare", "--out", ext, "--download")
    for u in KOMUT_EXT.split():
        name = u.rsplit("/", 1)[1]
        urllib.request.urlretrieve(u, f"/kaggle/tmp/{name}")
        with gzip.open(f"/kaggle/tmp/{name}", "rb") as f_in, open(f"{ext}/{name[:-3]}", "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)
        print(f"ORION: komut ek verisi {name}", flush=True)
    sh(sys.executable, "-m", "orion_core.train", "--out", run, "--steps", "2000000", "--time-budget-min", KOMUT_MIN,
       "--ext-data", ext, "--ext-frac", "0.07", "--device", "auto", "--ckpt-every", "2000", *KOMUT_ARCH)
    sh(sys.executable, "-m", "orion_core.export", "--run", run, "--out", exp)
    sh(sys.executable, "-m", "orion_core.manifest", "--dir", exp, "--run", run, "--ext-data", ext)
    gate = subprocess.run([sys.executable, "-m", "orion_core.evaluate", "--model", exp, "--gate", "--ext-data", ext])
    with open(f"{exp}/taban.json", "w") as f:
        json.dump({"passed": gate.returncode == 0, "status": json.load(open(f"{run}/status.json"))}, f)
    print(f"ORION: komut beyni tabanı {'GEÇTİ' if gate.returncode == 0 else 'geçmedi'}", flush=True)


if KOMUT_MIN.isdigit() and int(KOMUT_MIN) > 0:
    _t = _time.time()
    try:
        komut_phase()
    except Exception as e:
        print(f"ORION: komut beyni aşaması hata verdi (sohbet beyni sürüyor): {e!r}", flush=True)
    print(f"ORION: komut beyni aşaması {(_time.time() - _t) / 60:.0f} dk; kalan {minutes_left():.0f} dk", flush=True)


def fetch_ckpt(dst):
    """ckpt.pt; yoksa 2GB Release sınırı yüzünden bölünmüş parçalar (ckpt.pt.part00, part01, ...) birleştirilir."""
    try:
        urllib.request.urlretrieve(CKPT_URL, dst)
        return
    except Exception as e0:
        parts, k = [], 0
        while True:
            pth = f"{dst}.part{k:02d}"
            try:
                urllib.request.urlretrieve(f"{CKPT_URL}.part{k:02d}", pth)
            except Exception:
                break
            parts.append(pth)
            k += 1
        if not parts:
            raise e0
        with open(dst, "wb") as w:
            for pth in parts:
                with open(pth, "rb") as r:
                    while True:
                        b = r.read(1 << 24)
                        if not b:
                            break
                        w.write(b)
                os.remove(pth)
        print(f"ORION: checkpoint {len(parts)} parçadan birleştirildi", flush=True)


try:
    fetch_ckpt(prev)
    print("ORION: önceki checkpoint indirildi, devam edilecek", flush=True)
    # 2026-12-30 (O11 ilk denemesi düştü): tokenizer özeti olmayan eski checkpoint'i dialog_guard ancak YANINDAKİ özgün
    # tokenizer'la kabul eder (yeni sözlüğün ilk parçalarıyla birebir mi diye bakar). Devam sürümündeki tokenizer'ı yanına koy.
    try:
        urllib.request.urlretrieve(CKPT_URL.rsplit("/", 1)[0] + "/tokenizer.json", os.path.join(os.path.dirname(prev), "tokenizer.json"))
        print("ORION: devam noktasının özgün tokenizer'ı indirildi", flush=True)
    except Exception as e:
        print("ORION: devam noktasının özgün tokenizer'ı inmedi:", repr(e), flush=True)
except Exception as e:
    # Devam noktası varken (tokenizer adresi verilmiş) checkpoint inemezse sıfırdan eğitmek beyni bozar: dur.
    if TOK_URL.startswith("http"):
        raise SystemExit(f"ORION HATA: devam checkpoint'i indirilemedi: {e!r}")
    print("önceki checkpoint yok (ilk oturum):", e, flush=True)
    prev = ""
teacher = fetch_teacher("/kaggle/tmp/teacher") if SIZE in ("buyuk", "dev") else ""
tok = ""
if TOK_URL.startswith("http"):
    try:
        urllib.request.urlretrieve(TOK_URL, "/kaggle/tmp/prev-tokenizer.json")
        tok = "/kaggle/tmp/prev-tokenizer.json"
    except Exception as e:
        print("tokenizer indirilemedi:", e, flush=True)
if teacher:
    # Büyük beyin: tokenizer öğretmeninki YA DA onun sonuna parça eklenmiş hâli (2026-12-13, sohbet-tokenizer.json:
    # 8192 → 16384). Eski parçalar ve kimlikler aynı kalır; eğitim devamda sözlüğü genişletir, damıtmayı kapatır.
    # Başka bir tokenizer (ya da inmediyse devamda) DUR.
    tt = f"{teacher}/tokenizer.json"
    if tok and sha256(tok) != TEACHER_SHA["tokenizer.json"]:
        a, b = json.load(open(tt, encoding="utf-8")), json.load(open(tok, encoding="utf-8"))
        if a["pretokenize"] != b["pretokenize"] or b["merges"][:len(a["merges"])] != a["merges"]:
            raise SystemExit("ORION HATA: tokenizer öğretmeninkinin uzantısı değil")
        print(f"ORION: genişletilmiş tokenizer ({len(a['merges'])} → {len(b['merges'])} birleştirme)", flush=True)
    else:
        if prev and not tok:
            raise SystemExit("ORION HATA: devam noktasının tokenizer'ı inmedi")
        tok = tt
if prev and not tok:
    # Farklı tokenizer'la devam etmek modeli bozar: sıfırdan başla
    print("UYARI: önceki tokenizer yok; checkpoint kullanılmadan sıfırdan eğitilecek", flush=True)
    prev = ""
extra = ""
if EXTRA_URL.startswith("http"):
    # Çeviri verisi istendiyse SESSİZCE atlanmaz (76000 oturumu indirme hatasıyla eski veriyle eğitilmişti):
    # birkaç deneme, olmazsa oturum hata verir; zamanlanmış iş akışı günlüğü gösterir, kendiliğinden yeniden başlatmaz.
    import time
    err = None
    for attempt in range(1, 6):
        try:
            # Yedekli indirme: urllib → curl → wget (hangisi Kaggle ağında çalışırsa)
            dst = "/kaggle/tmp/ceviri.jsonl.gz"
            try:
                urllib.request.urlretrieve(EXTRA_URL, dst)
            except Exception as e1:
                print(f"ORION: urllib indiremedi: {e1!r}; curl deneniyor", flush=True)
                r = subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", dst, EXTRA_URL], capture_output=True, text=True)
                if r.returncode != 0:
                    print(f"ORION: curl indiremedi ({r.returncode}): {r.stderr[-300:]}; wget deneniyor", flush=True)
                    r = subprocess.run(["wget", "-q", "-O", dst, EXTRA_URL], capture_output=True, text=True)
                    if r.returncode != 0:
                        raise IOError(f"urllib/curl/wget başarısız: {e1!r}; wget {r.returncode} {r.stderr[-200:]}")
            size = os.path.getsize("/kaggle/tmp/ceviri.jsonl.gz")
            if size < 1000:
                raise IOError(f"dosya çok küçük ({size} bayt)")
            extra = "/kaggle/tmp/ceviri.jsonl.gz"
            print(f"ORION: çeviri verisi indirildi ({size} bayt); ince ayar ayarları kullanılacak:", EXTRA_URL, flush=True)
            break
        except Exception as e:
            err = e
            print(f"ORION: çeviri verisi indirilemedi (deneme {attempt}/5): {e!r}", flush=True)
            time.sleep(10 * attempt)
    if not extra:
        raise SystemExit(f"ORION HATA: çeviri verisi istendi ama indirilemedi: {err!r}")
corpus_urls = [u for u in CORPUS_URLS.split() if u.startswith("http")]


def fetch_parts(url, dst):
    """Tek dosya; yoksa 2GB Release sınırı yüzünden bölünmüş parçalar (dst.part00, part01, ...) birleştirilir."""
    try:
        urllib.request.urlretrieve(url, dst)
        return
    except Exception as e0:
        k = 0
        with open(dst, "wb") as w:
            while True:
                pth = f"{dst}.part{k:02d}"
                try:
                    urllib.request.urlretrieve(f"{url}.part{k:02d}", pth)
                except Exception:
                    break
                with open(pth, "rb") as r:
                    shutil.copyfileobj(r, w, 1 << 24)
                os.remove(pth)
                k += 1
        if k == 0:
            os.remove(dst)
            raise e0


def fetch_hazir():
    """GitHub'da önceden belirteçlere ayrılmış Vikipedi + derlem (train.bin/val.bin). Tokenizer, derlem listesi ve
    karakter sınırı bu oturumunkiyle aynıysa indirilir; değilse ya da inemezse eski yol (burada hazırlama)."""
    if not (HAZIR_URL.startswith("http") and tok and corpus_urls):
        return False
    os.makedirs(data, exist_ok=True)
    mark = f"{data}/lm-hazir.json"
    try:
        urllib.request.urlretrieve(HAZIR_URL + "lm-hazir.json", mark)
        m = json.load(open(mark, encoding="utf-8"))
        if m.get("tokenizer_sha256") != sha256(tok):
            raise ValueError("tokenizer farklı")
        if sorted(m.get("corpus", [])) != sorted(corpus_urls) or int(m.get("corpus_max_chars", 0)) != int(CORPUS_MAX_CHARS):
            raise ValueError("derlem listesi ya da karakter sınırı farklı (hazır veri eski)")
        fetch_parts(HAZIR_URL + "val.bin", f"{data}/val.bin")
        fetch_parts(HAZIR_URL + "train.bin", f"{data}/train.bin")
        shutil.copy(tok, f"{data}/tokenizer.json")
        print(f"ORION: hazır veri kullanılıyor ({m.get('olusturma')}, {m.get('train_tokens')} belirteç); "
              "Vikipedi + derlem burada yeniden hazırlanmayacak", flush=True)
        return True
    except Exception as e:
        print(f"ORION: hazır veri kullanılamadı, burada hazırlanacak: {e!r}", flush=True)
        for n in ("lm-hazir.json", "train.bin", "val.bin", "tokenizer.json"):
            if os.path.exists(f"{data}/{n}"):
                os.remove(f"{data}/{n}")
        return False


hazir = fetch_hazir()
# MKQA Türkçe bilgi soruları (CC BY-SA 3.0) chat.prepare içinde sabit commit adresinden sha256 doğrulamasıyla iner;
# inemezse ya da hash uymazsa prepare hata verir (sessiz atlama yok). Ek argüman gerekmez.
prep = [sys.executable, "-m", "orion_core.chat", "prepare", "--out", data]
if tok:
    prep += ["--tokenizer", tok]
if extra:
    prep += ["--extra-dialogs", extra]
if DMMATH_URL.startswith("http"):
    prep += ["--extra-dialogs", DMMATH_URL]
if KOD_DIYALOG_URL.startswith("http"):
    prep += ["--extra-dialogs", KOD_DIYALOG_URL]
if KOD_SINAV_URL.startswith("http"):
    try:  # kodlama sınavı dosyası; inemezse sınav atlanır (eğitim etkilenmez)
        urllib.request.urlretrieve(KOD_SINAV_URL, "/kaggle/tmp/humaneval.jsonl.gz")
        os.environ["ORION_HUMANEVAL"] = "/kaggle/tmp/humaneval.jsonl.gz"
    except Exception as e:
        print(f"ORION: kodlama sınavı dosyası inemedi: {e!r}", flush=True)
for u in OZ_URLS.split():
    if u.startswith("http"):
        prep += ["--extra-dialogs", u]
for u in DIY_URLS.split():
    if u.startswith("http"):
        prep += ["--extra-dialogs", u]
for u in corpus_urls:
    prep += ["--corpus", u]
if corpus_urls:
    prep += ["--corpus-max-chars", CORPUS_MAX_CHARS]
    print(f"ORION: derlem {len(corpus_urls)} Release:", " ".join(corpus_urls), flush=True)
sh(*prep)
# Eğitim bütçesi: kalan süreden dışa aktarma (~25 dk), kendi kendine öğrenme ve güvenlik payı düşülür
_train_cap = int(minutes_left() - 25 - SELF_MIN - KOD_SELF_MIN - SAFETY_MIN)
if _train_cap < int(BUDGET_MIN):
    print(f"ORION: eğitim bütçesi {BUDGET_MIN} → {max(_train_cap, 30)} dk (12 saat sınırı; kalan {minutes_left():.0f} dk)", flush=True)
    BUDGET_MIN = str(max(_train_cap, 30))
# Büyük beyin her zaman ince ayar ayarlarıyla (büyütülmüş, eğitilmiş başlangıç) ve sınavla eğitilir
ft = bool(extra or teacher)
lr, dfrac = (FT_LR, FT_DIALOG_FRAC) if ft else ("5e-4", "0.25")
args = [sys.executable, "-m", "orion_core.chat", "train", "--data", data, "--out", f"{out}/chat-run", "--size", SIZE,
        "--steps", STEPS, "--batch", BATCH, "--budget-min", BUDGET_MIN, "--lr", lr, "--dialog-frac", dfrac]
if ft:
    args += ["--exam-every", FT_EXAM_EVERY]
if teacher:
    # İlk oturum (ckpt yok): öğretmenden büyüt (buyuk: genişlik; dev: genişlik + derinlik, işlev korunur), adım 0;
    # sonraki oturumlar ckpt'den devam (büyütme yok sayılır)
    args += ["--teacher", teacher, "--init-grown-from", teacher]
if SIZE == "dev":
    # ~361M: ekran kartı belleği için küçük toplu iş × 3 biriktirme (etkin toplu iş 24, buyuk ile aynı);
    # Muon optimizer (speedrun tekniği, muon.py, MIT): aynı öğrenme daha az adımda (Kaggle'da ölçülecek)
    # Muon öğrenme hızı 0.02 sıfırdan eğitim içindir; büyütülmüş, eğitilmiş modelde ilk oturumda bozulma görüldü
    # (ara sınav 2000'de 0,36): devamda daha düşük (doğrulanmadı, sonraki oturumda ölçülecek)
    # 2026-12-13 (Oturum 5): pencere 1024 → toplu iş 4 × 6 biriktirme (satır başına bellek iki katı; etkin 24 satır aynı)
    # 2026-12-13 (Oturum 5 hız ölçümü, sahibin onayı): kart başına en çok 7,8 GB / ~15 GB → toplu iş 8 × 3 biriktirme
    # (etkin 24 satır aynı, kartlar daha dolu). Bellek yetmezse aşağıda bir kez 4 × 6 ile ckpt'den devam edilir.
    args += ["--grad-accum", "3", "--optim", "muon", "--muon-lr", "0.008"]
if prev:
    args += ["--resume-from", prev]
_t_train = _time.time()
try:
    sh(*args)
except subprocess.CalledProcessError:
    if SIZE != "dev" or BATCH == "4":
        raise
    # Büyük olasılıkla ekran kartı belleği: eski ayarla (4 × 6) kalan bütçeyle, kayıtlı ckpt'den devam
    _left = max(int(float(BUDGET_MIN) - (_time.time() - _t_train) / 60), 30)
    print(f"ORION: eğitim kırıldı (toplu iş {BATCH}); 4 × 6 ile {_left} dk devam", flush=True)
    args[args.index("--batch") + 1] = "4"
    args[args.index("--grad-accum") + 1] = "6"
    args[args.index("--budget-min") + 1] = str(_left)
    sh(*args)
sh(sys.executable, "-m", "orion_core.chat", "export", "--run", f"{out}/chat-run", "--data", data, "--out", f"{out}/chat-export")
def _same_weights(a, b):
    # best.pt son ckpt ile aynı adımsa ikinci dışa aktarma aynı modeli yeniden sınar (Oturum 5: ~60 dk boşa)
    import torch
    try:
        return torch.load(a, map_location="cpu", weights_only=False).get("step") == \
            torch.load(b, map_location="cpu", weights_only=False).get("step")
    except Exception:
        return False


if os.path.exists(f"{out}/chat-run/best.pt") and _same_weights(f"{out}/chat-run/best.pt", f"{out}/chat-run/ckpt.pt"):
    print("ORION: en iyi sınav son adımda; ikinci dışa aktarma atlandı", flush=True)
elif os.path.exists(f"{out}/chat-run/best.pt"):
    sh(sys.executable, "-m", "orion_core.chat", "export", "--run", f"{out}/chat-run", "--data", data,
       "--out", f"{out}/chat-export-best", "--ckpt", "best.pt")
for f in glob.glob(f"{out}/chat-run/*.tmp"):
    os.remove(f)
# Kendi kendine öğrenme: denetlenebilir problemleri (çeviri "final" + kodla üretilen matematik) kendisi çözer; yalnız son
# cevabı doğru olan adımlı çözümler sonraki oturumun ek verisi olur. Hata olursa eğitim sonucu yine yayınlanır.
probs = sorted(glob.glob(f"{data}/extra*/extra-dialogs.jsonl*")) + ([extra] if extra and os.path.exists(extra) else [])
SELF_MIN = int(min(SELF_MIN, minutes_left() - SAFETY_MIN))
if SELF_MIN < 5:
    print(f"ORION: kendi kendine öğrenme atlandı: süre az (kalan {minutes_left():.0f} dk)", flush=True)
if probs and SELF_MIN >= 5:
    try:
        sl = [sys.executable, "-m", "orion_core.selflearn", "--model", f"{out}/chat-export", "--out", f"{out}/ozogrenme.jsonl.gz",
              "--limit", "20000", "--k", "4", "--budget-min", str(SELF_MIN)]
        for p_ in probs:
            sl += ["--problems", p_]
        sh(*sl)
    except Exception as e:
        print(f"ORION: kendi kendine öğrenme atlandı: {e!r}", flush=True)
# Kodla kendi kendine öğrenme: Orion testli problemlere kod yazar; testleri kum havuzunda geçen çözümler sonraki eğitime
KOD_SELF_MIN = int(min(KOD_SELF_MIN, minutes_left() - SAFETY_MIN))
if KOD_PROBLEM_URL.startswith("http") and KOD_SELF_MIN >= 5:
    try:
        urllib.request.urlretrieve(KOD_PROBLEM_URL, "/kaggle/tmp/kod-problem.jsonl.gz")
        sh(sys.executable, "-m", "orion_core.selflearn", "kod", "--model", f"{out}/chat-export", "--problems",
           "/kaggle/tmp/kod-problem.jsonl.gz", "--out", f"{out}/ozogrenme-kod.jsonl.gz", "--budget-min", str(KOD_SELF_MIN))
    except Exception as e:
        print(f"ORION: kodla kendi kendine öğrenme atlandı: {e!r}", flush=True)
print("bitti", flush=True)
