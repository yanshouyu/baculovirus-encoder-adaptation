"""Run the training-only probe freeze or a single digest-gated prediction pass on Nibi."""

import argparse
import os
from pathlib import Path

import numpy as np
from analyze_validation_readouts import CS, fit, folds
from clean_v3_study import (
    SIZES,
    group_array,
    inputs,
    matrix,
    now,
    require,
    rows,
    sha,
    verify_freeze,
    write,
)
from evaluate_controlled_adaptation import screen_pooling, select_c
from run_sequence_baselines import features
from scipy.special import expit


def extract_features(directory, records, panel):
    import torch
    from extract_test_duration import extract, load_model
    from huggingface_hub import hf_hub_download
    from safetensors import safe_open

    device = torch.device("cpu")
    threads = int(os.environ["SLURM_CPUS_PER_TASK"])
    torch.set_num_threads(threads)
    print(now(), device, threads, "threads", flush=True)
    directory.mkdir()
    hashes = {}
    for size in SIZES:
        source = panel[f"{size}_before"]["source"]
        model, tokenizer = load_model(source, device)
        reference = hf_hub_download(
            source["source"],
            "model.safetensors",
            revision=source["revision"],
            local_files_only=True,
        )
        with safe_open(reference, framework="pt", device="cpu") as tensors:
            for name, param in model.named_parameters():
                require(torch.equal(param.detach().cpu(), tensors.get_tensor(name)), name)
        for key, entry in panel.items():
            if entry["size"] != size:
                continue
            if "path" in entry:
                path = Path(entry["path"])
                require(sha(path) == entry["sha256"], f"Bad state: {key}")
                state = torch.load(path, map_location="cpu", weights_only=True)
                model.load_state_dict(state, strict=True)
                loaded = model.state_dict()
                require(all(torch.equal(loaded[k].cpu(), v) for k, v in state.items()), key)
                del state, loaded
            else:
                require(
                    key == f"{size}_before" and not any(k.startswith(size) for k in hashes),
                    "Original must precede all adapted states",
                )
            arrays, repeat, tokens = extract(model, tokenizer, records, device)
            require(repeat == 0 and all(np.isfinite(x).all() for x in arrays.values()), key)
            output = directory / f"{key}.npz"
            np.savez(
                output, **arrays, name=[r["name"] for r in records], group=group_array(records)
            )
            hashes[key] = sha(output)
            print(now(), key, len(records), tokens, "tokens", flush=True)
        del model
    torch.set_num_threads(1)
    return {
        "hashes": hashes,
        "device": str(device),
        "threads": threads,
        "repeat_max_abs": 0,
        "original_parameters_exact": True,
        "state_hashes_and_reload_verified": True,
    }


def fold_record(y, groups, indices, count, seed):
    result = []
    for train, held in folds(y[indices], groups[indices], count, seed):
        a, b = indices[train], indices[held]
        row = {
            "held_indices": b.tolist(),
            "held_groups": np.unique(groups[b]).tolist(),
            "class_counts": np.bincount(y[b], minlength=2).tolist(),
        }
        if count == 5:
            row["inner"] = fold_record(y, groups, a, 3, 43)
        result.append(row)
    return result


def select(directory, records, hashes):
    """The October selectors refit both pipeline steps within each fitting fold."""
    y = np.array([int(r["label"]) for r in records])
    groups = group_array(records)
    settings = {}
    for size in SIZES:
        key = f"{size}_before"
        x = {p: matrix(directory, key, records, p, hashes[key]) for p in ("cls", "mean")}
        pooling, screen = screen_pooling(x, y, groups)
        c, losses = select_c(x[pooling], y, groups)
        settings[size] = {"pooling": pooling, "C": c, "losses": losses, "screen": screen}
    c, losses = select_c(features([r["sequence"] for r in records]), y, groups)
    settings["kmer"] = {"C": c, "losses": losses}
    return settings


