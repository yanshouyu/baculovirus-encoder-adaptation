# baculovirus-encoder-adaptation

This repository began as an ECE657D course project on frozen Nucleotide Transformer representations. The [December 17 probing study](documents/probing-2026-12-17/report.md) uses [clean_v3](data/processed/clean_v3/README.md) with grouped cross-validation on 310 training windows and an internal test on 78 windows. The October study and [December 16 endpoint evaluation](documents/test-evaluation-2026-12-16/report.md) used `clean_v2`.

## Reports and recovery

- [December 17 probing results](documents/probing-2026-12-17/report.md), [protocol](documents/probing-2026-12-17/protocol.md) and [reproducibility record](documents/probing-2026-12-17/reproducibility.md)
- [Final report](documents/final-report-2026-10-26/report.md), [HTML edition](documents/final-report-2026-10-26/report.html), and [reproducibility and evidence index](documents/final-report-2026-10-26/reproducibility.md)
- [Documentation index](documents/README.md) for dated studies, audits, and historical handoffs
- [October 27 wrap-up](documents/wrap-up-2026-10-27/README.md) for branch recovery points, archive inventories, and restore instructions
- [Contributor guide](AGENTS.md) for development commands, tests, and contribution conventions

## Repository layout

| Path | Contents |
| --- | --- |
| `src/` | Python packages `baculo_tss_probe` and `baculo_adapt` |
| `scripts/` and `tests/` | Command-line tools, SLURM job files, and regression tests |
| `data/` | Raw inputs, intermediate files, and [versioned exports](data/processed/README.md) |
| `notebooks/` | Course preparation and exploratory analysis |
| `documents/` | Reports, verification artifacts, and project history |

## Local files

The WSL setup previously used the `ece657d` Conda environment. See the [repair report](documents/repair-2026-10-13/README.md) for recorded environment differences and `pyproject.toml` for declared dependencies.

Git ignores local inputs, intermediate results, and run outputs alongside caches. Treat ignored files as local working data until their purpose and recovery status are known. The ignored `archives/` directory holds recovery material described in the wrap-up.
