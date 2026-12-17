"""Read-only audit of the December endpoint records. Run from the repository root."""

import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from scipy.special import expit

ANALYSIS = Path("documents/test-evaluation-2026-12-16/analysis")
RUN = Path("runs/2026-12-16-test-evaluation")
READOUTS = Path("runs/2026-10-24/development-primary")
TEST = Path("data/processed/clean_v2/test.csv")
EXTRACTOR = "scripts/extract_test_duration.py"
EVALUATOR = "scripts/evaluate_test_duration.py"
TOLERANCE = 1e-10


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text())


def check_freeze(files, exceptions):
    """Accept only the two specific, documented digest transitions."""
    require(set(exceptions) == {EXTRACTOR, EVALUATOR} <= files.keys(), "source exception set")
    for path, original in files.items():
        expected = original
        if path in exceptions:
            entry = exceptions[path]
            require(original == entry["freeze_sha256"], f"freeze mismatch: {path}")
            expected = entry["audited_sha256"]
        require(digest(path) == expected, f"SHA-256 mismatch: {path}")
    return len(files) - len(exceptions)


def check_endpoints(frozen, local, extraction):
    """The amendment retained the 4096 selections and relocated their files."""
    require(frozen["sizes"] == local["sizes"], "backbone revisions")
    require(frozen["runs"].keys() == local["runs"].keys(), "endpoint run set")
    for run, record in frozen["runs"].items():
        endpoint = local["runs"][run]
        selection = record["budgets"]["4096"]
        path = endpoint["budgets"]["4096"]["path"]
        expected = {**record, "budgets": {"4096": {**selection, "path": path}}}
        require(endpoint == expected, f"changed endpoint: {run}")
        for split in ("validation", "test"):
            meta = extraction["states"][f"{run}|budget-4096|{split}"]
            require(meta["state_path"] == path, f"state path: {run}")
            for key in ("state_sha256", "selected_step"):
                require(meta[key] == selection[key], f"{key}: {run}")
    for size, info in frozen["sizes"].items():
        for split in ("validation", "test"):
            meta = extraction["before"][f"{size}|{split}"]
            require(meta["source"] == info["source"], f"revision: {size}")


def check_rows(archive, names, labels):
    for field, expected in (("names", names), ("labels", labels)):
        require(np.array_equal(archive[field], expected), f"row mismatch: {field}")


def check_residuals(matrix, readout, saved):
    """Check archived probabilities using scalar summation independent of the evaluator."""
    mean, scale, coef, bias = (readout[k] for k in ("mean", "scale", "coefficients", "intercept"))
    require(matrix.shape == (len(saved), mean.size), "matrix shape")
    require(mean.shape == scale.shape == (mean.size,) and np.all(scale > 0), "scaler")
    require(coef.shape == (1, mean.size) and bias.shape == (1,), "coefficient shape")
    require(saved.shape == (len(saved),) and len(saved) > 0, "probability shape")
    require(np.all((saved >= 0) & (saved <= 1)), "invalid probabilities")
    errors = []
    for row, probability in zip(matrix, saved, strict=True):
        terms = ((row.astype(np.float64) - mean) / scale) * coef[0]
        logit = math.fsum(terms) + bias[0]
        require(math.isfinite(logit), "non-finite linear score")
        errors.append(abs(float(expit(logit)) - float(probability)))
    maximum = max(errors)
    require(maximum < TOLERANCE, f"probability discrepancy: {maximum}")
    return maximum


def audit():
    provenance = load(ANALYSIS / "provenance.json")
    for path, expected in provenance["files_sha256"].items():
        require(digest(path) == expected, f"post-run SHA-256 mismatch: {path}")
    freeze = load(ANALYSIS / "freeze-manifest.json")
    exceptions = provenance["source_exceptions"]
    matched = check_freeze(freeze["files_sha256"], exceptions)
    extraction = load(ANALYSIS / "extraction-metadata.json")
    sources = {Path(p).name: h for p, h in extraction["source_sha256"].items()}
    logged = sources[Path(EXTRACTOR).name]
    require(logged == exceptions[EXTRACTOR]["execution_sha256"] == digest(EXTRACTOR), "extractor")
    local = RUN / "expected_endpoint_local.json"
    require(digest(local) == extraction["expected_sha256"], "local endpoint manifest")
    frozen = load(RUN / "expected_states.json")
    check_endpoints(frozen, load(local), extraction)
    require(digest(TEST) == extraction["dataset_sha256"]["test"], "test dataset")
    with TEST.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    names = [r["name"] for r in rows]
    labels = [int(r["label"]) for r in rows]
    require(len(rows) == 78, "test size")

    # Import the original baseline feature helper only after checking its digest.
    from run_sequence_baselines import features

    records = {f"{size}_before": extraction["before"][f"{size}|test"] for size in frozen["sizes"]}
    for run in frozen["runs"]:
        records[f"{run}-budget4096"] = extraction["states"][f"{run}|budget-4096|test"]
    panel = set(records) | {"kmer"}
    require(len(panel) == 15 and panel <= set(freeze["readouts"]), "frozen panel")
    require(panel == set(load(ANALYSIS / "metrics.json")["readouts"]), "reported panel")
    errors = {}
    for name in sorted(panel):
        if name == "kmer":
            matrix = features([r["sequence"] for r in rows])
        else:
            meta = records[name]
            require(digest(meta["output"]) == meta["output_sha256"], f"embedding: {name}")
            with np.load(meta["output"]) as data:
                check_rows(data, names, labels)
                matrix = data["mean"]
        prediction = RUN / "predictions" / f"{name}_test.npz"
        readout = READOUTS / f"{name}_readout.npz"
        require(str(prediction) in provenance["files_sha256"], f"unrecorded predictions: {name}")
        require(str(readout) in freeze["files_sha256"], f"unfrozen readout: {name}")
        with np.load(prediction) as archive, np.load(readout) as coefficients:
            check_rows(archive, names, labels)
            errors[name] = check_residuals(matrix, coefficients, archive["probabilities"])
    return {
        "scope": "Retrospective read-only audit of saved endpoints",
        "verifier_sha256": digest(__file__),
        "provenance_sha256": digest(ANALYSIS / "provenance.json"),
        "freeze_entries": len(freeze["files_sha256"]),
        "original_hashes_matched": matched,
        "documented_source_exceptions": sorted(exceptions),
        "endpoint_selections_matched": len(frozen["runs"]),
        "readouts": len(errors),
        "probabilities_checked": len(errors) * len(rows),
        "strict_absolute_tolerance": TOLERANCE,
        "test_probability_replay_max_abs": max(errors.values()),
        "per_readout_max_abs": errors,
    }


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2, allow_nan=False))
