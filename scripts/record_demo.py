"""Record a real, captioned 3-4 minute walkthrough of the static production app.

Uses a separate headless browser and a bounded local server; no user profile or audio.
"""

from __future__ import annotations

import functools
import hashlib
import json
import shutil
import subprocess
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

from qa_web import AuditServer, QuietHandler

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    output = ROOT / "reports" / "demo-recording"
    output.mkdir(parents=True, exist_ok=True)
    data = json.loads((ROOT / "web" / "src" / "data" / "dataset.json").read_text(encoding="utf-8"))
    public = next(task for task in data["tasks"] if task["access"] == "public_demo")
    protected = next(task for task in data["tasks"] if task["access"] == "protected_test")
    server = AuditServer(("127.0.0.1", 0), functools.partial(QuietHandler, directory=str(ROOT / "web" / "out")))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    errors, scenes = [], []
    start = time.perf_counter()
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context = browser.new_context(viewport={"width": 1366, "height": 768}, color_scheme="light",
                                          reduced_motion="reduce", record_video_dir=str(output / "raw"),
                                          record_video_size={"width": 1366, "height": 768}, accept_downloads=True)
            context.add_init_script("localStorage.setItem('opsight-theme','light')")
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)

            def go(route):
                page.goto(base + route, wait_until="networkidle", timeout=60000)

            def scene(title, detail, hold=12):
                page.evaluate("""({title,detail}) => {
                  let caption=document.querySelector('#demo-caption');
                  if(!caption){caption=document.createElement('aside');caption.id='demo-caption';document.body.appendChild(caption)}
                  Object.assign(caption.style,{position:'fixed',zIndex:'2147483647',left:'24px',right:'24px',bottom:'18px',
                    padding:'12px 18px',background:'rgba(15,19,24,.96)',color:'#fff',font:'15px/1.45 Arial',pointerEvents:'none',borderRadius:'4px'});
                  caption.replaceChildren();const heading=document.createElement('strong');heading.textContent=title;
                  const text=document.createElement('div');text.textContent=detail;caption.append(heading,text);
                }""", {"title": title, "detail": detail})
                scenes.append({"seconds": round(time.perf_counter() - start, 2), "title": title, "detail": detail,
                               "route": page.url.removeprefix(base)})
                page.wait_for_timeout(hold * 1000)
                page.screenshot(path=str(output / f"scene-{len(scenes):02}.png"))

            try:
                go("/")
                scene("OpsSight | The Silicon OGs", "A real application for generating and checking visual-reasoning tasks over industrial dashboards.")
                page.get_by_role("heading", name="Benchmark snapshot").scroll_into_view_if_needed()
                scene("One active benchmark and run", f"{data['summary']['taskCount']} archived tasks. Current validation is shown with rejections and review needs, alongside historical results.")
                go("/studio/")
                scene("Studio runs the project in this browser", "Set a seed and scenario count, then execute generation, rendering, questions, oracle and validation.")
                page.locator("#count").fill("4")
                page.locator(".studio__run").click()
                page.wait_for_selector(".studio__stats", timeout=60000)
                if page.locator(".studio__error").count() or page.locator(".studio__row-result.is-fail").count():
                    raise RuntimeError("The demonstration pipeline contains a validation failure")
                page.locator(".studio__stats").scroll_into_view_if_needed()
                scene("Actual generated output", "Seed 42: four scenarios, twelve valid tasks and seven detected mutation types. These values are the application's live output.")
                page.locator(".studio__row").filter(has_text="Cross-panel").first.click()
                page.locator(".studio__question").scroll_into_view_if_needed()
                scene("Inspect a generated question", "The reference answer and trace come from the deterministic oracle, before any evaluated model sees the input.")
                page.locator(".studio__derivation").scroll_into_view_if_needed()
                scene("A second derivation reads painted evidence", "The same oracle runs on facts recovered from the actual DOM; a mismatch is a validation failure.")
                page.locator(".studio__export").scroll_into_view_if_needed()
                with page.expect_download() as download_info:
                    page.get_by_role("button", name="dataset.json", exact=True).click()
                exported = output / "studio-export.json"
                download_info.value.save_as(exported)
                exported_data = json.loads(exported.read_text(encoding="utf-8"))
                if not exported_data:
                    raise ValueError("Studio exported empty JSON")
                scene("Export the real generated dataset", "The JSON download contains the run's tasks, scenarios, reference answers and validation output.")
                go("/tasks/")
                page.locator("#task-split").select_option("test")
                scene("Browse and filter the benchmark", "Scenario-based splits keep questions from one dashboard together. The historical test references were previously disclosed.")
                go(f"/tasks/{protected['taskId']}/")
                scene("Protected test input", "Current public test pages withhold references, traces, evidence overlays and answer-dependent prediction records.")
                go(f"/tasks/{public['taskId']}/")
                scene("Public development example", "Inspect the dashboard, answer choices, evidence regions and oracle trace. Public examples remain useful for understanding the task.")
                go(f"/scenarios/#{public['scenarioId']}")
                scene("Inspect a scenario", "Each row links the actual rendered dashboard to its derived tasks; layout, theme and resolution remain visible.")
                go("/evaluation/")
                page.get_by_role("heading", name="Separate baseline experiments").scroll_into_view_if_needed()
                scene("Separate input modes, explicit populations", "Mirage decision form measures option discrimination; OCR matching is a separate experiment. Neither is question-conditioned reasoning.")
                page.get_by_role("heading", name="mirage", exact=True).scroll_into_view_if_needed()
                scene("Read accuracy together with coverage", "Decision form: 29/88 correct, out of 309 requested. Latency uses all 309 recorded inferences, including abstentions.")
                go("/validation/")
                page.get_by_role("heading", name="Counterfactual sensitivity").scroll_into_view_if_needed()
                scene("Executed sensitivity and pending human review", "18 answer-changing and 18 invariant cases succeeded. A 30-task human review pack exists; zero decisions are recorded.")
                go("/evaluation/")
                page.get_by_role("heading", name="Run artifacts").scroll_into_view_if_needed()
                response = page.request.get(base + "/reports/metrics.json")
                if response.status != 200 or response.json()["run_id"] != data["activeRunId"]:
                    raise ValueError("Metrics download does not match the active run")
                scene("Download evidence and reproduce the result", "Metrics, protected predictions and validation reports are tied to the active fingerprint. Frontier inference remains not run.")
                go("/studio/")
                scene("Use OpsSight", "opsight-benchmark.vercel.app | Generate a task, inspect its evidence and export the result. Captioned recording; no narration.")
            finally:
                video = page.video
                context.close()
                raw = Path(video.path())
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
    if errors:
        raise RuntimeError(f"Browser errors during recording: {errors}")
    target = ROOT / "OpsSight_Demo.mp4"
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise FileNotFoundError("ffmpeg is required to encode the recorded video")
    subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(raw),
                    "-c:v", "libx264", "-preset", "fast", "-crf", "22", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", str(target)], check=True)
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=width,height",
                            "-of", "json", str(target)], capture_output=True, text=True, check=True)
    media = json.loads(probe.stdout)
    duration = float(media["format"]["duration"])
    if not 180 <= duration <= 240:
        raise ValueError(f"Video duration {duration} is outside the required 3-4 minutes")
    receipt = {"video": target.name, "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
               "duration_seconds": duration, "media": media, "scenes": scenes,
               "recording": "Real local static production app, automated native browser actions, caption overlay, no audio",
               "browser_errors": errors, "server_stopped": not thread.is_alive(), "hosted_url": None}
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"Recorded {target.name}: {duration:.1f} seconds, {len(scenes)} scenes, zero browser errors")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
