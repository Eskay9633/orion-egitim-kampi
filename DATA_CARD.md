# Orion simulation dataset · Veri kartı

**Snapshot:** 2026-12-30 (Türkiye time). Canonical data release: [diyalog-kurgu](https://github.com/Eskay9633/orion-egitim-kampi/releases/tag/diyalog-kurgu). The release files may be replaced by later simulation runs; verify the hash and date for reproducibility.

## Purpose / Amaç

The deterministic simulation generates a fictional district, towns, independent world rules, events, document-like records, question-answer conversations, counterfactual twins and research tasks. The aim is to teach reading and reasoning from visible context rather than to memorize a knowledge base.

## Current published package (29 December 2026)

- [Run 52455270355](https://github.com/Eskay9633/orion-egitim-kampi/actions/runs/52455270355), source commit `ad1b9c57`, package updated 15:29 UTC.
- `kurgu.jsonl.gz`: 200,000 selected rows, 351,000 candidate pool rows, 39 districts.
- 47,805 selected multi-turn conversations; 2,674 complete twin groups, zero incomplete selected groups, 1,165 reported example types, 24,333,359 selected tokens.
- Published gzip SHA-256: `d5ae46f998bb017dc03af70540e3855233b963b4053a674c57513102e5d35152` (release asset digest).
- Quality gate passed, but the release precedes [commit 3151d4c](https://github.com/Eskay9633/orion-egitim-kampi/commit/3151d4c1edf4a412d5574e8010206ab90e6791ea), a later correction for Turkish number suffixes in numeric training twins. A regenerated package using that correction is not yet verified. The current published bytes have not been independently re-audited for source purity; the historical audit below applies only to its own hash.

## Previously inspected package (27 December 2026; historical snapshot)

- File: `kurgu.jsonl.gz` (200,000 rows).
- SHA-256: `ecac29985cbefcc7876d8ea559ae874b69abd006d792a510e06c204df340dead`.
- Source/license labels: 199,746 `kurgu-kasaba / orion-kendi`; 254 `kurgu-kutuphane / kamu-mali`.
- Provenance limitation: 572 `oran` rows use stated real inflation or approximate temperature values, and 244 additional rows in other families contain TÜİK data through distractor augmentation. These are not all independently verified factual values. A source label alone does not establish wholly original provenance. At least 1,070 rows involve public-domain text or externally derived factual/statistical material.
- The package precedes some newer simulation lessons. Its exact file hash, not the latest source code, identifies this snapshot.

## Structure and generation

JSONL rows can contain `q`/`a`, multi-turn `turns`, contextual `bilgi`, `kind`, `source`, `license` and `training_allowed`. See [simulation](simulasyon/), [generator](core-model/orion_core/kurgu.py) and [data validation](core-model/orion_core/veri_denetim.py). The intended 200,000-row selection applies group, family and repetition controls. Exam and training splits use separate seeds and selected rule combinations. These checks do not prove absence of all semantic leakage.

## Data lineage and licence

The goal is to strengthen first-party simulation and replace outside material with original simulated records. Historical external corpus and translated dialogue sources are documented separately in [DIS-VERI.md](shared/core-model/DIS-VERI.md), [derlem/README.md](derlem/README.md) and [ceviri/README.md](ceviri/README.md). This simulation release is not the entire chat training mixture.

[LICENSE](LICENSE) applies to Orion-owned portions only; third-party material, public-domain works and earlier publications retain their own status. See [LICENSE-SCOPE.md](LICENSE-SCOPE.md). Do not treat invented people, places or events as real. Model performance requires separate checkpoint evaluation.
