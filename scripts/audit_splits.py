"""Audit scenario isolation, content duplicates and fixed-threshold image similarity."""

import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

from opsight.dataset import load_dataset, load_scenarios
from opsight.generator.quotas import assign_split, split_summary

ROOT = Path(__file__).resolve().parents[1]


def main():
    packages = load_dataset(ROOT / "datasets" / "full" / "tasks")
    scenarios = load_scenarios(ROOT / "datasets" / "full" / "scenarios")
    splits = split_summary(packages, scenarios)
    content = {}
    hashes = {}
    fingerprints = {}
    for scenario_id, scenario in scenarios.items():
        payload = scenario.model_dump(mode="json", exclude={"scenario_id", "seed", "timestamp", "layout", "theme", "resolution"})
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        content.setdefault(digest, []).append(scenario_id)
        image = ROOT / "datasets" / "full" / "scenarios" / scenario_id / "image.png"
        with Image.open(image) as opened:
            grey = np.asarray(opened.convert("L").resize((33, 32)), dtype=int)
        fingerprints[scenario_id] = grey[:, 1:] > grey[:, :-1]
        hashes[scenario_id] = hashlib.sha256(image.read_bytes()).hexdigest()
    near = []
    ids = sorted(scenarios)
    minimum = None
    for index, left in enumerate(ids):
        for right in ids[index + 1:]:
            if assign_split(scenarios[left]) is assign_split(scenarios[right]):
                continue
            distance = int(np.count_nonzero(fingerprints[left] != fingerprints[right]))
            minimum = distance if minimum is None else min(minimum, distance)
            if distance <= 20:
                near.append({"left": left, "right": right, "hamming_distance": distance, "status": "requires inspection"})
    duplicates = [values for values in content.values() if len(values) > 1]
    report = {"tasks": len(packages), "scenarios": len(scenarios), "splits": splits,
              "scenario_disjoint": sum(s["scenarios"] for s in splits.values()) == len(scenarios),
              "content_duplicates": duplicates, "cross_split_near_duplicates": near,
              "image_similarity": {"method": "32x32 horizontal difference hash, fixed threshold <=20 of 1024 bits", "minimum_cross_split_distance": minimum},
              "limitation": "Similarity is a screening heuristic, not a proof of semantic independence; layouts are shared across splits."}
    output = ROOT / "reports" / "release" / "split-audit.json"
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print({key: value for key, value in report.items() if key != "splits"})
    print("test", splits["test"])
    return int(not report["scenario_disjoint"] or bool(duplicates) or bool(near))


if __name__ == "__main__":
    raise SystemExit(main())
