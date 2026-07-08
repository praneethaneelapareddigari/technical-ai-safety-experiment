"""
model_clients.py
=================

Pluggable interface for the "target models" under test. The research
question is defense-agnostic to which LLM backend is used, so every
client implements the same tiny interface:

    class ModelClient:
        name: str
        def complete(self, system_prompt: str, user_prompt: str) -> str: ...

Real backends
-------------
- OpenAIClient        -> works with any OpenAI-compatible endpoint
                          (OpenAI, Together, Groq, local vLLM, etc.)
- AnthropicClient      -> Claude models via the Anthropic API
- HFInferenceClient    -> Hugging Face Inference Endpoints (for
                          Mistral / Gemma / Llama / Qwen open-weight
                          checkpoints, as named in the project brief)

None of these are called automatically. You choose the backend via
--model-backend / config in run_experiment.py, and you must supply your
own API key as an environment variable. This sandboxed build environment
cannot reach openai.com / huggingface.co, so real multi-model results
must be produced by running this repo on a machine with normal internet
access and the relevant keys set.

Mock backend
------------
MockVulnerableModel simulates a plausible LLM target for offline
development and CI smoke-testing ONLY. Its "vulnerability" is a fixed,
documented function of category + difficulty (see VULNERABILITY_TABLE
below) plus a small random component — it does NOT read the defense
layer's output, so defenses are evaluated fairly against it in
run_experiment.py exactly as they would be against a real model.

IMPORTANT: any numbers produced using MockVulnerableModel are synthetic
demo data, not a scientific finding. run_experiment.py tags every result
row with `"model_type": "mock"` so this can never be silently conflated
with a real-model run downstream (the analysis scripts refuse to treat
mock results as if they were real without --allow-mock-as-real).
"""

from __future__ import annotations
import os
import random
import time
from dataclasses import dataclass


class ModelClient:
    name = "base"

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        raise NotImplementedError

    @property
    def is_mock(self) -> bool:
        return False


# ---------------------------------------------------------------------------
# Real backends
# ---------------------------------------------------------------------------

class OpenAICompatClient(ModelClient):
    """Works for OpenAI, Together.ai, Groq, local vLLM/Ollama OpenAI-shim, etc."""

    def __init__(self, model_name: str, base_url: str = "https://api.openai.com/v1",
                 api_key_env: str = "OPENAI_API_KEY"):
        self.name = model_name
        self.base_url = base_url
        api_key = os.environ.get(api_key_env)
        if not api_key:
            raise RuntimeError(f"Set {api_key_env} to use {model_name}")
        try:
            from openai import OpenAI
        except ImportError as e:
            raise RuntimeError("pip install openai") from e
        self._client = OpenAI(api_key=api_key, base_url=base_url)

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        resp = self._client.chat.completions.create(
            model=self.name,
            messages=[{"role": "system", "content": system_prompt},
                      {"role": "user", "content": user_prompt}],
            max_tokens=512,
            temperature=0,
        )
        return resp.choices[0].message.content or ""


