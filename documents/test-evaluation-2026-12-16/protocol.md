# AcMNPV clean_v2 test evaluation — frozen protocol

Frozen 2026-12-16 UTC, before any test-split embedding extraction or prediction for
this evaluation. This records the single internal test pass for the October 24
adaptation-duration panel, as authorized as a separate decision after the final
report. No test-driven revision is permitted after this point; any deviation must be
recorded as a deviation, not folded into the primary result.

## Scope

Reproduce the October 24 development-duration panel (final report Figure 2) on the
held-out `clean_v2` test split:

- Both NTv2 multispecies backbones (100M, 500M), original pretrained revisions
  `f34324c6fde36a4f635f0f1f06cac5d25acd6798` (100M) and
  `06615c1660c892fc199840c18123f8385b3542a8` (500M).
- Full-parameter baculovirus and matched general continued-training runs, seeds
  42/43/44, evaluated at the four MLM-selected states already fixed by the October 24
  study for maximum budgets 512 / 1024 / 2048 / 4096.
- The frozen oriented 1–4-mer logistic readout as reference.
- No LoRA pilot states in the primary panel (user decision 2026-12-16: "B, no").
  LoRA remains exploratory and is not evaluated here.

The October 24 interpretation's closure recommendation is the frozen panel; the user
additionally requested the earlier budgets so the test-side figure mirrors Figure 2.

## Cohort and disclosure

`data/processed/clean_v2/test.csv`: 78 labelled 300-bp oriented AcMNPV windows,
64 groups, 41 positive / 37 negative. The test partition was inspected during earlier
project history (course-era work). It has not been predicted by any October 24
adaptation state before this evaluation. It is a **historically exposed internal
test set**, not a pristine independent external cohort; results must be described that
way. Train (233) and validation (77) are unchanged.

The panel is evaluated once. Test labels are used only to compute the fixed metrics
after predictions are generated; no label is used for training, selection, threshold,
pooling, or hyperparameter choice.

## Frozen readout

Identical to `runs/2026-10-21/frozen-readout-selection.json` and the October 24
analysis:

- Masked-mean pooled last-layer embeddings (`mean`), FP32 forward pass without
  autocast, batch size 32, same tokenizer/truncation rules as the archived extraction
  (`scripts/run_controlled_adaptation.py:extract`).
- For each of the 51 fixed readouts (2 sizes × [unadapted + 2 conditions × 3 seeds ×
  4 budgets] + k-mer), apply the **already-fitted** `runs/2026-10-24/development-primary/
  <readout>_readout.npz` training-only scaler and logistic coefficients to the test
  embeddings. No refitting, no recalibration, no threshold change.
- Binary decision threshold > 0.5. k-mer features are the frozen oriented 1–4-mer
  counts from `scripts/run_sequence_baselines.py:features`, with the saved `kmer`
  readout.

State selection: each budget uses the viral-MLM-selected state recorded in
`runs/2026-10-24/collected/<run>/budget-<b>/selection.json` (`state_sha256`,
`selected_step`). General-control arms select the same early state at every budget
(their four budget entries share one hash); the 4096 state is used for all four
budget columns, reproducing the zero duration change seen on validation. Early-budget
states (512/1024/2048) are restored from the verified nearline archive
`experiment-2026-10-24.tar`; each state file must hash to its recorded `state_sha256`
before use.

## Endpoints / outcomes

Metrics per readout on the 78 test windows: log loss (lower is better), MCC
(threshold > 0.5, higher is better), ROC AUC (higher is better); accuracy, precision,
recall, average precision also recorded. Adapted entries are mean ± sample SD across
seeds 42/43/44 (not ensembles, not confidence intervals).

Pre-specified descriptive comparisons (same family as validation analysis), with
paired group-bootstrap 95% intervals using 2,000 resamples of the 64 test groups
(`numpy.random.default_rng(42)`, block resampling of groups, seed-specific metrics
averaged within condition before differencing, conditional on the fitted models and
this cohort):

1. Per size and budget: baculovirus − general, baculovirus − unadapted.
2. Per size and condition: budget 4096 − budget 512 (duration).
3. Per size at budget 4096: baculovirus − oriented 1–4-mer.

Intervals are unadjusted descriptive conditional intervals for one bounded internal
test pass; no formal multiplicity-adjusted or confirmatory superiority claim is
attached to them.

## Verification required

- Dataset SHA-256 for train/validation/test match the recorded October 24 hashes
  (test hash recorded in the freeze manifest).
- Every restored/used state file SHA-256 equals the recorded selection hash.
- Fresh-process validation embedding replay: fresh masked-mean embeddings for the
  validation split, extracted from each used state, match the archived October 24
  validation embeddings; report exact max absolute difference.
- Readout replay: applying each saved readout to archived validation embeddings
  reproduces the archived validation probabilities (maximum absolute difference) and
  the recorded validation metrics.
- Fresh test predictions are produced only after the freeze manifest is written;
  recorded probabilities replay via the saved coefficients to <1e-10.

## Outputs

- `documents/test-evaluation-2026-12-16/`: protocol (this file), report, figure(s),
  per-readout score CSV, paired effects, verification JSON.
- Working/ignored: `runs/2026-12-16-test-evaluation/` (collected embeddings,
  predictions, freeze manifest), `runs/2026-10-24/scientific/` restored states.
- Scripts: `scripts/extract_test_duration.py` (Nibi GPU extraction),
  `scripts/test_duration_extract.slurm`, `scripts/evaluate_test_duration.py`
  (CPU-only local readout application, metrics, intervals, figure).

## Compute

Feature extraction runs as one short GPU job on Nibi (4 CPUs, 1 H100; no training).
Local analysis is CPU-only and does not load model weights. No new training, no
re-selection, no LoRA, no second test pass.
