# Frozen encoder probes on clean_v3

December 17, 2026 · AcMNPV · [Protocol](protocol.md) · [Reproducibility and evidence](reproducibility.md)

**The internal test did not establish a benefit specific to baculovirus
adaptation at either model size.** At the prespecified 4,096-step endpoint,
the MCC difference from matched general training was +0.024 for 100M
and −0.055 for 500M. Both intervals include gains and losses. The large
500M advantage seen on the [October validation split](../final-report-2026-10-26/report.md)
was absent here.

## Test results at the 4,096-step budget

| Model and condition | Log loss ↓ | MCC ↑ | ROC AUC ↑ |
|---|---:|---:|---:|
| 100M unadapted | 0.552 | 0.436 | 0.792 |
| 100M general | 0.534 ± 0.011 | 0.493 ± 0.003 | 0.807 ± 0.006 |
| 100M baculovirus | 0.509 ± 0.010 | 0.516 ± 0.046 | 0.815 ± 0.010 |
| 500M unadapted | 0.486 | 0.563 | 0.844 |
| 500M general | 0.453 ± 0.003 | **0.610 ± 0.077** | 0.869 ± 0.001 |
| 500M baculovirus | 0.464 ± 0.020 | 0.555 ± 0.014 | 0.843 ± 0.017 |
| Oriented 1–4-mers | **0.435** | 0.512 | **0.877** |

The 78 test windows include 41 positives and 37 negatives. Adapted rows
show the mean and sample SD of scores across seeds 42, 43 and 44. The
classifier threshold was strictly above 0.5. Bold values mark the best
point estimate in each column. The general 500M control had the highest
MCC, while the k-mer baseline had the lowest log loss and highest ROC AUC.
We made no selection from these rankings.

[All seven metrics by seed](per-seed.csv) · [Means and sample SDs](summary.csv)

## Does longer adaptation help?

![Test outcomes by model size, metric and maximum adaptation budget](figures/duration.png)

The 512-step prefix had the most favorable mean of all three metrics
among the four baculovirus budgets at each size. From 512 to 4,096 steps,
mean MCC changed from 0.551 to 0.516 for 100M and from 0.570 to 0.555 for
500M. Mean log loss rose and ROC AUC fell at both sizes. The intervals
below leave the direction uncertain. The endpoint remained fixed at 4,096.

[Duration figure as PDF](figures/duration.pdf)

## How precise are the differences?

![Paired group-bootstrap intervals for endpoint and duration comparisons](figures/paired-effects.png)

| Baculovirus comparison | Δ log loss [95% interval] | Δ MCC [95% interval] | Δ ROC AUC [95% interval] |
|---|---:|---:|---:|
| 100M − general | −0.026 [−0.087, +0.039] | +0.024 [−0.105, +0.146] | +0.008 [−0.044, +0.056] |
| 100M − unadapted | −0.043 [−0.132, +0.044] | +0.080 [−0.100, +0.267] | +0.023 [−0.056, +0.107] |
| 100M − k-mers | +0.073 [−0.006, +0.162] | +0.004 [−0.145, +0.156] | −0.062 [−0.140, +0.003] |
| 100M 4,096 − 512 | +0.004 [−0.026, +0.035] | −0.034 [−0.089, +0.026] | −0.013 [−0.042, +0.013] |
| 500M − general | +0.011 [−0.085, +0.102] | −0.055 [−0.202, +0.092] | −0.026 [−0.093, +0.037] |
| 500M − unadapted | −0.022 [−0.168, +0.127] | −0.008 [−0.182, +0.174] | −0.001 [−0.101, +0.093] |
| 500M − k-mers | +0.029 [−0.082, +0.147] | +0.043 [−0.144, +0.227] | −0.034 [−0.120, +0.047] |
| 500M 4,096 − 512 | +0.019 [−0.050, +0.089] | −0.014 [−0.155, +0.119] | −0.020 [−0.075, +0.034] |

Each of the 2,000 bootstrap draws sampled 64 whole groups with replacement
and used the same draw for every probe. Differences use unrounded
seed-mean metrics. Negative loss changes and positive MCC or AUC changes
favor the first condition. Every nonconstant interval across the full
panel spans zero. This leaves meaningful differences possible in both
directions and does not establish equivalence.

[All 22 contrasts](paired-effects.csv) · [Paired effects as PDF](figures/paired-effects.pdf)

## How the probes were selected

The [clean_v3 partition](../../data/processed/clean_v3/README.md) assigns
310 windows in 255 groups to development and 78 windows in 64 groups to
evaluation. Each outer fold held out exactly 62 windows from 51 groups. The
remaining 248 windows supplied three inner folds for choosing logistic
regularization separately for CLS and masked-mean pooling. Each scaler used
only the fitting rows of its fold. We compared the two representations by
pooling all 310 out-of-fold predictions for each unadapted encoder, then
selected the final C in a separate three-fold grouped comparison on all
training windows.

| Representation | Outer CLS loss | Outer masked-mean loss | Final C | Three-fold loss at selected C |
|---|---:|---:|---:|---:|
| NTv2 100M | 0.7046 | **0.5164** | 0.01 | 0.5037 |
| NTv2 500M | 0.7393 | **0.5415** | 0.01 | 0.5697 |
| Oriented 1–4-mers | — | — | 0.01 | 0.5147 |

Both sizes selected final-layer masked mean. The three-fold losses use
different folds from the outer comparison. These are selection diagnostics.
[Fold membership](evidence/folds.json) · [All candidate losses](evidence/selection.json)

Each size shared its pooling and C across all checkpoints. Each distinct
classifier and scaler was fitted afresh on all 310 training windows.
The original masked-language-model selections were retained. A budget is
a maximum on a shared training trajectory. For example, 100M baculovirus
seed 42 used step 3,584 at budget 4,096. Each general-control trajectory
selected the same early state at all four budgets. Its duration effect is
therefore zero by construction. In total, 24 baculovirus checkpoints, six
general checkpoints, two originals and one k-mer reference produced 33
distinct probes and 51 reported configurations.

The [pre-test verification](evidence/pre-test-verification.json) checked the
freeze before the second Nibi job. [Independent replay](evidence/verification.json)
reproduced all 2,574 probabilities with a maximum absolute error of
2.22 × 10⁻¹⁶, all seven metrics per probe and all paired differences and
intervals. No further test inference was used.

## Interpretation limits

This is a historically exposed internal evaluation on one genome. The 78
test windows include 48 former training, 16 former validation and 14 former
test windows. A fresh split and refitted classifiers prevent direct reuse of
old supervised fits. Prior project exposure still limits independent
confirmation. The [earlier endpoint evaluation](../test-evaluation-2026-12-16/report.md)
used different membership, so a difference between those scores and this
study cannot isolate the effect of adding training windows.

Inference is conditional on these groups, fitted probes and the documented
sampling and strand rules. The 37 cross-split opposite-strand overlaps
permitted by the original policy remain. Three seeds describe variation
across adaptation runs on the same data. They provide no additional biological
replication. The intervals are descriptive and unadjusted for multiple
comparisons. The study cannot establish transfer to other genomes.
