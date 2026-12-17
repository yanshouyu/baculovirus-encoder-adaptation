"""Exercise independent replay against tied scores and unequal-sized group resamples."""

from pathlib import Path

import numpy as np
import pytest


def test_independent_score_and_contrast_replay(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    from clean_v3_study import panel
    from score_clean_v3 import summarize
    from verify_clean_v3 import check_effects, independent_scores, resample_rows

    rng = np.random.default_rng(75)
    y = np.tile([0, 1, 1, 0, 1], 16)
    groups = np.repeat([f"g{j}" for j in range(32)], [2, 3] * 16)
    p = {k: rng.integers(1, 10, len(y)) / 10 for k in [*panel(), "kmer"]}
    result = summarize(y, groups, p)
    w = resample_rows(groups)
    samples = {k: independent_scores(y, v, w, result["scores"][k]) for k, v in p.items()}
    check_effects(samples, result["effects"])
    result["effects"]["100m-budget512-baculo-minus-general"]["mcc"]["interval"][1] += 0.01
    with pytest.raises(AssertionError):
        check_effects(samples, result["effects"])


def test_scalar_probability_replay(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    from analyze_validation_readouts import fit
    from verify_clean_v3 import replay

    rng = np.random.default_rng(6)
    x = rng.normal(size=(120, 14))
    pipeline = fit(x[:90], np.tile([0, 1], 45), 0.1)
    scaler, head = pipeline[0], pipeline[1]
    model = {
        "mean": scaler.mean_,
        "scale": scaler.scale_,
        "coef": head.coef_[0],
        "intercept": head.intercept_[0],
    }
    np.testing.assert_allclose(
        replay(x[90:], model), pipeline.predict_proba(x[90:])[:, 1], atol=1e-12, rtol=0
    )
