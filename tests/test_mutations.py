"""Mutation testing: the validator must detect every deliberate break."""

from __future__ import annotations

import pytest

from opsight.questions import build_tasks
from opsight.renderer import render_scenario
from opsight.validation.mutation import MUTATIONS, mutation_summary, run_mutations

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def sample(scenario, tmp_path_factory):
    directory = tmp_path_factory.mktemp("mutation")
    manifest = render_scenario(scenario, directory)
    result = build_tasks(scenario, manifest, tasks_per_scenario=6)
    return scenario, result.packages[0]


def test_every_mutation_is_detected(sample):
    scenario, package = sample
    results = run_mutations(package, scenario)
    summary = mutation_summary(results)
    assert summary["survived"] == 0, f"surviving mutations: {summary['survivors']}"


def test_mutation_count_matches_the_registry(sample):
    scenario, package = sample
    results = run_mutations(package, scenario)
    assert len(results) == len(MUTATIONS)


def test_unmutated_package_is_valid(sample):
    from opsight.validation.task_quality import validate_package

    scenario, package = sample
    assert validate_package(package, scenario).valid


def test_rendered_value_mutation_is_caught_by_the_dom_check(sample):
    """The DOM re-derivation check must be the thing that catches a painted-value change."""
    scenario, package = sample
    results = {result.name: result for result in run_mutations(package, scenario)}
    rendered = results["rendered_value_corrupted"]
    assert rendered.detected
    assert any(code.startswith("dom_") for code in rendered.codes)