# Evidence index

Curated raw artifacts backing the claims in docs/ and README.md. All files are
small JSON/log extracts; large predictions and model weights are not committed.

| Path | What it proves |
|---|---|
| `vl01/torch-ops.json` | 32 ROCm operator records, 28 required, 0 failures, verdict GFX1151_PHYSICAL_ROCM_GO |
| `vl01/verify-rocm-2026-12-03.json` | runtime gate re-run: torch ROCm + gfx1151 + bf16 GPU op + imports PASS |
| `vl04/*.json` | dtype/attention probes: bf16 vs fp16 vs fp32, eager vs sdpa, all params on cuda:0 |
| `vl05/backend_proof.vl05-hybrid-demo.json` | official pipeline placement: VLM on gfx1151 GPU, layout on CPU, mode GPU_HYBRID |
| `vl08/smoke10-run-stats.json` | 10/10 PASS, per-page seconds, schema-v2 stats, run fingerprint |
| `vl08/smoke10-backend-proof.json` | live backend proof for the 10-page smoke run |
| `vl08/smoke10-image-manifest.json` | page set SHA-256 manifest of the smoke run |
| `vl08/smoke10-ledger.json` | per-page status/hashes/timings ledger |
| `vl08/smoke10.log` | smoke inference log (ANSI stripped) |
| `scoring/smoke10-metric-result.json` | official OmniDocBench scorer output for the 10-page PPT smoke (text/RO only) |
| `scoring/smoke10-run-summary.json` | scorer runtime environment + notebook aggregation denominators |
| `cdm/verify-windows-2026-12-03.log` | Windows native CDM gate PASS + identical-formula F1=1.0 |
| `setup/eval-setup.log` | OmniDocBench clone/patches/dataset/venv provisioning log |
| `environment/hardware-evidence-2026-12-03.json` | host, GPU, driver, UMA, DXGI LUID, runtime snapshot |
| `vl08-rep10/` | representative 10-page four-metric smoke evidence package (selection, inference, scoring, verification, report) |

Evidence levels follow the evaluation repo convention:
`smoke` < `validated resumed` < `clean-room` < `independent`. Everything here is
`smoke`/provisioning evidence; no full-set score is claimed.