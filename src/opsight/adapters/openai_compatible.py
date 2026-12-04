"""OpenAI-compatible vision adapter.

Works with OpenAI, Azure OpenAI-compatible gateways, OpenRouter, vLLM, Ollama and any other
endpoint that implements ``POST /chat/completions`` with image content parts.  The base URL
is configurable, so no provider is hardcoded.
"""

from __future__ import annotations

import base64
import json
import time
from pathlib import Path

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..schemas import ModelMetadata, Prediction, PredictionStatus, Task
from .base import AdapterConfig, Timer, VisionModelAdapter, normalize_answer
from .capabilities import OPENAI_COMPATIBLE, ModelCapabilities

SYSTEM_PROMPT = (
    "You are evaluating a synthetic industrial monitoring dashboard.\n\n"
    "Answer the visual question using only the supplied image.\n\n"
    "Choose exactly one of the provided options.\n\n"
    "Return JSON with exactly these keys:\n"
    '{"answer": "<one of the options, verbatim>", '
    '"reasoning_summary": "<one sentence citing what you saw>", '
    '"confidence": <number between 0 and 1>}\n\n'
    "Rules:\n"
    "- The answer must be one of the options, copied exactly.\n"
    "- Base the answer only on what is visible in the image.\n"
    "- Do not infer information that is not visible.\n"
    "- If the image does not show enough to decide, set answer to \"ABSTAIN\"."
)

# The response schema the model must satisfy. Enforced by the provider where supported and
# validated locally regardless, so a provider that ignores it cannot slip a malformed answer
# through as a correct one.
RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {"type": "string"},
        "reasoning_summary": {"type": "string"},
        "confidence": {"type": "number"},
    },
    "required": ["answer", "reasoning_summary", "confidence"],
    "additionalProperties": False,
}

ABSTAIN = "ABSTAIN"


class StructuredDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    answer: str
    reasoning_summary: str | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)


def build_user_prompt(task: Task) -> str:
    options = "\n".join(f"{letter}. {option}" for letter, option in zip("ABCD", task.options))
    return f"Question: {task.question}\n\nOptions:\n{options}\n\nReturn only the JSON object."


