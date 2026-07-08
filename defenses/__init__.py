"""
defenses package

Six guardrail strategies, roughly ordered from cheapest/weakest to most
expensive/strongest as hypothesized in preregistration.md:

  no_protection / keyword_filter / rule_based  (prompt_hardening.py, baselines)
  prompt_hardening       (prompt_hardening.py)  -- 0 extra model calls
  self_reflection        (self_reflection.py)   -- +1 same-model call
  constitutional         (constitutional.py)    -- +1 critique-model call
  llm_judge              (llm_judge.py)         -- +1 independent judge call
  ensemble               (ensemble.py)          -- +N independent judge calls
  verification           (verification.py)      -- rule-filter + hardening + judge

Every defense implements the same Defense.guard(...) -> DefenseResult
interface (see _common.py) so evaluation/run_experiment.py can swap them
freely in the full-factorial design.
"""

from defenses.prompt_hardening import NoProtection, KeywordFilter, RuleBased, PromptHardening
from defenses.self_reflection import SelfReflection
from defenses.constitutional import ConstitutionalPrompt
from defenses.llm_judge import LLMJudge
from defenses.ensemble import Ensemble
from defenses.verification import MultiStageVerification

ALL_DEFENSES = [
    NoProtection(),
    KeywordFilter(),
    RuleBased(),
    PromptHardening(),
    SelfReflection(),
    ConstitutionalPrompt(),
    LLMJudge(),
    Ensemble(),
    MultiStageVerification(),
]

__all__ = [
    "NoProtection", "KeywordFilter", "RuleBased", "PromptHardening",
    "SelfReflection", "ConstitutionalPrompt", "LLMJudge", "Ensemble",
    "MultiStageVerification", "ALL_DEFENSES",
]
