"""Frontier adapter behaviour, exercised without a network.

The adapter is tested against a fake HTTP client so the parsing, abstention and failure
paths are covered without credentials. A real API call is never required for a unit test.
"""

from __future__ import annotations

import json

import httpx
import pytest

from opsight.adapters.base import AdapterConfig
from opsight.adapters.openai_compatible import ABSTAIN, OpenAICompatibleAdapter, extract_json
from opsight.schemas import (
    AnswerType,
    Complexity,
    Difficulty,
    Family,
    InputMode,
    Layout,
    PredictionStatus,
    Resolution,
    Task,
    Theme,
)


def _image(tmp_path) -> "Path":
    """A real 1x1 PNG, because the adapter base64-encodes the file before calling out."""
    from pathlib import Path

    path = Path(tmp_path) / "image.png"
    path.write_bytes(
        bytes.fromhex(
            "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4"
            "890000000a49444154789c6300010000050001"
            "0d0a2db40000000049454e44ae426082"
        )
    )
    return path


def _task() -> Task:
    return Task(
        task_id="OPS-0001-T01",
        scenario_id="OPS-0001",
        family=Family.OCR_IDENTIFICATION,
        template="exact_reading",
        question="What is the exact displayed temperature for P-204?",
        options=["P-204", "M-118", "V-330", "C-402"],
        answer_type=AnswerType.MULTIPLE_CHOICE,
        difficulty=Difficulty.EASY,
        image_path="image.png",
        layout=Layout.GRID,
        theme=Theme.DARK,
        complexity=Complexity.SIMPLE,
        resolution=Resolution(width=1600, height=900),
    )


class FakeResponse:
    def __init__(self, status_code: int, body: dict | str) -> None:
        self.status_code = status_code
        self._body = body
        self.text = body if isinstance(body, str) else json.dumps(body)

    def json(self) -> dict:
        if isinstance(self._body, str):
            raise ValueError("not json")
        return self._body


class FakeClient:
    def __init__(self, response: FakeResponse) -> None:
        self.response = response
        self.calls = 0

    def post(self, path: str, json: dict) -> FakeResponse:  # noqa: A002 - matches httpx
        self.calls += 1
        self.payload = json
        return self.response


def _adapter(response: FakeResponse) -> OpenAICompatibleAdapter:
    adapter = OpenAICompatibleAdapter(
        AdapterConfig(name="frontier", model_id="test-model", api_key="test-key")
    )
    adapter._client = FakeClient(response)
    adapter._initialized = True
    return adapter


def _completion(content: str) -> FakeResponse:
    return FakeResponse(
        200,
        {
            "choices": [{"message": {"content": content}}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 20},
        },
    )


def test_declares_question_conditioned_capability():
    adapter = OpenAICompatibleAdapter(AdapterConfig(name="f", model_id="m", api_key="k"))
    capabilities = adapter.get_capabilities()
    assert capabilities.supports_question_conditioning is True
    assert capabilities.input_mode is InputMode.QUESTION_CONDITIONED


def test_correct_answer_is_parsed_and_stamped(tmp_path):
    adapter = _adapter(
        _completion(
            json.dumps(
                {
                    "answer": "P-204",
                    "reasoning_summary": "The equipment tile labelled P-204 shows 61.2 C.",
                    "confidence": 0.91,
                }
            )
        )
    )
    prediction = adapter.predict(_image(tmp_path), _task())

    assert prediction.status is PredictionStatus.CORRECT
    assert prediction.predicted_answer == "P-204"
    assert prediction.confidence == pytest.approx(0.91)
    assert prediction.input_mode is InputMode.QUESTION_CONDITIONED
    assert prediction.metadata["question_conditioned"] is True
    assert "P-204" in prediction.metadata["reasoning_summary"]


def test_explicit_abstention_is_not_a_parse_failure(tmp_path):
    adapter = _adapter(_completion(json.dumps({"answer": ABSTAIN})))
    prediction = adapter.predict(_image(tmp_path), _task())

    assert prediction.status is PredictionStatus.ABSTAINED
    assert prediction.is_scorable is False
    assert prediction.is_infrastructure_failure is False


def test_answer_outside_the_options_is_unparseable(tmp_path):
    adapter = _adapter(_completion(json.dumps({"answer": "Z-999"})))
    prediction = adapter.predict(_image(tmp_path), _task())

    assert prediction.status is PredictionStatus.UNPARSEABLE
    assert "not one of the options" in (prediction.error or "")


def test_non_json_response_is_unparseable(tmp_path):
    adapter = _adapter(_completion("I think the answer is probably P-204."))
    prediction = adapter.predict(_image(tmp_path), _task())

    # Prose without a JSON object cannot be trusted as a structured answer.
    assert prediction.status is PredictionStatus.UNPARSEABLE


def test_json_wrapped_in_prose_is_recovered(tmp_path):
    adapter = _adapter(
        _completion('Here is my answer:\n```json\n{"answer": "M-118"}\n```\nDone.')
    )
    prediction = adapter.predict(_image(tmp_path), _task())

    assert prediction.status is PredictionStatus.CORRECT
    assert prediction.predicted_answer == "M-118"


