# Reproducing the clean_v3 analysis

The [protocol](protocol.md) records the selection and scoring rules. The
[report](report.md) interprets the results. All scientific jobs ran on Nibi
under `runs/2026-12-17-clean-v3/` from the project root. The local copy of
that directory contains the same study artifacts for independent verification.
It is ignored by Git. The tracked evidence includes the results, fold membership
and checksums. Replaying individual probabilities also requires the saved
features, fitted parameters and probabilities in the run directory.

## Evidence and execution order

1. Both checkouts were on `main` at `317d033eb866abcdea4fb0dfe4cb52324bc32820`.
   The new study files were applied on Nibi with checked Git patches. The
   [freeze](evidence/freeze.json) hashes the exact scientific code and protocol,
   includes software versions, and records the mapping from budget to checkpoint.
   The [data audit](evidence/dataset-audit.json) checks the two CSVs against the
   repository annotations and grouping policy. See the [split manifest](../../data/processed/clean_v3/manifest.json)
   and [archived selections](../adaptation-2026-10-24/results/run-metadata.json).
2. The initial GPU request 30570006 was cancelled while pending with zero
   elapsed time. The two scientific jobs used FP32 CPU extraction on 32 cores
   with the same batch size of 32 and pinned offline sources. The
   [SLURM accounting](evidence/jobs.psv) includes all three requests.
3. Job 30570087 ran [training extraction](evidence/train-extraction.json),
   [nested grouped selection](evidence/selection.json) and all 33 fits.
   The [fold record](evidence/folds.json) uses zero-based indices into its
   ordered training names, including inner folds. Fitting rows are the
   complement of the listed held-out indices within each parent subset.
   The recorded class counts are ordered negative, positive.
4. The [local check before test](evidence/pre-test-verification.json)
   verified file hashes, fold coverage and group separation, choices against
   the saved losses, and each training scaler. It compared new CPU features
   for all 32 encoders with the archived H100 features on 246 current training
   windows that had been in the old training or validation set. Maximum
   absolute differences were 5.612 × 10⁻⁵ for masked mean and 2.018 × 10⁻⁴
   for CLS. The independent check did not refit any model.
5. Job 30570586 required the verified digest below before [starting](evidence/started.json).
   It checked the source parameters and restored states again during
   [test extraction](evidence/extraction.json). The extractor repeats the first
   batch to check deterministic embeddings. Each distinct classifier generated
   one probability vector. The [prediction receipt](evidence/predicted.json)
   binds the saved vectors to the freeze. A separate scoring process used
   labels after prediction and wrote [scores and effects](evidence/results.json).
6. The [independent replay](evidence/verification.json) used compensated scalar
   summation for logits, recomputed seven metrics, and regenerated bootstrap
   draws. It checked paired intervals using per-window weights, confusion
   counts and pairwise AUC concordance. The two general duration contrasts
   are identically zero because each seed uses a single shared checkpoint.

## Replay without inference

Run from the repository root in the project environment. The verifier only
reads the existing study artifacts and writes a new audit. The optional
`--archive runs/2026-10-24/collected` also checks historical feature agreement
when the October caches are available locally.

```bash
export PYTHONPATH=src:scripts
run=runs/2026-12-17-clean-v3
digest=1eb85053f5e50de9541399402306ab8f604aead4390baefcf16127492e44e508
out=$(mktemp -d "$run/replay-XXXXXXXX")
python scripts/verify_clean_v3.py "$run" "$digest" --test --output "$out/verification.json"
python scripts/report_clean_v3.py "$run" "$out/verification.json" "$out"
```

The figures and tables can also be regenerated from the tracked evidence alone
by placing `evidence/freeze.json` and `evidence/results.json` at the paths used
by the renderer.

```bash
export PYTHONPATH=src:scripts
evidence=documents/probing-2026-12-17/evidence
tmp=$(mktemp -d)
mkdir "$tmp/test"
cp "$evidence/freeze.json" "$tmp/"
cp "$evidence/results.json" "$tmp/test/"
python scripts/report_clean_v3.py "$tmp" "$evidence/verification.json" "$tmp/figures-and-tables"
```

[Job wrapper](../../scripts/probe_clean_v3.slurm) · [Study inputs](../../scripts/clean_v3_study.py) · [Extraction and fitting](../../scripts/probe_clean_v3.py) · [Scoring](../../scripts/score_clean_v3.py) · [Verification](../../scripts/verify_clean_v3.py) · [Rendering](../../scripts/report_clean_v3.py)
