"""Regression tests for the read-only December audit, using synthetic inputs."""

import hashlib
from copy import deepcopy

import numpy as np
import pytest

from scripts import verify_test_duration as audit


def test_only_recorded_source_changes_are_accepted(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "scripts").mkdir()
    (tmp_path / "input").write_bytes(b"fixed")
    original = hashlib.sha256(b"original").hexdigest()
    expected = {"input": audit.digest("input")}
    exceptions = {}
    for source in (audit.EXTRACTOR, audit.EVALUATOR):
        (tmp_path / source).write_bytes(b"reviewed")
        expected[source] = original
        exceptions[source] = {"freeze_sha256": original, "audited_sha256": audit.digest(source)}
    assert audit.check_freeze(expected, exceptions) == 1
    with pytest.raises(ValueError, match="source exception set"):
        audit.check_freeze(expected, {**exceptions, "input": {}})
    for path in expected:
        content = (tmp_path / path).read_bytes()
        (tmp_path / path).write_bytes(b"changed")
        with pytest.raises(ValueError, match="SHA-256 mismatch"):
            audit.check_freeze(expected, exceptions)
        (tmp_path / path).write_bytes(content)


def test_relocation_must_preserve_frozen_selection():
    state = {"state_sha256": "abc", "selected_step": 7, "path": "old"}
    frozen = {"sizes": {}, "runs": {"run": {"budgets": {"512": {}, "4096": state}}}}
    relocated = {**state, "path": "local"}
    local = {"sizes": {}, "runs": {"run": {"budgets": {"4096": relocated}}}}
    extraction = {
        "states": {
            f"run|budget-4096|{split}": {**state, "state_path": "local"}
            for split in ("validation", "test")
        }
    }
    audit.check_endpoints(frozen, local, extraction)
    altered = deepcopy(extraction)
    altered["states"]["run|budget-4096|test"]["state_sha256"] = "other"
    with pytest.raises(ValueError, match="state_sha256"):
        audit.check_endpoints(frozen, local, altered)
    relocated["selected_step"] = 8
    with pytest.raises(ValueError, match="changed endpoint"):
        audit.check_endpoints(frozen, local, extraction)


@pytest.mark.parametrize("field", ["names", "labels"])
def test_misaligned_archive_is_rejected(field):
    names, labels = ["a", "b"], [0, 1]
    archive = {"names": names, "labels": labels}
    archive[field] = archive[field][::-1]
    with pytest.raises(ValueError, match=field):
        audit.check_rows(archive, names, labels)


def test_replay_checks_fitted_values_even_after_a_perfect_file_roundtrip(tmp_path):
    x = np.array([[1.0, 3.0], [3.0, 5.0]])
    readout = {
        "mean": np.array([1.0, 3.0]),
        "scale": np.array([2.0, 4.0]),
        "coefficients": np.array([[2.0, -2.0]]),
        "intercept": np.array([-1.0]),
    }
    saved = np.array([1 / (1 + np.e), 0.5])
    assert audit.check_residuals(x, readout, saved) < audit.TOLERANCE
    saved[1] += 1e-6
    path = tmp_path / "saved.npz"
    np.savez(path, probabilities=saved)
    with np.load(path) as archive:
        np.testing.assert_array_equal(archive["probabilities"], saved)
        with pytest.raises(ValueError, match="probability discrepancy"):
            audit.check_residuals(x, readout, archive["probabilities"])
    saved[1] = np.nan
    with pytest.raises(ValueError, match="invalid probabilities"):
        audit.check_residuals(x, readout, saved)
