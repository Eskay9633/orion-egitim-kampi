"""RunPod anahtar sınaması: YALNIZ okur (GET), pod açmaz, para harcamaz.

Halka açık depoda koşar: günlük herkese açıktır. Bu yüzden anahtar ve hesap bilgisi YAZILMAZ;
yalnız "çalışıyor mu", pod sayısı ve herkese açık kart fiyatları yazılır.
Adres: RunPod SDK 2.x REST'i (https://api.runpod.io/v2). Eski rest.runpod.io/v1 artık çözülmüyor (2026-12-25).
"""
import json, os, sys, urllib.error, urllib.request

API = os.environ.get("RUNPOD_API_BASE_URL", "https://api.runpod.io").rstrip("/")
KEY = os.environ.get("RUNPOD_API_KEY", "").strip()


def oku(yol):
    req = urllib.request.Request(API + yol, headers={
        "Authorization": "Bearer " + KEY, "Accept": "application/json", "User-Agent": "orion-kampi-kontrol/2"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        try:  # yalnız hata metni yazılır; başarılı cevabın gövdesi asla
            print(f"  [{yol.split('?')[0]} HTTP {e.code}] {e.read()[:200].decode('utf-8', 'replace')}")
        except Exception:
            pass
        return e.code, None
    except Exception as e:
        print(f"  [{yol.split('?')[0]}] {type(e).__name__}: {str(e)[:200]}")
        return 0, None


def main():
    if not KEY:
        print("SONUÇ: RUNPOD_API_KEY sırrı bulunamadı (boş).")
        return 1
    satir = []
    st, d = oku("/v2/pods")
    ok = st == 200
    satir.append(f"Anahtar (Podlar oku): {'ÇALIŞIYOR' if ok else 'OLMADI'} (HTTP {st})")
    if ok and isinstance(d, dict):
        pods = d.get("pods") or []
        acik = sum(1 for p in pods if str((p or {}).get("desiredStatus") or (p or {}).get("status") or "").upper() == "RUNNING")
        satir.append(f"Pod sayısı: {len(pods)} (çalışan: {acik})")
    st2, g = oku("/v2/catalog/gpus")
    gpus = (g or {}).get("gpus") or [] if isinstance(g, dict) else []
    satir.append(f"Katalog okuma: {'ÇALIŞIYOR' if st2 == 200 else 'OLMADI'} (HTTP {st2})")
    if gpus:
        satir.append("Kart fiyatları (1 kart, saatlik $):")
        ist = ("A100", "H100", "L40S", "4090", "A6000", "L4", "3090", "A40", "5090", "H200")

        def fiyat(x):
            p = x.get("price") or {}
            v = [p.get(k) for k in ("community", "secure") if p.get(k)]
            return min(v) if v else 99

        for x in sorted(gpus, key=fiyat):
            ad = str(x.get("name") or x.get("id") or "?")
            if any(k in ad for k in ist):
                p = x.get("price") or {}
                satir.append(f"  {ad} {x.get('memory')} GB: topluluk {p.get('community')}, güvenli {p.get('secure')}")
    print("\n".join(satir))
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
