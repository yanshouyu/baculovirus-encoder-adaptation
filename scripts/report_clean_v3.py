"""Render audited clean_v3 scores, budget trajectories and paired test effects."""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from clean_v3_study import ARMS, BUDGETS, SEEDS, SIZES, read, require, sha
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator
from score_clean_v3 import arm_keys

METRICS = {"log_loss": "Log loss ↓", "mcc": "MCC ↑", "roc_auc": "ROC AUC ↑"}
COLORS = {"baculo": "#1664ad", "general": "#b75c0d", "before": "#586773", "kmer": "#188469"}


def write_csv(path, records):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def tables(output, scores, effects, panel):
    entries = []
    summaries = []
    for size in SIZES:
        for arm in ["before", *ARMS]:
            for budget in BUDGETS if arm != "before" else [None]:
                keys = arm_keys(size, arm, budget) if budget else [f"{size}_before"]
                row = {"size": size, "condition": arm, "budget": budget}
                for key in keys:
                    info = panel[key]
                    entries.append(
                        {
                            **row,
                            "seed": info.get("seed"),
                            "selected_step": info.get("step"),
                            "readout": key,
                            **scores[key],
                        }
                    )
                for name in scores[keys[0]]:
                    values = [scores[k][name] for k in keys]
                    row[name] = np.mean(values)
                    row[name + "_sd"] = np.std(values, ddof=1) if len(keys) > 1 else None
                summaries.append(row)
    entries.append({"condition": "kmer", "readout": "kmer", **scores["kmer"]})
    summaries.append({"condition": "kmer", **scores["kmer"]})
    require(len(entries) == 51, "Panel coverage")
    write_csv(output / "per-seed.csv", entries)
    write_csv(output / "summary.csv", summaries)
    write_csv(
        output / "paired-effects.csv",
        [
            {
                "contrast": name,
                "metric": metric,
                "delta": s["delta"],
                "lower": s["interval"][0],
                "upper": s["interval"][1],
            }
            for name, effect in effects.items()
            for metric, s in effect.items()
        ],
    )


def save(fig, destination):
    for ext in ("png", "pdf"):
        fig.savefig(destination.with_suffix("." + ext), dpi=180, facecolor="white")
    plt.close(fig)


def duration(output, scores):
    fig, axes = plt.subplots(2, 3, figsize=(12.8, 7.3), sharex=True, sharey="col")
    fig.subplots_adjust(left=0.085, right=0.985, top=0.79, bottom=0.14, hspace=0.19, wspace=0.205)
    fig.text(0.033, 0.945, "Test performance across adaptation budgets", fontsize=18, weight="bold")
    x = np.arange(4)
    for i, size in enumerate(SIZES):
        for j, (key, title) in enumerate(METRICS.items()):
            ax = axes[i, j]
            for arm, marker, shift in [("baculo", "o", -0.035), ("general", "s", 0.035)]:
                v = np.array([[scores[k][key] for k in arm_keys(size, arm, b)] for b in BUDGETS])
                for s in range(len(SEEDS)):
                    ax.plot(x + shift, v[:, s], color=COLORS[arm], lw=1, alpha=0.28)
                ax.errorbar(
                    x + shift,
                    v.mean(1),
                    yerr=v.std(1, ddof=1),
                    color=COLORS[arm],
                    marker=marker,
                    ms=5,
                    capsize=4,
                    lw=1.9,
                    elinewidth=1.3,
                    zorder=4,
                )
            ax.axhline(scores[f"{size}_before"][key], color=COLORS["before"], ls="--", lw=1.6)
            ax.axhline(scores["kmer"][key], color=COLORS["kmer"], ls=":", lw=2.3)
            ax.set_xticks(x, ["512", "1,024", "2,048", "4,096"])
            ax.set_xlim(-0.26, 3.26)
            ax.yaxis.set_major_locator(MaxNLocator(5))
            ax.grid(axis="y", color="#e3e9ef", lw=0.8)
            ax.margins(y=0.13)
            if i == 0:
                ax.set_title(title, pad=10, weight="bold")
            if j == 0:
                ax.set_ylabel("NTv2 " + size.upper(), fontsize=12, weight="bold", labelpad=12)
    legend = [
        Line2D([], [], label=label, color=COLORS[k], marker=m, ls=ls, lw=2)
        for k, label, m, ls in (
            ("baculo", "Baculovirus", "o", "-"),
            ("general", "General control", "s", "-"),
            ("before", "Unadapted", None, "--"),
            ("kmer", "Oriented 1–4-mers", None, ":"),
        )
    ]
    fig.legend(
        handles=legend, loc="upper left", bbox_to_anchor=(0.024, 0.923), ncol=4, frameon=False
    )
    fig.text(0.53, 0.062, "Maximum adaptation steps", ha="center", fontsize=11)
    fig.text(
        0.033,
        0.014,
        "78 internal test windows  •  Thin lines show seeds 42–44. Error bars show ±1 sample SD across seeds.",
        fontsize=9,
        color="#445462",
    )
    save(fig, output / "duration")


