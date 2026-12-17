"""Independent CPU audit of the clean_v3 freeze and saved predictions, without refitting."""

import argparse
import math
from pathlib import Path

import numpy as np
from clean_v3_study import (
    BUDGETS,
    SEEDS,
    SIZES,
    group_array,
    matrix,
    panel,
    read,
    require,
    rows,
    sha,
    verify_freeze,
    write,
)
from run_sequence_baselines import features
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    log_loss,
    matthews_corrcoef,
    precision_score,
    recall_score,
    roc_auc_score,
)


def check_folds(folds, eligible, groups, labels, count):
    require(len(folds) == count, "Wrong fold count")
    seen = []
    for fold in folds:
        held = fold["held_indices"]
        seen.extend(held)
        train = np.setdiff1d(eligible, held)
        require(np.unique(groups[held]).tolist() == fold["held_groups"], "Group mismatch")
        require(not set(groups[train]) & set(groups[held]), "Fold split a group")
        require(set(labels[train]) == set(labels[held]) == {0, 1}, "Missing class")
        require(np.bincount(labels[held]).tolist() == fold["class_counts"], "Class count")
        if count == 5:
            check_folds(fold["inner"], train, groups, labels, 3)
    require(sorted(seen) == sorted(eligible), "Out-of-fold coverage")


def check_choices(root, records, heads):
    folds = read(root / "folds.json")
    require(folds["names"] == [r["name"] for r in records], "Training order")
    labels = np.array([int(r["label"]) for r in records])
    for key, n in (("outer", 5), ("final", 3)):
        check_folds(folds[key], np.arange(len(labels)), group_array(records), labels, n)
    grid = [0.01, 0.1, 1, 10, 100]
    require(folds["grid"] == grid, "C candidates")
    choices = read(root / "selection.json")
    for size, result in choices.items():
        require(result["C"] == grid[np.argmin(result["losses"])], "C choice")
        if size != "kmer":
            screen = result["screen"]
            best = min(("cls", "mean"), key=lambda p: screen[p]["pooled"]["log_loss"])
            require(result["pooling"] == best, "Pooling choice")
            for option in screen.values():
                require(len(option["folds"]) == 5, "Missing outer scores")
                for f in option["folds"]:
                    require(f["C"] == grid[np.argmin(f["inner_losses"])], "Inner C choice")
    for key, head in heads.items():
        choice = choices[key[:4]]
        require(head == {"C": choice["C"], "pooling": choice.get("pooling")}, key)


def compare_archive(archive, directory, key, records):
    """Match only current training IDs against the two archived development splits."""
    if key.endswith("_before"):
        prefix = archive / f"{key[:4]}-full-baculo-seed42" / "before"
    else:
        run, budget = key.rsplit("-budget", 1)
        prefix = archive / run / f"budget-{budget}" / "after"
    lookup = {r["name"]: i for i, r in enumerate(records)}
    errors = {"cls": 0.0, "mean": 0.0}
    matched = set()
    with np.load(directory / f"{key}.npz") as fresh:
        for split in ("train", "validation"):
            with np.load(f"{prefix}_{split}.npz") as old:
                pairs = [(i, lookup[name]) for i, name in enumerate(old["names"]) if name in lookup]
                a, b = np.array(pairs).T
                matched.update(b)
                for p, previous in errors.items():
                    errors[p] = max(previous, float(np.max(abs(old[p][a] - fresh[p][b]))))
    require(len(matched) == 246, "Unexpected old/new training overlap")
    return errors


def audit_train(root, frozen, archive=None):
    records = rows("train", labels=True)
    require(len(records) == 310 and len(set(group_array(records))) == 255, "Training set")
    require(frozen["inputs"]["panel"] == panel() and frozen["threshold"] == 0.5, "Panel changed")
    check_choices(root, records, frozen["heads"])
    hashes = read(root / "train-extraction.json")["hashes"]
    errors = {}
    for key, head in frozen["heads"].items():
        if key == "kmer":
            x = features([r["sequence"] for r in records])
        else:
            x = matrix(root / "train", key, records, head["pooling"], hashes[key])
            if archive:
                errors[key] = compare_archive(archive, root / "train", key, records)
        with np.load(root / "heads" / f"{key}.npz") as model:
            sd = x.std(0)
            sd[sd == 0] = 1
            np.testing.assert_allclose(x.mean(0), model["mean"], atol=1e-12, rtol=1e-12)
            np.testing.assert_allclose(sd, model["scale"], atol=1e-12, rtol=1e-10)
            require(model["coef"].shape == sd.shape, key)
            require(all(np.isfinite(model[k]).all() for k in model.files), key)
    return {
        "heads": len(frozen["heads"]),
        "training_scalers_verified": True,
        "grouped_folds_and_choices_verified": True,
        "archive_training_overlap": 246 if archive else None,
        "archive_max_abs": errors,
    }


def replay(x, model):
    # Compute each scalar using compensated summation, independently of BLAS and scipy.expit.
    coef, intercept = model["coef"], float(model["intercept"])
    values = (x - model["mean"]) / model["scale"]
    return np.array([1 / (1 + math.exp(-math.fsum(row * coef) - intercept)) for row in values])


def resample_rows(groups):
    unique = sorted(set(groups))
    rng = np.random.default_rng(42)
    weights = np.ones((2001, len(groups)))
    for w in weights[1:]:
        counts = np.bincount(rng.choice(len(unique), len(unique)), minlength=len(unique))
        by_group = dict(zip(unique, counts))
        w[:] = [by_group[g] for g in groups]
    return weights


