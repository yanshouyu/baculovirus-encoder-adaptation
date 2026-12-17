# Clean_v2 internal test evaluation — October 24 adaptation endpoints

December 16, 2026 · single frozen endpoint pass (Fallback C)

This is the separate internal test evaluation authorized after the October 26 final
report, following the [protocol](protocol.md) and its
[amendment 1](protocol-amendment-1.md). Two scripts differed from the pre-test
freeze, as documented under [Verification](#verification). The evaluation applied
the October 24 frozen linear-probe readouts once to the held-out `clean_v2` test
split for the budget-4096 adaptation
endpoints, plus the unadapted models and the oriented 1–4-mer baseline. No model was
refit, no threshold or pooling was changed, and no test-driven revision was made.

The test partition was inspected during earlier project history. It has not been
predicted by these adaptation states before this pass, but it is a **historically
exposed internal test set**, not a pristine independent external cohort.

## Summary

The large validation advantage reported for the NTv2 500M baculovirus endpoint did
**not** replicate on the test split. On 78 test windows (64 groups), the 500M
baculovirus endpoint reaches MCC **0.482 ± 0.016** (mean ± sample SD across seeds
42/43/44), versus 0.497 ± 0.088 for the general control, 0.382 for the unadapted
model and 0.566 for the oriented 1–4-mer logistic baseline. Apart from the 100M
baculovirus − 1–4-mer comparison, all paired endpoint differences (baculovirus −
general, baculovirus − unadapted, baculovirus − k-mer at budget 4096) have 95%
group-bootstrap intervals spanning zero for log loss, MCC and ROC AUC.

The 100M endpoints show the same pattern of unresolved paired differences against
the unadapted model and the general control. Against oriented 1–4-mers, the 100M
baculovirus endpoint is worse with intervals excluding zero on all three metrics
(log loss +0.150 [+0.058, +0.254]; MCC −0.154 [−0.296, −0.021]; ROC AUC −0.102
[−0.189, −0.031]). The 1–4-mer readout is near-identical on validation and test
(log loss 0.449 → 0.449; MCC 0.565 → 0.566; ROC AUC 0.882 → 0.880), while every
NTv2 endpoint lost substantial accuracy from validation to test.

These are one bounded internal test pass with unadjusted descriptive intervals. They
qualify the validation-derived conclusion of a 500M-specific baculovirus benefit on
this AcMNPV probe: the benefit is not reproduced on the held-out test windows.

## Frozen endpoint results (test, 78 windows / 64 groups)

![Test endpoint outcomes](figures/test-endpoint.png)

*Test endpoint outcomes at maximum budget 4096. Points are means across seeds
42/43/44; error bars are sample SD; small dots are individual seeds. Unadapted
backbones and the oriented 1–4-mer logistic are fixed single references. This is the
endpoint-only Fallback C panel (budgets 512–2048 and LoRA were not evaluated).*

| Model / condition | Log loss ↓ | MCC ↑ | ROC AUC ↑ |
|---|---:|---:|---:|
| 100M original | 0.658 | 0.463 | 0.775 |
| 100M general | 0.601 ± 0.008 | 0.388 ± 0.024 | 0.782 ± 0.007 |
| 100M baculo | 0.599 ± 0.005 | 0.412 ± 0.027 | 0.778 ± 0.006 |
| 500M original | 0.629 | 0.382 | 0.790 |
| 500M general | 0.533 ± 0.016 | 0.497 ± 0.088 | 0.822 ± 0.020 |
| 500M baculo | 0.542 ± 0.026 | 0.482 ± 0.016 | 0.809 ± 0.010 |
| Oriented 1–4-mer logistic | 0.449 | 0.566 | 0.880 |

*Table 1. Fixed readout endpoints at budget 4096 (MLM-selected states, already
frozen on October 24). Adapted rows are mean ± sample SD across seeds 42/43/44, not
confidence intervals. All NTv2 backbones are multispecies-pretrained; general arms
use their early MLM-selected states. Full-precision source:
[test-endpoint-table.md](results/test-endpoint-table.md).*

## Paired endpoint effects (test)

![Test endpoint effects](figures/test-endpoint-effects.png)

*Test endpoint comparisons with 2,000-resample paired group-bootstrap 95% intervals
over the 64 test groups. Negative log-loss changes and positive MCC/AUC changes favor
baculovirus adaptation. Intervals cross zero except for the 100M baculovirus −
1–4-mer comparison, which favors oriented 1–4-mers.*

| Comparison (left minus right) | Log loss [95% CI] | MCC [95% CI] | ROC AUC [95% CI] |
|---|---:|---:|---:|
| 100m-budget4096-baculo-minus-general | -0.0023 [-0.0773, +0.0679] | +0.0240 [-0.1182, +0.1700] | -0.0046 [-0.0677, +0.0567] |
| 100m-budget4096-baculo-minus-before | -0.0597 [-0.1700, +0.0298] | -0.0504 [-0.2248, +0.1177] | +0.0026 [-0.0566, +0.0626] |
| 100m-budget4096-baculo-minus-kmer | +0.1500 [+0.0584, +0.2537] | -0.1540 [-0.2959, -0.0211] | -0.1022 [-0.1886, -0.0306] |
| 500m-budget4096-baculo-minus-general | +0.0090 [-0.1185, +0.1424] | -0.0153 [-0.1760, +0.1410] | -0.0127 [-0.0960, +0.0619] |
| 500m-budget4096-baculo-minus-before | -0.0874 [-0.2799, +0.0817] | +0.1002 [-0.1077, +0.3057] | +0.0191 [-0.0771, +0.1132] |
| 500m-budget4096-baculo-minus-kmer | +0.0933 [-0.0384, +0.2335] | -0.0844 [-0.2755, +0.1036] | -0.0705 [-0.1703, +0.0173] |

*Table 2. Planned endpoint comparisons, conditional on the frozen readouts and this
test cohort; unadjusted descriptive intervals. Complete values:
[paired-effects.md](analysis/paired-effects.md).*

## Validation versus test

| Condition (budget 4096) | MCC validation | MCC test | Log loss val → test | ROC AUC val → test |
|---|---:|---:|---:|---:|
| 100M original | 0.584 | 0.463 | 0.477 → 0.658 | 0.848 → 0.775 |
| 100M general | 0.541 | 0.388 | 0.471 → 0.601 | 0.856 → 0.782 |
| 100M baculo | 0.627 | 0.412 | 0.452 → 0.599 | 0.864 → 0.778 |
| 500M original | 0.506 | 0.382 | 0.524 → 0.629 | 0.824 → 0.790 |
| 500M general | 0.558 | 0.497 | 0.491 → 0.533 | 0.841 → 0.822 |
| 500M baculo | 0.724 | 0.482 | 0.341 → 0.542 | 0.934 → 0.809 |
| Oriented 1–4-mer | 0.565 | 0.566 | 0.449 → 0.449 | 0.882 → 0.880 |

*Table 3. Validation means are the October 24 reported scores; test means are from
this pass. [Full table](results/validation-vs-test-endpoint.md).*

The test cohort is generally harder for the NTv2 probes than validation, and the
oriented 1–4-mer baseline is unchanged, which argues against a purely cohort-level
difficulty explanation for the reversal of the 500M baculovirus advantage. Both
explanations (cohort difference and repeated-development overfitting) remain
possible for the adapted arms; neither can be separated with one genome.

## Verification

### Original evaluation

- Training and validation dataset hashes match the October 24 record. The test
  SHA-256 matches the value in the freeze manifest and the evaluation record.
- All 24 run×split endpoint embedding files came from state files whose SHA-256
  matched the recorded `budget-4096` selection hash. Both original backbones were
  loaded from the pinned offline cache. In-extraction repeat forward difference 0.0.
- Comparing fresh CPU validation embeddings with the original H100 extraction
  gave maximum absolute differences of 3.64e-5 (mean) and 1.04e-4 (CLS).
  These values measure embedding differences only.
- Applying the saved October 24 training-only coefficients to archived validation
  embeddings reproduces the archived validation probabilities to max abs 3.33e-16
  and all recorded validation metrics to <1e-12 (all 15 readouts).
- The evaluator wrote the test probabilities and read them back unchanged
  (maximum absolute difference 0.0). This checked file integrity. The corrected
  [evaluation record](analysis/verification.json) labels it
  `test_probability_roundtrip_max_abs` and identifies the single pass as a
  declaration. The original record did not independently verify the pass count.

### Retrospective audit on December 16

**Source provenance.** The [original freeze](analysis/freeze-manifest.json) was
written at 17:16:57 UTC, before [extraction](analysis/extraction-metadata.json)
began at 17:50:47 UTC. The audit found **259 of 261** SHA-256 hashes matched,
including the data, readouts and original selection records. All 12 adapted
endpoints retained their frozen checkpoint hashes and selected steps. The local
endpoint manifest changed only the paths within those selections. Both original
backbone revisions matched.

The two exceptions were already present when the audit began.

| File | Evidence and limitation |
|---|---|
| `extract_test_duration.py` | The reviewed copy matches the execution hash logged during extraction. It differs from the freeze. |
| `evaluate_test_duration.py` | The reviewed copy differs from the freeze. The original run logged no evaluator hash, so its exact execution version cannot be authenticated. |

The [supplemental provenance record](analysis/provenance.json) preserves the
original and observed hashes separately. The [audit patch](analysis/evaluator-audit.patch)
shows the subsequent reporting changes and adds evaluator hashing for future runs.
Neither frozen script was recovered for a source comparison. The amendment
documents the scope change, but cannot establish the complete code changes.

**Independent probability replay.** A separate process checked row identities
and labels, reloaded the frozen scalers and coefficients, and compared the saved
probabilities with an independent scalar calculation using the archived mean
embeddings and the original baseline feature routine. All **1,170 probabilities**
(15 readouts × 78 windows) passed the strict absolute tolerance of 1 × 10⁻¹⁰.
The largest absolute difference was **3.33 × 10⁻¹⁶**. The
[audit results](analysis/post-run-verification.json) give the maximum for each
readout. This check used the existing files without re-extraction, refitting,
selection or changes to the predictions, [metrics](analysis/metrics.json),
[scores](results/test-readout-scores.csv) or conclusions.

## Scope and deviations

- Endpoint-only (budget 4096) was executed as Fallback C because the nearline archive
  containing the 18 early-budget baculovirus states (`experiment-2026-10-24.tar`,
  38.3 GB) failed to restore from hierarchical storage (`tar: Cannot read: No data
  available` after ~45 minutes of staging). Budgets 512/1024/2048 are therefore not
  reported; no LoRA states were evaluated (user decision).
- All comparisons are descriptive for one internal pass; intervals are conditional
  on the fitted readouts, unadjusted, and treat 64 genomic groups as resampling
  blocks. They are not biological replicates.
- The test set was historically inspected in course-era project work; results must be
  reported as a historically exposed internal evaluation, not independent external
  validation.

## Verify the archived results

From the repository root with the original local run files and the `ece657d`
environment, run the [read-only verifier](../../scripts/verify_test_duration.py).
It prints a JSON summary and fails on an unexpected hash, mismatched rows or a
replay error at or above the tolerance.

```bash
python scripts/verify_test_duration.py
```

### Historical commands

The original WSL commands below write to the study directories and can overwrite
archived evidence. They are included for provenance. The audit did not run them.

```bash
# Fresh endpoint embeddings (CPU, 9m02s; 16 threads)
HF_HOME="$PWD/archives/2026-10-27-wrap-up/model-support" HF_HUB_OFFLINE=1 \
OMP_NUM_THREADS=16 PYTHONPATH=src:scripts \
python scripts/extract_test_duration.py \
  --root archives/2026-10-27-wrap-up/checkpoints/2026-10-24 \
  --output runs/2026-12-16-test-evaluation \
  --expected runs/2026-12-16-test-evaluation/expected_endpoint_local.json --include-test

# Frozen readout application, metrics, intervals, figures
PYTHONPATH=src:scripts python scripts/evaluate_test_duration.py --endpoint-only \
  --expected runs/2026-12-16-test-evaluation/expected_endpoint_local.json
```
