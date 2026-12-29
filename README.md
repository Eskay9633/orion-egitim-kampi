# ORION | Türkçe kişisel yapay zekâ · Turkish personal AI

**Orion Eğitim Kampı**, Türkçe öncelikli kişisel yapay zekâ Orion'un herkese açık araştırma ve eğitim deposudur. Orion'un hedefi, hazır bir dil modeline bağımlı olmadan, kendi simülasyonundan öğrenen; okuyan, yorumlayan, araştıran ve yapılandırılmış araçlarını güvenilir biçimde kullanan küçük bir asistan geliştirmektir.

**Orion Training Camp** is the public research and training repository for Orion, a Turkish-first personal assistant developed from scratch. Its goal is a compact assistant that learns from its own simulated experiences, understands context, researches information, compares evidence and uses structured tools reliably.

Bu depo model eğitim kodunu, simülasyon motorunu, veri üreticilerini, tokenizer'ı, sınavları ve yayımlanmış model/veri paketlerini içerir. Özel Android uygulama kaynakları ve kişisel telefon verileri bu depoda değildir.

## Güncel durum · Current status

**30 Aralık 2026 (TSİ) / 30 December 2026 (Türkiye time).** Model, tokenizer ve simülasyon ayrı sürümlenir. Aşağıdaki rakamlar kamuya açık sürüm ve iş akışı kayıtlarından alınmıştır.