def design(key, directory, records, hashes, settings):
    if key == "kmer":
        return features([r["sequence"] for r in records])
    return matrix(directory, key, records, settings["pooling"], hashes[key])


def train(root):
    require(not (root / "test").exists(), "Test directory already exists")
    start, provenance = now(), inputs()
    records = rows("train", labels=True)
    train_dir = root / "train"
    extraction = extract_features(train_dir, records, provenance["panel"])
    write(root / "train-extraction.json", extraction)
    hashes = extraction["hashes"]
    y = np.array([int(r["label"]) for r in records])
    groups = group_array(records)
    ix = np.arange(len(y))
    write(
        root / "folds.json",
        {
            "names": [r["name"] for r in records],
            "grid": CS,
            "outer": fold_record(y, groups, ix, 5, 42),
            "final": fold_record(y, groups, ix, 3, 43),
        },
    )
    settings = select(train_dir, records, hashes)
    write(root / "selection.json", settings)
    heads = {}
    (root / "heads").mkdir()
    for key, info in {**provenance["panel"], "kmer": {"size": "kmer"}}.items():
        selected = settings[info["size"]]
        x = design(key, train_dir, records, hashes, selected)
        pipeline = fit(x, y, selected["C"])
        scaler, lr = pipeline[0], pipeline[1]
        np.testing.assert_allclose(scaler.mean_, x.mean(0), atol=1e-12, rtol=1e-12)
        require(lr.classes_.tolist() == [0, 1], key)
        np.savez(
            root / "heads" / f"{key}.npz",
            mean=scaler.mean_,
            scale=scaler.scale_,
            coef=lr.coef_[0],
            intercept=lr.intercept_[0],
        )
        heads[key] = {"C": selected["C"], "pooling": selected.get("pooling")}
    require(inputs() == provenance, "Study changed during training")
    artifacts = list((root / "heads").glob("*.npz")) + [
        root / name for name in ("selection.json", "folds.json", "train-extraction.json")
    ]
    freeze = {
        "start": start,
        "frozen": now(),
        "job": os.environ["SLURM_JOB_ID"],
        "inputs": provenance,
        "heads": heads,
        "threshold": 0.5,
        "files": {str(p.relative_to(root)): sha(p) for p in sorted(artifacts)},
    }
    write(root / "freeze.json", freeze)
    print("Freeze SHA-256", sha(root / "freeze.json"), flush=True)


def predict(root, expected):
    frozen = verify_freeze(root, expected)
    records = rows("test")
    require(not set(group_array(records)) & set(group_array(rows("train"))), "Group leakage")
    directory = root / "test"
    directory.mkdir()
    write(
        directory / "started.json",
        {"start": now(), "job": os.environ["SLURM_JOB_ID"], "freeze_sha256": expected},
    )
    extraction = extract_features(directory / "features", records, frozen["inputs"]["panel"])
    write(directory / "extraction.json", extraction)
    predictions = {}
    for key, head in frozen["heads"].items():
        x = design(key, directory / "features", records, extraction["hashes"], head)
        with np.load(root / "heads" / f"{key}.npz") as model:
            z = ((x - model["mean"]) / model["scale"]) @ model["coef"] + model["intercept"]
        predictions[key] = expit(z)
        require(np.isfinite(predictions[key]).all(), key)
    verify_freeze(root, expected)
    output = directory / "probabilities.npz"
    np.savez(output, **predictions, name=[r["name"] for r in records], group=group_array(records))
    write(
        directory / "predicted.json",
        {
            "completed": now(),
            "freeze_sha256": expected,
            "probabilities_sha256": sha(output),
            "extraction_sha256": sha(directory / "extraction.json"),
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("phase", choices=["train", "test"])
    parser.add_argument("--freeze-sha256")
    args = parser.parse_args()
    if args.phase == "train":
        train(args.root)
    else:
        predict(args.root, args.freeze_sha256)
