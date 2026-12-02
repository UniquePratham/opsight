"""Shared pytest fixtures."""

from __future__ import annotations

import pytest

from opsight.generator import GenerationRequest, generate_scenario
from opsight.schemas import Complexity, Layout, Resolution, Theme


@pytest.fixture(scope="session")
def scenario():
    """A deterministic scenario used across generator and oracle tests."""
    return generate_scenario(
        GenerationRequest(
            scenario_id="OPS-9001",
            seed=4217,
            layout=Layout.GRID,
            theme=Theme.DARK,
            complexity=Complexity.MODERATE,
            resolution=Resolution(width=1440, height=900),
            inject_anomaly=True,
        )
    )


@pytest.fixture(scope="session")
def plain_scenario():
    """A scenario with no injected anomaly."""
    return generate_scenario(
        GenerationRequest(
            scenario_id="OPS-9002",
            seed=99,
            layout=Layout.MULTI_COLUMN,
            theme=Theme.LIGHT,
            complexity=Complexity.SIMPLE,
            resolution=Resolution(width=1280, height=720),
            inject_anomaly=False,
        )
    )
