# Orion chat and command models · Model kartı

**Snapshot:** 2026-12-30 (Türkiye time). This card describes public checkpoint releases; it does not certify unpublished code or the model on an individual device.

## Chat model

| Field | Public release metadata |
|---|---|
| Project | Orion, Turkish-first personal assistant |
| Architecture | Small GPT-style autoregressive language model, custom BPE tokenizer |
| Latest published checkpoint | [sohbet-kaggle-dev-0098240](https://github.com/Eskay9633/orion-egitim-kampi/releases/tag/sohbet-kaggle-dev-0098240) (O10; 2026-12-21) |
| Parameter count | 370,522,112 as reported by this release (360M class) |
| Training step | 98,240 |
| Released O10 vocabulary | 16,384 tokens |
| Current source vocabulary | 17,408 tokens, append-only expansion; [tokenizer](shared/core-model/sohbet-tokenizer.json) |
| Training status | O11 on hold; no new training result verified |

The repository vocabulary is newer than the released O10 vocabulary. Do not substitute it for the tokenizer distributed with O10. The new tokens' learned behavior and the O11 continuation are not yet verified.
| Previous checkpoint | [sohbet-kaggle-dev-0094331](https://github.com/Eskay9633/orion-egitim-kampi/releases/tag/sohbet-kaggle-dev-0094331) (O9) |

The model was developed from scratch and continued from earlier Orion checkpoints. The tokenizer, training code, model files and release manifests are distributed separately. Consult the particular manifest for architecture, hashes and reported evaluation metrics. Historical training includes external and translated sources; a completely own-data model is a research direction, not a claim about these weights.

## Command model

A separate structured command model maps Turkish requests to supported machine-language actions. The [command training code](core-model/orion_core/train.py) and [historical external data notes](shared/core-model/DIS-VERI.md) document the data path. Earlier command releases use both generated and external examples; the [own-data command experiment](https://github.com/Eskay9633/orion-egitim-kampi/releases/tag/saf-deney-20261204-2149) is a separate experimental release, not a production replacement.

## Intended direction and limitations

- Turkish conversation, comprehension, context, reasoning and explicit source use.
- Personal-assistant research, with structured tools and separately evaluated action selection.
- The model can hallucinate, misread context and make incorrect decisions. A generated answer is not independent evidence.
- Model scores are checkpoint- and exam-dependent. A later dataset or simulation feature does not imply that a previously trained checkpoint learned it.
- No benchmark comparison or deployment claim is made without checkpoint-specific evaluation.

## Licence and attribution

See [LICENSE-SCOPE.md](LICENSE-SCOPE.md). Existing mixed-source model releases are not automatically re-licensed by the new repository licence. Use the release notices and the underlying sources' terms; obtain permission where required.
