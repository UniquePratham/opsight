"""Validated data contracts for OpsSight.

The central design rule of this project is that a single structured scenario drives
rendering, question generation, reference-answer calculation and validation.  Nothing
downstream is allowed to invent a value that the scenario does not contain.

Two *views* of a scenario exist:

``Scenario``
    The authoritative ground truth, produced by the generator and never shown to an
    evaluated model.

``ScenarioView``
    A reduced projection containing only the facts a question can depend on.  It can be
    built from the scenario JSON (``Scenario.view()``) or reconstructed from the rendered
    DOM (``ScenarioView.from_manifest``).  Answer calculators run against the view, so
    running the same calculator over both views is an independent check that the answer
    is actually visible in the image.
"""

from __future__ import annotations

import hashlib
import json
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

GENERATOR_VERSION = "1.0.0"
RENDERER_VERSION = "1.1.0"
SCHEMA_VERSION = "1.0.0"


# --------------------------------------------------------------------------------------
# Enumerations
# --------------------------------------------------------------------------------------
class Metric(str, Enum):
    TEMPERATURE = "temperature"
    PRESSURE = "pressure"
    VIBRATION = "vibration"
    CURRENT = "current"
    POWER = "power"


class Status(str, Enum):
    NORMAL = "NORMAL"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class Severity(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class Layout(str, Enum):
    GRID = "grid"
    SIDEBAR = "sidebar"
    MULTI_COLUMN = "multi_column"
    EQUIPMENT_CENTRIC = "equipment_centric"
    ALARM_FOCUSED = "alarm_focused"
    CHART_HEAVY = "chart_heavy"


class Theme(str, Enum):
    DARK = "dark"
    LIGHT = "light"
    HIGH_CONTRAST = "high_contrast"
    COMPACT = "compact"


class Complexity(str, Enum):
    SIMPLE = "simple"
    MODERATE = "moderate"
    DENSE = "dense"


class Family(str, Enum):
    OCR_IDENTIFICATION = "ocr_identification"
    THRESHOLD_REASONING = "threshold_reasoning"
    CHART_TREND = "chart_trend"
    CROSS_PANEL = "cross_panel"
    SPATIAL_LAYOUT = "spatial_layout"
    ANOMALY_DETECTION = "anomaly_detection"


class Difficulty(str, Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class AnswerType(str, Enum):
    MULTIPLE_CHOICE = "multiple_choice"
    NUMERIC = "numeric"
    TEXT = "text"


class InputMode(str, Enum):
    """What a model actually received for a given prediction.

    These are deliberately not interchangeable. ``QUESTION_CONDITIONED`` is the only mode
    that measures visual reasoning against a question; the others measure narrower
    capabilities and are reported as separate experiments.
    """

    QUESTION_CONDITIONED = "question_conditioned"
    """Image + question text + options. The only mode that tests visual reasoning."""

    CONSTRAINED_DECISION = "constrained_decision"
    """Image + options, no question text. Measures option discrimination."""

    PERCEPTION_ONLY = "perception_only"
    """Image only; the adapter extracts structure and the harness matches it. No question."""

    OCR_ONLY = "ocr_only"
    """Image only; text recognition, matched against options. No question, no reasoning."""

    NOT_RUN = "not_run"
    """The adapter could not run (no credentials, unsupported operation)."""


class ExperimentKind(str, Enum):
    """How a model's results may be compared.

    Two models are only directly comparable when they share an experiment kind. A
    perception-only run and a question-conditioned run answer different questions, so
    ranking them against each other would be a category error.
    """

    VISUAL_REASONING = "visual_reasoning"
    OPTION_DISCRIMINATION = "option_discrimination"
    PERCEPTION = "perception"
    OCR = "ocr"


METRIC_UNITS: dict[Metric, str] = {
    Metric.TEMPERATURE: "\u00b0C",
    Metric.PRESSURE: "bar",
    Metric.VIBRATION: "mm/s",
    Metric.CURRENT: "A",
    Metric.POWER: "kW",
}

METRIC_LABELS: dict[Metric, str] = {
    Metric.TEMPERATURE: "Temperature",
    Metric.PRESSURE: "Pressure",
    Metric.VIBRATION: "Vibration",
    Metric.CURRENT: "Current",
    Metric.POWER: "Power",
}


# --------------------------------------------------------------------------------------
# Scenario building blocks
# --------------------------------------------------------------------------------------
class MetricThreshold(BaseModel):
    """Warning/critical limits for one metric, as displayed on the dashboard."""

    model_config = ConfigDict(frozen=True)

    warning: float
    critical: float
    unit: str
    higher_is_worse: bool = True

    @model_validator(mode="after")
    def _ordered(self) -> "MetricThreshold":
        if self.higher_is_worse and not self.warning < self.critical:
            raise ValueError("warning must be below critical when higher_is_worse")
        if not self.higher_is_worse and not self.warning > self.critical:
            raise ValueError("warning must be above critical when not higher_is_worse")
        return self

    def classify(self, value: float) -> Status:
        if self.higher_is_worse:
            if value >= self.critical:
                return Status.CRITICAL
            if value >= self.warning:
                return Status.WARNING
            return Status.NORMAL
        if value <= self.critical:
            return Status.CRITICAL
        if value <= self.warning:
            return Status.WARNING
        return Status.NORMAL


class Equipment(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    type: str
    line: str
    readings: dict[Metric, float]
    status: Status
    status_source: Literal["derived", "injected"] = "derived"
    schematic_index: int = 0

    @field_validator("readings")
    @classmethod
    def _all_metrics(cls, value: dict[Metric, float]) -> dict[Metric, float]:
        missing = set(Metric) - set(value)
        if missing:
            raise ValueError(f"equipment is missing readings for {sorted(m.value for m in missing)}")
        return value


class Alarm(BaseModel):
    model_config = ConfigDict(frozen=True)

    equipment_id: str
    severity: Severity
    message: str
    metric: Metric | None = None


class ProductionLine(BaseModel):
    model_config = ConfigDict(frozen=True)

    line: str
    units_produced: int
    efficiency_pct: float
    rate_series: list[float]
    target_rate: float


class MaintenanceNote(BaseModel):
    model_config = ConfigDict(frozen=True)

    equipment_id: str
    note: str
    due_in_days: int
    severity: Severity


class Anomaly(BaseModel):
    """A deliberately injected inconsistency.  Recorded so it is never mistaken for a bug."""

    model_config = ConfigDict(frozen=True)

    kind: Literal["status_mismatch", "alarm_mismatch", "trend_mismatch"]
    equipment_id: str
    description: str
    displayed: str
    implied: str


class Resolution(BaseModel):
    model_config = ConfigDict(frozen=True)

    width: int
    height: int

    @property
    def label(self) -> str:
        return f"{self.width}x{self.height}"


class Scenario(BaseModel):
    """The authoritative, fully validated ground truth for one dashboard."""

    model_config = ConfigDict(frozen=True)

    scenario_id: str
    seed: int
    facility: str
    area: str
    layout: Layout
    theme: Theme
    complexity: Complexity
    resolution: Resolution
    equipment: list[Equipment]
    thresholds: dict[Metric, MetricThreshold]
    alarms: list[Alarm]
    history: dict[str, dict[Metric, list[float]]]
    production: list[ProductionLine]
    maintenance: list[MaintenanceNote]
    timestamp: str
    anomalies: list[Anomaly] = Field(default_factory=list)
    generator_version: str = GENERATOR_VERSION

    @field_validator("equipment")
    @classmethod
    def _unique_ids(cls, value: list[Equipment]) -> list[Equipment]:
        ids = [e.id for e in value]
        if len(ids) != len(set(ids)):
            raise ValueError("equipment identifiers must be unique")
        return value

    @model_validator(mode="after")
    def _referential_integrity(self) -> "Scenario":
        ids = {e.id for e in self.equipment}
        for alarm in self.alarms:
            if alarm.equipment_id not in ids:
                raise ValueError(f"alarm references unknown equipment {alarm.equipment_id}")
        for note in self.maintenance:
            if note.equipment_id not in ids:
                raise ValueError(f"maintenance note references unknown equipment {note.equipment_id}")
        for anomaly in self.anomalies:
            if anomaly.equipment_id not in ids:
                raise ValueError(f"anomaly references unknown equipment {anomaly.equipment_id}")
        if set(self.history) != ids:
            raise ValueError("history must cover exactly the equipment set")
        return self

    # -- helpers -----------------------------------------------------------------
    def equipment_by_id(self, equipment_id: str) -> Equipment:
        for item in self.equipment:
            if item.id == equipment_id:
                return item
        raise KeyError(equipment_id)

    def derived_status(self, equipment: Equipment) -> Status:
        """Status implied purely by the readings and the displayed thresholds."""
        worst = Status.NORMAL
        for metric, value in equipment.readings.items():
            status = self.thresholds[metric].classify(value)
            if status is Status.CRITICAL:
                return Status.CRITICAL
            if status is Status.WARNING:
                worst = Status.WARNING
        return worst

    def view(self) -> "ScenarioView":
        return ScenarioView(
            equipment=[
                EquipmentView(
                    id=e.id,
                    type=e.type,
                    line=e.line,
                    readings=dict(e.readings),
                    status=e.status,
                    schematic_index=e.schematic_index,
                )
                for e in self.equipment
            ],
            thresholds=dict(self.thresholds),
            alarms=[AlarmView(**a.model_dump()) for a in self.alarms],
            history={k: {m: list(v) for m, v in series.items()} for k, series in self.history.items()},
            production=[ProductionLineView(**p.model_dump()) for p in self.production],
            maintenance=[MaintenanceView(**m.model_dump()) for m in self.maintenance],
            anomalies=[AnomalyView(**a.model_dump()) for a in self.anomalies],
            schematic_order=[e.id for e in sorted(self.equipment, key=lambda x: x.schematic_index)],
        )

    def config_hash(self) -> str:
        payload = {
            "layout": self.layout.value,
            "theme": self.theme.value,
            "complexity": self.complexity.value,
            "resolution": self.resolution.model_dump(),
            "generator_version": self.generator_version,
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]


# --------------------------------------------------------------------------------------
# Views: the only facts a question may depend on
# --------------------------------------------------------------------------------------
class EquipmentView(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    type: str
    line: str
    readings: dict[Metric, float]
    status: Status
    schematic_index: int = 0


class AlarmView(BaseModel):
    model_config = ConfigDict(frozen=True)

    equipment_id: str
    severity: Severity
    message: str
    metric: Metric | None = None


class ProductionLineView(BaseModel):
    model_config = ConfigDict(frozen=True)

    line: str
    units_produced: int
    efficiency_pct: float
    rate_series: list[float]
    target_rate: float


class MaintenanceView(BaseModel):
    model_config = ConfigDict(frozen=True)

    equipment_id: str
    note: str
    due_in_days: int
    severity: Severity


class AnomalyView(BaseModel):
    model_config = ConfigDict(frozen=True)

    kind: str
    equipment_id: str
    description: str
    displayed: str
    implied: str


class ScenarioView(BaseModel):
    """Everything a question is allowed to depend on, from either source."""

    model_config = ConfigDict(frozen=True)

    equipment: list[EquipmentView]
    thresholds: dict[Metric, MetricThreshold]
    alarms: list[AlarmView]
    history: dict[str, dict[Metric, list[float]]]
    production: list[ProductionLineView]
    maintenance: list[MaintenanceView]
    anomalies: list[AnomalyView]
    schematic_order: list[str]

    def by_id(self, equipment_id: str) -> EquipmentView:
        for item in self.equipment:
            if item.id == equipment_id:
                return item
        raise KeyError(equipment_id)

    def ids(self) -> list[str]:
        return [e.id for e in self.equipment]

    def implied_status(self, equipment: EquipmentView) -> Status:
        worst = Status.NORMAL
        for metric, value in equipment.readings.items():
            status = self.thresholds[metric].classify(value)
            if status is Status.CRITICAL:
                return Status.CRITICAL
            if status is Status.WARNING:
                worst = Status.WARNING
        return worst

    @classmethod
    def from_manifest(cls, manifest: "RenderManifest") -> "ScenarioView":
        """Reconstruct the view from what was actually painted.

        Raises ``EvidenceError`` when the rendered DOM does not contain enough
        information to rebuild the scenario, which is exactly the condition that makes a
        task invalid.
        """
        from .validation.evidence import view_from_manifest

        return view_from_manifest(manifest)


# --------------------------------------------------------------------------------------
# Rendering manifest
# --------------------------------------------------------------------------------------
class ChartSeries(BaseModel):
    """One plotted series, as painted."""

    model_config = ConfigDict(frozen=True)

    label: str
    points: list[tuple[float, float]]
    value: float | None = None
    """For a bar, the value the bar encodes, read from its own `data-value` attribute.

    A bar's `y` is its top edge, not the position of its value, so inverting the geometry
    would recover the wrong number. The published value is the authoritative one.
    """


class ChartAxis(BaseModel):
    """The y-axis mapping published on the rendered SVG element."""

    model_config = ConfigDict(frozen=True)

    y_min: float
    y_max: float
    plot_top: float
    plot_height: float
    ticks: list[tuple[float, float]] = Field(default_factory=list)


class RenderedElement(BaseModel):
    """One addressable element in the rendered dashboard."""

    model_config = ConfigDict(frozen=True)

    element_id: str
    text: str = ""
    bbox_normalized: tuple[float, float, float, float]
    visible: bool = True
    occlusion_fraction: float | None = None
    clipped: bool | None = None
    font_size_px: float | None = None
    kind: Literal["text", "chart", "node", "panel"] = "text"
    # Chart-only payload, read from the rendered SVG geometry (not hidden metadata).
    chart_series: list[ChartSeries] = Field(default_factory=list)
    chart_axis: ChartAxis | None = None
    chart_kind: str | None = None


class RenderManifest(BaseModel):
    model_config = ConfigDict(frozen=True)

    scenario_id: str
    layout: Layout
    theme: Theme
    resolution: Resolution
    elements: list[RenderedElement]
    image_sha256: str
    image_path: str
    renderer_version: str = RENDERER_VERSION

    def element(self, element_id: str) -> RenderedElement:
        for item in self.elements:
            if item.element_id == element_id:
                return item
        raise KeyError(element_id)

    def find(self, element_id: str) -> RenderedElement | None:
        for item in self.elements:
            if item.element_id == element_id:
                return item
        return None

    def ids(self) -> set[str]:
        return {e.element_id for e in self.elements}


# --------------------------------------------------------------------------------------
# Tasks
# --------------------------------------------------------------------------------------
class EvidenceRegion(BaseModel):
    model_config = ConfigDict(frozen=True)

    element_id: str
    bbox_normalized: tuple[float, float, float, float]
    description: str


class EvidenceSpec(BaseModel):
    """What a template declares it needs, before bounding boxes are resolved."""

    model_config = ConfigDict(frozen=True)

    element_id: str
    description: str


class Task(BaseModel):
    """The public evaluation input.  Contains no answer information."""

    model_config = ConfigDict(frozen=True)

    task_id: str
    scenario_id: str
    family: Family
    template: str
    question: str
    options: list[str]
    answer_type: AnswerType = AnswerType.MULTIPLE_CHOICE
    difficulty: Difficulty
    image_path: str
    layout: Layout
    theme: Theme
    complexity: Complexity
    resolution: Resolution
    requires_cross_panel: bool = False
    distractor_count: int = 0

    @field_validator("options")
    @classmethod
    def _unique_options(cls, value: list[str]) -> list[str]:
        if len(value) != len(set(value)):
            raise ValueError("options must be unique")
        return value

    @model_validator(mode="after")
    def _option_count(self) -> "Task":
        if self.answer_type is AnswerType.MULTIPLE_CHOICE and len(self.options) != 4:
            raise ValueError("multiple-choice tasks must have exactly four options")
        return self


class GroundTruth(BaseModel):
    """Hidden answer material.  Never given to an evaluated model."""

    model_config = ConfigDict(frozen=True)

    task_id: str
    scenario_id: str
    correct_answer: str
    canonical_answer: str
    calculation_trace: list[str]
    difficulty: Difficulty
    family: Family
    template: str
    validated: bool = False
    validation_notes: list[str] = Field(default_factory=list)


class EvidenceDocument(BaseModel):
    model_config = ConfigDict(frozen=True)

    task_id: str
    scenario_id: str
    evidence_regions: list[EvidenceRegion]
    required_elements: list[str]


class TaskManifest(BaseModel):
    model_config = ConfigDict(frozen=True)

    task_id: str
    scenario_id: str
    seed: int
    generator_version: str
    renderer_version: str
    schema_version: str = SCHEMA_VERSION
    image_sha256: str
    config_hash: str
    timestamp: str
    split: str = "test"
    counterfactual_of: str | None = None


class TaskPackage(BaseModel):
    """A complete, self-contained benchmark item."""

    model_config = ConfigDict(frozen=True)

    task: Task
    ground_truth: GroundTruth
    evidence: EvidenceDocument
    manifest: TaskManifest
    render_manifest: RenderManifest


# --------------------------------------------------------------------------------------
# Evaluation records
# --------------------------------------------------------------------------------------
class PredictionStatus(str, Enum):
    """Exactly one status per prediction.

    These are deliberately not merged. An API timeout is not a model reasoning failure, and
    a malformed response is not necessarily an incorrect visual interpretation. Pooling them
    would let a model with poor answer coverage look competitive on the few answers it
    produced.
    """

    CORRECT = "correct"
    INCORRECT = "incorrect"
    ABSTAINED = "abstained"
    """The model declined to answer. A deliberate refusal, not a parse failure."""
    UNPARSEABLE = "unparseable"
    """A response arrived but could not be mapped onto an option."""
    TIMEOUT = "timeout"
    UNSUPPORTED = "unsupported"
    """The adapter cannot perform this task at all (capability mismatch)."""
    PROVIDER_ERROR = "provider_error"
    SKIPPED = "skipped"
    """The model was not run (no credentials). Never scored as zero."""


class Prediction(BaseModel):
    model_config = ConfigDict(frozen=True)

    task_id: str
    model: str
    run_id: str | None = None
    dataset_version: str | None = None
    dataset_fingerprint: str | None = None
    reference_answer: str | None = None
    status: PredictionStatus
    predicted_answer: str | None = None
    raw_response: str | None = None
    latency_ms: float | None = None
    error: str | None = None
    confidence: float | None = None
    cost_usd: float | None = None
    input_mode: InputMode | None = None
    """What the model actually received. Stamped by the adapter from its declaration."""
    metadata: dict[str, Any] = Field(default_factory=dict)

    @property
    def is_scorable(self) -> bool:
        return self.status in (PredictionStatus.CORRECT, PredictionStatus.INCORRECT)

    @property
    def is_infrastructure_failure(self) -> bool:
        """A failure of the harness or provider, not of the model's visual reasoning."""
        return self.status in (
            PredictionStatus.TIMEOUT,
            PredictionStatus.PROVIDER_ERROR,
            PredictionStatus.UNSUPPORTED,
            PredictionStatus.SKIPPED,
        )


class ModelMetadata(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    provider: str
    model_id: str | None = None
    supports_question_conditioning: bool = True
    notes: str = ""
    pricing_per_million_input: float | None = None
    pricing_per_million_output: float | None = None
    capabilities: dict[str, Any] | None = None
    """The adapter's full capability declaration, so a report can state what it received."""
