# MDPBench / OmniDocBench table-TEDS aggregation verification

Generated: 2026-12-06T19:40:15+08:00

## Result

**PASS** - 13/13 checks

## MDPBench

| Population | Table pages | Tables | Page-level TEDS | Pooled TEDS | Page-level vs official |
|---|---:|---:|---:|---:|---:|
| Official target (full 2,720) | - | - | 78.700 | - | 0.000 |
| Local full 2,720 (official population) | 616 | 1104 | 75.968 | 69.510 | -2.732 |
| Diagnostic: pure-default 2,546 (not official) | 562 | 1000 | 78.892 | 72.761 | +0.192 |

The official MDPBench population is the full 2,720 pages. The 2,546 subset is a
diagnostic only: it excludes the 174 hardest pages and must not replace the full-set score.

Decomposition (pp): {"official_target_population": "full_2720", "old_reported_pooled_full": 69.51, "aggregation_correction_pooled_to_page_full": 6.458, "full_page_level_vs_official": -2.732, "remaining_full_gap_vs_official": -2.732, "diagnostic_default2546_page_level": 78.892, "diagnostic_default2546_vs_official": 0.192, "diagnostic_population_correction_full_to_default": 2.923}

## OmniDocBench v1.6

| Convention | Table TEDS | Delta vs official 96.56 |
|---|---:|---:|
| Page-level (official notebook) | 96.502 | -0.058 |
| Pooled (old report) | 95.949 | -0.611 |

## Checks

| Check | Actual | Expected | Pass |
|---|---:|---:|---|
| full pooled table TEDS == old reported 69.51 | 0.695099 | 0.695099 | PASS |
| full page-level table TEDS == 75.968 | 0.759682 | 0.759682 | PASS |
| full page-level structure TEDS == 81.018 | 0.810179 | 0.810179 | PASS |
| default page-level table TEDS == 78.892 | 0.788915 | 0.788915 | PASS |
| default page-level structure TEDS == 83.749 | 0.837485 | 0.837485 | PASS |
| default pooled table TEDS == old 72.76 | 0.727612 | 0.727612 | PASS |
| full page-level vs official 78.70 (official population) | -0.027318 | -0.027318 | PASS |
| diagnostic default vs official 78.70 (not official population) | 0.001915 | 0.001915 | PASS |
| full page-level vs pooled delta == 6.458 pp | 0.064583 | 0.064583 | PASS |
| full vs default page-level delta == 2.923 pp | 0.029234 | 0.029233 | PASS |
| OmniDocBench page-level table TEDS == 96.502 | 0.965023 | 0.965023 | PASS |
| OmniDocBench pooled table TEDS == old 95.949 | 0.959490 | 0.959490 | PASS |
| OmniDocBench page-level vs official 96.56 | 0.965023 | 0.965600 | PASS |
