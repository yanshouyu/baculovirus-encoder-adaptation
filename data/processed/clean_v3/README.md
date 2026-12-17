# Clean AcMNPV dataset, version 3

## Study design

The December 17 design decision establishes `clean_v3` as the primary split for
the planned probing study across both NTv2 sizes, four adaptation budgets and
three seeds. Grouped cross-validation within the training set replaces the
separate validation partition. This makes 310 windows available for development
and reduces reliance on a single 77-window validation sample. The design stands
regardless of how the results compare with earlier scores.

## Dataset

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

The [December 16 evaluation](../../../documents/test-evaluation-2026-12-16/report.md)
preceded this design decision. Its fitted classifiers used 48 windows that now
belong to the `clean_v3` test set. Scores from those particular classifiers on
these windows would therefore include training examples. The earlier studies
and the three-way dataset loader retain `clean_v2`.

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
