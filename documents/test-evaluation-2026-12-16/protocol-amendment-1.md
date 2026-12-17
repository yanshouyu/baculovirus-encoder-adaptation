# Protocol amendment 1 — endpoint-only test evaluation (Fallback C)

Recorded 2026-12-16T17:50Z, before any clean_v2 test-split extraction or prediction.
No test prediction had been produced when this amendment was written.

## Reason

The single authorized test pass under `protocol.md` requires the 18 early-budget
baculovirus states (budgets 512/1024/2048) recorded in the October 24 study. Those
states exist only inside the nearline archive
`/nearline/6002642/shouyu/virus-genome-extrapolation/2026-10-27-wrap-up/experiments/experiment-2026-10-24.tar`
(38,296,115,200 bytes), which was still awaiting hierarchical-storage recall at the
time of this amendment (a read request had been pending since 17:10 UTC). The
endpoint restore completed at 16:59 UTC covers only the 14 budget-4096 selected
states.

The user therefore selected Fallback C: the frozen endpoint (budget 4096) panel is
evaluated now from locally verified endpoint states, and the early-budget columns of
the Figure 2 analogue are omitted as a documented scope reduction. If the early-budget
states are later restored, extending to the full duration panel would be a separately
recorded extension, not a retroactive change to this pass.

## Frozen endpoint panel (15 readouts)

- Unadapted: `100m_before`, `500m_before` (original pretrained revisions, locally
  cached).
- Full-training endpoints (budget 4096 MLM-selected states, already used in the
  October 24 validation analysis): `{100m,500m}-full-{baculo,general}-seed{42,43,44}-budget4096`.
- Reference: `kmer` (oriented 1–4-mer, frozen readout).
- No LoRA (as before).

## Unchanged from protocol.md

Frozen readout coefficients (`runs/2026-10-24/development-primary/*_readout.npz`),
masked-mean pooling, threshold >0.5, no refitting, metrics, 2,000-resample 64-test-
group paired bootstrap, verification requirements, and the historical-exposure
disclosure. Fresh extraction uses the same FP32 batch-32 code as the archived
October 24 extraction and is performed locally on CPU (16 threads); checkpoint SHA-256
values must equal the recorded `budget-4096` selection hashes.

## Comparisons retained

Per size (100M, 500M): budget-4096 baculovirus minus general; baculovirus minus
unadapted; baculovirus minus oriented 1–4-mer, with paired 95% group-bootstrap
intervals. The duration comparison (4096 minus 512) is omitted for baculovirus arms
because the 512 state is not available locally; general arms are unchanged across
budgets by construction.

## Inputs added

- `runs/2026-12-16-test-evaluation/expected_endpoint.json` — endpoint state hashes and
  paths (subset of `expected_states.json`).
- Local checkpoint directory
  `archives/2026-10-27-wrap-up/checkpoints/2026-10-24/<run>/selected_state.pt`
  (already verified in `documents/wrap-up-2026-10-27/local-checkpoint-verification.json`).