| Bileşen / Component | Doğrulanmış durum / Verified status |
|---|---|
| Sohbet beyni / Chat model | **O10** · [370,522,112 parametre / parameters, 98,240 eğitim adımı / steps](https://github.com/Eskay9633/orion-egitim-kampi/releases/tag/sohbet-kaggle-dev-0098240) · 360M sınıfı |
| Bağlam penceresi / Context window | 1,024 token |
| Mevcut modelin sözlüğü / Released model vocabulary | 16,384 token (O10 ile yayımlanan tokenizer) |
| Güncel özel BPE sözlüğü / Current custom BPE | **17,408 token**, önceki 16,384 kimliğe eklemeli genişleme · [kaynak / source](shared/core-model/sohbet-tokenizer.json) |
| Yayımlanmış simülasyon paketi / Published simulation data | **200,000 konuşma / conversations**, 351,000 satırlık havuzdan / from candidate pool; [29 Aralık koşusu / run 52455270355](https://github.com/Eskay9633/orion-egitim-kampi/actions/runs/52455270355) |
| Çok turlu örnekler / Multi-turn examples | 47,805 (seçilen paketin %23,90'ı / 23.90% of selected data) |
| Tam ikiz grupları / Complete twin groups | 2,674; eksik seçilen grup / incomplete selected groups: 0 |
| Seçilen veri tokeni / Selected data tokens | 24,333,359 (üretim raporu / generation report) |
| Kod testleri / Code tests | [869 passed, 8 skipped](https://github.com/Eskay9633/orion-egitim-kampi/actions/runs/52603998090) (29 Aralık / December) |
| O11 | Beklemede; yeni eğitim sonucu yok / on hold, no new training result |

**Önemli:** 17,408 parçalı sözlük kaynak kodunda hazırdır; mevcut O10 ağırlıkları 16,384 parçalık sözlükle yayımlanmıştır. Yeni tokenların eğitim kazanımı henüz ölçülmemiştir. O11'in veri ve devam noktası uyumu doğrulanmadan yeni model başarısı iddia edilmez. **The newer vocabulary and data do not imply that O10 has learned them.**

## Orion nasıl öğrenir? · How Orion learns

### 1. Kendine ait simülasyon / First-party simulation

[Simülasyon](simulasyon/) kasaba ve ilçelerde yaşayan kurgu kişiler, olaylar, kurallar, kurumlar ve belge benzeri kaynaklar üretir. Eğitim örnekleri yalnızca isim/sayı değiştirmekten ibaret değildir: farklı dünya kuralları, olayların sonuçları, eksik bilgi, yanlış karar ve karşı-olgusal senaryolar bulunur.

- **Yaşayan dünyalar:** ulaşım, okul, enerji, ekonomi, sağlık ve pazar gibi alanların neden-sonuç ilişkileri.
- **Çok turlu bağlam:** önceki bilgi ve kararları takip etme, düzeltme, yorumlama ve sonuç çıkarma.
- **Araştırma:** kurgu arama sonuçlarından kaynak seçme, çelişen iddiaları karşılaştırma, eksik bilgi fark etme ve kaynaklı cevap verme.
- **İkiz örnekler:** aynı soru farklı bilgiyle sorulduğunda cevabın gerektiğinde değişmesi; kural değişikliklerinin etkisini sınama.
- **Kalite kontrolü:** veri denetimi, tekrar sınırları, dengeli seçim, eğitim/sınav ayrımı ve yayın öncesi kalite kapısı.

The simulation creates fictional districts, interacting events, rule-governed worlds, document-like sources, counterfactual pairs and multi-turn reasoning tasks. Quality controls check candidate selection, repetition and other data defects before publication. Passing them is not proof of perfect semantic accuracy.

### 2. Okuma ve araştırma / Reading and research

Orion'un hedefi ansiklopedik bilgileri sürekli ezberlemek değil, gerektiğinde bilgiyi bulmak, metni anlamak ve kaynak seçmektir. Araştırma, dil modelinin anlama yeteneği ve yapılandırılmış araçları kullanma ayrı ayrı ölçülür. Kaynaklar birer bilgi girdisidir; sayfalardaki talimatlar güvenilir komut olarak kabul edilmemelidir.

The training direction prioritizes comprehension, reasoning, grounded research and tool use over memorizing facts. Sources are evidence, not trusted execution instructions. A model should recognize missing information rather than fabricate an answer.

### 3. Model mimarisi / Model architecture

- **Sohbet beyni / Chat brain:** decoder-only GPT-style model, custom Turkish BPE, conversation, reading, reasoning and research.
- **Komut beyni / Command brain:** ayrı model; Türkçe istekleri desteklenen yapılandırılmış işlemlere dönüştürür. A distinct model, not the chat checkpoint.
- **Tokenizer:** Türkçe özel BPE. Yeni parçalar önceki token kimliklerini koruyacak şekilde eklenir.
- **Eğitim / Training:** [Python çekirdeği](core-model/orion_core/), [Kaggle betikleri](kaggle/), [değerlendirme testleri](core-model/tests/).

## Veri ve değerlendirme · Data and evaluation

[Son yayımlanan kurgu paketi](https://github.com/Eskay9633/orion-egitim-kampi/releases/tag/diyalog-kurgu) 29 Aralık 2026'da 18:29 TSİ'de (15:29 UTC) güncellendi. 39 ilçeden seçilen 200,000 satır, 1,165 farklı örnek türü, 10,488 deney ailesi satırı ve 2,674 tam ikiz grubu üretim raporunda yer alır. `kurgu.jsonl.gz` dosyasının SHA-256 değeri:

```
d5ae46f998bb017dc03af70540e3855233b963b4053a674c57513102e5d35152
```

Bu yayın, [Türkçe sayılara bağlı ekleri koruyan sonraki düzeltmeden](https://github.com/Eskay9633/orion-egitim-kampi/commit/3151d4c1edf4a412d5574e8010206ab90e6791ea) önce üretildi. Düzeltilmiş kodun testi geçti; aynı düzeltmeyle yenilenmiş veri paketi henüz doğrulanmadı.

**Kaynak politikası:** Yeni eğitimin yönü Orion'un kendi simülasyon verisidir. Ancak geçmiş model ağırlıkları dış kaynakları ve çeviri verilerini de görmüştür. Önceki yayımlanan paketlerde kamu malı metin ve dışarıdan türetilmiş bilgiler saptanmıştır. Mevcut eğitim yükleyicisi de başka derlem ve diyalog kaynaklarını keşfedebilmektedir; yalnızca kendi verisinin kullanıldığı tam bir eğitim henüz doğrulanmamıştır. Kaynak geçmişi saklanır, lisanslar korunur. [Veri kartı](DATA_CARD.md) · [Dış veri açıklaması](shared/core-model/DIS-VERI.md).

**English:** The latest published simulation package was updated at 15:29 UTC on 29 December and predates a subsequent training-generator correction for Turkish number suffixes. A successful code test is not evidence that the released dataset was regenerated. First-party simulation is the project's intended training direction; historical model weights include external sources, and a strictly own-data-only training run has not yet been verified. Refer to release manifests, dataset hashes and evaluation results rather than inferring capabilities from source code.

## Proje rehberi · Project links

| Kaynak / Resource | Bağlantı / Link |
|---|---|
| Son model / Latest chat checkpoint (O10) | [sohbet-kaggle-dev-0098240](https://github.com/Eskay9633/orion-egitim-kampi/releases/tag/sohbet-kaggle-dev-0098240) |
| Önceki model / Previous checkpoint (O9) | [sohbet-kaggle-dev-0094331](https://github.com/Eskay9633/orion-egitim-kampi/releases/tag/sohbet-kaggle-dev-0094331) |
| Model ve veri paketleri / Releases | [GitHub Releases](https://github.com/Eskay9633/orion-egitim-kampi/releases) |
| Model kartı / Model card | [MODEL_CARD.md](MODEL_CARD.md) |
| Veri kartı / Data card | [DATA_CARD.md](DATA_CARD.md) |
| Yapay zekâlar için kısa rehber / AI navigation | [llms.txt](llms.txt) |
| Lisans ve kapsam / Licence and scope | [LICENSE](LICENSE) · [LICENSE-SCOPE.md](LICENSE-SCOPE.md) |
| Atıf / Citation | [CITATION.cff](CITATION.cff) |

## Lisans · Licensing

[Orion Lisansı 1.1](LICENSE), Orion'un hak sahibi olduğu içerik için kişisel ve ticari olmayan kullanıma izin verir. **Ticari kullanım yazılı izne tabidir.** Harici verilerin, üçüncü taraf kütüphanelerinin ve önceki yayınların kendi hak ve lisans koşulları korunur. Bu depo kamuya açık kaynak kodu sunar; lisans OSI onaylı açık kaynak lisansı olarak tanımlanmaz. Ayrıntılar [lisans kapsamındadır](LICENSE-SCOPE.md).

The Orion License 1.1 permits personal and noncommercial use of project-owned material; commercial use requires written permission. Third-party and historical release terms remain applicable.

## Yerelde test · Local tests

```bash
cd core-model
pip install -r requirements.txt
python -m pytest -q
```

Orion deneysel bir kişisel asistandır. Kod testi, veri üretimi, model eğitimi ve gerçek cihazda kullanım farklı ölçümlerdir. Önemli cevapları ayrıca doğrulayın. / Orion is experimental; independently verify important outputs.
