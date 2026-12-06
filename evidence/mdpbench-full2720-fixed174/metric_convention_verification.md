# MDPBench / OmniDocBench table-TEDS aggregation verification

Generated: 2026-12-06T18:09:50+08:00

## Result

**PASS** - 12/12 checks

## MDPBench

| Population | Table pages | Tables | Page-level TEDS | Pooled TEDS | Page - pooled |
|---|---:|---:|---:|---:|---:|
| Full 2,720 (mixed decoding) | 616 | 1104 | 75.968 | 69.510 | +6.458 |
| Pure-default 2,546 | 562 | 1000 | 78.892 | 72.761 | +6.130 |
| Official target | - | - | 78.70 | - | - |

Decomposition (pp): {"old_reported_pooled_full": 69.51, "aggregation_correction_pooled_to_page_full": 6.458, "population_correction_full_to_default": 2.923, "corrected_default_vs_official": 0.192, "derived_from_old_to_official": 0.192}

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
| default page-level vs official 78.70 (like-for-like) | 0.788915 | 0.787000 | PASS |
| full page-level vs pooled delta == 6.458 pp | 0.064583 | 0.064583 | PASS |
| full vs default page-level delta == 2.923 pp | 0.029234 | 0.029233 | PASS |
| OmniDocBench page-level table TEDS == 96.502 | 0.965023 | 0.965023 | PASS |
| OmniDocBench pooled table TEDS == old 95.949 | 0.959490 | 0.959490 | PASS |
| OmniDocBench page-level vs official 96.56 | 0.965023 | 0.965600 | PASS |
