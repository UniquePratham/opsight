"""Task assembly.

The factory turns a scenario into a set of tasks.  It guarantees:

* every family is attempted, and a family that cannot produce a well-posed question is
  skipped rather than faked;
* options are shuffled with a reproducible stream, so option order carries no signal;
* the task ID, filename and public metadata never encode the answer;
* exactly one option is correct.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..generator.seed import SeedStream
from ..schemas import (
    AnswerType,
    Difficulty,
    EvidenceDocument,
    EvidenceRegion,
    Family,
    GroundTruth,
    RenderManifest,
    Scenario,
    Task,
    TaskManifest,
    TaskPackage,
)
from .templates import TEMPLATES, TEMPLATES_BY_FAMILY, QuestionTemplate, TemplateContext, TemplateRejected


@dataclass(frozen=True)
class FactoryResult:
    packages: list[TaskPackage]
    rejected: list[tuple[str, str]]  # (template name, reason)


def _shuffle_options(stream: SeedStream, correct: str, distractors: list[str]) -> list[str]:
    options = [correct, *distractors]
    stream.shuffle(options)
    return options


def _resolve_evidence(manifest: RenderManifest, specs) -> list[EvidenceRegion]:
    regions: list[EvidenceRegion] = []
    for spec in specs:
        element = manifest.find(spec.element_id)
        if element is None:
            raise TemplateRejected(f"evidence element {spec.element_id} was not rendered")
        if not element.visible:
            raise TemplateRejected(f"evidence element {spec.element_id} is not visible")
        if element.clipped or (element.occlusion_fraction is not None and element.occlusion_fraction > 0.2):
            raise TemplateRejected(f"evidence element {spec.element_id} is clipped or covered")
        regions.append(
            EvidenceRegion(
                element_id=spec.element_id,
                bbox_normalized=element.bbox_normalized,
                description=spec.description,
            )
        )
    return regions


def build_tasks(
    scenario: Scenario,
    manifest: RenderManifest,
    *,
    tasks_per_scenario: int = 3,
    families: tuple[Family, ...] | None = None,
    templates: tuple[str, ...] | None = None,
    split: str = "test",
    start_index: int = 1,
) -> FactoryResult:
    """Build up to ``tasks_per_scenario`` tasks, one per distinct family where possible.

    ``templates`` pins the candidate set to specific template names, which is what the
    counterfactual check needs: it must re-run the *same* template against mutated evidence.
    """
    view = scenario.view()
    stream = SeedStream(scenario.seed, f"tasks:{scenario.scenario_id}")
    wanted = families or tuple(Family)

    # Order families by a shuffled stream so a scenario does not always lead with OCR.
    family_order = list(wanted)
    stream.shuffle(family_order)

    packages: list[TaskPackage] = []
    rejected: list[tuple[str, str]] = []
    used_templates: set[str] = set()

    for family in family_order:
        if len(packages) >= tasks_per_scenario:
            break
        candidates = [t for t in TEMPLATES_BY_FAMILY.get(family, []) if t.name not in used_templates]
        if templates is not None:
            candidates = [t for t in candidates if t.name in templates]
        stream.shuffle(candidates)
        for template in candidates:
            if len(packages) >= tasks_per_scenario:
                break
            try:
                package = _build_one(
                    scenario,
                    manifest,
                    view,
                    template,
                    stream,
                    split=split,
                    task_index=start_index + len(packages),
                )
            except TemplateRejected as exc:
                rejected.append((template.name, str(exc)))
                continue
            packages.append(package)
            used_templates.add(template.name)
            break

    return FactoryResult(packages=packages, rejected=rejected)


def _build_one(
    scenario: Scenario,
    manifest: RenderManifest,
    view,
    template: QuestionTemplate,
    stream: SeedStream,
    *,
    split: str,
    task_index: int,
) -> TaskPackage:
    context = TemplateContext(
        view=view,
        stream=stream.fork(template.name),
        scenario_id=scenario.scenario_id,
        task_index=task_index,
        rendered_elements=frozenset(manifest.ids()),
        rendered_chart_kinds={
            element.element_id: (element.chart_kind or "line")
            for element in manifest.elements
            if element.kind == "chart"
        },
    )
    output = template.render(context)

    options = _shuffle_options(stream.fork(f"options:{template.name}"), output.correct_answer, output.distractors)
    if len(options) != 4:
        raise TemplateRejected(f"{template.name} produced {len(options)} options, expected 4")
    if options.count(output.correct_answer) != 1:
        raise TemplateRejected(f"{template.name} produced an ambiguous option set")

    evidence_regions = _resolve_evidence(manifest, output.evidence)

    task_id = f"{scenario.scenario_id}-T{task_index:02d}"
    task = Task(
        task_id=task_id,
        scenario_id=scenario.scenario_id,
        family=template.family,
        template=template.name,
        question=output.question,
        options=options,
        answer_type=AnswerType.MULTIPLE_CHOICE,
        difficulty=output.difficulty,
        image_path=manifest.image_path,
        layout=scenario.layout,
        theme=scenario.theme,
        complexity=scenario.complexity,
        resolution=scenario.resolution,
        requires_cross_panel=output.requires_cross_panel or template.requires_cross_panel,
        distractor_count=len(output.distractors),
    )
    ground_truth = GroundTruth(
        task_id=task_id,
        scenario_id=scenario.scenario_id,
        correct_answer=output.correct_answer,
        canonical_answer=output.correct_answer.strip().lower(),
        calculation_trace=output.trace,
        difficulty=output.difficulty,
        family=template.family,
        template=template.name,
    )
    evidence = EvidenceDocument(
        task_id=task_id,
        scenario_id=scenario.scenario_id,
        evidence_regions=evidence_regions,
        required_elements=[spec.element_id for spec in output.evidence],
    )
    task_manifest = TaskManifest(
        task_id=task_id,
        scenario_id=scenario.scenario_id,
        seed=scenario.seed,
        generator_version=scenario.generator_version,
        renderer_version=manifest.renderer_version,
        image_sha256=manifest.image_sha256,
        config_hash=scenario.config_hash(),
        timestamp=scenario.timestamp,
        split=split,
    )
    return TaskPackage(
        task=task,
        ground_truth=ground_truth,
        evidence=evidence,
        manifest=task_manifest,
        render_manifest=manifest,
    )
