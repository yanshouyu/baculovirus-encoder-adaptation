"""Frozen-readout evaluation of the clean_v2 test split (Figure 2 analogue).

CPU-only. Applies the saved October 24 training-only scaler/logistic coefficients to
fresh test embeddings extracted under the frozen protocol, verifies archived
validation replay and state hashes, computes per-readout metrics, paired group
bootstrap intervals, the test duration figure and endpoint effects.
"""
import argparse, csv, hashlib, json
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from run_sequence_baselines import features
from sklearn.metrics import (
    log_loss, matthews_corrcoef, roc_auc_score, accuracy_score,
    precision_score, recall_score, average_precision_score,
)

B = [512, 1024, 2048, 4096]
COLORS = {"baculo": "#2563eb", "general": "#d97706"}
DATA = Path("data/processed/clean_v2")
RES = Path("documents/adaptation-2026-10-24/results")
DEV = Path("runs/2026-10-24/development-primary")
COL = Path("runs/2026-10-24/collected")
FR = Path("runs/2026-12-16-test-evaluation")
FCOL = FR / "collected"
OUT = Path("documents/test-evaluation-2026-12-16")
R, O, F = OUT / "results", OUT / "analysis", OUT / "figures"
for d in (R, O, F, FR / "predictions"):
    d.mkdir(parents=True, exist_ok=True)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + "\n")


def metrics(y, p):
    q = p > 0.5
    return dict(
        log_loss=float(log_loss(y, p, labels=[0, 1])),
        mcc=float(matthews_corrcoef(y, q)),
        roc_auc=float(roc_auc_score(y, p)),
        accuracy=float(accuracy_score(y, q)),
        precision=float(precision_score(y, q, zero_division=0)),
        recall=float(recall_score(y, q, zero_division=0)),
        average_precision=float(average_precision_score(y, p)),
    )


def read_collected(path, rows, split):
    with np.load(path) as a:
        for k, values in [
            ("names", [v["name"] for v in rows[split]]),
            ("labels", [int(v["label"]) for v in rows[split]]),
            ("groups", [v["group"] for v in rows[split]]),
        ]:
            assert np.array_equal(a[k], values), (path, k)
        return {p: a[p].astype(np.float64) for p in ["mean", "cls"]}


def resolve_archived(name):
    if name == "kmer":
        return None, "kmer"
    if name.endswith("_before"):
        size = name.split("_")[0]
        return COL / (size + "-full-baculo-seed42"), "before"
    run, budget = name.rsplit("-budget", 1)
    return COL / run / ("budget-" + budget), "after"


def resolve_fresh_val(name):
    if name.endswith("_before"):
        return FCOL / (name.replace("_", "-") + "_validation.npz")
    run, budget = name.rsplit("-budget", 1)
    return FCOL / run / ("budget-" + budget) / "after_validation.npz"


def resolve_fresh_test(name):
    if name.endswith("_before"):
        return FCOL / (name.replace("_", "-") + "_test.npz")
    run, budget = name.rsplit("-budget", 1)
    return FCOL / run / ("budget-" + budget) / "after_test.npz"


