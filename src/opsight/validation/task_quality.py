"""Task-quality validation.

A task is valid only when all of the following hold:

1. the answer is derivable from the scenario (the oracle produced it);
2. the same answer is derivable from the *rendered DOM* (the evidence is visible);
3. every declared evidence region exists, is visible and lies inside the image;
4. the question text does not leak the answer;
5. exactly one option is correct and all options are distinct;
6. the image exists and its hash matches the manifest.

Checks 2 and 3 are what make this an independent validation rather than a self-consistency
check: they read the painted page, not the generator's intent.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from datetime import datetime, timezone

from ..schemas import (
    Family,
    RenderManifest,
    Scenario,
    TaskPackage,
)
from .evidence import EvidenceError, view_from_manifest


@dataclass
class ValidationIssue:
    code: str
    message: str
    severity: str = "error"  # error | warning


@dataclass
class ValidationResult:
    task_id: str
    valid: bool
    issues: list[ValidationIssue] = field(default_factory=list)
    checks_run: list[str] = field(default_factory=list)
    executions: list[dict] = field(default_factory=list)
    raster: dict | None = None

    def start(self, check_id: str) -> None:
        self.checks_run.append(check_id)
        self.executions.append({"id": check_id, "version": "2.0.0", "executed_at": datetime.now(timezone.utc).isoformat()})

    def finish(self) -> None:
        from .registry import CHECKS
        descriptors = {check["id"]: check for check in CHECKS}
        for execution in self.executions:
            codes = descriptors[execution["id"]]["codes"]
            issues = [issue for issue in self.issues if any(issue.code.startswith(code) for code in codes)]
            execution["result"] = "failed" if any(i.severity == "error" for i in issues) else "needs_review" if issues else "passed"
            execution["issues"] = [i.code for i in issues]

    def add(self, code: str, message: str, severity: str = "error") -> None:
        self.issues.append(ValidationIssue(code=code, message=message, severity=severity))
        if severity == "error":
            self.valid = False

    @property
    def errors(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == "error"]

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == "warning"]


def _normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9.]", "", text.strip().lower())


def validate_package(
    package: TaskPackage,
    scenario: Scenario,
    *,
    image_root: Path | None = None,
    crop_dir: Path | None = None,
) -> ValidationResult:
    result = ValidationResult(task_id=package.task.task_id, valid=True)
    task = package.task
    truth = package.ground_truth

    # -- 1. option integrity ------------------------------------------------------
    result.start("option_integrity")
    if len(task.options) != 4:
        result.add("option_count", f"expected 4 options, found {len(task.options)}")
    if len(set(task.options)) != len(task.options):
        result.add("option_duplicate", "options are not unique")
    if truth.correct_answer not in task.options:
        result.add("answer_missing", "correct answer is not among the options")
    if task.options.count(truth.correct_answer) != 1:
        result.add("answer_ambiguous", "correct answer appears more than once")
    # -- 2. answer not leaked by the question text --------------------------------
    result.start("answer_leakage")
    question_norm = _normalize(task.question)
    answer_norm = _normalize(truth.correct_answer)
    if answer_norm and answer_norm in question_norm:
        result.add("answer_leak", "the question text contains the correct answer")

    # -- 3. evidence regions exist, are visible and inside the image --------------
    result.start("evidence_regions")
    manifest = package.render_manifest
    if not package.evidence.evidence_regions:
        result.add("evidence_missing", "the task declares no evidence regions")
    for region in package.evidence.evidence_regions:
        element = manifest.find(region.element_id)
        if element is None:
            result.add("evidence_missing", f"evidence element {region.element_id} was not rendered")
            continue
        if not element.visible:
            result.add("evidence_invisible", f"evidence element {region.element_id} is not visible")
        if element.occlusion_fraction is not None and element.occlusion_fraction > 0.2:
            result.add("evidence_occluded", f"evidence element {region.element_id} is covered at sampled points")
        if element.clipped:
            result.add("evidence_clipped", f"evidence element {region.element_id} is clipped")
        if element.font_size_px is not None and element.kind == "text" and element.font_size_px < 6:
            result.add("evidence_text_tiny", f"evidence text {region.element_id} is below 6px")
        left, top, right, bottom = region.bbox_normalized
        if not (0.0 <= left < right <= 1.0 and 0.0 <= top < bottom <= 1.0):
            result.add(
                "evidence_outside_image",
                f"evidence element {region.element_id} bbox {region.bbox_normalized} is outside the image",
            )
        if (right - left) * (bottom - top) < 1e-6:
            result.add("evidence_degenerate", f"evidence element {region.element_id} has zero area")

    # -- 4. independent re-derivation from the rendered DOM -----------------------
    result.start("dom_rederivation")
    try:
        rendered_view = view_from_manifest(manifest)
    except EvidenceError as exc:
        result.add("dom_unreadable", f"rendered DOM cannot be read back: {exc}")
        rendered_view = None

    if rendered_view is not None:
        _check_rederivation(package, scenario, rendered_view, result)

    # -- 5. image exists and hash matches ----------------------------------------
    result.start("image_hash")
    image_path = Path(task.image_path)
    if image_root is not None and not image_path.is_absolute():
        image_path = image_root / image_path
    if not image_path.exists():
        result.add("image_missing", f"image not found at {image_path}")
    else:
        digest = hashlib.sha256(image_path.read_bytes()).hexdigest()
        if digest != package.manifest.image_sha256:
            result.add("image_hash_mismatch", "image hash does not match the manifest")

        # -- 6. raster legibility -------------------------------------------------
        # The DOM check proves the fact exists in the page. This proves it is legible in
        # the screenshot. A failure here is a warning, not an error: a raster heuristic is
        # weaker evidence than the DOM re-derivation, so it flags for review rather than
        # rejecting a task the oracle can still answer.
        result.start("raster_legibility")
        try:
            from .raster import validate_raster

            report = validate_raster(
                task.task_id,
                image_path,
                package.evidence.evidence_regions,
                crop_dir=crop_dir,
            )
            result.raster = report.as_dict()
            for region in report.regions:
                if region.needs_review:
                    result.add(
                        "raster_needs_review",
                        f"evidence {region.element_id}: {'; '.join(region.reasons)}",
                        severity="warning",
                    )
        except (OSError, ValueError) as exc:
            result.add(
                "raster_unavailable",
                f"raster validation could not run: {exc}",
            )

    result.finish()
    return result


def _check_rederivation(package: TaskPackage, scenario: Scenario, rendered_view, result: ValidationResult) -> None:
    """Re-run the task's own oracle against the DOM-derived view."""
    from ..questions import oracle
    from ..schemas import Metric

    template = package.ground_truth.template
    truth = package.ground_truth.correct_answer
    scenario_view = scenario.view()

    try:
        recomputed = _recompute(template, rendered_view, scenario_view, package)
    except (ValueError, KeyError) as exc:
        result.add(
            "dom_answer_unavailable",
            f"the rendered DOM does not support this question: {exc}",
        )
        return

    if recomputed is None:
        result.add("dom_answer_unavailable", "could not recompute the answer from the rendered DOM")
        return

    if _normalize(recomputed) != _normalize(truth):
        result.add(
            "dom_answer_mismatch",
            f"scenario answer is {truth!r} but the rendered DOM implies {recomputed!r}",
        )


