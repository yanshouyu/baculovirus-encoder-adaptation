"""Score saved clean_v3 probabilities without loading any encoder or fitting a model."""

import argparse
from pathlib import Path

import numpy as np
from clean_v3_study import (
    ARMS,
    BUDGETS,
    SEEDS,
    SIZES,
    group_array,
    now,
    read,
    require,
    rows,
    sha,
    verify_freeze,
    write,
)
from run_sequence_baselines import metrics

from baculo_adapt.retention import paired_bootstrap_scores

ORDER = ("mcc", "log_loss", "roc_auc")


def arm_keys(size, arm, budget):
    used = 4096 if arm == "general" else budget
    return [f"{size}-full-{arm}-seed{s}-budget{used}" for s in SEEDS]


def comparisons():
    for size in SIZES:
        for b in BUDGETS:
            baculo = arm_keys(size, "baculo", b)
            yield f"{size}-budget{b}-baculo-minus-general", baculo, arm_keys(size, "general", b)
            yield f"{size}-budget{b}-baculo-minus-before", baculo, [f"{size}_before"]
        for arm in ARMS:
            yield (
                f"{size}-{arm}-4096-minus-512",
                arm_keys(size, arm, 4096),
                arm_keys(size, arm, 512),
            )
        yield f"{size}-budget4096-baculo-minus-kmer", arm_keys(size, "baculo", 4096), ["kmer"]


def group_weights(groups):
    labels, inverse = np.unique(groups, return_inverse=True)
    n = len(labels)
    draws = np.random.default_rng(42).integers(n, size=(2000, n))
    weights = np.ones((2001, n), dtype=int)
    for row, draw in zip(weights[1:], draws):
        row[:] = np.bincount(draw, minlength=n)
    return weights, inverse


def summarize(y, groups, predictions):
    weights, inverse = group_weights(groups)
    scores, samples, effects = {}, {}, {}
    for key, p in predictions.items():
        scores[key] = metrics(y, p)
        samples[key] = paired_bootstrap_scores(y, np.column_stack((1 - p, p)), inverse, weights)
        np.testing.assert_allclose(
            samples[key][0], [scores[key][k] for k in ORDER], rtol=0, atol=1e-12
        )
        require(np.isfinite(samples[key]).all(), f"Undefined resample: {key}")
    for contrast, left, right in comparisons():
        diff = np.mean([samples[k] for k in left], 0) - np.mean([samples[k] for k in right], 0)
        effects[contrast] = {
            metric: {"delta": float(d[0]), "interval": np.quantile(d[1:], [0.025, 0.975]).tolist()}
            for metric, d in zip(ORDER, diff.T)
        }
    return {
        "scores": scores,
        "effects": effects,
        "bootstrap": {"groups": weights.shape[1], "replicates": 2000, "seed": 42, "paired": True},
    }


def score(root, expected):
    frozen = verify_freeze(root, expected)
    directory = root / "test"
    receipt = read(directory / "predicted.json")
    path = directory / "probabilities.npz"
    require(
        receipt["freeze_sha256"] == expected and receipt["probabilities_sha256"] == sha(path),
        "Missing or altered predictions",
    )
    records = rows("test", labels=True)
    with np.load(path) as data:
        require(
            set(data.files) == set(frozen["heads"]) | {"name", "group"}, "Incomplete predictions"
        )
        for field in ("name", "group"):
            require(np.array_equal(data[field], [r[field] for r in records]), field)
        predictions = {key: data[key] for key in frozen["heads"]}
    y = np.array([int(r["label"]) for r in records])
    summary = summarize(y, group_array(records), predictions)
    write(directory / "results.json", dict(**summary, completed=now(), predictions=receipt))
    print("Scored", len(predictions), "distinct probes and", len(summary["effects"]), "contrasts")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("digest")
    args = parser.parse_args()
    score(args.root, args.digest)
