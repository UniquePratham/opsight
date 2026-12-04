"""One registry for implemented checks and their published execution contracts."""

CHECKS = (
    {"id": "option_integrity", "name": "Option integrity", "description": "Four distinct choices and exactly one reference.", "inputs": ["task", "ground_truth"], "criterion": "No option errors", "test": "tests/test_evidence.py", "codes": ["option_", "answer_missing", "answer_ambiguous"]},
    {"id": "answer_leakage", "name": "Answer leakage", "description": "Question text does not contain its answer.", "inputs": ["question", "reference"], "criterion": "No answer leak", "test": "tests/test_evidence.py", "codes": ["answer_leak"]},
    {"id": "evidence_regions", "name": "Evidence regions", "description": "Declared support is visible, in bounds, unclipped and not covered at sampled points.", "inputs": ["evidence", "render_manifest"], "criterion": "All declared regions satisfy geometry checks", "test": "tests/test_evidence.py", "codes": ["evidence_"]},
    {"id": "dom_rederivation", "name": "Independent derivation", "description": "Oracle recomputation from painted text and geometry equals the reference.", "inputs": ["render_manifest", "question", "ground_truth"], "criterion": "Matching unique answer", "test": "tests/test_evidence.py", "codes": ["dom_"]},
    {"id": "image_hash", "name": "Image integrity", "description": "Final PNG exists and matches the recorded hash.", "inputs": ["PNG", "manifest"], "criterion": "Matching SHA-256", "test": "tests/test_evidence.py", "codes": ["image_"]},
    {"id": "raster_legibility", "name": "Raster evidence heuristics", "description": "Actual PNG crops satisfy size, non-flat content, contrast and edge checks. Flags require review; these are not an OCR proof of text recovery.", "inputs": ["PNG", "evidence"], "criterion": "No raster flags or read failures", "test": "tests/test_raster.py", "codes": ["raster_"]},
)


def registry() -> list[dict]:
    return [{**check, "version": "2.0.0", "implementation": "opsight.validation.task_quality.validate_package"} for check in CHECKS]
