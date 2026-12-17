# Frozen encoder probing on clean_v3

Approved December 17, 2026, before the new fits or test predictions. The
[dataset decision](../../data/processed/clean_v3/README.md) supersedes the
old validation split. All 78 test windows have previous project exposure
(48 formerly training, 16 validation, 14 test). This is an internal comparison
on one genome. Use no classifier or scaler fitted on clean_v2.

## Fixed comparisons

Follow the [October duration design](../adaptation-2026-10-24/protocol.md)
and [original full test panel](../test-evaluation-2026-12-16/protocol.md).
Keep the pinned NTv2 100M and 500M originals, both full-parameter conditions,
seeds 42/43/44, and maximum budgets 512/1024/2048/4096. Use the previously
recorded MLM selection at each prefix of the common schedule. Record actual
selected steps and verify every SHA-256. The six general trajectories each
use one identical checkpoint across budgets. Compute each distinct readout
once and retain every budget label. Include oriented 1–4-mer frequencies.
This yields 33 fits and 51 reported configurations. Exclude LoRA and new
encoder training. Neither seed nor budget is selected by probing outcomes.

## Development and lock

Check split hashes, grouping and row integrity. Use frozen final-layer FP32
features (batch 32, CLS and masked mean, padding and special tokens excluded
from the mean). Follow the [original selection rule](../adaptation-2026-10-21/protocol.md)
on the 310 training windows in 255 groups. Use shuffled stratified group folds.
For each unadapted size and pooling, use five outer folds (seed 42).
Within each outer fit partition choose C by pooled three-fold out-of-fold
log loss (seed 43), then score its outer held-out rows. Minimize pooled
outer log loss to choose pooling, ties to CLS. Reselect C with the same
three-fold rule over all training rows at that pooling. Select k-mer C
separately. Candidates are 0.01, 0.1, 1, 10, 100, ties to smaller C.

Standardize within each fit, then use L2 logistic regression (lbfgs, maximum
5,000 iterations, seed 42). Share pooling and C across all conditions per size.
Refit separate scalers and heads on all training windows. Freeze folds, choices,
fitted parameters, sources, versions, data and checkpoint identities. Verify
the freeze digest in a separate job before test extraction. Save probabilities
before scoring with test labels. No test-driven changes or second test pass.

## Analysis

Report log loss, MCC at probability strictly above 0.5 and ROC AUC, plus
accuracy, precision, recall and average precision. Report all seeds and their
mean and sample SD. For each size compare baculovirus with general and original
at each budget, 4096 against 512 for each condition, and baculovirus against
k-mers at the principal 4096 endpoint. Compute differences of seed-mean
metrics using common paired bootstrap draws of 64 whole test groups with
replacement (2,000 draws, NumPy default_rng seed 42, sorted groups, 2.5th and
97.5th percentiles). These descriptive intervals are unadjusted and conditional
on the fitted panel and cohort. Independently check training scalers, identities,
probabilities (maximum absolute error below 1e-10), scores and contrasts.
