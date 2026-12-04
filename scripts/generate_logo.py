"""Generate logo candidates with Vultr Z-Image Turbo.

The key is read from the local proxy env file and never printed. Candidates are written
to a scratch folder for inspection; nothing is adopted automatically.
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
ENV = Path(r"C:\Users\gargp\vultr-vscode-proxy\.env.image")
OUT = ROOT / "reports" / "logo-candidates"
ENDPOINT = "https://api.vultrinference.com/v1/images/generations"

BASE = (
    "A flat vector logo mark for a technical benchmark product called OpsSight. "
    "Concept: an eye formed from a dashboard grid, or a monitoring gauge fused with a "
    "viewfinder. Strictly geometric, built from straight lines and circles, even stroke "
    "weight, single dark ink colour on a pure white background. "
    "No text, no letters, no words, no gradient, no glow, no 3D, no shadow, no bevel, "
    "no photorealism, no mockup, no frame. Centred with generous empty margin. "
    "Minimal, precise, engineering-drawing character."
)

PROMPTS = {
    "a-grid-eye": BASE + " The mark is a square grid of four cells where the top-right cell is a circular aperture.",
    "b-gauge": BASE + " The mark is a circular gauge arc with a single needle and a small square node at the centre.",
    "c-viewfinder": BASE + " The mark is four corner brackets framing a small filled square, like a camera focus reticle.",
    "d-stack": BASE + " The mark is three stacked horizontal bars of decreasing width with a circular dot at the right of the top bar.",
}


def key() -> str:
    for line in ENV.read_text(encoding="utf-8").splitlines():
        if line.startswith("VULTR_IMAGE_KEY="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("VULTR_IMAGE_KEY is not configured")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    token = key()
    with httpx.Client(timeout=300) as client:
        for name, prompt in PROMPTS.items():
            target = OUT / f"{name}.png"
            if target.exists():
                print(f"skip {name}")
                continue
            response = client.post(
                ENDPOINT,
                headers={"authorization": f"Bearer {token}", "content-type": "application/json"},
                json={"model": "z-image-turbo", "prompt": prompt, "size": "1024x1024",
                      "steps": 8, "response_format": "b64_json", "output_format": "png", "seed": 7},
            )
            if response.status_code != 200:
                print(f"{name}: HTTP {response.status_code}")
                continue
            payload = response.json()
            encoded = payload.get("data", [{}])[0].get("b64_json")
            if not encoded:
                print(f"{name}: no image")
                continue
            target.write_bytes(base64.b64decode(encoded))
            print(f"{name}: {target.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
