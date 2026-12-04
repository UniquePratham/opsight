"""Configuration loading and structured JSON logging."""

from __future__ import annotations

import json
import logging
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .schemas import Layout

PACKAGE_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_ROOT.parent.parent
CONFIG_DIR = PROJECT_ROOT / "configs"


def _load_dotenv(path: Path) -> None:
    """Minimal .env reader so the project needs no extra dependency."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def load_env() -> None:
    _load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class GenerationConfig:
    layouts: tuple[str, ...] = tuple(layout.value for layout in Layout)
    themes: tuple[str, ...] = ("dark", "light", "high_contrast", "compact")
    complexities: tuple[str, ...] = ("simple", "moderate", "dense")
    resolutions: tuple[tuple[int, int], ...] = ((1280, 720), (1440, 900), (1600, 900))
    equipment_min: int = 4
    equipment_max: int = 7
    anomaly_rate: float = 0.25
    tasks_per_scenario: int = 3
    history_points: int = 12


@dataclass(frozen=True)
class ModelConfig:
    name: str
    provider: str
    model_id: str | None = None
    base_url: str | None = None
    api_key_env: str | None = None
    api_key: str | None = None
    """A literal key for a local endpoint that ignores it. Never used for a hosted provider."""
    timeout: float = 60.0
    max_retries: int = 2
    requests_per_minute: int = 60
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AppConfig:
    generation: GenerationConfig
    models: dict[str, ModelConfig]
    raw: dict[str, Any] = field(default_factory=dict)


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def load_config(config_dir: Path | None = None) -> AppConfig:
    load_env()
    directory = config_dir or CONFIG_DIR
    default = _read_yaml(directory / "default.yaml")
    models_raw = _read_yaml(directory / "models.yaml")

    gen_raw = default.get("generation", {})
    generation = GenerationConfig(
        layouts=tuple(gen_raw.get("layouts", GenerationConfig.layouts)),
        themes=tuple(gen_raw.get("themes", GenerationConfig.themes)),
        complexities=tuple(gen_raw.get("complexities", GenerationConfig.complexities)),
        resolutions=tuple(tuple(r) for r in gen_raw.get("resolutions", GenerationConfig.resolutions)),
        equipment_min=int(gen_raw.get("equipment_min", GenerationConfig.equipment_min)),
        equipment_max=int(gen_raw.get("equipment_max", GenerationConfig.equipment_max)),
        anomaly_rate=float(gen_raw.get("anomaly_rate", GenerationConfig.anomaly_rate)),
        tasks_per_scenario=int(gen_raw.get("tasks_per_scenario", GenerationConfig.tasks_per_scenario)),
        history_points=int(gen_raw.get("history_points", GenerationConfig.history_points)),
    )

    models: dict[str, ModelConfig] = {}
    for name, spec in (models_raw.get("models") or {}).items():
        models[name] = ModelConfig(
            name=name,
            provider=spec.get("provider", name),
            model_id=spec.get("model_id") or os.environ.get(spec.get("model_id_env", ""), None),
            base_url=spec.get("base_url") or os.environ.get(spec.get("base_url_env", ""), None),
            api_key_env=spec.get("api_key_env"),
            api_key=spec.get("api_key"),
            timeout=float(spec.get("timeout", os.environ.get("OPSIGHT_REQUEST_TIMEOUT", 60))),
            max_retries=int(spec.get("max_retries", os.environ.get("OPSIGHT_MAX_RETRIES", 2))),
            requests_per_minute=int(
                spec.get("requests_per_minute", os.environ.get("OPSIGHT_REQUESTS_PER_MINUTE", 60))
            ),
            extra=spec.get("extra", {}) or {},
        )

    return AppConfig(generation=generation, models=models, raw=default)


# --------------------------------------------------------------------------------------
# Structured logging
# --------------------------------------------------------------------------------------
class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key, value in getattr(record, "extra_fields", {}).items():
            payload[key] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(level: str = "INFO", json_logs: bool = False) -> None:
    root = logging.getLogger("opsight")
    root.handlers.clear()
    handler = logging.StreamHandler(sys.stderr)
    if json_logs:
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(logging.Formatter("%(levelname)-7s %(name)s: %(message)s"))
    root.addHandler(handler)
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    root.propagate = False


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"opsight.{name}")


def log_event(logger: logging.Logger, level: int, message: str, **fields: Any) -> None:
    logger.log(level, message, extra={"extra_fields": fields})