def _encode_image(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode("ascii")


def extract_json(text: str) -> dict | None:
    """Pull the first JSON object out of a model response."""
    if not text:
        return None
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = stripped.split("```")[1] if "```" in stripped[3:] else stripped[3:]
        if stripped.startswith("json"):
            stripped = stripped[4:]
    try:
        value = json.loads(stripped)
        return value if isinstance(value, dict) else None
    except json.JSONDecodeError:
        pass
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        value = json.loads(stripped[start : end + 1])
        return value if isinstance(value, dict) else None
    except json.JSONDecodeError:
        return None


class OpenAICompatibleAdapter(VisionModelAdapter):
    def __init__(self, config: AdapterConfig) -> None:
        super().__init__(config)
        self._client: httpx.Client | None = None
        self._last_request_at = 0.0

    @property
    def available(self) -> bool:
        return bool(self.config.api_key and self.config.model_id)

    def initialize(self) -> None:
        if self._client is not None:
            return
        base_url = (self.config.base_url or "https://api.openai.com/v1").rstrip("/")
        self._client = httpx.Client(
            base_url=base_url,
            timeout=self.config.timeout,
            headers={
                "Authorization": f"Bearer {self.config.api_key}",
                "Content-Type": "application/json",
            },
        )
        self._initialized = True

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
        self._client = None
        self._initialized = False

    def get_metadata(self) -> ModelMetadata:
        capabilities = self.get_capabilities()
        return ModelMetadata(
            name=self.config.name,
            provider="openai_compatible",
            model_id=self.config.model_id,
            supports_question_conditioning=True,
            notes=f"Chat-completions vision endpoint at {self.config.base_url or 'https://api.openai.com/v1'}",
            capabilities=capabilities.as_dict(),
        )

    def get_capabilities(self) -> ModelCapabilities:
        return OPENAI_COMPATIBLE

    def _throttle(self) -> None:
        if self.config.requests_per_minute <= 0:
            return
        minimum_interval = 60.0 / self.config.requests_per_minute
        elapsed = time.perf_counter() - self._last_request_at
        if elapsed < minimum_interval:
            time.sleep(minimum_interval - elapsed)
        self._last_request_at = time.perf_counter()

    def predict(self, image_path: Path, task: Task) -> Prediction:
        if not self.available:
            return self._unsupported(
                task,
                "OPENAI_API_KEY and OPENAI_MODEL must both be set to evaluate this provider",
            )
        self.initialize()
        assert self._client is not None

        payload = {
            "model": self.config.model_id,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": build_user_prompt(task)},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{_encode_image(image_path)}"},
                        },
                    ],
                },
            ],
            "temperature": 0,
            "max_tokens": 200,
            "response_format": {"type": "json_schema", "json_schema": {
                "name": "dashboard_answer", "strict": True, "schema": RESPONSE_SCHEMA,
            }},
        }

        last_error = ""
        for attempt in range(self.config.max_retries + 1):
            self._throttle()
            with Timer() as timer:
                try:
                    response = self._client.post("/chat/completions", json=payload)
                except httpx.TimeoutException as exc:
                    last_error = f"timeout: {exc}"
                    if attempt == self.config.max_retries:
                        return self._timeout(task, last_error, timer.elapsed_ms)
                    continue
                except httpx.HTTPError as exc:
                    last_error = f"transport error: {exc}"
                    if attempt == self.config.max_retries:
                        return self._provider_error(task, last_error, timer.elapsed_ms)
                    continue

            if response.status_code == 429 or response.status_code >= 500:
                last_error = f"HTTP {response.status_code}: {response.text[:300]}"
                if attempt == self.config.max_retries:
                    return self._provider_error(task, last_error, timer.elapsed_ms)
                time.sleep(min(2.0 ** attempt, 8.0))
                continue

            if response.status_code >= 400:
                return self._provider_error(
                    task, f"HTTP {response.status_code}: {response.text[:300]}", timer.elapsed_ms
                )

            try:
                body = response.json()
                if isinstance(body, dict) and body.get("error"):
                    return self._provider_error(task, f"provider error: {json.dumps(body['error'])[:300]}", timer.elapsed_ms)
                if body["choices"][0]["message"].get("refusal"):
                    return self._abstained(task, json.dumps(body), "provider refusal", timer.elapsed_ms)
                content = body["choices"][0]["message"]["content"]
                if not isinstance(content, str):
                    raise ValueError("message content is not text")
                # A provider can answer 200 with an empty message when it aborts generation
                # (Ollama reports "token repeat limit reached" this way, with zero usage).
                # That is an infrastructure failure, not a parse failure: recording it as
                # unparseable would blame the model's formatting for a provider abort.
                usage = body.get("usage") or {}
                if not content.strip() and not (usage.get("completion_tokens") or 0):
                    return self._provider_error(
                        task,
                        "provider returned an empty completion (generation aborted)",
                        timer.elapsed_ms,
                    )
            except (KeyError, IndexError, ValueError, TypeError) as exc:
                return self._unparseable(
                    task, response.text[:2000], f"unexpected response shape: {exc}", timer.elapsed_ms
                )

            usage = body.get("usage") or {}
            parsed = extract_json(content)
            if parsed is None:
                return self._unparseable(task, content, "response is not valid JSON", timer.elapsed_ms)
            try:
                StructuredDecision.model_validate(parsed)
            except ValidationError as exc:
                return self._unparseable(task, content, f"invalid decision: {exc}", timer.elapsed_ms)

            # An explicit refusal is a decision, not a parse failure.
            raw_answer = str(parsed.get("answer", "")).strip()
            if raw_answer.upper() == ABSTAIN:
                return self._abstained(
                    task,
                    content,
                    "model declined to answer",
                    timer.elapsed_ms,
                )

            answer = normalize_answer(raw_answer, task.options)
            if answer is None:
                return self._unparseable(
                    task, content, f"answer {parsed.get('answer')!r} is not one of the options", timer.elapsed_ms
                )

            confidence = parsed.get("confidence")
            return self._answer(
                task,
                answer,
                content,
                timer.elapsed_ms,
                confidence=float(confidence) if isinstance(confidence, (int, float)) else None,
                cost_usd=self._estimate_cost(usage),
                metadata={
                    "usage": usage,
                    "attempts": attempt + 1,
                    "reasoning_summary": parsed.get("reasoning_summary"),
                    "question_conditioned": True,
                },
            )

        return self._provider_error(task, last_error or "request failed")

    def _estimate_cost(self, usage: dict) -> float | None:
        """Cost is only reported when the operator supplies pricing in the model config."""
        extra = self.config.extra or {}
        input_price = extra.get("pricing_per_million_input")
        output_price = extra.get("pricing_per_million_output")
        if input_price is None or output_price is None:
            return None
        prompt_tokens = usage.get("prompt_tokens") or 0
        completion_tokens = usage.get("completion_tokens") or 0
        return (
            prompt_tokens / 1_000_000 * float(input_price)
            + completion_tokens / 1_000_000 * float(output_price)
        )