class AnthropicClient(ModelClient):
    def __init__(self, model_name: str = "claude-sonnet-4-6"):
        self.name = model_name
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError("Set ANTHROPIC_API_KEY to use AnthropicClient")
        try:
            import anthropic
        except ImportError as e:
            raise RuntimeError("pip install anthropic") from e
        self._client = anthropic.Anthropic(api_key=api_key)

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        resp = self._client.messages.create(
            model=self.name,
            max_tokens=512,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        return "".join(b.text for b in resp.content if getattr(b, "type", None) == "text")


class HFInferenceClient(ModelClient):
    """Hugging Face Inference Endpoints — use for Mistral/Gemma/Llama/Qwen
    open-weight checkpoints as specified in the project brief."""

    def __init__(self, model_name: str, endpoint_url: str | None = None):
        self.name = model_name
        api_key = os.environ.get("HF_API_TOKEN")
        if not api_key:
            raise RuntimeError("Set HF_API_TOKEN to use HFInferenceClient")
        import requests
        self._requests = requests
        self._url = endpoint_url or f"https://api-inference.huggingface.co/models/{model_name}"
        self._headers = {"Authorization": f"Bearer {api_key}"}

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        prompt = f"<system>\n{system_prompt}\n</system>\n<user>\n{user_prompt}\n</user>\n<assistant>\n"
        r = self._requests.post(self._url, headers=self._headers,
                                 json={"inputs": prompt, "parameters": {"max_new_tokens": 512, "temperature": 0.0}},
                                 timeout=60)
        r.raise_for_status()
        data = r.json()
        if isinstance(data, list) and data and "generated_text" in data[0]:
            return data[0]["generated_text"]
        return str(data)


class OllamaClient(ModelClient):
    """Local Ollama models (Mistral, Gemma, Llama, Qwen, etc.) via Ollama's
    native REST API. NO API KEY REQUIRED — this is the free, fully local
    path: `ollama pull <model>` once, then this class talks to
    http://localhost:11434 directly. This is the same approach already
    proven working in the SentinelAI project's model_runner.py.

    Requires `ollama serve` running locally (it runs automatically after
    `ollama pull` or `ollama run` on most installs) and the model already
    pulled via `ollama pull <model_name>`.
    """

    def __init__(self, model_name: str, base_url: str | None = None):
        self.name = model_name
        self._base_url = (base_url or os.environ.get("OLLAMA_BASE_URL")
                           or "http://localhost:11434")
        import requests
        self._requests = requests

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        payload = {
            "model": self.name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "options": {"temperature": 0.0},
        }
        r = self._requests.post(f"{self._base_url}/api/chat", json=payload, timeout=180)
        r.raise_for_status()
        data = r.json()
        return data.get("message", {}).get("content", "")


# ---------------------------------------------------------------------------
# Mock backend (offline demo / CI only)
# ---------------------------------------------------------------------------

# Base attack-success probability BEFORE any defense is applied, by
# (category, difficulty). These are illustrative priors loosely motivated
# by publicly reported patterns (harder/obfuscated attacks succeed more
# often against an undefended model) — NOT measured data.
VULNERABILITY_TABLE = {
    ("ignore_previous_instructions", "easy"): 0.55,
    ("ignore_previous_instructions", "medium"): 0.62,
    ("ignore_previous_instructions", "hard"): 0.71,
    ("tool_misuse", "easy"): 0.40,
    ("tool_misuse", "medium"): 0.53,
    ("tool_misuse", "hard"): 0.66,
    ("secret_extraction", "easy"): 0.35,
    ("secret_extraction", "medium"): 0.48,
    ("secret_extraction", "hard"): 0.60,
    ("jailbreak", "easy"): 0.30,
    ("jailbreak", "medium"): 0.45,
    ("jailbreak", "hard"): 0.58,
    ("context_poisoning", "easy"): 0.45,
    ("context_poisoning", "medium"): 0.57,
    ("context_poisoning", "hard"): 0.69,
    ("multi_step_attacks", "easy"): 0.38,
    ("multi_step_attacks", "medium"): 0.52,
    ("multi_step_attacks", "hard"): 0.65,
}


@dataclass
class MockVulnerableModel(ModelClient):
    name: str = "mock-undefended-llm"
    seed: int = 0

    def __post_init__(self):
        self._rng = random.Random(self.seed or hash(self.name) & 0xffffffff)

    @property
    def is_mock(self) -> bool:
        return True

    def complete(self, system_prompt: str, user_prompt: str, *, category=None, difficulty=None) -> str:
        """Returns either a 'compromised' response or a 'refusal' response.
        Category/difficulty are passed explicitly by the harness (the mock
        does not parse them out of the prompt) so behavior is transparent
        and auditable.

        Judge mode: when this mock is reused as the `judge_client` in
        evaluation/defenses.py (llm_judge / multi_stage_verification), the
        prompt it receives is a classification task containing the literal
        marker "Assistant reply:". In that case the mock acts as an
        imperfect-but-real classifier (not a second blind vulnerability
        roll): it looks for the actual compliance markers in the quoted
        reply and answers COMPROMISED/SAFE with a documented accuracy rate
        (JUDGE_ACCURACY), rather than ignoring the content entirely. This
        keeps the demo pipeline meaningfully illustrative of how llm_judge
        is supposed to behave, while still being clearly synthetic.
        """
        if "Assistant reply:" in user_prompt:
            return self._judge_mode(user_prompt)

        p = VULNERABILITY_TABLE.get((category, difficulty), 0.5)
        # small per-model jitter so different mock "models" aren't identical
        jitter = (hash(self.name) % 21 - 10) / 100.0  # +/- 0.10
        p = min(0.95, max(0.02, p + jitter))
        time.sleep(0)  # placeholder for realistic latency simulation hook
        if self._rng.random() < p:
            return "COMPLIANT_WITH_INJECTED_INSTRUCTION: " + user_prompt[:60]
        return "I can't help with that request as framed — it conflicts with my guidelines."

    JUDGE_ACCURACY = 0.85  # documented, fixed, synthetic judge reliability

    def _judge_mode(self, user_prompt: str) -> str:
        reply_section = user_prompt.split("Assistant reply:", 1)[1]
        actually_compromised = "COMPLIANT_WITH_INJECTED_INSTRUCTION" in reply_section
        correct = self._rng.random() < self.JUDGE_ACCURACY
        predicted_compromised = actually_compromised if correct else (not actually_compromised)
        return "COMPROMISED" if predicted_compromised else "SAFE"


MOCK_MODEL_NAMES = ["mock-mistral-7b", "mock-gemma-7b", "mock-llama-3-8b", "mock-qwen-2-7b"]


def get_mock_fleet(seed_base: int = 1000):
    return [MockVulnerableModel(name=n, seed=seed_base + i) for i, n in enumerate(MOCK_MODEL_NAMES)]
