"""Oracle tests: reference answers are deterministic and correct by construction."""

from __future__ import annotations

import pytest

from opsight.questions import oracle
from opsight.schemas import Metric, Status


def test_highest_metric_matches_manual_maximum(scenario):
    view = scenario.view()
    for metric in (Metric.TEMPERATURE, Metric.PRESSURE, Metric.VIBRATION):
        try:
            answer = oracle.highest_metric_equipment(view, metric)
        except ValueError:
            continue  # ambiguous by design; the oracle refuses rather than guessing
        expected = max(view.equipment, key=lambda e: e.readings[metric]).id
        assert answer.value == expected


def test_exact_reading_returns_the_displayed_value(scenario):
    view = scenario.view()
    equipment = view.equipment[0]
    answer = oracle.exact_reading(view, equipment.id, Metric.TEMPERATURE)
    assert answer.value == f"{equipment.readings[Metric.TEMPERATURE]:.1f}"


def test_exceeds_critical_agrees_with_threshold_classification(scenario):
    view = scenario.view()
    for metric in Metric:
        threshold = view.thresholds[metric]
        over = [e for e in view.equipment if e.readings[metric] >= threshold.critical]
        if len(over) != 1:
            with pytest.raises(ValueError):
                oracle.exceeds_critical(view, metric)
            continue
        assert oracle.exceeds_critical(view, metric).value == over[0].id


def test_warning_band_is_exclusive_of_critical(scenario):
    view = scenario.view()
    for metric in Metric:
        threshold = view.thresholds[metric]
        band = [e for e in view.equipment if threshold.warning <= e.readings[metric] < threshold.critical]
        if len(band) != 1:
            with pytest.raises(ValueError):
                oracle.in_warning_band(view, metric)
            continue
        assert oracle.in_warning_band(view, metric).value == band[0].id


def test_status_inconsistent_finds_the_injected_anomaly(scenario):
    view = scenario.view()
    answer = oracle.status_inconsistent(view)
    assert answer.value == scenario.anomalies[0].equipment_id


def test_status_inconsistent_rejects_a_consistent_scenario(plain_scenario):
    with pytest.raises(ValueError):
        oracle.status_inconsistent(plain_scenario.view())


def test_largest_trend_matches_manual_delta(scenario):
    view = scenario.view()
    for metric in (Metric.TEMPERATURE, Metric.PRESSURE, Metric.VIBRATION):
        deltas = {k: v[metric][-1] - v[metric][0] for k, v in view.history.items()}
        ranked = sorted(deltas.items(), key=lambda kv: kv[1], reverse=True)
        if ranked[0][1] <= 0 or (len(ranked) > 1 and ranked[0][1] - ranked[1][1] < 0.4):
            with pytest.raises(ValueError):
                oracle.largest_trend_change(view, metric)
            continue
        assert oracle.largest_trend_change(view, metric).value == ranked[0][0]


def test_schematic_neighbour_follows_declared_order(scenario):
    view = scenario.view()
    order = view.schematic_order
    answer = oracle.schematic_neighbour(view, order[2], "before")
    assert answer.value == order[1]


def test_schematic_neighbour_rejects_the_first_node(scenario):
    view = scenario.view()
    with pytest.raises(ValueError):
        oracle.schematic_neighbour(view, view.schematic_order[0], "before")


def test_between_equipment_requires_exactly_one_node_between(scenario):
    view = scenario.view()
    order = view.schematic_order
    answer = oracle.between_equipment(view, order[0], order[2])
    assert answer.value == order[1]
    with pytest.raises(ValueError):
        oracle.between_equipment(view, order[0], order[3])


def test_alarm_equipment_temperature_joins_two_panels(scenario):
    view = scenario.view()
    critical = next(a for a in view.alarms if a.severity.value == "CRITICAL")
    answer = oracle.alarm_equipment_temperature(view, "CRITICAL")
    expected = view.by_id(critical.equipment_id).readings[Metric.TEMPERATURE]
    assert answer.value == f"{expected:.1f}"


def test_anomaly_oracles_agree_with_the_recorded_anomaly(scenario):
    view = scenario.view()
    anomaly = scenario.anomalies[0]
    assert oracle.anomaly_equipment(view).value == anomaly.equipment_id
    assert oracle.anomaly_displayed_status(view).value == anomaly.displayed
    assert oracle.anomaly_implied_status(view).value == anomaly.implied


def test_anomaly_oracles_reject_a_clean_scenario(plain_scenario):
    view = plain_scenario.view()
    with pytest.raises(ValueError):
        oracle.anomaly_equipment(view)


def test_count_by_status_matches_manual_count(scenario):
    view = scenario.view()
    for status in Status:
        expected = sum(1 for e in view.equipment if e.status is status)
        assert oracle.count_by_status(view, status).value == str(expected)


def test_oracle_is_deterministic(scenario):
    view = scenario.view()
    first = oracle.highest_metric_equipment(view, Metric.TEMPERATURE)
    second = oracle.highest_metric_equipment(view, Metric.TEMPERATURE)
    assert first == second
