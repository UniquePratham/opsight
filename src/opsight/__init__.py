"""OpsSight - a reproducible Visual Task Factory for industrial dashboards."""

from .schemas import (
    GENERATOR_VERSION,
    RENDERER_VERSION,
    SCHEMA_VERSION,
    Family,
    Layout,
    Theme,
    Scenario,
    Task,
    TaskPackage,
)

__version__ = "0.1.0"

__all__ = [
    "GENERATOR_VERSION",
    "RENDERER_VERSION",
    "SCHEMA_VERSION",
    "Family",
    "Layout",
    "Theme",
    "Scenario",
    "Task",
    "TaskPackage",
    "__version__",
]