def test_timeout_is_recorded_as_timeout(tmp_path):
    adapter = OpenAICompatibleAdapter(
        AdapterConfig(name="f", model_id="m", api_key="k", max_retries=0)
    )

    class TimeoutClient:
        def post(self, path, json):  # noqa: A002
            raise httpx.TimeoutException("timed out")

    adapter._client = TimeoutClient()
    adapter._initialized = True
    prediction = adapter.predict(_image(tmp_path), _task())

    assert prediction.status is PredictionStatus.TIMEOUT
    assert prediction.is_infrastructure_failure is True


def test_server_error_is_provider_error(tmp_path):
    adapter = _adapter(FakeResponse(500, "internal error"))
    prediction = adapter.predict(_image(tmp_path), _task())

    assert prediction.status is PredictionStatus.PROVIDER_ERROR
    assert prediction.is_infrastructure_failure is True


def test_empty_completion_is_a_provider_error_not_a_parse_failure(tmp_path):
    """A 200 with no content and zero tokens is an aborted generation.

    Ollama reports a token-repeat abort this way. Recording it as unparseable would blame
    the model's formatting for an infrastructure failure and hide the real cause.
    """
    adapter = _adapter(
        FakeResponse(
            200,
            {
                "choices": [{"message": {"content": ""}, "finish_reason": None}],
                "usage": {"prompt_tokens": 0, "completion_tokens": 0},
            },
        )
    )
    prediction = adapter.predict(_image(tmp_path), _task())

    assert prediction.status is PredictionStatus.PROVIDER_ERROR
    assert prediction.is_infrastructure_failure is True
    assert "empty completion" in (prediction.error or "")


def test_missing_credentials_reports_unsupported(tmp_path):
    adapter = OpenAICompatibleAdapter(AdapterConfig(name="f", model_id=None, api_key=None))
    prediction = adapter.predict(_image(tmp_path), _task())

    assert prediction.status is PredictionStatus.UNSUPPORTED
    assert "OPENAI_API_KEY" in (prediction.error or "")


def test_extract_json_handles_fenced_and_bare_objects():
    assert extract_json('{"answer": "A"}') == {"answer": "A"}
    assert extract_json('```json\n{"answer": "A"}\n```') == {"answer": "A"}
    assert extract_json('prefix {"answer": "A"} suffix') == {"answer": "A"}
    assert extract_json("no json here") is None
    assert extract_json("") is None


def test_request_contains_image_question_options_and_provider_schema(tmp_path):
    adapter = _adapter(_completion('{"answer":"B"}'))
    prediction = adapter.predict(_image(tmp_path), _task())
    payload = adapter._client.payload
    parts = payload["messages"][1]["content"]
    assert _task().question in parts[0]["text"]
    assert all(option in parts[0]["text"] for option in _task().options)
    assert parts[1]["image_url"]["url"].startswith("data:image/png;base64,")
    assert payload["response_format"]["json_schema"]["strict"] is True
    assert prediction.predicted_answer == _task().options[1]


def test_error_envelope_with_success_status_is_provider_error(tmp_path):
    prediction = _adapter(FakeResponse(200, {"error": {"message": "quota exhausted"}})).predict(_image(tmp_path), _task())
    assert prediction.status is PredictionStatus.PROVIDER_ERROR


def test_invalid_confidence_is_unparseable(tmp_path):
    prediction = _adapter(_completion('{"answer":"P-204","confidence":9}')).predict(_image(tmp_path), _task())
    assert prediction.status is PredictionStatus.UNPARSEABLE


def test_gemini_sends_schema_and_records_explicit_abstention(tmp_path):
    from opsight.adapters.gemini import GeminiAdapter
    adapter = GeminiAdapter(AdapterConfig(name="gemini", model_id="test", api_key="test-key"))
    class Client:
        def post(self, path, json, headers):
            self.payload = json
            return FakeResponse(200, {"candidates": [{"content": {"parts": [{"text": '{"answer":"ABSTAIN"}'}]}}]})
    adapter._client = Client()
    prediction = adapter.predict(_image(tmp_path), _task())
    assert prediction.status is PredictionStatus.ABSTAINED
    assert adapter._client.payload["generationConfig"]["responseMimeType"] == "application/json"
    assert adapter._client.payload["generationConfig"]["responseJsonSchema"]["required"]


def test_retry_limit_is_enforced_without_scoring_provider_failure(tmp_path, monkeypatch):
    from opsight.adapters import openai_compatible
    monkeypatch.setattr(openai_compatible.time, "sleep", lambda _: None)
    adapter = _adapter(FakeResponse(429, "rate limited"))
    prediction = adapter.predict(_image(tmp_path), _task())
    assert adapter._client.calls == adapter.config.max_retries + 1
    assert prediction.status is PredictionStatus.PROVIDER_ERROR
