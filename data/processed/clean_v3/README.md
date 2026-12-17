# Clean AcMNPV dataset, version 3

On December 17, 2026, all 388 curated windows were repartitioned into train and test.
Each of the 319 existing groups belongs to exactly one split. There is no separate
validation file. The sequences, identifiers, labels and group IDs are unchanged from
[clean_v2](../clean_v2/README.md).

| Split | Positive | Negative | Windows | Groups |
|---|---:|---:|---:|---:|
| Train | 162 | 148 | 310 | 255 |
| Test | 41 | 37 | 78 | 64 |
| Total | 203 | 185 | 388 | 319 |

## Membership changes

| Previous split | New train | New test |
|---|---:|---:|
| Train | 185 | 48 |
| Validation | 61 | 16 |
| Test | 64 | 14 |

This is an internal resplit of previously used data. The new test set includes 48
windows used to fit the [earlier readouts](../../../documents/test-evaluation-2026-12-16/report.md).
Scores from those fitted readouts on this split cannot serve as held-out estimates.
The original studies and three-way dataset loader still use `clean_v2`.

## Reproducibility

Pool the three `clean_v2` CSV files and sort all rows by `name` in ascending
lexicographic order. Apply [`_holdout`](../../../src/baculo_tss_probe/splitting.py)
once with the existing `group` column, fraction `0.2` and seed `20261217`.
The function considers 512 grouped partitions and takes the first with the lowest
total absolute deviation from the two class-count targets. Previous split membership
and model scores play no role in that choice.

The CSV files retain the column order `sequence,name,label,group`. The corresponding
FASTA files contain the same records in the same order. The [manifest](manifest.json)
records the source and output SHA-256 hashes. The three rows excluded during the
original [dataset repair](../../../documents/repair-2026-10-13/README.md) remain excluded.

Run the repository audit from the project root.

```bash
PYTHONPATH=src python scripts/audit_dataset.py --data-dir data/processed/clean_v3
```

The audit found zero duplicate identifiers, label errors or forbidden cross-split
relationships. The existing policy permits the 37 opposite-strand overlap pairs.