def _recompute(template: str, view, scenario_view, package: TaskPackage) -> str | None:
    """Dispatch to the oracle function that produced this task's answer.

    The parameters are recovered from the question text and the scenario, so the check is
    genuinely re-deriving the answer rather than replaying a stored value.
    """
    from ..questions import oracle
    from ..schemas import Metric

    question = package.task.question
    metric = _metric_from_question(question)

    if template == "highest_metric" and metric:
        return oracle.highest_metric_equipment(view, metric).value
    if template == "exact_reading" and metric:
        equipment_id = _equipment_from_question(question, view)
        return oracle.exact_reading(view, equipment_id, metric).value
    if template == "alarm_equipment":
        return oracle.alarm_equipment(view, "CRITICAL").value
    if template == "exceeds_critical" and metric:
        return oracle.exceeds_critical(view, metric).value
    if template == "warning_band" and metric:
        return oracle.in_warning_band(view, metric).value
    if template == "status_inconsistent":
        return oracle.status_inconsistent(view).value
    if template == "largest_trend" and metric:
        return oracle.largest_trend_change(view, metric).value
    if template == "highest_chart_current" and metric:
        return oracle.highest_chart_current(view, metric).value
    if template == "decreasing_series" and metric:
        return oracle.decreasing_series(view, metric).value
    if template == "production_leader":
        return oracle.production_leader(view).value
    if template == "alarm_temperature":
        return oracle.alarm_equipment_temperature(view, "CRITICAL").value
    if template == "vibration_with_maintenance":
        return oracle.highest_vibration_with_maintenance(view).value
    if template == "alarm_line":
        return oracle.alarm_line(view, "CRITICAL").value
    if template == "schematic_neighbour":
        equipment_id = _equipment_from_question(question, view)
        return oracle.schematic_neighbour(view, equipment_id, "before").value
    if template == "schematic_position":
        position = _position_from_question(question)
        return oracle.schematic_position(view, position).value
    if template == "between_equipment":
        left, right = _pair_from_question(question, view)
        return oracle.between_equipment(view, left, right).value
    if template == "anomaly_equipment":
        return oracle.anomaly_equipment(view).value
    if template == "anomaly_displayed":
        return oracle.anomaly_displayed_status(view).value
    if template == "anomaly_implied":
        return oracle.anomaly_implied_status(view).value
    return None


def _metric_from_question(question: str):
    from ..schemas import Metric

    lowered = question.lower()
    for metric in Metric:
        if metric.value in lowered:
            return metric
    return None


def _equipment_from_question(question: str, view) -> str:
    """Find the equipment identifier a question names.

    Identifiers are matched against the scenario's own ID set with word boundaries, so a
    question that names a machine only in the schematic (where the card may be absent)
    still resolves, and a prefix of another identifier is not matched by accident.
    """
    matches = [
        equipment_id
        for equipment_id in view.ids()
        if re.search(rf"(?<![\w-]){re.escape(equipment_id)}(?![\w-])", question)
    ]
    if not matches:
        raise ValueError("question does not name an equipment identifier")
    return max(matches, key=len)


def _position_from_question(question: str) -> int:
    match = re.search(r"position\s+(\d+)", question, re.IGNORECASE)
    if not match:
        raise ValueError("question does not state a position")
    return int(match.group(1))


def _pair_from_question(question: str, view) -> tuple[str, str]:
    """Find the two equipment identifiers a 'between' question names.

    Matching uses word boundaries so an identifier that is a prefix of another cannot be
    counted twice.
    """
    found = [
        equipment_id
        for equipment_id in view.ids()
        if re.search(rf"(?<![\w-]){re.escape(equipment_id)}(?![\w-])", question)
    ]
    if len(found) != 2:
        raise ValueError(f"expected two equipment identifiers in the question, found {found}")
    return found[0], found[1]