def forest(output, effects):
    fig, axes = plt.subplots(1, 3, figsize=(13.2, 6.5), sharey=True)
    fig.subplots_adjust(left=0.23, right=0.985, top=0.813, bottom=0.15, wspace=0.18)
    fig.text(
        0.027, 0.925, "Paired differences on the internal test set", fontsize=18, weight="bold"
    )
    labels = [
        "Baculovirus − general",
        "Baculovirus − unadapted",
        "Baculovirus − 1–4-mers",
        "Baculovirus 4,096 − 512",
    ]
    ys = [8, 7, 6, 5, 3, 2, 1, 0]
    for ax, (metric, title) in zip(axes, METRICS.items()):
        ax.set_title(title, pad=9, weight="bold")
        ax.axvline(0, color="#566574", ls="--", lw=1.2)
        ax.grid(axis="x", color="#e3e9ef", lw=0.8)
        for i, size in enumerate(SIZES):
            keys = [
                f"{size}-budget4096-baculo-minus-{arm}" for arm in ["general", "before", "kmer"]
            ]
            keys.append(f"{size}-baculo-4096-minus-512")
            for j, key in enumerate(keys):
                effect = effects[key][metric]
                y = ys[4 * i + j]
                lo, hi = effect["interval"]
                c = ("#2765a5", "#6b4ca3")[i]
                ax.plot([lo, hi], [y, y], color=c, lw=2)
                ax.plot([lo, hi], [y, y], "|", ms=8, color=c)
                ax.plot(effect["delta"], y, "o", color=c, ms=6)
        ax.set_ylim(-0.6, 8.7)
        ax.margins(x=0.09)
        ax.xaxis.set_major_locator(MaxNLocator(5))
        ax.set_yticks(ys, labels * 2)
        ax.axhline(4, color="#cdd5dd", lw=0.9)
    for y, size, color in [(8.5, "100M", "#2765a5"), (3.5, "500M", "#6b4ca3")]:
        axes[0].text(
            -0.78,
            y,
            "NTv2 " + size,
            weight="bold",
            color=color,
            fontsize=11,
            transform=axes[0].get_yaxis_transform(),
            ha="left",
            va="bottom",
        )
    fig.text(
        0.027,
        0.057,
        "All reference comparisons use the 4,096-step budget. Lower log loss and higher MCC or ROC AUC favor the first condition.",
        fontsize=10,
    )
    fig.text(
        0.027,
        0.021,
        "Lines show unadjusted 95% intervals from 2,000 paired resamples of the 64 test groups.",
        fontsize=9,
        color="#445462",
    )
    save(fig, output / "paired-effects")


def report(root, verification, output):
    results = root / "test/results.json"
    audit = read(verification)
    require(sha(results) == audit["test"]["results_sha256"], "Results changed after verification")
    require(sha(root / "freeze.json") == audit["freeze_sha256"], "Freeze mismatch")
    values = read(results)
    plt.rcParams.update(
        {
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.spines.bottom": False,
            "axes.axisbelow": True,
            "xtick.major.size": 0,
            "ytick.major.size": 0,
            "xtick.major.pad": 7,
            "ytick.major.pad": 7,
            "text.color": "#1c2d3e",
            "xtick.color": "#37485a",
            "ytick.color": "#37485a",
            "axes.labelcolor": "#1c2d3e",
            "pdf.fonttype": 42,
        }
    )
    figures = output / "figures"
    figures.mkdir(parents=True, exist_ok=True)
    tables(
        output, values["scores"], values["effects"], read(root / "freeze.json")["inputs"]["panel"]
    )
    duration(figures, values["scores"])
    forest(figures, values["effects"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("verification", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report(args.root, args.verification, args.output)
