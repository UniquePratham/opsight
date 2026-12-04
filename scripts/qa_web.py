"""Bounded static-export browser audit; its local server always shuts down."""

from __future__ import annotations

import functools
import json
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class AuditServer(ThreadingHTTPServer):
    # A page with many eager images opens more concurrent connections than the default
    # backlog accepts, which surfaces as ERR_CONNECTION_REFUSED / ERR_NO_BUFFER_SPACE for
    # assets that exist. A larger backlog and a longer request queue remove that noise.
    request_queue_size = 256
    daemon_threads = True
    allow_reuse_address = True


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def translate_path(self, path):
        parsed = urlsplit(path)
        parts = [part for part in unquote(parsed.path).split("/") if part]
        if parts and parts[-1].startswith("__next.") and parts[-1].endswith(".txt"):
            segments = parts[-1][len("__next.") : -len(".txt")].split(".")
            if len(segments) > 1:
                parts[-1] = f"__next.{segments[0]}"
                parts.extend(segments[1:-1])
                parts.append(f"{segments[-1]}.txt")
        translated = super().translate_path("/" + "/".join(parts))
        candidate = Path(translated)
        if not candidate.exists() and not candidate.suffix and candidate.with_suffix(".html").is_file():
            return str(candidate.with_suffix(".html"))
        return translated


