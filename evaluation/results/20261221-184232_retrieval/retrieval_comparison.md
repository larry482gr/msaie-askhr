# Retrieval comparison (no LLM)

- **run_at_utc**: 2026-12-21 18:42:26
- **dataset_version**: 1.0-draft
- **questions**: 16: G01, G02, G03, G04, G05, G06, G07, G08, G09, G10, G11, G12, G13, G14, G15, G19
- **ks**: [3, 5, 6, 10]
- **index_section**: {'collection': 'hr_policies_section_1000_100', 'chunks': 226, 'mean_chars': 277, 'chunk_size': 1000, 'chunk_overlap': 100}
- **embedder**: huggingface / sentence-transformers/all-MiniLM-L6-v2
- **index_plain**: {'collection': 'hr_policies_plain_1000_100', 'chunks': 89, 'mean_chars': 777, 'chunk_size': 1000, 'chunk_overlap': 100}

Relevance *primary* = the chunk's own section is an expected section; *covered* = an expected section is anywhere in the chunk's text. Precision is the share of the retrieved chunks that are relevant, so it is low whenever fewer than K sections are expected.

## Relevance: primary

| Strategy | K | Hit rate | Recall | Precision | MRR |
|---|---|---|---|---|---|
| section | 3 | 44% | 27% | 17% | 0.33 |
| section | 5 | 50% | 30% | 12% | 0.35 |
| section | 6 | 56% | 38% | 15% | 0.36 |
| section | 10 | 69% | 49% | 11% | 0.37 |
| plain | 3 | 19% | 14% | 6% | 0.09 |
| plain | 5 | 31% | 19% | 6% | 0.12 |
| plain | 6 | 38% | 21% | 6% | 0.13 |
| plain | 10 | 44% | 22% | 4% | 0.14 |

## Relevance: covered

| Strategy | K | Hit rate | Recall | Precision | MRR |
|---|---|---|---|---|---|
| section | 3 | 44% | 27% | 17% | 0.33 |
| section | 5 | 50% | 30% | 12% | 0.35 |
| section | 6 | 56% | 38% | 15% | 0.36 |
| section | 10 | 69% | 49% | 11% | 0.37 |
| plain | 3 | 44% | 31% | 17% | 0.34 |
| plain | 5 | 62% | 43% | 15% | 0.38 |
| plain | 6 | 81% | 50% | 16% | 0.42 |
| plain | 10 | 81% | 55% | 11% | 0.42 |

## Index and speed

| Strategy | Chunks | Mean chunk length (chars) | Mean query (ms) | p95 query (ms) |
|---|---|---|---|---|
| section | 226 | 277 | 12 | 29 |
| plain | 89 | 777 | 10 | 11 |

## Per question at K=6: rank of the first relevant chunk (primary / covered)

| ID | Expected | section | plain |
|---|---|---|---|
| G01 | POL-001 §5.1 | 1 / 1 | - / 1 |
| G02 | POL-001 §5.2 | 10 / 10 | 2 / 2 |
| G03 | POL-002 §5.1, POL-006 §7.2 | 1 / 1 | - / 1 |
| G04 | POL-003 §4.1, POL-003 §4.3, POL-003 §5.2 | 2 / 2 | - / 1 |
| G05 | POL-005 §5.1 | 1 / 1 | 2 / 2 |
| G06 | POL-002 §5.1, POL-006 §7.2, POL-004 §4.1, POL-004 §5.1 | - / - | 5 / 5 |
| G07 | POL-005 §4.1, POL-005 §5.2, POL-006 §9.1 | 2 / 2 | - / 1 |
| G08 | POL-005 §6.4, POL-006 §9.2 | - / - | - / 6 |
| G09 | POL-004 §4.1, POL-004 §4.2, POL-006 §7.4, POL-006 §10.1 | 1 / 1 | 2 / 2 |
| G10 | POL-001 §5.3, POL-001 §6.2, POL-006 §6.2, POL-006 §6.3 | 7 / 7 | 10 / 5 |
| G11 | POL-001 §6.4, POL-006 §6.4 | - / - | - / - |
| G12 | POL-001 §5.2, POL-001 §5.3 | 3 / 3 | 4 / 4 |
| G13 | POL-003 §4.1, POL-003 §4.2, POL-003 §5.3, POL-004 §4.1, POL-004 §5.1, POL-006 §8.5 | 6 / 6 | - / 6 |
| G14 | POL-003 §4.3, POL-003 §5.2, POL-006 §8.2, POL-006 §8.5 | - / - | - / - |
| G15 | POL-003 §4.3, POL-003 §5.3, POL-006 §8.4, POL-006 §8.5 | - / - | - / - |
| G19 | POL-003 §6.1, POL-003 §6.2, POL-006 §8.5 | 5 / 5 | 6 / 6 |

A dash means no relevant chunk among the top 10 retrieved.
