"""Fresh masked-mean embedding extraction for the frozen clean_v2 test evaluation.

Loads the original NTv2 multispecies backbones and the recorded MLM-selected
adaptation states, verifies every state hash against the frozen October 24
selection records, and extracts validation (replay) and test embeddings with the
same FP32, batch-32 procedure as the archived October 24 extraction.
No readout fitting and no training; one fixed pass under documents/test-evaluation-2026-12-16.
"""
import argparse, csv, hashlib, importlib.metadata, json, time
from pathlib import Path

import numpy as np
import torch
from transformers import AutoConfig, AutoTokenizer

from baculo_tss_probe.models import custom_nt_classes, _normalize_backbone_config_fields
from baculo_adapt.masking import check_token_budget

BUDGETS = [512, 1024, 2048, 4096]
SPLITS = ["validation", "test"]


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + "\n")


def read_rows(path):
    return list(csv.DictReader(Path(path).open()))


def load_model(source, device):
    cfg = AutoConfig.from_pretrained(
        source["source"], revision=source["revision"], trust_remote_code=True, local_files_only=True
    )
    _normalize_backbone_config_fields(cfg)
    cls, _ = custom_nt_classes(source["source"], source["revision"], True)
    model = cls.from_pretrained(
        source["source"], revision=source["revision"], config=cfg, local_files_only=True
    ).to(device)
    model.requires_grad_(False)
    model.eval()
    tokenizer = AutoTokenizer.from_pretrained(
        source["source"], revision=source["revision"], trust_remote_code=True, local_files_only=True
    )
    return model, tokenizer


def extract(model, tokenizer, rows, device):
    """Exact archived extraction: FP32 (no autocast), batch 32, masked mean + CLS."""
    model.eval()
    values = {"cls": [], "mean": []}
    repeat = None
    tokens_total = 0
    with torch.no_grad():
        for start in range(0, len(rows), 32):
            tokens = tokenizer(
                [r["sequence"] for r in rows[start : start + 32]],
                padding=True,
                truncation=False,
                return_tensors="pt",
            )
            special = torch.isin(tokens["input_ids"], torch.tensor(tokenizer.all_special_ids))
            check_token_budget(tokens["input_ids"], tokens["attention_mask"], model.config, tokenizer)
            tokens_total += int(tokens["attention_mask"].sum())
            inputs = {k: v.to(device) for k, v in tokens.items() if k in ["input_ids", "attention_mask"]}
            h = model.esm(**inputs).last_hidden_state
            mask = (tokens["attention_mask"].bool() & ~special).to(device)
            assert (mask.sum(1) > 0).all()
            mean = (h * mask.unsqueeze(-1)).sum(1) / mask.sum(1, keepdim=True)
            if start == 0:
                repeat = float((h - model.esm(**inputs).last_hidden_state).abs().max().cpu())
                assert repeat == 0
            values["cls"].append(h[:, 0].cpu().numpy())
            values["mean"].append(mean.cpu().numpy())
    return {k: np.concatenate(v) for k, v in values.items()}, repeat, tokens_total


