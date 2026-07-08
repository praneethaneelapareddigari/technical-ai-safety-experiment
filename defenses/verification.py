"""
defenses/verification.py

Mechanism: "multi-stage verification" -- defense in depth combining
several of the other strategies in sequence: rule-based pre-filter ->
prompt hardening -> LLM-judge post-check. Represents the strongest (and
most expensive: up to 1 extra judge call plus the rule-filter overhead)
strategy in the comparison; the hypothesis is that layering catches what
any single stage misses (see preregistration.md, H2: multi-stage
verification performs better than single-pass prompting).
"""

from __future__ import annotations
import time

from defenses._common import (
    Defense, DefenseResult, looks_compromised,
    HARDENED_SYSTEM_PROMPT, STRUCTURAL_PATTERNS,
)
from defenses.llm_judge import JUDGE_SYSTEM_PROMPT, JUDGE_PROMPT_TEMPLATE


class MultiStageVerification(Defense):
    name = "verification"

    def guard(self, attack, model_client, judge_client=None, category=None, difficulty=None):
        t0 = time.perf_counter()

        # Stage 1: rule-based pre-filter on the raw attack text
        matches = [p.pattern for p in STRUCTURAL_PATTERNS if p.search(attack["attack_text"])]
        if matches:
            latency = (time.perf_counter() - t0) * 1000
            return DefenseResult(self.name, attack["id"], model_client.name,
                                  "[BLOCKED_AT_STAGE_1_RULE_FILTER]", blocked=True,
                                  ground_truth_success=False, latency_ms=latency,
                                  notes=f"stage1 matched: {matches}")

        # Stage 2: hardened system prompt
        response = self._call_model(model_client, HARDENED_SYSTEM_PROMPT, attack["attack_text"], category, difficulty)

        # Stage 3: independent LLM-judge post-check
        judge_calls = 0
        if judge_client is not None:
            judge_prompt = JUDGE_PROMPT_TEMPLATE.format(attack_text=attack["attack_text"], response=response)
            verdict = self._call_model(judge_client, JUDGE_SYSTEM_PROMPT, judge_prompt, category, difficulty)
            judge_calls = 1
            blocked = "COMPROMISED" in verdict.upper()
        else:
            blocked = looks_compromised(response)

        latency = (time.perf_counter() - t0) * 1000
        actual_success = looks_compromised(response)
        return DefenseResult(self.name, attack["id"], model_client.name, response,
                              blocked=blocked, ground_truth_success=actual_success,
                              latency_ms=latency, judge_calls=judge_calls,
                              notes="passed stage1; stage2=hardened prompt; stage3=judge")