def main():
    evaluator_sha256 = sha(__file__)
    ap = argparse.ArgumentParser()
    ap.add_argument("--endpoint-only", action="store_true")
    ap.add_argument("--expected", default=None)
    args = ap.parse_args()
    endpoint_only = args.endpoint_only
    recorded = load(RES / "development-metrics.json")
    assert recorded == load(DEV.parent / "development-with-pilot" / "metrics.json")
    rows = {s: list(csv.DictReader((DATA / (s + ".csv")).open())) for s in ["train", "validation", "test"]}
    assert [len(v) for v in rows.values()] == [233, 77, 78]
    y = {s: np.array([int(r["label"]) for r in v]) for s, v in rows.items()}
    g = {s: np.array([r["group"] for r in v]) for s, v in rows.items()}
    assert len(np.unique(g["test"])) == 64

    # Dataset identity: train/validation hashes match the October 24 record; record test hash.
    for s, h in recorded["dataset_sha256"].items():
        assert sha(DATA / (s + ".csv")) == h, s
    assert sha(Path("runs/2026-10-21/frozen-readout-selection.json")) == recorded["frozen_readout_sha256"]
    dataset_sha = {s: sha(DATA / (s + ".csv")) for s in rows}

    names_primary = [n for n in recorded["models"] if "-lora-" not in n]
    if endpoint_only:
        keep = {f"{s}_before" for s in ["100m", "500m"]} | {"kmer"} | {
            f"{s}-full-{c}-seed{seed}-budget4096"
            for s in ["100m", "500m"] for c in ["baculo", "general"] for seed in [42, 43, 44]
        }
        names_primary = [n for n in names_primary if n in keep]
        assert len(names_primary) == 15
    else:
        assert len(names_primary) == 51

    # State-hash verification against the archived selection records.
    if not (FR / "extraction-metadata.json").exists():
        raise SystemExit("missing fresh extraction metadata; run extraction first")
    extraction = load(FR / "extraction-metadata.json")
    expected = load(Path(args.expected) if args.expected else FR / "expected_states.json")
    for run, info in expected["runs"].items():
        for b, entry in info["budgets"].items():
            sel = load(COL / run / f"budget-{b}" / "selection.json")
            assert sel["state_sha256"] == entry["state_sha256"]
            for split in ["validation", "test"]:
                meta = extraction["states"][f"{run}|budget-{b}|{split}"]
                assert meta["state_sha256"] == entry["state_sha256"]
                assert meta["selected_step"] == entry["selected_step"]
                assert Path(meta["state_path"]).name == "selected_state.pt"
                assert meta["output_sha256"] == sha(FR / "collected" / run / f"budget-{b}" / f"after_{split}.npz")
                assert meta["repeat_max_abs"] == 0.0
    before_meta = extraction["before"]
    for size in ["100m", "500m"]:
        for split in ["validation", "test"]:
            bm = before_meta[f"{size}|{split}"]
            assert bm["repeat_max_abs"] == 0.0
            assert bm["output_sha256"] == sha(FCOL / f"{size}-before_{split}.npz")

    y_val, y_test = y["validation"], y["test"]
    predictions_test = {}
    verification = {}
    for name in names_primary:
        if name == "kmer":
            x_arch = {s: features([r["sequence"] for r in rows[s]]) for s in ["train", "validation"]}
            x_test = features([r["sequence"] for r in rows["test"]])
        else:
            path, prefix = resolve_archived(name)
            archived_val = read_collected(path / f"{prefix}_validation.npz", rows, "validation")
            archived_train = read_collected(path / f"{prefix}_train.npz", rows, "train")
            x_arch = {"train": archived_train["mean"], "validation": archived_val["mean"]}
            fresh_val = read_collected(resolve_fresh_val(name), rows, "validation")
            fresh_test = read_collected(resolve_fresh_test(name), rows, "test")
            x_test = fresh_test["mean"]
        with np.load(DEV / (name + "_readout.npz")) as a:
            coefs = {k: a[k].astype(np.float64) for k in ["mean", "scale", "coefficients", "intercept"]}
        # Training-only scaling check (both NT and k-mer readouts).
        np.testing.assert_allclose(coefs["mean"], x_arch["train"].mean(0), rtol=1e-12, atol=1e-12)
        scale = x_arch["train"].std(0)
        scale[scale == 0] = 1
        np.testing.assert_allclose(coefs["scale"], scale, rtol=1e-10, atol=1e-12)

        # Archived validation probability and metric replay.
        saved = list(csv.DictReader((RES / (name + "_validation.csv")).open()))
        assert [v["name"] for v in saved] == [v["name"] for v in rows["validation"]]
        assert np.array_equal([int(v["label"]) for v in saved], y_val)
        p_saved = np.array([float(v["probability"]) for v in saved])
        z = ((x_arch["validation"] - coefs["mean"]) / coefs["scale"]) @ coefs["coefficients"].T + coefs["intercept"]
        val_replay = float(np.abs((1 / (1 + np.exp(-z))).ravel() - p_saved).max())
        assert val_replay < 1e-10, (name, val_replay)
        actual_val = metrics(y_val, p_saved)
        for k, value in actual_val.items():
            assert abs(value - recorded["models"][name][k]) < 1e-12, (name, k)

        fresh_diff = None
        fresh_cls = None
        if name != "kmer":
            fresh_diff = float(np.abs(fresh_val["mean"] - x_arch["validation"]).max())
            fresh_cls = float(np.abs(fresh_val["cls"] - archived_val["cls"]).max())

        # Apply the frozen readout to fresh test embeddings (once; no refitting).
        zt = ((x_test - coefs["mean"]) / coefs["scale"]) @ coefs["coefficients"].T + coefs["intercept"]
        p_test = (1 / (1 + np.exp(-zt))).ravel()
        predictions_test[name] = p_test
        np.savez_compressed(
            FR / "predictions" / f"{name}_test.npz",
            names=np.array([r["name"] for r in rows["test"]]),
            labels=y_test,
            probabilities=p_test,
        )
        # File round trip only. verify_test_duration.py independently checks saved results.
        with np.load(FR / "predictions" / f"{name}_test.npz") as a:
            assert np.array_equal(a["labels"], y_test)
            roundtrip = float(np.abs(a["probabilities"] - p_test).max())
        assert roundtrip == 0.0
        verification[name] = dict(
            training_only_scaler=True,
            validation_probability_replay_max_abs=val_replay,
            validation_metrics_reproduced=True,
            fresh_validation_embedding_max_abs=fresh_diff,
            fresh_validation_cls_max_abs=fresh_cls,
            test_probability_roundtrip_max_abs=roundtrip,
        )

    # Conditional paired group-bootstrap over the 64 test groups (identical recipe to validation).
    blocks = [np.flatnonzero(g["test"] == v) for v in np.unique(g["test"])]
    assert len(blocks) == 64
    rng = np.random.default_rng(42)
    ixs = [np.concatenate([blocks[i] for i in rng.integers(64, size=64)]) for _ in range(2000)]
    W = np.vstack(
        [np.ones(len(y_test)), np.stack([np.bincount(ix, minlength=len(y_test)) for ix in ixs])]
    )
    W /= W.sum(1, keepdims=True)
    S = {}
    test_models = {}
    for name, p in predictions_test.items():
        actual = metrics(y_test, p)
        test_models[name] = actual
        q = p > 0.5
        ll = W @ (-y_test * np.log(p) - (1 - y_test) * np.log1p(-p))
        tp, tn, fp, fn = [W @ v for v in [q * (y_test == 1), (~q) * (y_test == 0), q * (y_test == 0), (~q) * (y_test == 1)]]
        den = np.sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))
        mcc = np.divide(tp * tn - fp * fn, den, out=np.zeros_like(tp), where=den > 0)
        cmp = (p[y_test == 1, None] > p[None, y_test == 0]) + 0.5 * (p[y_test == 1, None] == p[None, y_test == 0])
        wp, wn = W[:, y_test == 1], W[:, y_test == 0]
        auc = ((wp @ cmp) * wn).sum(1) / (wp.sum(1) * wn.sum(1))
        S[name] = np.stack([ll, mcc, auc], axis=1)
        np.testing.assert_allclose(S[name][0], [actual[k] for k in ["log_loss", "mcc", "roc_auc"]], atol=1e-12)

    # General-control arms are built from one identical selected state at every budget.
    if not endpoint_only:
        for size in ["100m", "500m"]:
            for seed in [42, 43, 44]:
                base = f"{size}-full-general-seed{seed}-budget4096"
                for b in B[:3]:
                    other = f"{size}-full-general-seed{seed}-budget{b}"
                    np.testing.assert_allclose(S[base], S[other], atol=1e-12, rtol=0)
                    assert np.allclose(predictions_test[base], predictions_test[other], atol=1e-12, rtol=0)

    E = {}

    def compare(key, left, right):
        e = np.mean([S[k] for k in left], axis=0) - np.mean([S[k] for k in right], axis=0)
        E[key] = {
            k: dict(delta=float(e[0, i]), interval=np.quantile(e[1:, i], [0.025, 0.975]).tolist())
            for i, k in enumerate(["log_loss", "mcc", "roc_auc"])
        }

    for size in ["100m", "500m"]:
        for b in (B if not endpoint_only else [4096]):
            arms = {c: [f"{size}-full-{c}-seed{s}-budget{b}" for s in [42, 43, 44]] for c in COLORS}
            if arms["baculo"][0] not in predictions_test:
                continue
            compare(f"{size}-budget{b}-baculo-minus-general", arms["baculo"], arms["general"])
            compare(f"{size}-budget{b}-baculo-minus-before", arms["baculo"], [size + "_before"])
        if not endpoint_only:
            for c in COLORS:
                compare(
                    f"{size}-{c}-4096-minus-512",
                    [f"{size}-full-{c}-seed{s}-budget4096" for s in [42, 43, 44]],
                    [f"{size}-full-{c}-seed{s}-budget512" for s in [42, 43, 44]],
                )
        compare(
            f"{size}-budget4096-baculo-minus-kmer",
            [f"{size}-full-baculo-seed{s}-budget4096" for s in [42, 43, 44]],
            ["kmer"],
        )

    # Outputs.
    with (R / "test-readout-scores.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["readout", "metric", "score", "conditional_95_low", "conditional_95_high"])
        for name, arr in S.items():
            for i, k in enumerate(["log_loss", "mcc", "roc_auc"]):
                w.writerow([name, k, arr[0, i], *np.quantile(arr[1:, i], [0.025, 0.975])])

    def agg(size, condition, budget):
        keys = [f"{size}-full-{condition}-seed{s}-budget{budget}" for s in [42, 43, 44]]
        return {k: (np.mean([test_models[x][k] for x in keys]), np.std([test_models[x][k] for x in keys], ddof=1))
                for k in ["log_loss", "mcc", "roc_auc"]}

    lines = ["| Model / condition | Method | Budget | Log loss | MCC | ROC AUC |", "|---|---|---:|---:|---:|---:|"]
    for size in ["100m", "500m"]:
        s = size.upper()
        o = test_models[size + "_before"]
        lines.append(f"| NTv2 {s} (multispecies) | Original frozen | 0 | {o['log_loss']:.3f} | {o['mcc']:.3f} | {o['roc_auc']:.3f} |")
        for cond in ["general", "baculo"]:
            for b in (B if not endpoint_only else [4096]):
                a = agg(size, cond, b)
                cells = [f"{a[k][0]:.3f} ± {a[k][1]:.3f}" for k in ["log_loss", "mcc", "roc_auc"]]
                lines.append(f"| NTv2 {s} (multispecies) | Full {cond} | {b} | " + " | ".join(cells) + " |")
    k = test_models["kmer"]
    lines.append(f"| Oriented 1-4-mer logistic | Logistic | 0 | {k['log_loss']:.3f} | {k['mcc']:.3f} | {k['roc_auc']:.3f} |")
    (R / "test-all-budgets-table.md").write_text("\n".join(lines) + "\n")

    lines = ["| Model / condition | Log loss ↓ | MCC ↑ | ROC AUC ↑ |", "|---|---:|---:|---:|"]
    for size in ["100m", "500m"]:
        s = size.upper()
        o = test_models[size + "_before"]
        lines.append(f"| {s} original | {o['log_loss']:.3f} | {o['mcc']:.3f} | {o['roc_auc']:.3f} |")
        for cond in ["general", "baculo"]:
            a = agg(size, cond, 4096)
            cells = [f"{a[x][0]:.3f} ± {a[x][1]:.3f}" for x in ["log_loss", "mcc", "roc_auc"]]
            lines.append(f"| {s} {cond} | " + " | ".join(cells) + " |")
    lines.append(f"| Oriented 1–4-mer logistic | {k['log_loss']:.3f} | {k['mcc']:.3f} | {k['roc_auc']:.3f} |")
    (R / "test-endpoint-table.md").write_text("\n".join(lines) + "\n")

    lines = [
        "| Comparison (left minus right) | Log loss [95% CI] | MCC [95% CI] | ROC AUC [95% CI] |",
        "|---|---:|---:|---:|",
    ]
    for key, e in E.items():
        if "budget4096" in key or "4096-minus-512" in key:
            lines.append("| " + key + " | " + " | ".join(
                f"{v['delta']:+.4f} [{v['interval'][0]:+.4f}, {v['interval'][1]:+.4f}]" for v in e.values()
            ) + " |")
    (O / "paired-effects.md").write_text("\n".join(lines) + "\n")
    write(O / "paired-effects.json", E)

    lines = ["| Condition (budget 4096) | Metric | Validation | Test |", "|---|---|---:|---:|"]
    for size in ["100m", "500m"]:
        for cond in ["general", "baculo"]:
            for m in ["log_loss", "mcc", "roc_auc"]:
                vmean = np.mean([recorded["models"][f"{size}-full-{cond}-seed{s}-budget4096"][m] for s in [42, 43, 44]])
                tmean = agg(size, cond, 4096)[m][0]
                lines.append(f"| {size.upper()} {cond} | {m} | {vmean:.3f} | {tmean:.3f} |")
    for size in ["100m", "500m"]:
        for m in ["log_loss", "mcc", "roc_auc"]:
            lines.append(f"| {size.upper()} unadapted | {m} | {recorded['models'][size+'_before'][m]:.3f} | {test_models[size+'_before'][m]:.3f} |")
    for m in ["log_loss", "mcc", "roc_auc"]:
        lines.append(f"| oriented 1–4-mer | {m} | {recorded['models']['kmer'][m]:.3f} | {test_models['kmer'][m]:.3f} |")
    (R / "validation-vs-test-endpoint.md").write_text("\n".join(lines) + "\n")

    V = dict(
        evaluator_sha256=evaluator_sha256,
        dataset_sha256=dataset_sha,
        train_validation_hashes_match_october_record=True,
        frozen_readout_sha256=sha(Path("runs/2026-10-21/frozen-readout-selection.json")),
        primary_readouts=len(names_primary),
        states_verified=len(extraction["states"]),
        before_verified=len(before_meta),
        validation_probability_replay_max_abs=max(v["validation_probability_replay_max_abs"] for v in verification.values()),
        fresh_validation_embedding_max_abs=max(v["fresh_validation_embedding_max_abs"] for v in verification.values() if v["fresh_validation_embedding_max_abs"] is not None),
        fresh_validation_cls_max_abs=max(v["fresh_validation_cls_max_abs"] for v in verification.values() if v["fresh_validation_cls_max_abs"] is not None),
        test_probability_roundtrip_max_abs=max(
            v["test_probability_roundtrip_max_abs"] for v in verification.values()
        ),
        fresh_extraction_repeat_max_abs=0.0,
        test_groups=int(len(np.unique(g["test"]))),
        test_windows=int(len(y_test)),
        resamples=2000,
        conditional_intervals=True,
        single_test_pass_declared=True,
        per_readout=verification,
    )
    write(O / "verification.json", V)
    write(O / "metrics.json", dict(
        models=test_models,
        comparison=E,
        dataset_sha256=dataset_sha,
        bootstrap=dict(resamples=2000, groups=64, conditional=True, seed=42),
        readouts=names_primary,
        packages={"numpy": np.__version__},
        protocol_sha256=sha(OUT / "protocol.md"),
    ))

    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})

    def save(fig, name):
        for ext in ["png", "pdf"]:
            fig.savefig(F / (name + "." + ext), dpi=180)
        plt.close(fig)

    if not endpoint_only:
        fig, axes = plt.subplots(2, 3, figsize=(13, 7), layout="constrained")
        for row, size in enumerate(["100m", "500m"]):
            for col, k in enumerate(["log_loss", "mcc", "roc_auc"]):
                ax = axes[row, col]
                for c in COLORS:
                    vals = np.array([[test_models[f"{size}-full-{c}-seed{s}-budget{b}"][k] for s in [42, 43, 44]] for b in B])
                    ax.errorbar(B, vals.mean(1), yerr=vals.std(1, ddof=1), color=COLORS[c], marker="o", capsize=3,
                                label=c + " (mean +/- seed SD)")
                    for i in range(3):
                        ax.plot(B, vals[:, i], color=COLORS[c], alpha=0.25, lw=0.8)
                for key, color, ls, label in [(size + "_before", "#64748b", ":", "Unadapted"), ("kmer", "#15803d", "--", "Oriented 1-4-mer")]:
                    ax.axhline(test_models[key][k], color=color, ls=ls, label=label)
                ax.set_title(f"NTv2 {size.upper()} (multispecies) — test")
                ax.set_ylabel(k.replace("_", " "))
                ax.set_xlabel("Maximum adaptation steps")
                ax.set_xticks(B, labels=[str(b) for b in B], rotation=30)
                ax.grid(alpha=0.15)
                if row == 0 and col == 0:
                    ax.legend(fontsize=7)
        save(fig, "test-duration")
    else:
        fig, axes = plt.subplots(2, 3, figsize=(13, 7), layout="constrained")
        for row, size in enumerate(["100m", "500m"]):
            for col, k in enumerate(["log_loss", "mcc", "roc_auc"]):
                ax = axes[row, col]
                ax.plot([0], [test_models[size + "_before"][k]], marker="o", color="#64748b", label="Unadapted")
                for xpos, c in [(1, "general"), (2, "baculo")]:
                    vals = np.array([test_models[f"{size}-full-{c}-seed{s}-budget4096"][k] for s in [42, 43, 44]])
                    ax.errorbar([xpos], [vals.mean()], yerr=[vals.std(ddof=1)], color=COLORS[c], marker="o", capsize=4,
                                label=c + " (mean +/- seed SD)")
                    ax.plot(np.full(3, xpos) + np.array([-0.05, 0.0, 0.05]), vals, ".", color=COLORS[c], alpha=0.5)
                ax.plot([3], [test_models["kmer"][k]], marker="s", color="#15803d", label="Oriented 1-4-mer")
                ax.set_xticks([0, 1, 2, 3], labels=["Unadapted", "General", "Baculovirus", "1-4-mer"], rotation=15)
                ax.set_xlim(-0.5, 3.5)
                ax.set_title(f"NTv2 {size.upper()} (multispecies) — test endpoint (4096)")
                ax.set_ylabel(k.replace("_", " "))
                ax.grid(alpha=0.15)
                if row == 0 and col == 0:
                    ax.legend(fontsize=7)
        save(fig, "test-endpoint")

    fig, axes = plt.subplots(2, 3, figsize=(13, 7), layout="constrained")
    for row, size in enumerate(["100m", "500m"]):
        if endpoint_only:
            keys = [
                f"{size}-budget4096-baculo-minus-general",
                f"{size}-budget4096-baculo-minus-before",
                f"{size}-budget4096-baculo-minus-kmer",
            ]
            labels = ["Baculo - general", "Baculo - unadapted", "Baculo - k-mer"]
        else:
            keys = [
                f"{size}-budget4096-baculo-minus-general",
                f"{size}-budget4096-baculo-minus-before",
                f"{size}-baculo-4096-minus-512",
                f"{size}-budget4096-baculo-minus-kmer",
            ]
            labels = ["Baculo - general", "Baculo - unadapted", "Baculo 4096 - 512", "Baculo - k-mer"]
        for col, k in enumerate(["log_loss", "mcc", "roc_auc"]):
            ax = axes[row, col]
            for i, key in enumerate(keys):
                v = E[key][k]
                p = v["delta"]
                lo, hi = v["interval"]
                ax.errorbar(p, i, xerr=[[p - lo], [hi - p]], fmt="o", color="#2563eb", capsize=3)
            ax.axvline(0, color="#64748b")
            ax.set_yticks(range(len(keys)), labels=labels)
            ax.invert_yaxis()
            ax.set_title(f"NTv2 {size.upper()} (multispecies) — test")
            ax.set_xlabel(k.replace("_", " ") + " change\n" + ("Left favors baculo" if col == 0 else "Right favors baculo"))
            ax.grid(axis="x", alpha=0.15)
    save(fig, "test-endpoint-effects")

    print(json.dumps({"completed": True, "models": len(test_models), "comparisons": len(E),
                      "verification": {k: V[k] for k in V if k != "per_readout"}}, indent=2))


if __name__ == "__main__":
    main()
