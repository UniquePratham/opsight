"""Adapter registry.

Adapters are constructed from configuration, so adding a provider means adding a factory
entry rather than editing the evaluation runner.
"""

from __future__ import annotations

import os
from typing import Callable

from ..config import ModelConfig
from .base import AdapterConfig, VisionModelAdapter
from .gemini import GeminiAdapter
from .mirage import MirageAdapter
from .mock import MockAdapter
from .openai_compatible import OpenAICompatibleAdapter


def _adapter_config(model: ModelConfig) -> AdapterConfig:
    api_key = os.environ.get(model.api_key_env, "") if model.api_key_env else None
    return AdapterConfig(
        name=model.name,
        model_id=model.model_id,
        base_url=model.base_url,
        api_key=api_key or model.api_key or None,
        timeout=model.timeout,
        max_retries=model.max_retries,
        requests_per_minute=model.requests_per_minute,
        extra=model.extra,
    )


def _build_mirage(model: ModelConfig) -> VisionModelAdapter:
    mode = (model.extra or {}).get("mode", "decision")
    return MirageAdapter(_adapter_config(model), mode=mode)


def _build_openai(model: ModelConfig) -> VisionModelAdapter:
    return OpenAICompatibleAdapter(_adapter_config(model))


def _build_gemini(model: ModelConfig) -> VisionModelAdapter:
    return GeminiAdapter(_adapter_config(model))


def _build_mock(model: ModelConfig) -> VisionModelAdapter:
    strategy = (model.extra or {}).get("strategy", "correct")
    return MockAdapter(_adapter_config(model), strategy=strategy)


FACTORIES: dict[str, Callable[[ModelConfig], VisionModelAdapter]] = {
    "mirage": _build_mirage,
    "openai_compatible": _build_openai,
    "gemini": _build_gemini,
    "mock": _build_mock,
}


def build_adapter(model: ModelConfig) -> VisionModelAdapter:
    factory = FACTORIES.get(model.provider)
    if factory is None:
        raise ValueError(
            f"unknown provider {model.provider!r} for model {model.name!r}; "
            f"known providers: {', '.join(sorted(FACTORIES))}"
        )
    return factory(model)


def build_adapters(models: dict[str, ModelConfig], names: list[str]) -> list[VisionModelAdapter]:
    adapters: list[VisionModelAdapter] = []
    for name in names:
        if name not in models:
            raise ValueError(f"model {name!r} is not configured; available: {', '.join(sorted(models))}")
        adapters.append(build_adapter(models[name]))
    return adapters
