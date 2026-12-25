"""RunPod anahtar sınaması: YALNIZ okur, pod açmaz, para harcamaz.

Halka açık depoda koşar: günlük herkese açıktır. Bu yüzden anahtar, bakiye tutarı ve hesap bilgisi
YAZILMAZ; yalnız "çalışıyor mu" ve herkese açık kart fiyatları yazılır.
Çağrılar: REST GET /pods, GET /billing/pods; GraphQL yalnız 'query' (mutation yok).
"""
import json, os, socket, sys, time, urllib.error, urllib.request

REST = os.environ.get("RUNPOD_REST_URL", "https://rest.runpod.io/v1").rstrip("/")
GQL = os.environ.get("RUNPOD_GQL_URL", "https://api.runpod.io/graphql")
KEY = os.environ.get("RUNPOD_API_KEY", "").strip()


def ad_coz(host):
    for i in range(4):
        try:
            return sorted({a[4][0] for a in socket.getaddrinfo(host, 443)})
        except OSError as e:
            print(f"  [ad çözme {host}, deneme {i + 1}] {e}")
            time.sleep(5 * (i + 1))
    return []


def istek(url, body=None):
    h = {"Authorization": "Bearer " + KEY, "Accept": "application/json", "User-Agent": "orion-kampi-kontrol/1"}
    data = None
    if body is not None:
        assert "mutation" not in body["query"], "sınama yalnız okur"
        h["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, headers=h, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        try:  # hata gövdesi yalnız hata metnidir; başarı gövdesi asla yazılmaz
            print(f"  [{url.split('?')[0]} HTTP {e.code}] {e.read()[:200].decode('utf-8', 'replace')}")
        except Exception:
            pass
        return e.code, None
    except Exception as e:  # ağ ya da biçim hatası
        print(f"  [{url.split('?')[0]}] {type(e).__name__}: {str(e)[:200]}")
        return 0, None


def main():
    if not KEY:
        print("SONUÇ: RUNPOD_API_KEY sırrı bulunamadı (boş).")
        return 1
    satir = []
    for host in ("rest.runpod.io", "api.runpod.io"):
        ip = ad_coz(host)
        satir.append(f"Adres {host}: {'bulundu' if ip else 'BULUNAMADI'}")
    st, pods = istek(REST + "/pods")
    ok = st == 200
    satir.append(f"Anahtar (Podlar oku): {'ÇALIŞIYOR' if ok else 'OLMADI'} (HTTP {st})")
    if ok and isinstance(pods, list):
        acik = sum(1 for p in pods if (p or {}).get("desiredStatus") == "RUNNING")
        satir.append(f"Pod sayısı: {len(pods)} (çalışan: {acik})")
    st2, _ = istek(REST + "/billing/pods?bucketSize=day")
    satir.append(f"Faturalama okuma: {'açık' if st2 == 200 else 'kapalı/yok'} (HTTP {st2})")
    st3, me = istek(GQL, {"query": "query { myself { clientBalance } }"})
    bak = ((me or {}).get("data") or {}).get("myself") if isinstance(me, dict) else None
    if bak and bak.get("clientBalance") is not None:
        b = float(bak["clientBalance"])
        satir.append(f"Bakiye okunabildi: evet; 1 saatlik deneme için yeterli mi (≥ 3 $): {'evet' if b >= 3 else 'HAYIR'}")
    else:
        satir.append(f"Bakiye okunamadı (HTTP {st3}; GraphQL izni verilmedi olabilir, sorun değil)")
    st4, g = istek(GQL, {"query": "query { gpuTypes { id displayName memoryInGb secureCloud communityCloud securePrice communityPrice } }"})
    gpus = (((g or {}).get("data") or {}).get("gpuTypes") or []) if isinstance(g, dict) else []
    if gpus:
        satir.append("Kart fiyatları (saatlik $, herkese açık liste):")
        ist = ("A100", "H100", "L40S", "4090", "A6000", "L4", "3090", "A40")
        for x in sorted(gpus, key=lambda x: x.get("communityPrice") or x.get("securePrice") or 99):
            ad = x.get("displayName") or x.get("id") or "?"
            if any(k in ad for k in ist):
                satir.append(f"  {ad} {x.get('memoryInGb')} GB: topluluk {x.get('communityPrice')}, güvenli {x.get('securePrice')}")
    else:
        satir.append(f"Kart fiyatları okunamadı (HTTP {st4})")
    print("\n".join(satir))
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