def main():
    export = ROOT / "web" / "out"
    data = json.loads((ROOT / "web" / "src" / "data" / "dataset.json").read_text(encoding="utf-8"))
    protected = [t for t in data["tasks"] if t["access"] == "protected_test"]
    demo = next(t for t in data["tasks"] if t["access"] == "public_demo")
    rejected = next(t for t in data["tasks"] if t["valid"] is False)
    output = ROOT / "reports" / "web-qa"
    output.mkdir(parents=True, exist_ok=True)
    server = AuditServer(("127.0.0.1", 0), functools.partial(QuietHandler, directory=str(export)))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    failures, captures = [], []
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                for width, height in [(1440, 1000), (390, 844)]:
                    for theme in ["light", "dark"]:
                        context = browser.new_context(viewport={"width": width, "height": height}, color_scheme=theme, reduced_motion="reduce")
                        context.add_init_script(f"localStorage.setItem('opsight-theme', '{theme}')")
                        page = context.new_page()
                        page.on("pageerror", lambda error: failures.append({"type": "pageerror", "error": str(error)}))
                        page.on("console", lambda message: failures.append({"type": "console", "error": message.text}) if message.type == "error" else None)
                        page.on("response", lambda response: failures.append({"type": "http", "status": response.status, "url": response.url}) if response.status >= 400 else None)
                        routes = ["/", "/studio/", "/tasks/", f"/tasks/{demo['taskId']}/", f"/tasks/{protected[0]['taskId']}/", "/scenarios/", f"/scenarios/#{demo['scenarioId']}", "/evaluation/", "/validation/", f"/tasks/{rejected['taskId']}/", "/reports/", "/review/"]
                        for index, route in enumerate(routes):
                            page.goto(base + route, wait_until="networkidle", timeout=60000)
                            page.wait_for_timeout(250)
                            numbers = page.locator(".section__index").all_text_contents()
                            if numbers and numbers != [f"{n:02}" for n in range(1, len(numbers) + 1)]:
                                failures.append({"route": route, "section_numbers": numbers})
                            if route == f"/tasks/{rejected['taskId']}/" and not page.get_by_text("rejected by current audit", exact=True).count():
                                failures.append({"route": route, "error": "Rejected task is not labelled"})
                            if route == "/studio/":
                                page.locator("#count").fill("4")
                                page.locator(".studio__run").click()
                                page.wait_for_selector(".studio__stats", timeout=60000)
                                stats = page.locator(".studio__stats").inner_text()
                                if page.locator(".studio__error").count() or page.locator(".studio__row-result.is-fail").count():
                                    failures.append({"route": route, "width": width, "error": "Studio rejected generated tasks", "stats": stats})
                            if route == "/evaluation/":
                                for link in page.locator('a[href^="/reports/"], a[href^="/submission/"]').all():
                                    href = link.get_attribute("href")
                                    response = context.request.head(base + href)
                                    if response.status != 200:
                                        failures.append({"download": href, "status": response.status})
                            if route == "/reports/":
                                for link in page.locator('a[href^="/reports/"], a[href^="/submission/"], a[href^="/evaluation/"], a[href^="/validation/"]').all():
                                    href = link.get_attribute("href")
                                    response = context.request.head(base + href)
                                    if response.status != 200:
                                        failures.append({"reports_link": href, "status": response.status})
                            page.evaluate("""async () => {
                              const images = [...document.images];
                              for (const img of images) img.loading = 'eager';
                              const step = Math.max(1, Math.floor(innerHeight * 0.8));
                              for (let top = 0; top < document.documentElement.scrollHeight; top += step) {
                                window.scrollTo({top, behavior: 'instant'});
                                await new Promise(resolve => setTimeout(resolve, 60));
                              }
                              window.scrollTo({top: 0, behavior: 'instant'});
                              await Promise.all(images.map(img => img.decode().catch(() => {})));
                            }""")
                            # A refused connection is a transport failure of this test host, not
                            # a missing asset. Retry the decode once before calling it a defect.
                            for _ in range(2):
                                bad = page.evaluate("""() => ({overflow:document.documentElement.scrollWidth > innerWidth + 1, images:[...document.images].filter(i=>!i.naturalWidth).map(i=>i.src),theme:document.documentElement.dataset.theme})""")
                                if not bad["images"]:
                                    break
                                page.wait_for_timeout(400)
                                page.evaluate("""async () => { await Promise.all([...document.images].map(img => img.decode().catch(() => {}))); }""")
                            if bad["overflow"] or bad["images"] or bad["theme"] != theme:
                                failures.append({"route": route, "width": width, "theme": theme, **bad})
                            shot = output / f"{width}-{theme}-{index}.png"
                            page.screenshot(path=str(shot), full_page=True, animations="disabled")
                            captures.append(str(shot))
                        page.goto(base + "/", wait_until="networkidle")
                        page.get_by_role("button", name="System theme").click()
                        if page.get_by_role("button", name="System theme").get_attribute("aria-pressed") != "true":
                            failures.append({"error": "System theme not selectable"})
                        if width == 390:
                            page.get_by_role("button", name="Open menu").click()
                            page.locator("#mobile-nav").get_by_role("link", name="Studio").click()
                            page.wait_for_url("**/studio/")
                            page.wait_for_load_state("networkidle", timeout=30000)
                        context.close()
                # Inspect the actual emitted HTML of every protected route, not just one.
                for task in protected:
                    text = (export / "tasks" / task["taskId"] / "index.html").read_text(encoding="utf-8")
                    for marker in ["How the answer was computed", "option--correct", "viewer__box", "reference answer"]:
                        if marker in text:
                            failures.append({"task": task["taskId"], "leak": marker})
                for path in export.rglob("*"):
                    if path.is_file() and any(token in path.name.lower() for token in ("ground_truth", "render_manifest", "reviews.json", ".env")):
                        failures.append({"public_private_file": str(path)})
                for record in map(json.loads, (export / "reports" / "predictions.jsonl").read_text().splitlines()):
                    if record["task_id"] in {t["taskId"] for t in protected}:
                        if record["reference_answer"] is not None or record["predicted_answer"] is not None or record["status"] in ("correct", "incorrect"):
                            failures.append({"prediction_leak": record["task_id"]})
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
    report = {"captures": len(captures), "protected_routes_checked": len(protected), "failures": failures, "screenshots": captures, "local_server_stopped": not thread.is_alive()}
    (output / "qa.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print({key: value for key, value in report.items() if key != "screenshots"})
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
