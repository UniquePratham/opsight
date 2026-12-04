"""Google Gemini vision adapter.

Uses the REST ``generateContent`` endpoint directly so the project needs no extra SDK
dependency.  The model name is configurable through ``GEMINI_MODEL``.
"""

from __future__ import annotations

import base64
import time
from pathlib import Path

import httpx
from pydantic import ValidationError

from ..schemas import ModelMetadata, Prediction, Task
from .base import AdapterConfig, Timer, VisionModelAdapter, normalize_answer
from .capabilities import GEMINI, ModelCapabilities
from .openai_compatible import ABSTAIN, RESPONSE_SCHEMA, SYSTEM_PROMPT, StructuredDecision, build_user_prompt, extract_json

API_ROOT = "https://generativelanguage.googleapis.com/v1beta"


class GeminiAdapter(VisionModelAdapter):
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
        self._client = httpx.Client(timeout=self.config.timeout)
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
            provider="gemini",
            model_id=self.config.model_id,
            supports_question_conditioning=True,
            notes="Google Generative Language API generateContent endpoint",
            capabilities=capabilities.as_dict(),
        )

    def get_capabilities(self) -> ModelCapabilities:
        return GEMINI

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
                task, "GEMINI_API_KEY and GEMINI_MODEL must both be set to evaluate this provider"
            )
        self.initialize()
        assert self._client is not None

        payload = {
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {"text": build_user_prompt(task)},
                        {
                            "inline_data": {
                                "mime_type": "image/png",
                                "data": base64.b64encode(image_path.read_bytes()).decode("ascii"),
                            }
                        },
                    ],
                }
            ],
            "generationConfig": {"temperature": 0, "maxOutputTokens": 200,
                                 "responseMimeType": "application/json", "responseJsonSchema": RESPONSE_SCHEMA},
        }
        url = f"{API_ROOT}/models/{self.config.model_id}:generateContent"

        last_error = ""
        for attempt in range(self.config.max_retries + 1):
            self._throttle()
            with Timer() as timer:
                try:
                    response = self._client.post(
                        url, json=payload, headers={"x-goog-api-key": self.config.api_key or ""}
                    )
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
                    return self._provider_error(task, f"provider error: {body['error']}", timer.elapsed_ms)
                content = body["candidates"][0]["content"]["parts"][0]["text"]
                if not isinstance(content, str):
                    raise ValueError("candidate content is not text")
            except (KeyError, IndexError, ValueError, TypeError) as exc:
                return self._unparseable(
                    task, response.text[:2000], f"unexpected response shape: {exc}", timer.elapsed_ms
                )

            parsed = extract_json(content)
            if parsed is None:
                return self._unparseable(task, content, "response is not valid JSON", timer.elapsed_ms)
            try:
                decision = StructuredDecision.model_validate(parsed)
            except ValidationError as exc:
                return self._unparseable(task, content, f"invalid decision: {exc}", timer.elapsed_ms)
            if decision.answer.upper() == ABSTAIN:
                return self._abstained(task, content, "model declined to answer", timer.elapsed_ms)

            answer = normalize_answer(str(parsed.get("answer", "")), task.options)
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
                metadata={"usage": body.get("usageMetadata", {}), "attempts": attempt + 1},
            )

        return self._provider_error(task, last_error or "request failed")
