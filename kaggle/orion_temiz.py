# Orion sohbet beyni — YALNIZ KENDİ SİMÜLASYONUMUZDAN sıfırdan eğitim (Kaggle ekran kartı oturumu).
# Sahibin kuralı (2026-12-31): "eğitim verisi yalnızca kendi simülasyonumuzdan gelmeli". O12'nin karışık hattının
# (orion_sohbet.py: derlem, hazır veri, açık setler, çeviri, dmmath, kod, öğretmen) yerine ayrı, kapalı hat:
#   * tek girdi: kurgu-temiz-<sha8>/kurgu.jsonl.gz (dondurulmuş), sha256 sabit (kaggle-temiz.yml doldurur), uymazsa DUR;
#   * sözlük: kaggle/temiz-girdi.txt 2. satırı (2027-01-01: yalnız simülasyondan öğrenilmiş sözlük), depo commit'inden, sha256 sabit, uymazsa DUR;
#   * kod: halka açık depo, sabit commit (oturum boyunca değişmez);
#   * prepare --yalniz-kendi --sadece-sim: kişilik diyaloğu, Vikipedi, derlem, hazır veri, açık set, MKQA YOK;
#     boş veri dizini şart (önbellek yok); doğrulama akışı paketten ayrılan konuşmalar;
#   * eğitim: öğretmen yok, büyütme yok, dialog_frac 1; ilk oturum sıfırdan, sonrakiler yalnız bu hattın kendi devam
#     noktasından (kaggle-devam-temiz-<boy>; kimlik dosyası aynı girdi + tokenizer + hat değilse DUR);
#   * kendi kendine öğrenme, komut beyni, kod sınavı yok. O11 devam noktasına (kaggle-devam-<boy>) dokunulmaz.
# Çıktı /kaggle/working/out: chat-run (ckpt), chat-export (model), temiz.json (girdi kimlikleri).
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

SIZE = "__SIZE__"
STEPS = "__STEPS__"
BATCH = "__BATCH__"
BUDGET_MIN = "__BUDGET__"
DEVAM_MIN = int("__DEVAM__")  # 2027-01-01: >0 ise devam noktası ŞART (en az bu adımda); yoksa oturum durur, sıfırdan başlamaz
CODE_SHA = "__CODESHA__"
REPO = "https://github.com/Eskay9633/orion-egitim-kampi.git"
KURGU_URL = "__KURGU__"
KURGU_SHA = "__KURGUSHA__"
TOK_URL = "https://raw.githubusercontent.com/Eskay9633/orion-egitim-kampi/__CODESHA__/__TOKPATH__"
TOK_SHA = "__TOKSHA__"
DEVAM_URL = "https://github.com/Eskay9633/orion-egitim-kampi/releases/download/kaggle-devam-temiz-__SIZE__/"
HAT = "orion-temiz-v1"
SESSION_START = time.time()
SESSION_LIMIT_MIN, SAFETY_MIN, EXPORT_MIN = 570, 30, 40


def sh(*a):
    print("+", " ".join(a), flush=True)
    t = time.time()
    subprocess.run(a, check=True)
    print(f"ORION: süre {' '.join(x for x in a[1:4] if not x.startswith('/'))}: {(time.time() - t) / 60:.1f} dk", flush=True)


