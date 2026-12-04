"""Run manifests: everything needed to reproduce an experiment.

An evaluation result without its environment is an anecdote. This module records the
provenance of a run — code version, dependency versions, seeds, dataset fingerprint, model
identity and settings — so a reader can tell whether two results are comparable and can
re-run one themselves.

The manifest is written next to the results and never overwritten silently: a new run gets a
new identifier, so history is preserved.
"""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field


def _git_commit() -> str | None:
    """The commit the run was produced from, or None outside a repository."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return result.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def _dependency_versions() -> dict[str, str]:
    """Versions of the packages whose behaviour affects a result.

    The import name is not always the distribution name, so each entry maps the
    distribution to the module that actually exposes `__version__`. A package that is
    installed but exposes no version is reported as "installed" rather than "unknown", and
    one that is genuinely absent is reported as "absent" — the two are different facts and
    a manifest that conflates them is misleading.
    """
    # distribution name -> import name
    modules = {
        "pydantic": "pydantic",
        "playwright": "playwright",
        "numpy": "numpy",
        "pillow": "PIL",
        "httpx": "httpx",
        "cactus-compute": "cactus",
        "typer": "typer",
        "rich": "rich",
    }
    versions: dict[str, str] = {}
    for distribution, module_name in modules.items():
        try:
            module = __import__(module_name)
        except Exception:
            versions[distribution] = "absent"
            continue
        version = getattr(module, "__version__", None)
        if version:
            versions[distribution] = str(version)
            continue
        # Some packages expose the version only through importlib.metadata.
        try:
            from importlib.metadata import version as dist_version

            versions[distribution] = dist_version(distribution)
        except Exception:
            versions[distribution] = "installed (no version exposed)"
    return versions


def dataset_fingerprint(root: Path) -> str:
    """Bind task content and references as well as image hashes, independent of paths."""
    digest = hashlib.sha256()
    tasks_dir = root / "tasks"
    if not tasks_dir.exists():
        return ""
    for directory in sorted(p for p in tasks_dir.iterdir() if p.is_dir()):
        manifest = directory / "manifest.json"
        if not manifest.exists():
            continue
        payload = json.loads(manifest.read_text(encoding="utf-8"))
        record = {"task_id": payload["task_id"], "image_sha256": payload["image_sha256"]}
        for name in ("task.json", "ground_truth.json", "evidence.json"):
            path = directory / name
            if path.exists():
                content = json.loads(path.read_text(encoding="utf-8"))
                content.pop("image_path", None)
                record[name] = content
        digest.update(json.dumps(record, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode())
    return digest.hexdigest()[:32]


class ModelSettings(BaseModel):
    """The settings a model was run with, so a result can be reproduced."""

    model_config = ConfigDict(frozen=True)

    name: str
    provider: str
    model_id: str | None = None
    input_mode: str | None = None
    experiment_kind: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    adapter_version: str = "1.0.0"
    extra: dict = Field(default_factory=dict)


class RunManifest(BaseModel):
    """Everything needed to reproduce one experiment."""

    model_config = ConfigDict(frozen=True)

    run_id: str
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    # -- code and environment -------------------------------------------------
    git_commit: str | None = None
    python_version: str = Field(default_factory=lambda: sys.version.split()[0])
    platform: str = Field(default_factory=lambda: platform.platform())
    dependencies: dict[str, str] = Field(default_factory=dict)

    # -- data -----------------------------------------------------------------
    dataset_path: str = ""
    dataset_fingerprint: str = ""
    task_count: int = 0
    generator_version: str = "1.0.0"
    renderer_version: str = "1.0.0"
    seed: int | None = None
    split: str | None = None

    # -- models ---------------------------------------------------------------
    models: list[ModelSettings] = Field(default_factory=list)

    # -- configuration --------------------------------------------------------
    configuration: dict = Field(default_factory=dict)

    def as_dict(self) -> dict:
        return self.model_dump(mode="json")


def build_manifest(
    *,
    run_id: str,
    dataset_root: Path,
    task_count: int,
    models: list[ModelSettings],
    seed: int | None = None,
    split: str | None = None,
    configuration: dict | None = None,
) -> RunManifest:
    return RunManifest(
        run_id=run_id,
        git_commit=_git_commit(),
        dependencies=_dependency_versions(),
        dataset_path=str(dataset_root),
        dataset_fingerprint=dataset_fingerprint(dataset_root),
        task_count=task_count,
        seed=seed,
        split=split,
        models=models,
        configuration=configuration or {},
    )


def write_manifest(manifest: RunManifest, output_dir: Path) -> Path:
    """Write a manifest, refusing to overwrite a different run's manifest.

    Silently overwriting history is how a benchmark loses the ability to say what it
    measured. A collision is an error the caller must resolve by choosing a new run id.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "run_manifest.json"
    if path.exists():
        existing = json.loads(path.read_text(encoding="utf-8"))
        if existing.get("run_id") != manifest.run_id:
            raise FileExistsError(
                f"{path} already holds run {existing.get('run_id')!r}; "
                f"refusing to overwrite it with {manifest.run_id!r}"
            )
    path.write_text(json.dumps(manifest.as_dict(), indent=2), encoding="utf-8")
    return path


def read_manifest(path: Path) -> RunManifest:
    return RunManifest.model_validate(json.loads(path.read_text(encoding="utf-8")))


def reproducibility_command(manifest: RunManifest) -> str:
    """The command that reproduces this run."""
    parts = ["opssight", "evaluate", "--dataset", manifest.dataset_path]
    if manifest.models:
        parts += ["--models", ",".join(m.name for m in manifest.models)]
    if manifest.seed is not None:
        parts += ["--seed", str(manifest.seed)]
    return " ".join(parts)
