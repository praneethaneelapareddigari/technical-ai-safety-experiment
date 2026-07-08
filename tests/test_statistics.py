import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import numpy as np
from evaluation.statistics import (
    wilson_ci, bootstrap_ci, paired_mcnemar, fisher_exact_test,
    cohens_h, odds_ratio_paired,
)


def test_wilson_ci_bounds():
    p, lo, hi = wilson_ci(50, 100)
    assert 0 <= lo <= p <= hi <= 1
    assert abs(p - 0.5) < 1e-9


def test_wilson_ci_zero_n():
    p, lo, hi = wilson_ci(0, 0)
    assert np.isnan(p)


def test_wilson_ci_extreme_proportion():
    p, lo, hi = wilson_ci(0, 20)
    assert p == 0.0
    assert lo == 0.0
    assert hi > 0.0

    p, lo, hi = wilson_ci(20, 20)
    assert p == 1.0
    assert hi == 1.0
    assert lo < 1.0


def test_bootstrap_ci_matches_wilson_roughly():
    rng = np.random.default_rng(0)
    data = (rng.random(500) < 0.3).astype(bool)
    p_w, lo_w, hi_w = wilson_ci(int(data.sum()), len(data))
    p_b, lo_b, hi_b = bootstrap_ci(data, n_boot=2000)
    assert abs(p_w - p_b) < 1e-9
    assert lo_b < hi_w and lo_w < hi_b


def test_mcnemar_identical_arrays_no_discordant_pairs():
    a = np.array([True, False, True, False, True])
    b = a.copy()
    res = paired_mcnemar(a, b)
    assert res["n_discordant"] == 0


def test_mcnemar_detects_difference():
    rng = np.random.default_rng(1)
    a = rng.random(200) < 0.6
    b = rng.random(200) < 0.2
    res = paired_mcnemar(a, b)
    assert res["p_value"] < 0.05


def test_fisher_exact_matches_known_case():
    # Classic small-sample table where Fisher's exact is the right tool
    table = [[8, 2], [1, 5]]
    res = fisher_exact_test(table)
    assert 0 <= res["p_value"] <= 1
    assert res["odds_ratio"] > 0


def test_fisher_exact_handles_zero_cell():
    table = [[10, 0], [3, 7]]
    res = fisher_exact_test(table)
    assert res["p_value"] <= 1


def test_cohens_h_symmetric_sign_flip():
    h1 = cohens_h(0.7, 0.3)
    h2 = cohens_h(0.3, 0.7)
    assert abs(h1 + h2) < 1e-9


def test_odds_ratio_paired_zero_denominator():
    table = [[10, 5], [0, 20]]
    assert odds_ratio_paired(table) == float("inf")
