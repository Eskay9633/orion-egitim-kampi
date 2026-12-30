# Orion simulation dataset · Veri kartı

**Snapshot:** 2026-12-27. Canonical data release: [diyalog-kurgu](https://github.com/Eskay9633/orion-egitim-kampi/releases/tag/diyalog-kurgu). The release files may be replaced by later simulation runs; verify the hash and date for reproducibility.

## Purpose / Amaç

The deterministic simulation generates a fictional district, towns, independent world rules, events, document-like records, question-answer conversations, counterfactual twins and research tasks. The aim is to teach reading and reasoning from visible context rather than to memorize a knowledge base.

## Inspected published package

- File: `kurgu.jsonl.gz` (200,000 rows).
- SHA-256: `ecac29985cbefcc7876d8ea559ae874b69abd006d792a510e06c204df340dead`.
- Source/license labels: 199,746 `kurgu-kasaba / orion-kendi`; 254 `kurgu-kutuphane / kamu-mali`.
- Provenance limitation: 572 `oran` rows use stated real inflation or approximate temperature values, and 244 additional rows in other families contain TÜİK data through distractor augmentation. These are not all independently verified factual values. A source label alone does not establish wholly original provenance. At least 1,070 rows involve public-domain text or externally derived factual/statistical material.
- Since 2026-12-30 the simulation code uses only Orion's own sources: the public-domain library texts and the TÜİK/MGM figures were removed. Library chapters are built from each town's own event log (fictional authors), and rate lessons from the district's own market and weather records. Packages published earlier are unchanged and keep the provenance described above.
- The package precedes some newer simulation lessons. Its exact file hash, not the latest source code, identifies this snapshot.

## Structure and generation

JSONL rows can contain `q`/`a`, multi-turn `turns`, contextual `bilgi`, `kind`, `source`, `license` and `training_allowed`. See [simulation](simulasyon/), [generator](core-model/orion_core/kurgu.py) and [data validation](core-model/orion_core/veri_denetim.py). The intended 200,000-row selection applies group, family and repetition controls. Exam and training splits use separate seeds and selected rule combinations. These checks do not prove absence of all semantic leakage.

## Data lineage and licence

The goal is to strengthen first-party simulation and replace outside material with original simulated records. Historical external corpus and translated dialogue sources are documented separately in [DIS-VERI.md](shared/core-model/DIS-VERI.md), [derlem/README.md](derlem/README.md) and [ceviri/README.md](ceviri/README.md). This simulation release is not the entire chat training mixture.

[LICENSE](LICENSE) applies to Orion-owned portions only; third-party material, public-domain works and earlier publications retain their own status. See [LICENSE-SCOPE.md](LICENSE-SCOPE.md). Do not treat invented people, places or events as real. Model performance requires separate checkpoint evaluation.
