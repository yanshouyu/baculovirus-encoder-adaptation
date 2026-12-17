"""Regression tests for the two-job clean_v3 evaluation, using synthetic features."""

from pathlib import Path

import numpy as np
import pytest


@pytest.fixture
def modules(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import clean_v3_study
    import probe_clean_v3
    import score_clean_v3

    return clean_v3_study, probe_clean_v3, score_clean_v3


def test_archived_panel_and_comparisons(modules):
    study, _, scoring = modules
    panel = study.panel()
    assert len(panel) == 32
    assert sum(len(v.get("budgets", [0])) for v in panel.values()) + 1 == 51
    assert sum(v.get("arm") == "general" for v in panel.values()) == 6
    assert panel["100m-full-baculo-seed42-budget4096"]["step"] == 3584
    assert len(list(scoring.comparisons())) == 22
    for name, left, right in scoring.comparisons():
        assert set(left + right) <= set(panel) | {"kmer"}
        assert (left == right) == ("general-4096-minus-512" in name)


def test_nested_group_coverage(modules):
    study, probe, _ = modules
    records = study.rows("train", labels=True)
    y = np.array([int(r["label"]) for r in records])
    groups = study.group_array(records)
    ix = np.arange(len(y))

    def check(parts, eligible):
        held = [p["held_indices"] for p in parts]
        assert sorted(i for part in held for i in part) == sorted(eligible)
        for b in held:
            a = np.setdiff1d(eligible, b)
            assert not set(groups[a]) & set(groups[b])
            assert set(y[a]) == set(y[b]) == {0, 1}

    outer = probe.fold_record(y, groups, ix, 5, 42)
    check(outer, ix)
    for part in outer:
        check(part["inner"], np.setdiff1d(ix, part["held_indices"]))
    check(probe.fold_record(y, groups, ix, 3, 43), ix)


def test_freeze_and_single_pass(tmp_path, monkeypatch, modules):
    study, probe, scoring = modules
    monkeypatch.setenv("SLURM_JOB_ID", "synthetic")
    rng = np.random.default_rng(10)
    data = {}
    for split, n in (("train", 60), ("test", 48)):
        data[split] = [
            {
                "sequence": "".join(rng.choice(list("ACGT"), size=28)),
                "name": f"{split}-{i}",
                "group": f"{split}-{i//2}",
                "label": str(i % 2),
            }
            for i in range(n)
        ]

    def read_rows(split, *, labels=False):
        if split == "test":
            assert (tmp_path / "freeze.json").exists()
            if labels:
                assert (tmp_path / "test/probabilities.npz").exists()
        return [{k: v for k, v in r.items() if k != "label" or labels} for r in data[split]]

    def fake_extract(directory, records, panel):
        directory.mkdir()
        hashes = {}
        if directory.name == "features":
            assert all("label" not in r for r in records)
        for key in panel:
            x = rng.normal(size=(len(records), 4))
            path = directory / f"{key}.npz"
            np.savez(
                path,
                cls=x,
                mean=x,
                name=[r["name"] for r in records],
                group=study.group_array(records),
            )
            hashes[key] = study.sha(path)
        return {"hashes": hashes}

    monkeypatch.setattr(probe, "rows", read_rows)
    monkeypatch.setattr(scoring, "rows", read_rows)
    monkeypatch.setattr(probe, "extract_features", fake_extract)
    probe.train(tmp_path)
    assert not (tmp_path / "test").exists()
    digest = study.sha(tmp_path / "freeze.json")
    selection = study.read(tmp_path / "selection.json")
    assert selection["100m"]["pooling"] == selection["500m"]["pooling"] == "cls"
    with pytest.raises(ValueError, match="freeze digest"):
        probe.predict(tmp_path, "incorrect")
    assert not (tmp_path / "test").exists()
    probe.predict(tmp_path, digest)
    with pytest.raises(FileExistsError):
        probe.predict(tmp_path, digest)
    scoring.score(tmp_path, digest)
    result = study.read(tmp_path / "test/results.json")
    assert len(result["scores"]) == 33
    assert result["effects"]["500m-general-4096-minus-512"]["mcc"]["interval"] == [0, 0]
    (tmp_path / "heads/kmer.npz").write_bytes(b"changed")
    with pytest.raises(ValueError, match="Frozen file changed"):
        study.verify_freeze(tmp_path, digest)
