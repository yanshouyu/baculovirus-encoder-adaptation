# Repository Guidelines

## Project Structure

- `src/baculo_tss_probe/` contains the probe package. `src/baculo_adapt/` contains the adaptation package.
- `scripts/` contains command-line utilities and SLURM job files. `tests/` contains pytest regression tests for both packages and repository scripts.
- `data/` is organized into `raw/`, `interim/`, and `processed/`. Track curated inputs and versioned exports according to the allowlist in `.gitignore`. Keep generated run output under the ignored `runs/` directory.
- `notebooks/` holds exploratory analysis. `documents/` holds dated reports, supporting evidence, and recovery notes.

## Manuscript Preparation

- When present, `manuscript/` is an independent Overleaf Git checkout. Use `git -C manuscript` for its Git operations. Keep it and `manuscript-notes/` out of the research repository and its Nibi sync.
- Preserve the supplied template, journal style, and collaborators' edits. Check for changes before editing. Coordinate moves or renames during review because they can detach Overleaf comments. Push to Overleaf only when explicitly requested.
- Keep private drafts, review notes, and build output in `manuscript-notes/`. Verify quantitative claims against the evidence indexed in `documents/final-report-2026-10-26/reproducibility.md`. Flag unsupported claims and unverified references for review.

## Development Commands

Run commands from the repository root in a Python virtual environment. Use a Python version that satisfies `pyproject.toml` and its dependency requirements.

- `python -m pip install -e '.[dev]'` installs the package in editable mode with pytest, Ruff, Black, and Jupyter tooling.
- `python -m ruff check <path>` lints a changed Python file or directory. `python -m black <path>` formats it.
- `python -m pytest tests/test_archive_artifacts.py tests/test_archive_retirement.py` runs the archive and retirement regressions against temporary files.

## Nibi SSH and Git Sync

The Nibi checkout is `/home/shouyu/projects/def-aucoin/shouyu/virus-genome-extrapolation` on `shouyu@nibi.alliancecan.ca`. From WSL, check the shared SSH master at `~/.ssh/nibi-codex-live.sock` before opening a new connection. The second command reuses the master to inspect the Nibi checkout.

```bash
ssh -S ~/.ssh/nibi-codex-live.sock -O check shouyu@nibi.alliancecan.ca &&
  ssh -S ~/.ssh/nibi-codex-live.sock -o ControlMaster=no -o BatchMode=yes \
    shouyu@nibi.alliancecan.ca \
    'cd /home/shouyu/projects/def-aucoin/shouyu/virus-genome-extrapolation &&
     git status --short --branch && git remote -v && git rev-parse HEAD'
```

If the master is unavailable, check any alternate socket path the user supplied. Otherwise, the user can start a new master from a WSL terminal and complete MFA there. If a stale socket occupies the path, use a fresh socket filename for the new master and for subsequent checks and connections.

```bash
ssh -M -S ~/.ssh/nibi-codex-live.sock -o ControlPersist=1h -N shouyu@nibi.alliancecan.ca
```

For Git sync, the canonical `origin` on both machines is `git@github.com:yanshouyu/baculovirus-encoder-adaptation.git`. Check the branch, working tree, and remote URL on both checkouts, then run `git fetch origin` in each. Compare `git rev-parse HEAD origin/main` on both sides and confirm that `origin/main` is the intended revision. On a clean `main` checkout that is behind that revision, use `git merge --ff-only --no-overwrite-ignore origin/main`. Review local-only commits or working-tree changes before advancing either checkout. Verify the result with `git status --short --branch` and `git rev-parse HEAD` on both machines. Use Git for tracked changes and preserve machine-local run outputs and other ignored files.

## Style and Testing

Indent Python with four spaces. Use `snake_case` for modules, functions, and variables, and `PascalCase` for classes. Ruff and Black share a 100-character line length and target Python 3.10 syntax. Strip notebook outputs with `nbstripout` before committing.

Name pytest files `test_<module>.py` and test functions `test_<behavior>`. Use `tmp_path` for filesystem fixtures and run the tests covering the behavior you changed. The repository defines no numeric coverage threshold.

## Commits and Pull Requests

Use concise, imperative commit subjects, following recent examples such as “Guard artifact retirement with verified off-host receipts.” In the PR description, explain the change and its motivation, list the checks you ran, and link any related issue. For changes to reported results, link the supporting evidence under `documents/`. Preserve archive receipts and consult `documents/wrap-up-2026-10-27/README.md` when changing recovery documentation.
