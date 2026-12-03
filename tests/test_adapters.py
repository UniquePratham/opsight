"""Adapter tests.  No paid API and no model download is required."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opsight.adapters.base import AdapterConfig, normalize_answer
from opsight.adapters.mock import MockAdapter
from opsight.adapters.openai_compatible import OpenAICompatibleAdapter, extract_json
from opsight.schemas import AnswerType, Difficulty, Family, InputMode, Layout, Complexity, PredictionStatus, Resolution, Task, Theme


def _task(options=("P-204", "M-102", "C-301", "V-405")) -> Task:
    return Task(
        task_id="OPS-0001-T01",
        scenario_id="OPS-0001",
        family=Family.OCR_IDENTIFICATION,
        template="highest_metric",
        question="Which equipment shows the highest temperature?",
        options=list(options),
        answer_type=AnswerType.MULTIPLE_CHOICE,
        difficulty=Difficulty.EASY,
        image_path="image.png",
        layout=Layout.GRID,
        theme=Theme.DARK,
        complexity=Complexity.SIMPLE,
        resolution=Resolution(width=1440, height=900),
    )


# -- normalization ---------------------------------------------------------------
@pytest.mark.parametrize(
    "raw,expected",
    [
        ("P-204", "P-204"),
        ("  p-204  ", "P-204"),
        ('"P-204"', "P-204"),
        ("The answer is P-204.", "P-204"),
        ("B", "M-102"),
        ("A", "P-204"),
        ("nonsense", None),
        ("", None),
    ],
)
def test_normalize_answer(raw, expected):
    assert normalize_answer(raw, ["P-204", "M-102", "C-301", "V-405"]) == expected


def test_normalize_answer_rejects_ambiguous_prose():
    assert normalize_answer("P-204 or M-102", ["P-204", "M-102", "C-301", "V-405"]) is None


# -- JSON extraction -------------------------------------------------------------
@pytest.mark.parametrize(
    "text",
    [
        '{"answer": "P-204"}',
        '```json\n{"answer": "P-204"}\n```',
        'Here you go: {"answer": "P-204"}',
    ],
)
def test_extract_json_handles_common_shapes(text):
    assert extract_json(text) == {"answer": "P-204"}


def test_extract_json_returns_none_for_prose():
    assert extract_json("I think it is P-204") is None


# -- mock adapter ----------------------------------------------------------------
def test_mock_correct_strategy(tmp_path):
    adapter = MockAdapter(AdapterConfig(name="mock"), strategy="correct", correct_answers={"OPS-0001-T01": "C-301"})
    prediction = adapter.predict(tmp_path / "image.png", _task())
    assert prediction.status is PredictionStatus.CORRECT
    assert prediction.predicted_answer == "C-301"


def test_mock_incorrect_strategy(tmp_path):
    adapter = MockAdapter(AdapterConfig(name="mock"), strategy="incorrect", correct_answers={"OPS-0001-T01": "C-301"})
    prediction = adapter.predict(tmp_path / "image.png", _task())
    assert prediction.predicted_answer != "C-301"


@pytest.mark.parametrize(
    "strategy,status",
    [
        ("timeout", PredictionStatus.TIMEOUT),
        ("provider_error", PredictionStatus.PROVIDER_ERROR),
        ("unparseable", PredictionStatus.UNPARSEABLE),
        ("unsupported", PredictionStatus.UNSUPPORTED),
    ],
)
def test_mock_failure_strategies(strategy, status, tmp_path):
    adapter = MockAdapter(AdapterConfig(name="mock"), strategy=strategy)
    prediction = adapter.predict(tmp_path / "image.png", _task())
    assert prediction.status is status


# -- openai adapter --------------------------------------------------------------
def test_openai_adapter_is_unavailable_without_credentials():
    adapter = OpenAICompatibleAdapter(AdapterConfig(name="openai", model_id=None, api_key=None))
    assert adapter.available is False


def test_openai_adapter_reports_unsupported_without_credentials(tmp_path):
    adapter = OpenAICompatibleAdapter(AdapterConfig(name="openai", model_id=None, api_key=None))
    prediction = adapter.predict(tmp_path / "image.png", _task())
    assert prediction.status is PredictionStatus.UNSUPPORTED
    assert "OPENAI_API_KEY" in (prediction.error or "")


def test_openai_adapter_parses_a_successful_response(tmp_path, monkeypatch):
    image = tmp_path / "image.png"
    image.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 64)

    adapter = OpenAICompatibleAdapter(
        AdapterConfig(name="openai", model_id="gpt-vision", api_key="test-key", max_retries=0)
    )

    class FakeResponse:
        status_code = 200
        text = ""

        def json(self):
            return {
                "choices": [{"message": {"content": '{"answer": "C-301", "confidence": 0.8}'}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 10},
            }

    class FakeClient:
        def post(self, *args, **kwargs):
            return FakeResponse()

        def close(self):
            pass

    adapter._client = FakeClient()
    prediction = adapter.predict(image, _task())
    assert prediction.status is PredictionStatus.CORRECT
    assert prediction.predicted_answer == "C-301"
    assert prediction.confidence == pytest.approx(0.8)


def test_openai_adapter_reports_unparseable_output(tmp_path):
    image = tmp_path / "image.png"
    image.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 64)
    adapter = OpenAICompatibleAdapter(
        AdapterConfig(name="openai", model_id="gpt-vision", api_key="test-key", max_retries=0)
    )

    class FakeResponse:
        status_code = 200
        text = ""

        def json(self):
            return {"choices": [{"message": {"content": "I cannot tell."}}]}

    class FakeClient:
        def post(self, *args, **kwargs):
            return FakeResponse()

        def close(self):
            pass

    adapter._client = FakeClient()
    prediction = adapter.predict(image, _task())
    assert prediction.status is PredictionStatus.UNPARSEABLE


def test_openai_adapter_reports_provider_error(tmp_path):
    image = tmp_path / "image.png"
    image.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 64)
    adapter = OpenAICompatibleAdapter(
        AdapterConfig(name="openai", model_id="gpt-vision", api_key="test-key", max_retries=0)
    )

    class FakeResponse:
        status_code = 401
        text = "unauthorized"

        def json(self):
            return {}

    class FakeClient:
        def post(self, *args, **kwargs):
            return FakeResponse()

        def close(self):
            pass

    adapter._client = FakeClient()
    prediction = adapter.predict(image, _task())
    assert prediction.status is PredictionStatus.PROVIDER_ERROR


def test_openai_adapter_reports_timeout(tmp_path):
    import httpx

    image = tmp_path / "image.png"
    image.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 64)
    adapter = OpenAICompatibleAdapter(
        AdapterConfig(name="openai", model_id="gpt-vision", api_key="test-key", max_retries=0)
    )

    class FakeClient:
        def post(self, *args, **kwargs):
            raise httpx.TimeoutException("timed out")

        def close(self):
            pass

    adapter._client = FakeClient()
    prediction = adapter.predict(image, _task())
    assert prediction.status is PredictionStatus.TIMEOUT


# -- mirage adapter --------------------------------------------------------------
def test_mirage_adapter_reports_unsupported_when_runtime_is_missing(monkeypatch, tmp_path):
    from opsight.adapters import mirage as mirage_module

    adapter = mirage_module.MirageAdapter(AdapterConfig(name="mirage"))
    monkeypatch.setattr(adapter, "_import_error", "cactus-compute is not installed")
    prediction = adapter.predict(tmp_path / "image.png", _task())
    assert prediction.status is PredictionStatus.UNSUPPORTED


def test_mirage_adapter_metadata_declares_no_question_conditioning():
    from opsight.adapters.mirage import MirageAdapter

    metadata = MirageAdapter(AdapterConfig(name="mirage")).get_metadata()
    assert metadata.supports_question_conditioning is False
    assert "question" in metadata.notes.lower()


def test_mirage_decision_form_parses_an_enum_result(tmp_path):
    from opsight.adapters.mirage import MirageAdapter

    adapter = MirageAdapter(AdapterConfig(name="mirage"), mode="decision")

    class FakeModel:
        def extract(self, path, form):
            return {
                "form": {
                    "answer": {
                        "value": "C-301",
                        "probabilities": {"P-204": 0.1, "M-102": 0.2, "C-301": 0.6, "V-405": 0.1},
                    }
                }
            }

    adapter._model = FakeModel()
    adapter._initialized = True
    prediction = adapter.predict(tmp_path / "image.png", _task())
    assert prediction.status is PredictionStatus.CORRECT
    assert prediction.predicted_answer == "C-301"
    assert prediction.confidence == pytest.approx(0.6)
    assert prediction.metadata["question_conditioned"] is False


def test_mirage_decision_form_records_abstention(tmp_path):
    from opsight.adapters.mirage import MirageAdapter

    adapter = MirageAdapter(AdapterConfig(name="mirage"), mode="decision")

    class FakeModel:
        def extract(self, path, form):
            return {"form": {"answer": {"value": None, "probabilities": {"-": 0.9}}}}

    adapter._model = FakeModel()
    adapter._initialized = True
    prediction = adapter.predict(tmp_path / "image.png", _task())
    # A refusal is a decision, not a parse failure. The two are reported separately.
    assert prediction.status is PredictionStatus.ABSTAINED
    assert "abstain" in (prediction.error or "")
    assert prediction.input_mode is InputMode.CONSTRAINED_DECISION


def test_mirage_ocr_mode_matches_a_unique_option(tmp_path):
    from opsight.adapters.mirage import MirageAdapter

    adapter = MirageAdapter(AdapterConfig(name="mirage"), mode="ocr")

    class FakeModel:
        def describe(self, path, sections=None):
            return {"text": [{"string": "C-301 TEMP 88.4 C"}]}

    adapter._model = FakeModel()
    adapter._initialized = True
    prediction = adapter.predict(tmp_path / "image.png", _task())
    assert prediction.status is PredictionStatus.CORRECT
    assert prediction.predicted_answer == "C-301"
    assert prediction.metadata["mode"] == "ocr"


def test_mirage_ocr_mode_abstains_when_several_options_are_visible(tmp_path):
    """A dashboard shows every machine ID, so OCR alone cannot select one option."""
    from opsight.adapters.mirage import MirageAdapter

    adapter = MirageAdapter(AdapterConfig(name="mirage"), mode="ocr")

    class FakeModel:
        def describe(self, path, sections=None):
            return {"text": [{"string": "C-301 TEMP 88.4 C"}, {"string": "P-204 TEMP 61.2 C"}]}

    adapter._model = FakeModel()
    adapter._initialized = True
    prediction = adapter.predict(tmp_path / "image.png", _task())
    # Several options are visible, so the option cannot be chosen without the question.
    # That is an abstention, not a malformed response.
    assert prediction.status is PredictionStatus.ABSTAINED
    assert "cannot be selected without the question" in (prediction.error or "")
    assert prediction.input_mode is InputMode.OCR_ONLY
