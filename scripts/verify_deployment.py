"""Verify public production bytes, protected routes and native Studio interactions."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="https://opsight-benchmark.vercel.app")
    args = parser.parse_args()
    base = args.url.rstrip("/")
    output = ROOT / "reports" / "live-qa"
    output.mkdir(parents=True, exist_ok=True)
    data = json.loads((ROOT / "web" / "src" / "data" / "dataset.json").read_text(encoding="utf-8"))
    protected = [task for task in data["tasks"] if task["access"] == "protected_test"]
    failures, artifacts, captures = [], [], []
    with httpx.Client(follow_redirects=True, timeout=60) as client:
        for folder in ("reports", "submission"):
            for path in sorted((ROOT / "web" / "public" / folder).iterdir()):
                expected = subprocess.check_output(["git", "show", f"HEAD:web/public/{folder}/{path.name}"], cwd=ROOT)
                public_path = f"/{folder}/research/" if path.name == "research.html" else f"/{folder}/{path.name}"
                response = client.get(base + public_path, headers={"Cache-Control": "no-cache"})
                same = response.status_code == 200 and response.content == expected
                artifacts.append({"path": public_path, "status": response.status_code,
                                  "bytes": len(response.content), "matches_committed_blob": same,
                                  "sha256": hashlib.sha256(response.content).hexdigest()})
                if not same:
                    failures.append({"artifact": path.name, "status": response.status_code, "error": "Production bytes differ from the committed artifact"})
        metrics = client.get(base + "/reports/metrics.json").json()
        if metrics["run_id"] != data["activeRunId"] or metrics["dataset_fingerprint"] != data["benchmark"]["dataset_fingerprint"]:
            failures.append({"error": "Production metrics are stale"})
        for route in ("/", "/studio/", "/tasks/", "/scenarios/", "/evaluation/", "/validation/"):
            response = client.get(base + route)
            if response.status_code != 200 or "OpsSight" not in response.text:
                failures.append({"route": route, "status": response.status_code, "error": "Application route is unavailable"})
        for task in protected:
            response = client.get(f"{base}/tasks/{task['taskId']}/")
            if response.status_code != 200:
                failures.append({"task": task["taskId"], "status": response.status_code})
            for marker in ("How the answer was computed", "option--correct", "viewer__box", "reference answer"):
                if marker in response.text:
                    failures.append({"task": task["taskId"], "leak": marker})
            response = client.get(f"{base}/inputs/tasks/{task['taskId']}.json")
            if response.status_code != 200 or set(response.json()) != {"task_id", "image", "question", "options", "family", "split"}:
                failures.append({"task": task["taskId"], "error": "Test input does not match the allowlist"})
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            for width, height in ((1440, 1000), (390, 844)):
                for theme in ("light", "dark"):
                    context = browser.new_context(viewport={"width": width, "height": height}, color_scheme=theme,
                                                  reduced_motion="reduce", accept_downloads=True)
                    context.add_init_script(f"localStorage.setItem('opsight-theme','{theme}')")
                    page = context.new_page()
                    page.on("pageerror", lambda error: failures.append({"type": "pageerror", "error": str(error)}))
                    page.on("console", lambda message: failures.append({"type": "console", "error": message.text}) if message.type == "error" else None)
                    for route in ("/studio/", "/evaluation/"):
                        response = page.goto(base + route, wait_until="networkidle", timeout=60000)
                        if response.status != 200:
                            failures.append({"route": route, "status": response.status})
                        if route == "/studio/":
                            page.locator("#count").fill("4")
                            page.locator(".studio__run").click()
                            page.wait_for_selector(".studio__stats", timeout=60000)
                            rows = page.locator(".studio__row")
                            if rows.count() != 12 or page.locator(".studio__row-result.is-fail").count():
                                failures.append({"route": route, "error": "Expected twelve passing live Studio tasks"})
                            with page.expect_download() as download_info:
                                page.get_by_role("button", name="dataset.json", exact=True).click()
                            path = output / f"studio-{width}-{theme}.json"
                            download_info.value.save_as(path)
                            exported = json.loads(path.read_text(encoding="utf-8"))
                            if exported["stats"]["valid"] != 12 or len(exported["tasks"]) != 12:
                                failures.append({"error": "Live Studio JSON export disagrees with its UI"})
                        elif data["activeRunId"] not in page.locator("body").inner_text():
                            failures.append({"route": route, "error": "Live Evaluation shows a different active run"})
                        else:
                            with page.expect_navigation(wait_until="domcontentloaded") as navigation:
                                page.get_by_role("link", name="Research HTML", exact=True).click()
                            if navigation.value.status != 200 or data["activeRunId"] not in page.locator("body").inner_text():
                                failures.append({"error": "Live research report link failed"})
                            page.go_back(wait_until="networkidle")
                        state = page.evaluate("""() => ({overflow:document.documentElement.scrollWidth>innerWidth+1,theme:document.documentElement.dataset.theme})""")
                        if state["overflow"] or state["theme"] != theme:
                            failures.append({"route": route, "width": width, **state})
                        shot = output / f"{width}-{theme}-{route.strip('/')}.png"
                        page.evaluate("window.scrollTo({top:0,behavior:'instant'})")
                        page.screenshot(path=str(shot), full_page=True, animations="disabled")
                        captures.append(str(shot))
                    page.get_by_role("button", name="System theme").click()
                    if page.get_by_role("button", name="System theme").get_attribute("aria-pressed") != "true":
                        failures.append({"error": "Live System theme control failed"})
                    context.close()
        finally:
            browser.close()
    report = {"url": base, "git_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
              "run": data["activeRunId"], "protected_routes_checked": len(protected), "input_allowlists_checked": len(protected),
              "artifacts": artifacts, "screenshots": captures, "failures": failures, "passed": not failures}
    (ROOT / "reports" / "release" / "live-verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if not failures:
        receipt_path = ROOT / "reports" / "release" / "submission.json"
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        receipt["deployment_verified"] = True
        receipt["url"] = base
        receipt["verified_commit"] = report["git_commit"]
        receipt_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print({"passed": report["passed"], "protected_routes": len(protected), "artifact_hashes": len(artifacts), "screenshots": len(captures), "failures": failures})
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
