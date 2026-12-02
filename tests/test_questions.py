"""Question factory tests: option integrity, no leakage, deterministic output."""

from __future__ import annotations

import pytest

from opsight.questions import TEMPLATES, build_tasks
from opsight.questions.templates import TemplateContext, TemplateRejected
from opsight.schemas import Family


def test_every_template_declares_a_family_and_difficulty():
    for template in TEMPLATES:
        assert isinstance(template.family, Family)
        assert template.difficulty is not None
        assert template.description


def test_template_names_are_unique():
    names = [template.name for template in TEMPLATES]
    assert len(names) == len(set(names))


def test_all_six_families_have_at_least_one_template():
    families = {template.family for template in TEMPLATES}
    assert families == set(Family)


def test_templates_reject_rather_than_crash_on_unsupported_scenarios(plain_scenario):
    """A scenario with no anomaly must not produce anomaly questions, and must not raise."""
    from opsight.renderer import render_scenario
    from pathlib import Path
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        manifest = render_scenario(plain_scenario, Path(tmp))
        result = build_tasks(plain_scenario, manifest, tasks_per_scenario=6)
    assert result.packages
    assert all(p.task.family is not Family.ANOMALY_DETECTION for p in result.packages)


def test_options_are_unique_and_contain_exactly_one_answer(scenario):
    from opsight.renderer import render_scenario
    from pathlib import Path
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        manifest = render_scenario(scenario, Path(tmp))
        result = build_tasks(scenario, manifest, tasks_per_scenario=6)

    for package in result.packages:
        assert len(package.task.options) == 4
        assert len(set(package.task.options)) == 4
        assert package.task.options.count(package.ground_truth.correct_answer) == 1


def test_question_never_contains_its_own_answer(scenario):
    from opsight.renderer import render_scenario
    from pathlib import Path
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        manifest = render_scenario(scenario, Path(tmp))
        result = build_tasks(scenario, manifest, tasks_per_scenario=6)

    for package in result.packages:
        assert package.ground_truth.correct_answer.lower() not in package.task.question.lower()


def test_task_ids_do_not_encode_the_answer(scenario):
    from opsight.renderer import render_scenario
    from pathlib import Path
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        manifest = render_scenario(scenario, Path(tmp))
        result = build_tasks(scenario, manifest, tasks_per_scenario=6)

    for package in result.packages:
        assert package.ground_truth.correct_answer not in package.task.task_id


def test_task_generation_is_deterministic(scenario):
    from opsight.renderer import render_scenario
    from pathlib import Path
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        manifest = render_scenario(scenario, Path(tmp))
        first = build_tasks(scenario, manifest, tasks_per_scenario=6)
        second = build_tasks(scenario, manifest, tasks_per_scenario=6)

    assert [p.task.model_dump() for p in first.packages] == [p.task.model_dump() for p in second.packages]
    assert [p.ground_truth.model_dump() for p in first.packages] == [
        p.ground_truth.model_dump() for p in second.packages
    ]


def test_option_order_varies_between_tasks(scenario):
    """Option order must not be a constant, or position alone would leak the answer."""
    from opsight.renderer import render_scenario
    from pathlib import Path
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        manifest = render_scenario(scenario, Path(tmp))
        result = build_tasks(scenario, manifest, tasks_per_scenario=6)

    positions = {p.task.options.index(p.ground_truth.correct_answer) for p in result.packages}
    assert len(positions) > 1


def test_evidence_regions_resolve_to_rendered_elements(scenario):
    from opsight.renderer import render_scenario
    from pathlib import Path
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        manifest = render_scenario(scenario, Path(tmp))
        result = build_tasks(scenario, manifest, tasks_per_scenario=6)

    rendered = manifest.ids()
    for package in result.packages:
        for region in package.evidence.evidence_regions:
            assert region.element_id in rendered


def test_template_rejects_when_evidence_is_not_rendered(scenario):
    """A chart question must be rejected when the layout does not paint that chart."""
    from opsight.questions.templates import _build_largest_trend

    context = TemplateContext(
        view=scenario.view(),
        stream=__import__("opsight.generator.seed", fromlist=["SeedStream"]).SeedStream(1, "t"),
        scenario_id=scenario.scenario_id,
        task_index=1,
        rendered_elements=frozenset({"panel-equipment"}),
    )
    with pytest.raises(TemplateRejected):
        _build_largest_trend(context)
