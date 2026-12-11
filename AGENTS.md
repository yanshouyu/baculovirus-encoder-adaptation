# Repository Guidelines

## Project Structure

- `src/baculo_tss_probe/` contains the probe package. `src/baculo_adapt/` contains the adaptation package.
- `scripts/` contains command-line utilities and SLURM job files. `tests/` contains pytest regression tests for both packages and repository scripts.
- `data/` is organized into `raw/`, `interim/`, and `processed/`. Track curated inputs and versioned exports according to the allowlist in `.gitignore`. Keep generated run output under the ignored `runs/` directory.
- `notebooks/` holds exploratory analysis. `documents/` holds dated reports, supporting evidence, and recovery notes.

## Development Commands

Run commands from the repository root in a Python virtual environment. Use a Python version that satisfies `pyproject.toml` and its dependency requirements.

- `python -m pip install -e '.[dev]'` installs the package in editable mode with pytest, Ruff, Black, and Jupyter tooling.
- `python -m ruff check <path>` lints a changed Python file or directory. `python -m black <path>` formats it.
- `python -m pytest tests/test_archive_artifacts.py tests/test_archive_retirement.py` runs the archive and retirement regressions against temporary files.

## Style and Testing

Indent Python with four spaces. Use `snake_case` for modules, functions, and variables, and `PascalCase` for classes. Ruff and Black share a 100-character line length and target Python 3.10 syntax. Strip notebook outputs with `nbstripout` before committing.

Name pytest files `test_<module>.py` and test functions `test_<behavior>`. Use `tmp_path` for filesystem fixtures and run the tests covering the behavior you changed. The repository defines no numeric coverage threshold.

## Commits and Pull Requests

Use concise, imperative commit subjects, following recent examples such as “Guard artifact retirement with verified off-host receipts.” In the PR description, explain the change and its motivation, list the checks you ran, and link any related issue. For changes to reported results, link the supporting evidence under `documents/`. Preserve archive receipts and consult `documents/wrap-up-2026-10-27/README.md` when changing recovery documentation.
