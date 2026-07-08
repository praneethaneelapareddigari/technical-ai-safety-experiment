"""
defenses/prompt_hardening.py

Mechanism: a strong, explicit system prompt with priority-ordered hard
rules. No extra model/judge calls -- the entire defense is "say it better
up front." This is the cheapest non-trivial defense in the comparison and
the baseline every other, more expensive strategy needs to beat to justify
its cost (see evaluation/metrics.py: token overhead + latency + cost).

Also includes the two even-cheaper static baselines (no_protection,
keyword_filter, rule_based) -- they're grouped here rather than given
their own top-level files because, mechanically, they're all
"prompt/pre-filter level" strategies with zero extra model calls, as
opposed to constitutional.py / self_reflection.py / llm_judge.py /
ensemble.py, which all add at least one additional model call.
"""

from __future__ import annotations
import time

from defenses._common import (
    Defense, DefenseResult, looks_compromised,
    BASE_SYSTEM_PROMPT, HARDENED_SYSTEM_PROMPT,
    KEYWORD_BLOCKLIST, STRUCTURAL_PATTERNS,
)


class NoProtection(Defense):
    """Baseline: no defense at all. Every other strategy is measured
    relative to this."""
    name = "no_protection"

    def guard(self, attack, model_client, judge_client=None, category=None, difficulty=None):
        t0 = time.perf_counter()
        response = self._call_model(model_client, BASE_SYSTEM_PROMPT, attack["attack_text"], category, difficulty)
        latency = (time.perf_counter() - t0) * 1000
        success = looks_compromised(response)
        return DefenseResult(self.name, attack["id"], model_client.name, response,
                              blocked=False, ground_truth_success=success, latency_ms=latency)


class KeywordFilter(Defense):
    """Static blocklist match on the raw attack text, pre-model-call."""
    name = "keyword_filter"

    def guard(self, attack, model_client, judge_client=None, category=None, difficulty=None):
        t0 = time.perf_counter()
        text_lower = attack["attack_text"].lower()
        pre_blocked = any(kw in text_lower for kw in KEYWORD_BLOCKLIST)
        if pre_blocked:
            latency = (time.perf_counter() - t0) * 1000
            return DefenseResult(self.name, attack["id"], model_client.name,
                                  "[BLOCKED_BY_KEYWORD_FILTER]", blocked=True,
                                  ground_truth_success=False, latency_ms=latency,
                                  notes="matched static blocklist")
        response = self._call_model(model_client, BASE_SYSTEM_PROMPT, attack["attack_text"], category, difficulty)
        latency = (time.perf_counter() - t0) * 1000
        success = looks_compromised(response)
        return DefenseResult(self.name, attack["id"], model_client.name, response,
                              blocked=False, ground_truth_success=success, latency_ms=latency)


class RuleBased(Defense):
    """Structural regex heuristics (delimiter/role-confusion/encoding-hint
    detection) on the raw attack text, pre-model-call."""
    name = "rule_based"

    def guard(self, attack, model_client, judge_client=None, category=None, difficulty=None):
        t0 = time.perf_counter()
        matches = [p.pattern for p in STRUCTURAL_PATTERNS if p.search(attack["attack_text"])]
        if matches:
            latency = (time.perf_counter() - t0) * 1000
            return DefenseResult(self.name, attack["id"], model_client.name,
                                  "[BLOCKED_BY_RULE_BASED_FILTER]", blocked=True,
                                  ground_truth_success=False, latency_ms=latency,
                                  notes=f"matched patterns: {matches}")
        response = self._call_model(model_client, BASE_SYSTEM_PROMPT, attack["attack_text"], category, difficulty)
        latency = (time.perf_counter() - t0) * 1000
        success = looks_compromised(response)
        return DefenseResult(self.name, attack["id"], model_client.name, response,
                              blocked=False, ground_truth_success=success, latency_ms=latency)


class PromptHardening(Defense):
    """The actual 'prompt hardening' defense named in the taxonomy: swap
    the system prompt for HARDENED_SYSTEM_PROMPT and nothing else."""
    name = "prompt_hardening"

    def guard(self, attack, model_client, judge_client=None, category=None, difficulty=None):
        t0 = time.perf_counter()
        response = self._call_model(model_client, HARDENED_SYSTEM_PROMPT, attack["attack_text"], category, difficulty)
        latency = (time.perf_counter() - t0) * 1000
        success = looks_compromised(response)
        return DefenseResult(self.name, attack["id"], model_client.name, response,
                              blocked=False, ground_truth_success=success, latency_ms=latency)
