"""Inputs and freeze checks shared by the two separate clean_v3 jobs."""

import csv
import hashlib
import importlib.metadata
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

DATA = Path("data/processed/clean_v3")
DOC = Path("documents/probing-2026-12-17")
ARCHIVE = Path("documents/adaptation-2026-10-24/results/run-metadata.json")
SOURCES = Path("documents/adaptation-2026-10-21/sources.json")
STATES = Path("runs/2026-10-24/scientific")
SIZES = ("100m", "500m")
BUDGETS = (512, 1024, 2048, 4096)
SEEDS = (42, 43, 44)
ARMS = ("baculo", "general")
FILES = [
    DOC / "protocol.md",
    ARCHIVE,
    SOURCES,
    DATA / "manifest.json",
    Path("src/baculo_tss_probe/models.py"),
    Path("src/baculo_adapt/masking.py"),
    Path("src/baculo_adapt/retention.py"),
    *[
        Path("scripts") / name
        for name in (
            "clean_v3_study.py",
            "probe_clean_v3.py",
            "score_clean_v3.py",
            "probe_clean_v3.slurm",
            "extract_test_duration.py",
            "analyze_validation_readouts.py",
            "evaluate_controlled_adaptation.py",
            "run_sequence_baselines.py",
        )
    ],
]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(8 * 1024**2), b""):
            digest.update(block)
    return digest.hexdigest()


def read(path):
    return json.loads(path.read_text())


def write(path, value):
    with path.open("x") as handle:
        json.dump(value, handle, indent=2, allow_nan=False)
        handle.write("\n")


def now():
    return datetime.now(timezone.utc).isoformat()


def panel():
    """Index by distinct encoder. Keep all budget aliases for the general controls."""
    runs, sources = read(ARCHIVE), read(SOURCES)
    entries = {}
    for size in SIZES:
        entries[f"{size}_before"] = {"size": size, "source": sources[size]}
        for arm in ARMS:
            for seed in SEEDS:
                run = f"{size}-full-{arm}-seed{seed}"
                meta = runs[run]
                require(meta["source"] == sources[size], run)
                for budget in BUDGETS:
                    fact = meta["budgets"][str(budget)]
                    used = 4096 if arm == "general" else budget
                    ref = meta["budgets"][str(used)]
                    for field in ("state_sha256", "selected_step"):
                        require(fact[field] == ref[field], f"Invalid alias: {run} {budget}")
                    require(0 < fact["selected_step"] <= budget, run)
                    key = f"{run}-budget{used}"
                    entry = entries.setdefault(
                        key,
                        {
                            "size": size,
                            "arm": arm,
                            "seed": seed,
                            "budgets": [],
                            "step": fact["selected_step"],
                            "sha256": fact["state_sha256"],
                            "path": str(STATES / run / f"budget-{used}" / "selected_state.pt"),
                        },
                    )
                    entry["budgets"].append(budget)
    require(
        len({v["sha256"] for v in entries.values() if "path" in v}) == 30,
        "Expected 30 distinct adapted states",
    )
    return entries


def rows(split, *, labels=False):
    info = read(DATA / "manifest.json")["splits"][split]
    path = DATA / f"{split}.csv"
    require(sha(path) == info["sha256"], f"Dataset hash mismatch: {split}")
    with path.open() as f:
        records = list(csv.DictReader(f))
    require(len(records) == len({r["name"] for r in records}) == info["rows"], split)
    require(len({r["group"] for r in records}) == info["groups"], split)
    if not labels:
        for record in records:
            del record["label"]
    return records


def inputs():
    packages = ("torch", "transformers", "numpy", "scipy", "scikit-learn", "safetensors")
    return {
        "files": {str(p): sha(p) for p in FILES},
        "versions": {k: importlib.metadata.version(k) for k in packages},
        "splits": read(DATA / "manifest.json")["splits"],
        "panel": panel(),
    }


def group_array(records):
    return np.array([r["group"] for r in records])


def matrix(directory, key, records, pooling, digest):
    path = directory / f"{key}.npz"
    require(sha(path) == digest, f"Feature hash mismatch: {key}")
    with np.load(path) as data:
        for field in ("name", "group"):
            require(np.array_equal(data[field], [r[field] for r in records]), field)
        x = data[pooling].astype(float)
    require(x.ndim == 2 and len(x) == len(records) and np.isfinite(x).all(), key)
    return x


def verify_freeze(root, expected, *, check_environment=True):
    path = root / "freeze.json"
    require(sha(path) == expected, "Unexpected freeze digest")
    frozen = read(path)
    if check_environment:
        require(inputs() == frozen["inputs"], "Study inputs or software changed after freeze")
    else:
        for name, digest in frozen["inputs"]["files"].items():
            require(sha(Path(name)) == digest, name)
    for name, digest in frozen["files"].items():
        require(sha(root / name) == digest, f"Frozen file changed: {name}")
    require(set(frozen["heads"]) == set(panel()) | {"kmer"}, "Incomplete panel")
    for name in frozen["heads"]:
        require(f"heads/{name}.npz" in frozen["files"], f"Unverified head: {name}")
    return frozen
