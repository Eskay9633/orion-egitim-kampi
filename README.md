# ORION — Turkish personal AI · Türkçe kişisel yapay zekâ

**Orion Eğitim Kampı / Orion Training Camp** is the public research and training repository of the Orion project, a Turkish-first personal assistant built from scratch. Its small language model is trained with a custom BPE tokenizer, its own simulation data, and separately documented training sources.

**Orion**, sıfırdan geliştirilen Türkçe öncelikli, kişisel yapay zekâ asistanıdır. Bu depo eğitim kodunu, simülasyonu, tokenizer'ı, veri üretimini, değerlendirme yöntemlerini ve yayımlanmış model paketlerini barındırır. Uygulamanın özel kaynak kodu, kişisel telefon verileri ve gizli anahtarlar burada bulunmaz.

## Proje ve kaynaklar · Project and resources

| Kaynak / Resource | Bağlantı / Link |
|---|---|
| Model sürümleri / Model releases | [GitHub Releases](https://github.com/Eskay9633/orion-egitim-kampi/releases) |
| Son yayımlanan sohbet modeli (O10) / Latest published chat checkpoint as of 2026-12-27 | [sohbet-kaggle-dev-0098240](https://github.com/Eskay9633/orion-egitim-kampi/releases/tag/sohbet-kaggle-dev-0098240) |
| Önceki sohbet modeli / Previous checkpoint | [sohbet-kaggle-dev-0094331](https://github.com/Eskay9633/orion-egitim-kampi/releases/tag/sohbet-kaggle-dev-0094331) |
| Simülasyon eğitim verisi / Simulation data | [diyalog-kurgu](https://github.com/Eskay9633/orion-egitim-kampi/releases/tag/diyalog-kurgu) |
| Model ve veri kartları / Model and dataset cards | [MODEL_CARD.md](MODEL_CARD.md) · [DATA_CARD.md](DATA_CARD.md) |
| Yapay zekâ rehberi / AI navigation guide | [llms.txt](llms.txt) |
| Lisans kapsamı / Licensing scope | [LICENSE](LICENSE) · [LICENSE-SCOPE.md](LICENSE-SCOPE.md) |
| Atıf / Citation | [CITATION.cff](CITATION.cff) |

## Mimari · Architecture

- **Sohbet beyni / Chat model:** 360M-class decoder-only GPT architecture, custom tokenizer, Turkish conversation, reading, reasoning and tool-use training. O10's release metadata reports 370,522,112 parameters and training step 98,240.
- **Komut beyni / Command model:** Türkçe istekleri yapısal komutlara dönüştüren ayrı bir model. Separate structured command model; not the same checkpoint as the chat brain.
- **Simülasyon / Simulation:** Kasaba, ilçe ve deney evrenleri; olaylar, kaynaklar, kurallar, karşı-olgusal ikizler ve çok turlu konuşmalar üreten deterministik motor. The simulation's fictional web pages teach searching, evidence comparison and source-grounded reasoning.
- **Eğitim yaklaşımı / Training direction:** Bilgi ezberlemek yerine okuma, yorumlama, mantık, araştırma ve güvenilir araç kullanımı. General factual knowledge should be retrieved when needed rather than assumed from memory. The project is moving toward a stronger own-data pipeline.

Current code locations: [Python training and data generators](core-model/orion_core/), [simulation engine](simulasyon/), [evaluation tests](core-model/tests/), [training scripts](kaggle/), [shared model documentation](shared/core-model/).

## Durum · Status (2026-12-27)

The public repository is under active development. New simulation code is **not** proof of learning by older checkpoints. Published model and dataset versions can differ from the current code. Refer to each release and its manifest when reproducing a result. O10 was trained before the newest simulation lessons; a new training result is not claimed.

Simülasyonun amacı özgün veri üretimidir. 200.000 satırlık yayımlanmış paket kendi kurgu verisi ağırlıklıdır, ancak kamu malı kitap parçaları ve gerçek istatistiklere dayalı dersler içerir. 2026-12-30'dan itibaren simülasyon kodu yalnız kendi kaynaklarımızı kullanır: kamu malı kitap metinleri ve TÜİK/MGM sayıları kaldırıldı, yerlerine kasabanın kendi yazarları, kendi olay kayıtlarından kurulan bölümler ve ilçenin kendi pazar/hava kayıtlarından oranlar geldi; daha önce yayımlanmış paketler değişmez. Geçmiş eğitimlerde belgelenen harici kaynaklar da kullanılmıştır; mevcut ağırlıklar bütünüyle dış verisiz olarak sunulmaz. Ayrıntılar [veri kartında](DATA_CARD.md) ve [harici veri açıklamasında](shared/core-model/DIS-VERI.md).

## Lisans · Licensing

[Orion Lisansı 1.1](LICENSE), hak sahibi olduğumuz içerik için bireysel ve ticari olmayan kullanıma izin verir; ticari kullanım yazılı izne tabidir. Harici veriler, üçüncü taraf kütüphaneleri, önceki yayınların hakları ve karma kaynaklarla eğitilmiş model ağırlıkları ayrıca değerlendirilir. Bu nedenle depo kaynakları halka açık olan özel lisanslı bir projedir, OSI onaylı bir açık kaynak lisansı iddia edilmez. [Kapsam ve istisnalar](LICENSE-SCOPE.md).

## Yerelde test · Local tests

```bash
cd core-model
pip install -r requirements.txt
python -m pytest -q
```

Training and release workflows are separate from local tests. No external credentials are included. Do not treat a source checkout or a successful test as evidence of a completed training run.

Orion is an experimental personal assistant. Model outputs may be incomplete, mistaken, or outdated. Verify important information independently.
