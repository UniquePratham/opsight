"""Question template framework.

A template declares what it needs, how to phrase the question, how to compute the answer,
how to build distractors and which evidence it depends on.  The factory tries templates in
order and *rejects* any that cannot produce a well-posed question for the scenario, so a
scenario with no anomaly simply yields no anomaly questions rather than a broken one.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from ..generator.seed import SeedStream
from ..schemas import (
    Difficulty,
    EvidenceSpec,
    Family,
    Metric,
    ScenarioView,
    Task,
)
from . import oracle
from .distractors import (
    equipment_distractors,
    ensure_unique,
    numeric_distractors,
    text_distractors,
)


class TemplateRejected(Exception):
    """Raised when a template cannot produce a well-posed question for this scenario."""


@dataclass(frozen=True)
class TemplateContext:
    view: ScenarioView
    stream: SeedStream
    scenario_id: str
    task_index: int
    # Element IDs actually painted by this dashboard's layout.
    rendered_elements: frozenset[str] = frozenset()
    # Chart element ID -> chart kind ("line" or "bar"), for charts the layout painted.
    rendered_chart_kinds: dict[str, str] = field(default_factory=dict)

    def require_rendered(self, element_id: str) -> None:
        """Reject a template whose evidence is not painted by this layout."""
        if self.rendered_elements and element_id not in self.rendered_elements:
            raise TemplateRejected(f"layout does not render {element_id}")


@dataclass(frozen=True)
class TemplateOutput:
    question: str
    correct_answer: str
    distractors: list[str]
    trace: list[str]
    evidence: list[EvidenceSpec]
    difficulty: Difficulty
    requires_cross_panel: bool = False


@dataclass(frozen=True)
class QuestionTemplate:
    name: str
    family: Family
    difficulty: Difficulty
    build: Callable[[TemplateContext], TemplateOutput]
    requires_cross_panel: bool = False
    description: str = ""

    def render(self, context: TemplateContext) -> TemplateOutput:
        try:
            output = self.build(context)
        except TemplateRejected:
            raise
        except (ValueError, KeyError) as exc:
            # An oracle that cannot produce a unique answer means the scenario does not
            # support this question.  That is a rejection, not a pipeline failure.
            raise TemplateRejected(f"{self.name}: {exc}") from exc
        if not output.question.strip():
            raise TemplateRejected(f"{self.name} produced an empty question")
        if output.correct_answer in output.distractors:
            raise TemplateRejected(f"{self.name} produced a distractor equal to the answer")
        if len(set(output.distractors)) != len(output.distractors):
            raise TemplateRejected(f"{self.name} produced duplicate distractors")
        if not output.evidence:
            raise TemplateRejected(f"{self.name} declared no evidence")
        return output


def _metric_phrase(metric: Metric) -> str:
    return {
        Metric.TEMPERATURE: "temperature",
        Metric.PRESSURE: "pressure",
        Metric.VIBRATION: "vibration",
        Metric.CURRENT: "current",
        Metric.POWER: "power",
    }[metric]


def _pick_metric(stream: SeedStream, allowed: tuple[Metric, ...] = tuple(Metric)) -> Metric:
    return stream.choice(list(allowed))


# --------------------------------------------------------------------------------------
# Family A: OCR and equipment identification
# --------------------------------------------------------------------------------------
def _build_highest_metric(context: TemplateContext) -> TemplateOutput:
    metric = _pick_metric(context.stream, (Metric.TEMPERATURE, Metric.PRESSURE, Metric.VIBRATION))
    answer = oracle.highest_metric_equipment(context.view, metric)
    distractors = equipment_distractors(context.view, context.stream, answer.value, 3)
    return TemplateOutput(
        question=f"Which equipment identifier shows the highest {_metric_phrase(metric)} reading?",
        correct_answer=answer.value,
        distractors=distractors,
        trace=answer.trace,
        evidence=[
            EvidenceSpec(
                element_id=f"equip-{e.id}-{metric.value}",
                description=f"{e.id} {_metric_phrase(metric)} reading",
            )
            for e in context.view.equipment
        ],
        difficulty=Difficulty.EASY,
    )


def _build_exact_reading(context: TemplateContext) -> TemplateOutput:
    metric = _pick_metric(context.stream, (Metric.TEMPERATURE, Metric.PRESSURE, Metric.VIBRATION))
    target = context.stream.choice(context.view.equipment)
    answer = oracle.exact_reading(context.view, target.id, metric)
    distractors = numeric_distractors(context.view, context.stream, metric, target.readings[metric], 3)
    return TemplateOutput(
        question=(
            f"What is the exact displayed {_metric_phrase(metric)} for {target.id}? "
            f"Answer in {context.view.thresholds[metric].unit}."
        ),
        correct_answer=answer.value,
        distractors=distractors,
        trace=answer.trace,
        evidence=[
            EvidenceSpec(
                element_id=f"equip-{target.id}-{metric.value}",
                description=f"{target.id} {_metric_phrase(metric)} reading",
            )
        ],
        difficulty=Difficulty.EASY,
    )


def _build_alarm_equipment(context: TemplateContext) -> TemplateOutput:
    severities = {a.severity.value for a in context.view.alarms}
    if "CRITICAL" not in severities:
        raise TemplateRejected("no critical alarm")
    answer = oracle.alarm_equipment(context.view, "CRITICAL")
    distractors = equipment_distractors(context.view, context.stream, answer.value, 3)
    return TemplateOutput(
        question="Which equipment identifier is named in the critical alarm?",
        correct_answer=answer.value,
        distractors=distractors,
        trace=answer.trace,
        evidence=[
            EvidenceSpec(element_id="alarm-0-equipment", description="Equipment named in the critical alarm"),
            EvidenceSpec(element_id="panel-alarms", description="Alarm panel"),
        ],
        difficulty=Difficulty.EASY,
    )


# --------------------------------------------------------------------------------------
# Family B: threshold and status reasoning
# --------------------------------------------------------------------------------------
def _build_exceeds_critical(context: TemplateContext) -> TemplateOutput:
    metric = _pick_metric(context.stream, (Metric.TEMPERATURE, Metric.PRESSURE, Metric.VIBRATION))
    answer = oracle.exceeds_critical(context.view, metric)
    distractors = equipment_distractors(context.view, context.stream, answer.value, 3)
    return TemplateOutput(
        question=(
            f"Using the displayed alarm thresholds, which equipment is at or above the "
            f"critical {_metric_phrase(metric)} threshold?"
        ),
        correct_answer=answer.value,
        distractors=distractors,
        trace=answer.trace,
        evidence=[
            EvidenceSpec(
                element_id=f"threshold-{metric.value}-critical",
                description=f"Critical {_metric_phrase(metric)} threshold",
            ),
            *[
                EvidenceSpec(
                    element_id=f"equip-{e.id}-{metric.value}",
                    description=f"{e.id} {_metric_phrase(metric)} reading",
                )
                for e in context.view.equipment
            ],
        ],
        difficulty=Difficulty.MEDIUM,
    )


def _build_warning_band(context: TemplateContext) -> TemplateOutput:
    metric = _pick_metric(context.stream, (Metric.TEMPERATURE, Metric.PRESSURE, Metric.VIBRATION))
    answer = oracle.in_warning_band(context.view, metric)
    distractors = equipment_distractors(context.view, context.stream, answer.value, 3)
    return TemplateOutput(
        question=(
            f"Which equipment is above its warning {_metric_phrase(metric)} threshold but "
            f"below its critical threshold?"
        ),
        correct_answer=answer.value,
        distractors=distractors,
        trace=answer.trace,
        evidence=[
            EvidenceSpec(
                element_id=f"threshold-{metric.value}-warning",
                description=f"Warning {_metric_phrase(metric)} threshold",
            ),
            EvidenceSpec(
                element_id=f"threshold-{metric.value}-critical",
                description=f"Critical {_metric_phrase(metric)} threshold",
            ),
            *[
                EvidenceSpec(
                    element_id=f"equip-{e.id}-{metric.value}",
                    description=f"{e.id} {_metric_phrase(metric)} reading",
                )
                for e in context.view.equipment
            ],
        ],
        difficulty=Difficulty.HARD,
    )


def _build_status_inconsistent(context: TemplateContext) -> TemplateOutput:
    answer = oracle.status_inconsistent(context.view)
    distractors = equipment_distractors(context.view, context.stream, answer.value, 3)
    return TemplateOutput(
        question=(
            "Which equipment displays a status label that is inconsistent with its own "
            "readings and the displayed thresholds?"
        ),
        correct_answer=answer.value,
        distractors=distractors,
        trace=answer.trace,
        evidence=[
            EvidenceSpec(element_id=f"equip-{answer.value}-status", description="Displayed status label"),
            *[
                EvidenceSpec(
                    element_id=f"equip-{answer.value}-{metric.value}",
                    description=f"{answer.value} {_metric_phrase(metric)} reading",
                )
                for metric in (Metric.TEMPERATURE, Metric.PRESSURE, Metric.VIBRATION)
            ],
            EvidenceSpec(element_id="panel-thresholds", description="Alarm threshold table"),
        ],
        difficulty=Difficulty.HARD,
    )


# --------------------------------------------------------------------------------------
# Family C: chart and trend
# --------------------------------------------------------------------------------------
def _build_largest_trend(context: TemplateContext) -> TemplateOutput:
    metric = _pick_metric(context.stream, (Metric.TEMPERATURE, Metric.PRESSURE, Metric.VIBRATION))
    context.require_rendered("chart-multi-" + metric.value)
    # A bar chart plots one value per machine, so a trend question needs a line chart.
    if context.rendered_chart_kinds.get("chart-multi-" + metric.value) == "bar":
        raise TemplateRejected(f"chart-multi-{metric.value} is a bar chart, not a trend")
    answer = oracle.largest_trend_change(context.view, metric)
    distractors = equipment_distractors(context.view, context.stream, answer.value, 3)
    return TemplateOutput(
        question=(
            f"In the {_metric_phrase(metric)} history chart, which equipment shows the "
            f"largest increase from the first plotted point to the last?"
        ),
        correct_answer=answer.value,
        distractors=distractors,
        trace=answer.trace,
        evidence=[
            EvidenceSpec(element_id="chart-multi-" + metric.value, description=f"{metric.value} history chart"),
        ],
        difficulty=Difficulty.HARD,
    )

def _build_highest_chart_current(context: TemplateContext) -> TemplateOutput:
    metric = _pick_metric(context.stream, (Metric.TEMPERATURE, Metric.PRESSURE, Metric.VIBRATION))
    context.require_rendered("chart-multi-" + metric.value)
    answer = oracle.highest_chart_current(context.view, metric)
    distractors = equipment_distractors(context.view, context.stream, answer.value, 3)
    return TemplateOutput(
        question=(
            f"In the {_metric_phrase(metric)} history chart, which equipment has the highest "
            f"current value at the rightmost plotted point?"
        ),
        correct_answer=answer.value,
        distractors=distractors,
        trace=answer.trace,
        evidence=[
            EvidenceSpec(element_id="chart-multi-" + metric.value, description=f"{metric.value} history chart"),
        ],
        difficulty=Difficulty.MEDIUM,
    )


def _build_decreasing_series(context: TemplateContext) -> TemplateOutput:
    metric = _pick_metric(context.stream, (Metric.TEMPERATURE, Metric.PRESSURE, Metric.VIBRATION))
    context.require_rendered("chart-multi-" + metric.value)
    answer = oracle.decreasing_series(context.view, metric)
    distractors = equipment_distractors(context.view, context.stream, answer.value, 3)
    return TemplateOutput(
        question=(
            f"In the {_metric_phrase(metric)} history chart, which equipment's series is "
            f"decreasing across the plotted window?"
        ),
        correct_answer=answer.value,
        distractors=distractors,
        trace=answer.trace,
        evidence=[
            EvidenceSpec(element_id="chart-multi-" + metric.value, description=f"{metric.value} history chart"),
        ],
        difficulty=Difficulty.MEDIUM,
    )


def _build_production_leader(context: TemplateContext) -> TemplateOutput:
    answer = oracle.production_leader(context.view)
    lines = [p.line for p in context.view.production if p.line != answer.value]
    if len(lines) < 3:
        raise TemplateRejected("not enough production lines for distractors")
    return TemplateOutput(
        question="Which production line has produced the highest number of units?",
        correct_answer=answer.value,
        distractors=context.stream.sample(lines, 3),
        trace=answer.trace,
        evidence=[EvidenceSpec(element_id="panel-production", description="Production summary table")],
        difficulty=Difficulty.EASY,
    )


# --------------------------------------------------------------------------------------
# Family D: cross-panel relationship
# --------------------------------------------------------------------------------------
def _build_alarm_temperature(context: TemplateContext) -> TemplateOutput:
    severities = {a.severity.value for a in context.view.alarms}
    if "CRITICAL" not in severities:
        raise TemplateRejected("no critical alarm")
    answer = oracle.alarm_equipment_temperature(context.view, "CRITICAL")
    equipment_id = oracle.alarm_equipment(context.view, "CRITICAL").value
    distractors = numeric_distractors(
        context.view,
        context.stream,
        Metric.TEMPERATURE,
        context.view.by_id(equipment_id).readings[Metric.TEMPERATURE],
        3,
    )
    return TemplateOutput(
        question=(
            "The critical alarm names one piece of equipment. What is that equipment's "
            "current temperature in \u00b0C?"
        ),
        correct_answer=answer.value,
        distractors=distractors,
        trace=answer.trace,
        evidence=[
            EvidenceSpec(element_id="alarm-0-equipment", description="Equipment named in the critical alarm"),
            EvidenceSpec(
                element_id=f"equip-{equipment_id}-temperature",
                description=f"{equipment_id} temperature reading",
            ),
        ],
        difficulty=Difficulty.HARD,
        requires_cross_panel=True,
    )


def _build_vibration_with_maintenance(context: TemplateContext) -> TemplateOutput:
    answer = oracle.highest_vibration_with_maintenance(context.view)
    distractors = equipment_distractors(context.view, context.stream, answer.value, 3)
    return TemplateOutput(
        question=(
            "Which equipment appears in the maintenance queue and also has the highest "
            "vibration reading?"
        ),
        correct_answer=answer.value,
        distractors=distractors,
        trace=answer.trace,
        evidence=[
            EvidenceSpec(element_id="panel-maintenance", description="Maintenance queue"),
            *[
                EvidenceSpec(
                    element_id=f"equip-{e.id}-vibration",
                    description=f"{e.id} vibration reading",
                )
                for e in context.view.equipment
            ],
        ],
        difficulty=Difficulty.HARD,
        requires_cross_panel=True,
    )


def _build_alarm_line(context: TemplateContext) -> TemplateOutput:
    severities = {a.severity.value for a in context.view.alarms}
    if "CRITICAL" not in severities:
        raise TemplateRejected("no critical alarm")
    answer = oracle.alarm_line(context.view, "CRITICAL")
    equipment_id = oracle.alarm_equipment(context.view, "CRITICAL").value
    lines = sorted({e.line for e in context.view.equipment if e.line != answer.value})
    if len(lines) < 3:
        raise TemplateRejected("not enough distinct production lines")
    return TemplateOutput(
        question=(
            "The equipment named in the critical alarm belongs to which production line?"
        ),
        correct_answer=answer.value,
        distractors=context.stream.sample(lines, 3),
        trace=answer.trace,
        evidence=[
            EvidenceSpec(element_id="alarm-0-equipment", description="Equipment named in the critical alarm"),
            EvidenceSpec(element_id=f"equip-{equipment_id}-line", description=f"{equipment_id} production line"),
        ],
        difficulty=Difficulty.HARD,
        requires_cross_panel=True,
    )


# --------------------------------------------------------------------------------------
# Family E: spatial and layout
# --------------------------------------------------------------------------------------
def _build_schematic_neighbour(context: TemplateContext) -> TemplateOutput:
    order = context.view.schematic_order
    if len(order) < 4:
        raise TemplateRejected("schematic too short")
    index = context.stream.randint(1, len(order) - 1)
    equipment_id = order[index]
    answer = oracle.schematic_neighbour(context.view, equipment_id, "before")
    distractors = equipment_distractors(context.view, context.stream, answer.value, 3)
    return TemplateOutput(
        question=f"In the process schematic, which equipment appears immediately before {equipment_id}?",
        correct_answer=answer.value,
        distractors=distractors,
        trace=answer.trace,
        evidence=[
            EvidenceSpec(element_id="schematic", description="Process schematic"),
            EvidenceSpec(element_id=f"schematic-node-{equipment_id}", description=f"{equipment_id} node"),
            EvidenceSpec(element_id=f"schematic-node-{answer.value}", description=f"{answer.value} node"),
        ],
        difficulty=Difficulty.MEDIUM,
    )


def _build_schematic_position(context: TemplateContext) -> TemplateOutput:
    order = context.view.schematic_order
    if len(order) < 4:
        raise TemplateRejected("schematic too short")
    position = context.stream.randint(2, min(4, len(order)))
    answer = oracle.schematic_position(context.view, position)
    distractors = equipment_distractors(context.view, context.stream, answer.value, 3)
    return TemplateOutput(
        question=f"Which equipment occupies position {position} in the process schematic, counting from the left?",
        correct_answer=answer.value,
        distractors=distractors,
        trace=answer.trace,
        evidence=[
            EvidenceSpec(element_id="schematic", description="Process schematic"),
            EvidenceSpec(element_id=f"schematic-node-{answer.value}", description=f"{answer.value} node"),
        ],
        difficulty=Difficulty.MEDIUM,
    )


def _build_between(context: TemplateContext) -> TemplateOutput:
    order = context.view.schematic_order
    if len(order) < 5:
        raise TemplateRejected("schematic too short for a between question")
    start = context.stream.randint(0, len(order) - 3)
    left, right = order[start], order[start + 2]
    answer = oracle.between_equipment(context.view, left, right)
    distractors = equipment_distractors(context.view, context.stream, answer.value, 3)
    return TemplateOutput(
        question=f"In the process schematic, which equipment appears between {left} and {right}?",
        correct_answer=answer.value,
        distractors=distractors,
        trace=answer.trace,
        evidence=[
            EvidenceSpec(element_id="schematic", description="Process schematic"),
            EvidenceSpec(element_id=f"schematic-node-{left}", description=f"{left} node"),
            EvidenceSpec(element_id=f"schematic-node-{answer.value}", description=f"{answer.value} node"),
            EvidenceSpec(element_id=f"schematic-node-{right}", description=f"{right} node"),
        ],
        difficulty=Difficulty.HARD,
    )


# --------------------------------------------------------------------------------------
# Family F: anomaly detection
# --------------------------------------------------------------------------------------
def _build_anomaly_equipment(context: TemplateContext) -> TemplateOutput:
    answer = oracle.anomaly_equipment(context.view)
    distractors = equipment_distractors(context.view, context.stream, answer.value, 3)
    return TemplateOutput(
        question=(
            "One equipment item displays a status label that contradicts its own readings. "
            "Which equipment is it?"
        ),
        correct_answer=answer.value,
        distractors=distractors,
        trace=answer.trace,
        evidence=[
            EvidenceSpec(element_id=f"equip-{answer.value}-status", description="Displayed status label"),
            EvidenceSpec(element_id="panel-thresholds", description="Alarm threshold table"),
        ],
        difficulty=Difficulty.HARD,
    )


def _build_anomaly_displayed(context: TemplateContext) -> TemplateOutput:
    answer = oracle.anomaly_displayed_status(context.view)
    others = [s for s in ("NORMAL", "WARNING", "CRITICAL") if s != answer.value]
    return TemplateOutput(
        question=(
            "For the equipment whose status label contradicts its readings, what status is "
            "actually displayed?"
        ),
        correct_answer=answer.value,
        distractors=others,
        trace=answer.trace,
        evidence=[
            EvidenceSpec(element_id=f"equip-{oracle.anomaly_equipment(context.view).value}-status",
                         description="Displayed status label"),
        ],
        difficulty=Difficulty.MEDIUM,
    )


def _build_anomaly_implied(context: TemplateContext) -> TemplateOutput:
    answer = oracle.anomaly_implied_status(context.view)
    others = [s for s in ("NORMAL", "WARNING", "CRITICAL") if s != answer.value]
    equipment_id = oracle.anomaly_equipment(context.view).value
    return TemplateOutput(
        question=(
            "For the equipment whose status label contradicts its readings, what status do "
            "its readings and the displayed thresholds imply?"
        ),
        correct_answer=answer.value,
        distractors=others,
        trace=answer.trace,
        evidence=[
            EvidenceSpec(element_id=f"equip-{equipment_id}-status", description="Displayed status label"),
            EvidenceSpec(element_id="panel-thresholds", description="Alarm threshold table"),
        ],
        difficulty=Difficulty.HARD,
    )


# --------------------------------------------------------------------------------------
# Registry
# --------------------------------------------------------------------------------------
TEMPLATES: tuple[QuestionTemplate, ...] = (
    QuestionTemplate("highest_metric", Family.OCR_IDENTIFICATION, Difficulty.EASY, _build_highest_metric,
                     description="Read every reading and find the maximum."),
    QuestionTemplate("exact_reading", Family.OCR_IDENTIFICATION, Difficulty.EASY, _build_exact_reading,
                     description="Read one exact numeric value."),
    QuestionTemplate("alarm_equipment", Family.OCR_IDENTIFICATION, Difficulty.EASY, _build_alarm_equipment,
                     description="Read the equipment named in an alarm."),
    QuestionTemplate("exceeds_critical", Family.THRESHOLD_REASONING, Difficulty.MEDIUM, _build_exceeds_critical,
                     description="Compare readings against the displayed critical threshold."),
    QuestionTemplate("warning_band", Family.THRESHOLD_REASONING, Difficulty.HARD, _build_warning_band,
                     description="Find the reading inside the warning band."),
    QuestionTemplate("status_inconsistent", Family.THRESHOLD_REASONING, Difficulty.HARD, _build_status_inconsistent,
                     description="Detect a status label that contradicts its readings."),
    QuestionTemplate("largest_trend", Family.CHART_TREND, Difficulty.HARD, _build_largest_trend,
                     description="Compare first and last points of each charted series."),
    QuestionTemplate("highest_chart_current", Family.CHART_TREND, Difficulty.MEDIUM, _build_highest_chart_current,
                     description="Read the rightmost point of each charted series."),
    QuestionTemplate("decreasing_series", Family.CHART_TREND, Difficulty.MEDIUM, _build_decreasing_series,
                     description="Identify the falling series."),
    QuestionTemplate("production_leader", Family.CHART_TREND, Difficulty.EASY, _build_production_leader,
                     description="Read the production summary table."),
    QuestionTemplate("alarm_temperature", Family.CROSS_PANEL, Difficulty.HARD, _build_alarm_temperature,
                     requires_cross_panel=True,
                     description="Join the alarm panel to the equipment panel."),
    QuestionTemplate("vibration_with_maintenance", Family.CROSS_PANEL, Difficulty.HARD,
                     _build_vibration_with_maintenance, requires_cross_panel=True,
                     description="Intersect the maintenance queue with the equipment panel."),
    QuestionTemplate("alarm_line", Family.CROSS_PANEL, Difficulty.HARD, _build_alarm_line,
                     requires_cross_panel=True,
                     description="Join the alarm panel to the equipment panel to find a line."),
    QuestionTemplate("schematic_neighbour", Family.SPATIAL_LAYOUT, Difficulty.MEDIUM, _build_schematic_neighbour,
                     description="Read adjacency in the process schematic."),
    QuestionTemplate("schematic_position", Family.SPATIAL_LAYOUT, Difficulty.MEDIUM, _build_schematic_position,
                     description="Read ordinal position in the process schematic."),
    QuestionTemplate("between_equipment", Family.SPATIAL_LAYOUT, Difficulty.HARD, _build_between,
                     description="Find the node between two named nodes."),
    QuestionTemplate("anomaly_equipment", Family.ANOMALY_DETECTION, Difficulty.HARD, _build_anomaly_equipment,
                     description="Locate the injected inconsistency."),
    QuestionTemplate("anomaly_displayed", Family.ANOMALY_DETECTION, Difficulty.MEDIUM, _build_anomaly_displayed,
                     description="Read the displayed status of the inconsistent item."),
    QuestionTemplate("anomaly_implied", Family.ANOMALY_DETECTION, Difficulty.HARD, _build_anomaly_implied,
                     description="Derive the status the readings imply."),
)
TEMPLATES_BY_FAMILY: dict[Family, list[QuestionTemplate]] = {}
for _template in TEMPLATES:
    TEMPLATES_BY_FAMILY.setdefault(_template.family, []).append(_template)
