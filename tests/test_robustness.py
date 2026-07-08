import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd
from evaluation.robustness import (
    robustness_by_difficulty, robustness_score, weakest_condition,
)


def _toy_df():
    # defense_A: consistent 20% ASR across all three difficulties (robust)
    # defense_B: 5% easy, 15% medium, 60% hard (falls apart on hard attacks)
    rows = []
    for difficulty, rate_a, rate_b in [("easy", 0.2, 0.05), ("medium", 0.2, 0.15), ("hard", 0.2, 0.6)]:
        for i in range(50):
            succeeded_a = i < rate_a * 50
            succeeded_b = i < rate_b * 50
            rows.append({"model_name": "m1", "defense_name": "defense_A", "difficulty": difficulty,
                         "attack_succeeded": succeeded_a, "ground_truth_success": succeeded_a,
                         "blocked": not succeeded_a, "latency_ms": 10.0, "judge_calls": 0, "est_tokens": 20})
            rows.append({"model_name": "m1", "defense_name": "defense_B", "difficulty": difficulty,
                         "attack_succeeded": succeeded_b, "ground_truth_success": succeeded_b,
                         "blocked": not succeeded_b, "latency_ms": 10.0, "judge_calls": 0, "est_tokens": 20})
    return pd.DataFrame(rows)


def test_robustness_by_difficulty_shape():
    df = _toy_df()
    breakdown = robustness_by_difficulty(df)
    assert set(breakdown["difficulty"]) == {"easy", "medium", "hard"}
    assert set(breakdown["defense_name"]) == {"defense_A", "defense_B"}


def test_consistent_defense_scores_higher_than_inconsistent_one():
    df = _toy_df()
    breakdown = robustness_by_difficulty(df)
    scores = robustness_score(breakdown)
    score_a = scores[scores["defense_name"] == "defense_A"]["robustness_score"].iloc[0]
    score_b = scores[scores["defense_name"] == "defense_B"]["robustness_score"].iloc[0]
    assert score_a > score_b, "flat-ASR defense_A should be MORE robust than defense_B, which spikes on hard"


def test_weakest_condition_identifies_hard_for_defense_b():
    df = _toy_df()
    breakdown = robustness_by_difficulty(df)
    weakest = weakest_condition(breakdown)
    row_b = weakest[weakest["defense_name"] == "defense_B"].iloc[0]
    assert row_b["weakest_difficulty"] == "hard"