def sha256(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def indir(url, dst, want=None):
    err = None
    for k in range(1, 5):
        try:
            urllib.request.urlretrieve(url, dst)
            err = None
            break
        except Exception as e:
            err = e
            print(f"ORION: indirilemedi ({k}/4): {url}: {e!r}", flush=True)
            time.sleep(15 * k)
    if err is not None:
        raise SystemExit(f"ORION HATA: {url} indirilemedi: {err!r}")
    if want is not None:
        got = sha256(dst)
        if got != want:
            raise SystemExit(f"ORION HATA: {os.path.basename(dst)} sha256 uymuyor: {got} != {want}")
        print(f"ORION: {os.path.basename(dst)} doğrulandı ({want[:12]}…)", flush=True)


for v in (SIZE, STEPS, BATCH, BUDGET_MIN, CODE_SHA, KURGU_URL, KURGU_SHA):
    if v.startswith("__"):
        raise SystemExit("ORION HATA: ayar doldurulmamış")
os.makedirs("/kaggle/tmp", exist_ok=True)
tmp = "/kaggle/tmp/temiz"
if os.path.exists(tmp):
    raise SystemExit("ORION HATA: geçici dizin dolu (önbellek kullanılmaz)")
os.makedirs(tmp)
sh("git", "clone", REPO, "/kaggle/working/src")
sh("git", "-C", "/kaggle/working/src", "checkout", "-q", CODE_SHA)
sh(sys.executable, "-m", "pip", "install", "-q", "regex")
os.chdir("/kaggle/working/src/core-model")
data, out = f"{tmp}/data", "/kaggle/working/out"
os.makedirs(out, exist_ok=True)
kurgu, tok = f"{tmp}/kurgu.jsonl.gz", f"{tmp}/sozluk.json"
indir(KURGU_URL, kurgu, KURGU_SHA)
indir(TOK_URL, tok, TOK_SHA)
kimlik = {"hat": HAT, "kurgu_sha256": KURGU_SHA, "kurgu_url": KURGU_URL, "tokenizer_sha256": TOK_SHA,
          "kod": CODE_SHA, "boy": SIZE}

# Devam: yalnız bu hattın kendi devam noktası ve kimliği birebir aynıysa; yoksa sıfırdan
prev = ""
# Sıfırdan YALNIZ devam dosyası gerçekten yoksa (404). Başka her okuma hatasında oturum durur: geçici bir ağ
# hatası ikinci oturumu sessizce sıfırdan başlatıp ilk oturumu boşa çıkarmasın (2027-01-01).
try:
    urllib.request.urlretrieve(DEVAM_URL + "temiz.json", f"{tmp}/devam-temiz.json")
    devam_var = True
except urllib.error.HTTPError as e:
    if e.code != 404:
        raise SystemExit(f"ORION HATA: devam noktası okunamadı (HTTP {e.code}); sıfırdan başlanmaz")
    if DEVAM_MIN > 0:
        raise SystemExit("ORION HATA: devam noktası istendi ama yok (404); sıfırdan başlanmaz")
    devam_var = False
except Exception as e:
    raise SystemExit(f"ORION HATA: devam noktası okunamadı ({e!r}); sıfırdan başlanmaz")
if devam_var:
    eski = json.load(open(f"{tmp}/devam-temiz.json", encoding="utf-8"))
    if {k: eski.get(k) for k in ("hat", "kurgu_sha256", "tokenizer_sha256", "boy")} != \
            {k: kimlik[k] for k in ("hat", "kurgu_sha256", "tokenizer_sha256", "boy")}:
        raise SystemExit(f"ORION HATA: devam noktası başka girdiyle eğitilmiş: {eski}")
    if not (DEVAM_MIN <= int(eski.get("adim") or 0) < int(STEPS)):
        raise SystemExit(f"ORION HATA: devam adımı {eski.get('adim')} beklenen aralıkta değil (en az {DEVAM_MIN}, hedef {STEPS})")
    prev = f"{tmp}/prev-ckpt.pt"
    with open(prev, "wb") as w:
        k = 0
        while True:
            pth = f"{prev}.part{k:02d}"
            try:
                urllib.request.urlretrieve(f"{DEVAM_URL}ckpt.pt.part{k:02d}", pth)
            except Exception:
                break
            with open(pth, "rb") as r:
                w.write(r.read())
            os.remove(pth)
            k += 1
    if not eski.get("ckpt_sha256"):
        raise SystemExit("ORION HATA: devam noktasında ckpt özeti yok")
    if k == 0:
        indir(DEVAM_URL + "ckpt.pt", prev, eski["ckpt_sha256"])
    elif sha256(prev) != eski["ckpt_sha256"]:
        raise SystemExit("ORION HATA: devam checkpoint'i bozuk")
    urllib.request.urlretrieve(DEVAM_URL + "tokenizer.json", f"{tmp}/prev-tokenizer.json")
    if sha256(f"{tmp}/prev-tokenizer.json") != TOK_SHA:
        raise SystemExit("ORION HATA: devam noktasının sözlüğü bu hattınki değil")
    os.replace(f"{tmp}/prev-tokenizer.json", f"{tmp}/tokenizer.json")
    print(f"ORION: temiz hattın devam noktası ({eski.get('adim')}. adım) indirildi", flush=True)
else:
    print("ORION: devam noktası yok (404), sıfırdan", flush=True)

sh(sys.executable, "-m", "orion_core.chat", "prepare", "--out", data, "--tokenizer", tok, "--no-open-data", "--no-mkqa",
   "--yalniz-kendi", "--sadece-sim", "--girdi-sha256", KURGU_SHA, "--extra-dialogs", kurgu)
dj = json.load(open(f"{data}/data.json", encoding="utf-8"))
if dj.get("source") != "Orion simülasyonu (kurgu-kasaba)" or dj.get("persona_dialogs") or dj.get("train_tokens") \
        or dj.get("tokenizer_sha256") != TOK_SHA or set(dj["ceviri"]["kaynaklar"]) != {"kurgu-kasaba"}:
    raise SystemExit(f"ORION HATA: hazırlık beklenen temiz veri değil: {dj.get('source')}")
kimlik["veri"] = {k: dj[k] for k in ("dialog_tokens", "val_tokens", "sadece_sim", "vocab")}
print("ORION: temiz veri:", json.dumps(kimlik["veri"], ensure_ascii=False), flush=True)

left = SESSION_LIMIT_MIN - (time.time() - SESSION_START) / 60 - EXPORT_MIN - SAFETY_MIN
budget = str(int(max(30, min(float(BUDGET_MIN), left))))
args = [sys.executable, "-m", "orion_core.chat", "train", "--data", data, "--out", f"{out}/chat-run", "--size", SIZE,
        "--steps", STEPS, "--batch", BATCH, "--budget-min", budget, "--lr", "5e-4", "--dialog-frac", "1.0",
        "--exam-every", "2000"]
if SIZE == "dev":
    args += ["--grad-accum", "3", "--optim", "muon", "--muon-lr", "0.02"]
if prev:
    args += ["--resume-from", prev]
sh(*args)
sh(sys.executable, "-m", "orion_core.chat", "export", "--run", f"{out}/chat-run", "--data", data, "--out", f"{out}/chat-export")
st = json.load(open(f"{out}/chat-run/status.json", encoding="utf-8"))
kimlik.update(adim=st.get("step"), ckpt_sha256=sha256(f"{out}/chat-run/ckpt.pt"))
json.dump(kimlik, open(f"{out}/temiz.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("bitti", flush=True)
