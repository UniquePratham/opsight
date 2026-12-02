"""Generator tests: determinism, validity and constraint satisfaction."""

from __future__ import annotations

import pytest

from opsight.generator import GenerationRequest, generate_scenario, plan_requests
from opsight.generator.seed import SeedStream, derive_seed
from opsight.schemas import Complexity, Layout, Metric, Resolution, Status, Theme


def _request(seed: int = 7, scenario_id: str = "OPS-0001") -> GenerationRequest:
    return GenerationRequest(
        scenario_id=scenario_id,
        seed=seed,
        layout=Layout.GRID,
        theme=Theme.DARK,
        complexity=Complexity.MODERATE,
        resolution=Resolution(width=1440, height=900),
    )


def test_same_seed_produces_identical_scenario():
    first = generate_scenario(_request())
    second = generate_scenario(_request())
    assert first.model_dump() == second.model_dump()


def test_different_seeds_produce_different_scenarios():
    first = generate_scenario(_request(seed=7))
    second = generate_scenario(_request(seed=8))
    assert first.model_dump() != second.model_dump()


def test_equipment_identifiers_are_unique(scenario):
    ids = [equipment.id for equipment in scenario.equipment]
    assert len(ids) == len(set(ids))


def test_every_equipment_has_all_five_readings(scenario):
    for equipment in scenario.equipment:
        assert set(equipment.readings) == set(Metric)


def test_readings_are_positive(scenario):
    for equipment in scenario.equipment:
        for value in equipment.readings.values():
            assert value > 0


def test_thresholds_are_ordered(scenario):
    for threshold in scenario.thresholds.values():
        assert threshold.warning < threshold.critical


def test_status_matches_readings_unless_anomaly_injected(plain_scenario):
    for equipment in plain_scenario.equipment:
        assert equipment.status is plain_scenario.derived_status(equipment)


def test_injected_anomaly_is_recorded_and_visible(scenario):
    assert scenario.anomalies, "the fixture injects an anomaly"
    anomaly = scenario.anomalies[0]
    equipment = scenario.equipment_by_id(anomaly.equipment_id)
    assert equipment.status.value == anomaly.displayed
    assert scenario.derived_status(equipment).value == anomaly.implied
    assert equipment.status_source == "injected"


def test_alarms_reference_existing_equipment(scenario):
    ids = {equipment.id for equipment in scenario.equipment}
    for alarm in scenario.alarms:
        assert alarm.equipment_id in ids


def test_history_covers_every_equipment_and_ends_at_current_reading(scenario):
    for equipment in scenario.equipment:
        series = scenario.history[equipment.id]
        for metric in (Metric.TEMPERATURE, Metric.PRESSURE, Metric.VIBRATION):
            assert len(series[metric]) == 12
            assert series[metric][-1] == pytest.approx(equipment.readings[metric], abs=0.05)


def test_equipment_count_respects_complexity():
    for complexity, (low, high) in {
        Complexity.SIMPLE: (4, 4),
        Complexity.MODERATE: (5, 6),
        Complexity.DENSE: (6, 7),
    }.items():
        request = GenerationRequest(
            scenario_id="OPS-0001",
            seed=11,
            layout=Layout.GRID,
            theme=Theme.DARK,
            complexity=complexity,
            resolution=Resolution(width=1440, height=900),
        )
        scenario = generate_scenario(request)
        assert low <= len(scenario.equipment) <= high


def test_plan_requests_covers_every_layout():
    requests = plan_requests(
        count=24,
        seed=42,
        layouts=tuple(layout.value for layout in Layout),
        themes=("dark", "light"),
        complexities=("simple", "moderate"),
        resolutions=((1280, 720), (1440, 900)),
    )
    assert {request.layout for request in requests} == set(Layout)


def test_plan_requests_is_deterministic():
    kwargs = dict(
        count=10,
        seed=42,
        layouts=("grid", "sidebar"),
        themes=("dark",),
        complexities=("simple",),
        resolutions=((1280, 720),),
    )
    first = plan_requests(**kwargs)
    second = plan_requests(**kwargs)
    assert first == second


def test_seed_streams_are_independent_by_purpose():
    a = SeedStream(1, "alpha")
    b = SeedStream(1, "beta")
    assert [a.random() for _ in range(5)] != [b.random() for _ in range(5)]


def test_derive_seed_is_stable():
    assert derive_seed(42, "x") == derive_seed(42, "x")
    assert derive_seed(42, "x") != derive_seed(42, "y")


def test_config_hash_changes_with_layout(scenario):
    other = scenario.model_copy(update={"layout": Layout.SIDEBAR})
    assert scenario.config_hash() != other.config_hash()
