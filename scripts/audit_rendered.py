"""Repaint archived scenarios and verify pixel identity before checking occlusion."""

import json
from collections import defaultdict
from pathlib import Path

from playwright.sync_api import sync_playwright

from opsight.dataset import load_dataset, load_scenarios
from opsight.renderer import render_scenario
from opsight.validation.task_quality import validate_package

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    packages = load_dataset(ROOT / "datasets" / "full" / "tasks")
    scenarios = load_scenarios(ROOT / "datasets" / "full" / "scenarios")
    by_scenario = defaultdict(list)
    for package in packages:
        by_scenario[package.task.scenario_id].append(package)
    output = ROOT / "reports" / "render-audit"
    output.mkdir(parents=True, exist_ok=True)
    records = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(args=["--force-color-profile=srgb", "--font-render-hinting=none"])
        try:
            for scenario_id, items in by_scenario.items():
                manifest = render_scenario(scenarios[scenario_id], output / scenario_id, browser=browser)
                identical = all(p.manifest.image_sha256 == manifest.image_sha256 for p in items)
                for package in items:
                    verdict = validate_package(package.model_copy(update={"render_manifest": manifest}), scenarios[scenario_id])
                    records.append({"task_id": package.task.task_id, "pixel_identical": identical,
                                    "valid": verdict.valid, "issues": [i.code for i in verdict.issues],
                                    "geometry_measured": True})
        finally:
            browser.close()
    report = {"tasks": len(records), "pixel_identical": sum(r["pixel_identical"] for r in records),
              "valid": sum(r["valid"] for r in records), "results": records,
              "limitation": "Sampled DOM occlusion plus raster heuristics; no independent OCR or human legibility approval."}
    (output / "render-audit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print({k: v for k, v in report.items() if k != "results"})


if __name__ == "__main__":
    main()
