# Processed datasets

| Export | Train | Validation | Test | Purpose |
|---|---:|---:|---:|---|
| [clean_v3](clean_v3/README.md) | 310 | — | 78 | Fresh grouped 80/20 partition of all 388 curated windows |
| [clean_v2](clean_v2/README.md) | 233 | 77 | 78 | Original three-way partition for reproducing the October and December studies |

Both exports preserve the same rows and groups. Split membership differs, so keep results and split-specific files separate by version. Existing three-way loaders still default to `clean_v2`.

The original `train.csv`, `test.csv`, `train.fasta` and `test.fasta` in this directory are local course artifacts. They remain unchanged for provenance. Their per-class MMseqs2 split contains same-strand genomic overlaps across train/test and three label-inconsistent source rows; do not use them for new model selection or final evaluation.

To reproduce `clean_v2` from the local interim inputs, run from the repository root.

```bash
PYTHONPATH=src python scripts/grouped_train_test_split.py
PYTHONPATH=src python scripts/audit_dataset.py
```

Git tracks both clean exports. Large raw data, interim clustering artifacts and the historical course exports remain ignored. See [the repair report](../../documents/repair-2026-10-13/README.md).