def independent_scores(y, p, w, expected):
    q = p > 0.5
    scores = [
        log_loss(y, p),
        matthews_corrcoef(y, q),
        roc_auc_score(y, p),
        accuracy_score(y, q),
        precision_score(y, q, zero_division=0),
        recall_score(y, q, zero_division=0),
        average_precision_score(y, p),
    ]
    keys = ("log_loss", "mcc", "roc_auc", "accuracy", "precision", "recall", "average_precision")
    np.testing.assert_allclose(scores, [expected[k] for k in keys], atol=1e-12, rtol=0)
    loss = (w @ -np.log(np.where(y, p, 1 - p))) / w.sum(axis=1)
    pos = y == 1
    tp, tn, fp, fn = (w @ mask for mask in [pos & q, ~pos & ~q, ~pos & q, pos & ~q])
    den = np.sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))
    mcc = np.divide(tp * tn - fp * fn, den, out=np.zeros_like(den), where=den > 0)
    difference = p[pos, None] - p[None, ~pos]
    concordance = (difference > 0) + 0.5 * (difference == 0)
    a, b = w[:, pos], w[:, ~pos]
    auc = ((a @ concordance) * b).sum(1) / (a.sum(1) * b.sum(1))
    result = np.column_stack([loss, mcc, auc])
    np.testing.assert_allclose(result[0], scores[:3], atol=1e-12, rtol=0)
    return result


def check_effects(samples, effects):
    expected = {}
    entries = panel()
    for size in SIZES:
        for budget in BUDGETS:
            for arm in ("baculo", "general"):
                keys = [
                    key
                    for key, entry in entries.items()
                    if entry["size"] == size
                    and entry.get("arm") == arm
                    and budget in entry["budgets"]
                ]
                require(len(keys) == len(SEEDS), arm)
                samples[size, arm, budget] = sum(samples[key] for key in keys) / len(keys)
            baculo = samples[size, "baculo", budget]
            prefix = f"{size}-budget{budget}-baculo-minus-"
            expected[prefix + "general"] = baculo - samples[size, "general", budget]
            expected[prefix + "before"] = baculo - samples[f"{size}_before"]
            if budget == 4096:
                expected[prefix + "kmer"] = baculo - samples["kmer"]
        for arm in ("baculo", "general"):
            expected[f"{size}-{arm}-4096-minus-512"] = (
                samples[size, arm, 4096] - samples[size, arm, 512]
            )
    require(expected.keys() == effects.keys(), "Comparison coverage")
    for name, values in expected.items():
        for key, column in zip(("log_loss", "mcc", "roc_auc"), values.T):
            ref = effects[name][key]
            np.testing.assert_allclose(
                [column[0], *np.percentile(column[1:], [2.5, 97.5])],
                [ref["delta"], *ref["interval"]],
                atol=1e-12,
                rtol=0,
            )


def audit_test(root, frozen, digest):
    directory = root / "test"
    started = read(directory / "started.json")
    receipt = read(directory / "predicted.json")
    result = read(directory / "results.json")
    require(started["freeze_sha256"] == receipt["freeze_sha256"] == digest, "Freeze identity")
    require(result["predictions"] == receipt, "Scoring receipt")
    require(
        frozen["frozen"] < started["start"] < receipt["completed"] < result["completed"],
        "Incorrect phase order",
    )
    require(sha(directory / "extraction.json") == receipt["extraction_sha256"], "Test extraction")
    path = directory / "probabilities.npz"
    require(sha(path) == receipt["probabilities_sha256"], "Test probability digest")
    records = rows("test", labels=True)
    y = np.array([int(r["label"]) for r in records])
    groups = group_array(records)
    require(len(records) == 78 and len(set(groups)) == 64, "Test set")
    require(not set(groups) & set(group_array(rows("train"))), "Group leakage")
    weights = resample_rows(groups)
    hashes = read(directory / "extraction.json")["hashes"]
    errors, samples = {}, {}
    with np.load(path) as saved:
        require(set(saved.files) == set(frozen["heads"]) | {"name", "group"}, "Prediction panel")
        require(np.array_equal(saved["name"], [r["name"] for r in records]), "Test row order")
        require(np.array_equal(saved["group"], groups), "Test group order")
        for key, head in frozen["heads"].items():
            if key == "kmer":
                x = features([r["sequence"] for r in records])
            else:
                x = matrix(directory / "features", key, records, head["pooling"], hashes[key])
            with np.load(root / "heads" / f"{key}.npz") as model:
                errors[key] = float(np.max(abs(replay(x, model) - saved[key])))
            require(errors[key] < 1e-10, key)
            samples[key] = independent_scores(y, saved[key], weights, result["scores"][key])
    check_effects(samples, result["effects"])
    return {
        "probabilities": len(records) * len(errors),
        "max_abs": max(errors.values()),
        "errors": errors,
        "metrics_per_head": 7,
        "paired_comparisons": len(result["effects"]),
        "bootstrap_draws": len(weights) - 1,
        "results_sha256": sha(directory / "results.json"),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("digest")
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--test", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    freeze = verify_freeze(args.root, args.digest, check_environment=False)
    audit = {
        "freeze_sha256": args.digest,
        "verifier_sha256": sha(Path(__file__)),
        "train": audit_train(args.root, freeze, args.archive),
    }
    if args.test:
        audit["test"] = audit_test(args.root, freeze, args.digest)
    write(args.output, audit)
    print("Verified", audit["train"]["heads"], "probes", "and test results" if args.test else "")