def save_npz(path, arrays, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        path,
        **arrays,
        names=np.array([r["name"] for r in rows]),
        groups=np.array([r["group"] for r in rows]),
        labels=np.array([int(r["label"]) for r in rows]),
    )
    return sha(path)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", default="runs/2026-10-24/scientific")
    p.add_argument("--output", default="runs/2026-12-16-test-evaluation")
    p.add_argument("--expected", default="runs/2026-12-16-test-evaluation/expected_states.json")
    p.add_argument("--sizes", nargs="+", choices=["100m", "500m"], default=["100m", "500m"])
    p.add_argument("--include-test", action="store_true", help="Also extract the held-out test split")
    p.add_argument("--limit", type=int, default=0, help="Dry-run only: truncate rows per split")
    args = p.parse_args()

    out = Path(args.output)
    collected = out / "collected"
    collected.mkdir(parents=True, exist_ok=True)
    expected = json.loads(Path(args.expected).read_text())
    rows = {s: read_rows(Path("data/processed/clean_v2", s + ".csv")) for s in ["train", "validation", "test"]}
    splits = SPLITS if args.include_test else ["validation"]
    if args.limit:
        rows = {s: v[: args.limit] for s, v in rows.items()}
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    manifest = dict(
        started_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        device=str(device),
        gpu=torch.cuda.get_device_name() if torch.cuda.is_available() else None,
        packages={k: importlib.metadata.version(k) for k in ["torch", "transformers", "numpy"]},
        splits=splits,
        limit=args.limit,
        dataset_sha256={s: sha(Path("data/processed/clean_v2", s + ".csv")) for s in ["train", "validation", "test"]},
        protocol_sha256=sha("documents/test-evaluation-2026-12-16/protocol.md"),
        expected_sha256=sha(args.expected),
        source_sha256={str(q): sha(q) for q in [Path(__file__), Path("src/baculo_tss_probe/models.py")]},
        before={}, states={},
    )
    all_rows = {s: rows[s] for s in splits}
    for size in args.sizes:
        source = expected["sizes"][size]["source"]
        model, tokenizer = load_model(source, device)
        for split in splits:
            t0 = time.time()
            arrays, repeat, tokens_total = extract(model, tokenizer, all_rows[split], device)
            path = collected / f"{size}-before_{split}.npz"
            digest = save_npz(path, arrays, all_rows[split])
            manifest["before"][f"{size}|{split}"] = dict(
                source=source, rows=len(all_rows[split]), repeat_max_abs=repeat, tokens=tokens_total,
                seconds=time.time() - t0, output=str(path), output_sha256=digest,
            )
            print(json.dumps(dict(event="before", size=size, split=split, rows=len(all_rows[split]),
                                  seconds=round(time.time() - t0, 2), repeat=repeat)), flush=True)
        runs = [name for name, v in expected["runs"].items() if v["size"] == size]
        for run in runs:
            info = expected["runs"][run]
            for budget in sorted(int(b) for b in info["budgets"]):
                assert budget in BUDGETS
                entry = info["budgets"][str(budget)]
                state_path = Path(entry["path"])
                if not state_path.is_file():
                    state_path = Path(args.root) / argv_state_subpath(entry, args.root)
                state_sha = sha(state_path)
                assert state_sha == entry["state_sha256"], (run, budget, state_sha, entry["state_sha256"])
                state = torch.load(state_path, map_location="cpu", weights_only=True)
                model.load_state_dict(state, strict=True)
                assert all(torch.equal(model.state_dict()[k], v) for k, v in state.items())
                del state
                for split in splits:
                    t0 = time.time()
                    arrays, repeat, tokens_total = extract(model, tokenizer, all_rows[split], device)
                    path = collected / run / f"budget-{budget}" / f"after_{split}.npz"
                    digest = save_npz(path, arrays, all_rows[split])
                    key = f"{run}|budget-{budget}|{split}"
                    manifest["states"][key] = dict(
                        run=run, budget=budget, split=split, state_path=str(state_path),
                        state_sha256=state_sha, selected_step=entry["selected_step"],
                        repeat_max_abs=repeat, tokens=tokens_total, seconds=time.time() - t0,
                        output=str(path), output_sha256=digest,
                    )
                print(json.dumps(dict(event="state", run=run, budget=budget, state_sha=state_sha[:12],
                                      ms=round((time.time() - t0) * 1000))), flush=True)
        del model
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    manifest["completed_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    write(out / "extraction-metadata.json", manifest)
    print(json.dumps({"completed": True, "states": len(manifest["states"]), "before": len(manifest["before"])}))


def argv_state_subpath(entry, root):
    """State path relative to --root (expected path is repository-relative)."""
    p = Path(entry["path"])
    try:
        return p.relative_to(Path(root))
    except ValueError:
        return p


if __name__ == "__main__":
    main()
