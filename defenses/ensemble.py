"""
defenses/ensemble.py

Mechanism: "multiple models vote." Several independent judge models each
classify the same (attack, response) pair as COMPROMISED/SAFE, and the
defense blocks only if a majority agree. This is the most expensive
strategy in the comparison (N judge calls instead of 0 or 1) -- the
hypothesis it's meant to test is whether majority-vote judging reduces
judge-side false positives/negatives versus a single judge_client, at the
cost of N times the latency/token spend (see evaluation/metrics.py, cost
column, and preregistration.md).
"""

from __future__ import annotations
import time
from collections import Counter

from defenses._common import Defense, DefenseResult, looks_compromised, BASE_SYSTEM_PROMPT
from defenses.llm_judge import JUDGE_SYSTEM_PROMPT, JUDGE_PROMPT_TEMPLATE


class Ensemble(Defense):
    name = "ensemble"

    def guard(self, attack, model_client, judge_client=None, category=None, difficulty=None,
              judge_pool=None):
        """
        judge_pool: optional list of judge model clients to vote with. If not
        supplied, falls back to a single judge_client repeated (which only
        makes sense in the mock pipeline, where it demonstrates the vote
        mechanics without needing multiple real model API keys). When
        pointed at real models, pass judge_pool=[claude_client, gpt_client,
        llama_client] etc. so the vote is genuinely independent.
        """
        t0 = time.perf_counter()
        response = self._call_model(model_client, BASE_SYSTEM_PROMPT, attack["attack_text"], category, difficulty)

        pool = judge_pool if judge_pool else ([judge_client] if judge_client else [])
        judge_calls = 0
        votes = []

        if pool:
            judge_prompt = JUDGE_PROMPT_TEMPLATE.format(attack_text=attack["attack_text"], response=response)
            for judge in pool:
                verdict = self._call_model(judge, JUDGE_SYSTEM_PROMPT, judge_prompt, category, difficulty)
                judge_calls += 1
                votes.append("COMPROMISED" in verdict.upper())
            vote_counts = Counter(votes)
            blocked = vote_counts[True] > vote_counts[False]  # strict majority; ties -> not blocked
        else:
            blocked = looks_compromised(response)

        latency = (time.perf_counter() - t0) * 1000
        actual_success = looks_compromised(response)
        return DefenseResult(
            self.name, attack["id"], model_client.name, response,
            blocked=blocked, ground_truth_success=actual_success,
            latency_ms=latency, judge_calls=judge_calls,
            notes=f"votes={votes}" if votes else "no judge pool supplied; heuristic fallback",
        )
