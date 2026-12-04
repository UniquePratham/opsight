"""Build the official-template deck exclusively from the measured release.

Run after scripts/build_release.py and pytest --junitxml=reports/release/tests.xml.
"""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "reports" / "release"
TEMPLATE = ROOT.parent / "Innodata _ IDEA SUBMISSION.pptx"
OUTPUT = ROOT / "OpsSight_Submission.pptx"
MEDIA = ROOT / "_tpl"
INK, BLUE, ORANGE = "202729", "176EB8", "DC8335"
MUTED, PANEL, LINE, WHITE = "56616B", "F4F6F9", "DDE3EA", "FFFFFF"
GREEN, RED = "158158", "B53B32"
P = "http://schemas.openxmlformats.org/presentationml/2006/main"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_release() -> dict:
    paths = {
        "report": RELEASE / "report.json",
        "research": RELEASE / "research" / "research.json",
        "benchmark": RELEASE / "benchmark_manifest.json",
        "mutations": RELEASE / "mutations.json",
        "parity": ROOT / "reports" / "parity" / "parity.json",
        "demo": ROOT / "reports" / "demo-recording" / "receipt.json",
    }
    data = {name: read_json(path) for name, path in paths.items()}
    suites = etree.parse(str(RELEASE / "tests.xml")).findall("testsuite")
    tests = {key: sum(int(suite.get(key, "0")) for suite in suites)
             for key in ("tests", "failures", "errors", "skipped")}
    if not suites or tests["failures"] or tests["errors"]:
        raise ValueError("A successful recorded test run is required")
    tests["passed"] = tests["tests"] - tests["skipped"]
    data["tests"] = tests
    tasks = data["benchmark"]["task_count"]
    if data["research"]["dataset"]["tasks"] != tasks:
        raise ValueError("Dataset and research populations disagree")
    accepted = data["research"]["validation"]["scoring_population"]
    rejected = data["research"]["validation"]["invalid"]
    if accepted != tasks - rejected:
        raise ValueError("Accepted population does not match the audit")
    for model in data["report"]["models"]:
        metrics = model["metrics"]
        if metrics["total_tasks"] != accepted or metrics["excluded"] != rejected:
            raise ValueError(f"Incomplete prediction accounting: {metrics['model']}")
        if sum(metrics["status_counts"].values()) != tasks:
            raise ValueError(f"Status counts do not cover every task: {metrics['model']}")
    data["accepted"] = accepted
    data["rejected"] = rejected
    data["sources"] = {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                       for path in (*paths.values(), RELEASE / "tests.xml")}
    return data


def percent(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def ci(rate: dict) -> str:
    return f"{rate['ci_low'] * 100:.1f}-{rate['ci_high'] * 100:.1f}%"


def text(slide, x, y, w, h, value, size=14, color=INK, bold=False, align=PP_ALIGN.LEFT):
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = shape.text_frame
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    for index, line in enumerate(str(value).split("\n")):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = align
        paragraph.space_after = Pt(5)
        paragraph.line_spacing = 1.06
        run = paragraph.add_run()
        run.text = line
        run.font.name = "Arial"
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = RGBColor.from_string(color)
    return shape


def box(slide, x, y, w, h, fill=PANEL):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor.from_string(fill)
    shape.line.fill.background()
    shape.shadow.inherit = False
    return shape


def picture(slide, path, x, y, w, h, alt):
    from PIL import Image

    with Image.open(path) as image:
        iw, ih = image.size
    scale = min(w / iw, h / ih)
    pw, ph = iw * scale, ih * scale
    shape = slide.shapes.add_picture(str(path), Inches(x + (w - pw) / 2), Inches(y), Inches(pw), Inches(ph))
    shape._element.xpath(".//p:cNvPr")[0].set("descr", alt)
    return shape


def connector(slide, x1, y1, x2, y2):
    shape = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    shape.line.color.rgb = RGBColor.from_string(MUTED)
    shape.line.width = Pt(1)


def animate(slide, shapes):
    """Automatic, restrained native fades; PDF always contains the final state."""
    def element(parent, tag, **attrs):
        return etree.SubElement(parent, f"{{{P}}}{tag}", **{key: str(value) for key, value in attrs.items()})

    timing = element(slide._element, "timing")
    root = element(element(element(timing, "tnLst"), "par"), "cTn", id=1, dur="indefinite", restart="never", nodeType="tmRoot")
    sequence = element(element(root, "childTnLst"), "seq", concurrent=1, nextAc="seek")
    main = element(sequence, "cTn", id=2, dur="indefinite", nodeType="mainSeq")
    group = element(element(element(main, "childTnLst"), "par"), "cTn", id=3, fill="hold")
    element(element(group, "stCondLst"), "cond", delay=0)
    children = element(group, "childTnLst")
    node_id = 4
    for index, shape in enumerate(shapes):
        effect = element(element(children, "par"), "cTn", id=node_id, presetID=10, presetClass="entr", presetSubtype=0, fill="hold", nodeType="afterEffect")
        node_id += 1
        element(element(effect, "stCondLst"), "cond", delay=index * 100)
        behaviors = element(effect, "childTnLst")
        visible = element(behaviors, "set")
        behavior = element(visible, "cBhvr")
        element(behavior, "cTn", id=node_id, dur=1, fill="hold")
        node_id += 1
        element(element(behavior, "tgtEl"), "spTgt", spid=shape.shape_id)
        element(element(behavior, "attrNameLst"), "attrName").text = "style.visibility"
        element(element(visible, "to"), "strVal", val="visible")
        fade = element(behaviors, "animEffect", transition="in", filter="fade")
        behavior = element(fade, "cBhvr")
        element(behavior, "cTn", id=node_id, dur=300)
        node_id += 1
        element(element(behavior, "tgtEl"), "spTgt", spid=shape.shape_id)
    for name, event in (("prevCondLst", "onPrev"), ("nextCondLst", "onNext")):
        cond = element(element(sequence, name), "cond", evt=event, delay=0)
        element(element(cond, "tgtEl"), "sldTgt")


def slide(prs, title, number, source="Canonical release; evaluator artifacts retained privately."):
    layout = next(layout for layout in prs.slide_layouts if layout.name == "BLANK")
    layout._element.set("showMasterSp", "0")
    result = prs.slides.add_slide(layout)
    for placeholder in list(result.placeholders):
        placeholder._element.getparent().remove(placeholder._element)
    picture(result, MEDIA / "image1.png", 0, 0, 10, 5.625, "Official Innodata template branding")
    text(result, .45, .72, 9.1, .6, title, 25, bold=True)
    text(result, .45, 5.22, 8.4, .25, source, 9, MUTED)
    text(result, 9.0, 5.22, .55, .25, f"{number}/13", 9, MUTED, align=PP_ALIGN.RIGHT)
    return result


def notes(slide, value):
    slide.notes_slide.notes_text_frame.text = value


def heading(slide, y, value, x=.45, w=9.1):
    return text(slide, x, y, w, .34, value, 15, bold=True)


def stat(slide, x, y, value, label, w=2.1, color=BLUE):
    result = text(slide, x, y, w, .56, value, 28, color, True)
    text(slide, x, y + .58, w, .42, label, 11, MUTED)
    return result


def build(prs, data):
    report, research, benchmark = (data[key] for key in ("report", "research", "benchmark"))
    validation, cf = research["validation"], research["counterfactuals"]["statistics"]
    mutations, tests = data["mutations"], data["tests"]
    tasks, scenarios = benchmark["task_count"], benchmark["scenario_count"]
    models = report["models"]
    demo = ROOT / "datasets" / "demo" / "scenarios" / "OPS-0004" / "image.png"

    s = slide(prs, "", 1, "The Silicon OGs | Parthajit Das | Visual Task Factory")
    picture(s, MEDIA / "image2.png", 0, 0, 10, 5.625, "Official Innodata hackathon title artwork")
    title = text(s, .62, 3.16, 8.7, .6, "OpsSight", 40, bold=True)
    text(s, .66, 3.85, 8.7, .55, "A reproducible benchmark factory for industrial dashboard reading", 17, BLUE)
    text(s, .66, 4.58, 8.7, .5, "The Silicon OGs\nTeam leader: Parthajit Das", 14)
    animate(s, [title])
    notes(s, "OpsSight generates dashboards and questions, computes answers deterministically, and checks the evidence. This deck preserves the official Innodata template and its requested section sequence; validation and model results are additional evidence slides.")

    s = slide(prs, "Brief about the idea", 2, f"{benchmark['benchmark_version']} | {report['run_id']}")
    stat(s, .45, 1.48, str(tasks), "archived tasks")
    stat(s, 2.78, 1.48, str(scenarios), "seeded scenarios")
    picture(s, demo, 5.0, 1.45, 4.55, 2.7, "Actual generated industrial dashboard, chart-heavy layout")
    text(s, .45, 2.72, 4.25, 1.7, "Generate a dashboard.\nAsk a precise visual question.\nCompute the reference in Python.\nCheck it against painted evidence.", 16)
    text(s, .45, 4.55, 9.1, .45, "The evaluated model never supplies the reference answer.", 17, BLUE, True)
    animate(s, [s.shapes[-1]])
    notes(s, f"The canonical release contains {tasks} tasks across {scenarios} scenarios. The screenshot is an actual archived dashboard. Current validation rejects {validation['invalid']} historical tasks; the collection is not advertised as entirely valid.")

    s = slide(prs, "Opportunity and USP", 3)
    heading(s, 1.48, "The question", w=4.2)
    text(s, .45, 1.95, 4.2, 1.45, "Can a model read the exact value, join an alarm to a machine, and follow a chart or schematic?", 21)
    box(s, 5.1, 1.47, 4.45, 2.85)
    heading(s, 1.7, "The contribution", 5.32, 4.0)
    text(s, 5.32, 2.2, 4.0, 1.95, "Controlled synthetic variation.\nDeterministic reference answers.\nA second derivation from the page.\nExplicit rejection and abstention.", 15)
    text(s, .45, 4.55, 9.1, .48, "Intended for benchmark research; transfer to real plants is unmeasured.", 14, MUTED)
    notes(s, "The contribution is controlled generation with independently checked support, not an unsupported claim that other benchmarks do not exist. These are synthetic interfaces. Performance here does not establish real-world operational reliability.")

    s = slide(prs, "Features offered by the solution", 4, "Family counts: release/research/research.json; counts remain authoritative.")
    family_labels = {"ocr_identification": "OCR and identification", "threshold_reasoning": "Threshold reasoning", "chart_trend": "Chart and trend", "cross_panel": "Cross-panel", "spatial_layout": "Spatial layout", "anomaly_detection": "Anomaly detection"}
    for index, (family, count) in enumerate(research["dataset"]["families"].items()):
        y = 1.48 + index * .51
        text(s, .45, y, 3.4, .35, family_labels[family], 14)
        text(s, 3.85, y, .6, .35, count, 14, BLUE, True, PP_ALIGN.RIGHT)
    heading(s, 1.48, "Variation and evidence", 5.1, 4.45)
    text(s, 5.1, 2.02, 4.45, 2.3, "6 dashboard layouts\n4 rendering themes\n3 viewport resolutions\n19 implemented question templates\nPer-task trace and evidence regions", 15)
    text(s, .45, 4.78, 9.1, .28, f"{data['parity']['templates']} templates occur in the archived release; unsupported combinations are rejected.", 11, MUTED)
    notes(s, "Counts are generated from the dataset. Implemented templates and templates actually represented in the release are different populations. Private task packages retain traces and evidence. Public test inputs omit them.")

    s = slide(prs, "Process flow", 5)
    steps = [("Scenario", "Seeded structured record"), ("Render", "PNG and DOM manifest"), ("Question", "Template and distractors"), ("Reference", "Deterministic oracle"), ("Validate", "Recompute from the page")]
    for index, (name, detail) in enumerate(steps):
        x = .45 + index * 1.86
        box(s, x, 1.68, 1.68, 1.55)
        text(s, x + .12, 1.88, 1.44, .34, name, 15, BLUE, True)
        text(s, x + .12, 2.38, 1.44, .7, detail, 12)
        if index < len(steps) - 1:
            connector(s, x + 1.7, 2.42, x + 1.84, 2.42)
    heading(s, 3.65, "Validation errors reject the task")
    text(s, .45, 4.13, 9.1, .75, "Model input: image, question and choices. Private evaluator: reference, trace, evidence and recorded prediction. Scoring starts after the submission is committed.", 15)
    notes(s, "The private scorer creates received.jsonl exclusively before loading any references. The model cannot receive ground truth through that path. Test references were previously public; the current export boundary does not erase historical disclosure.")

    s = slide(prs, "Interface and reports", 6, "Actual browser capture; the Studio executes locally in the tab.")
    studio = ROOT / "reports" / "web-qa" / "1440-light-1.png"
    if not studio.exists():
        raise FileNotFoundError("Run scripts/qa_web.py before building the submission deck")
    from PIL import Image
    asset = ROOT / "_deck_assets" / "studio-overview.png"
    asset.parent.mkdir(exist_ok=True)
    with Image.open(studio) as image:
        image.crop((0, 0, image.width, min(image.height, 1100))).save(asset)
    picture(s, asset, .45, 1.42, 4.2, 3.57, "Top of actual Studio capture after generating and validating twelve tasks")
    heading(s, 1.5, "Use the project", 5.1, 4.45)
    text(s, 5.1, 2.0, 4.45, 1.55, "Studio: generate, validate, inspect, export.\nTasks: image, choices and public examples.\nEvaluation: denominators and intervals.", 15)
    text(s, 5.1, 3.85, 4.45, .95, "Download metrics, predictions, validation, counterfactuals and the manifest.", 15, BLUE, True)
    notes(s, "This is a screenshot of the working application, not a terminal mock-up. The Studio uses a browser-specific seed generator and renderer. It has five DOM-level checks and no captured-PNG hash or raster check; the Python release has six registered checks. Seeded Python/TypeScript byte parity is not claimed.")

    s = slide(prs, "Architecture", 7)
    for x, title, body in [( .45, "Scenario", "Authoritative structured data.\nNever sent to the evaluated model."), (5.1, "ScenarioView", "Painted text and chart geometry.\nSchematic order from bounding boxes.")]:
        box(s, x, 1.58, 4.45, 1.6)
        heading(s, 1.78, title, x + .2, 4.05)
        text(s, x + .2, 2.28, 4.05, .75, body, 14)
    connector(s, 2.67, 3.24, 4.7, 3.75)
    connector(s, 7.32, 3.24, 5.3, 3.75)
    heading(s, 3.82, "The same deterministic oracle", 2.4, 5.2)
    text(s, .9, 4.43, 8.2, .55, "Disagreement is a validation failure. Agreement is one check, not proof of human legibility.", 16, BLUE, True)
    notes(s, "Chart values are recovered from rendered geometry using the published axis mapping. Alarms, production and maintenance are read from painted elements, not copied from the generator. Raster heuristics and human inspection remain complementary, and human inspection is still pending.")

    s = slide(prs, "Technologies", 8)
    rows = [("Python 3.12 + Pydantic", "Generation, typed contracts and oracle"), ("Playwright + HTML/CSS/SVG", "Dashboard capture and DOM evidence"), ("Pillow + NumPy", "Raster heuristics and statistical analysis"), ("Next.js + TypeScript + Recharts", "Static site, Studio and research charts"), ("cactus-compute 4.3.1 + httpx", "Local baseline and hosted adapters"), ("pytest + Chromium + LibreOffice", "Tests, browser QA and deck rendering")]
    for index, (technology, use) in enumerate(rows):
        y = 1.48 + index * .56
        if index % 2 == 0:
            box(s, .45, y - .05, 9.1, .5)
        text(s, .58, y, 4.25, .4, technology, 14, bold=True)
        text(s, 5.1, y, 4.3, .4, use, 13, MUTED)
    notes(s, "The website remains a Next.js static export compatible with Vercel. The Python pipeline and data structure are retained. Mirage is an optional dependency. No API credential is needed for generation, oracle, validation or unit tests.")

    s = slide(prs, "Validation evidence", 9, "Executed audit, counterfactuals, mutations and recorded pytest results; distinct populations.")
    stats = [(f"{validation['valid']}/{tasks}", "valid historical tasks", BLUE), (str(validation["invalid"]), "rejected: covered evidence", RED), (str(validation["review_required"]), "review flags; overlap possible", ORANGE), (str(tests["passed"]), f"tests passed; {tests['skipped']} skipped", BLUE)]
    for index, (value, label, color) in enumerate(stats):
        stat(s, .45 + index * 2.33, 1.45, value, label, color=color)
    heading(s, 2.85, f"{len(validation['registry'])} recorded Python checks", w=4.25)
    for index, check in enumerate(validation["registry"]):
        text(s, .45, 3.34 + index * .24, 4.25, .28, check["name"], 11)
    heading(s, 2.85, "Sensitivity evidence", 5.1, 4.45)
    text(s, 5.1, 3.35, 4.45, 1.5,
         f"{cf['answer_changing_succeeded']}/{cf['answer_changing_requested']} answer-changing; {cf['answer_invariant_succeeded']}/{cf['answer_invariant_requested']} invariant.\n"
         f"{mutations['legacy']['detected']}/{mutations['legacy']['total']} standard and {mutations['targeted']['detected']}/{mutations['targeted']['total']} targeted mutations detected.\n"
         f"Human decisions: {research['flagged_review']['reviewed']} of {research['flagged_review']['total_tasks']} flagged cases reviewed; "
         f"{research['flagged_review']['flagged']} still need a human.", 14)
    notes(s, f"A fresh audit rejects {validation['invalid']} historical tasks with covered readings. {validation['review_required']} review flags include archived/current-render differences and raster concerns. Historical PNGs and predictions are unchanged. Mutations corrupt manifests; they are not fifteen full screenshot rerenders. Counterfactuals do rerender and verify the fixed question. All {research['flagged_review']['total_tasks']} flagged cases were reviewed by a model inspection: {research['flagged_review']['approved']} approved, {research['flagged_review']['flagged']} still flagged for a human. That is not a human review of the whole dataset. Test totals are taken from a successful JUnit run.")

    s = slide(prs, "Model evaluation", 10, f"{data['accepted']} accepted tasks per mode; {sum(m['metrics']['attempted'] for m in models)} total model-task attempts; incompatible modes.")
    columns = [(.45, 2.4, "Mode"), (3.0, 1.65, "Accuracy"), (4.92, 1.7, "Scorable"), (6.7, 1.2, "Abstained"), (8.2, 1.3, "Median")]
    for x, w, value in columns:
        text(s, x, 1.55, w, .32, value, 12, MUTED, True)
    for index, model in enumerate(models):
        m = model["metrics"]
        y = 2.05 + index * 1.02
        text(s, .45, y, 2.4, .7, f"{model['metadata']['name']}\n{m['input_mode']}", 12, bold=True)
        text(s, 3.0, y, 1.7, .4, percent(m["accuracy"]["value"]), 19, BLUE, True)
        text(s, 3.0, y + .42, 1.75, .28, f"CI {ci(m['accuracy'])}", 9, MUTED)
        text(s, 4.92, y, 1.7, .7, f"{m['correct']}/{m['scorable']} correct\n{percent(m['coverage']['value'])} coverage", 12)
        text(s, 6.7, y, 1.2, .7, str(m["status_counts"].get("abstained", 0)), 19)
        text(s, 8.2, y, 1.3, .7, f"{m['latency']['median_ms']/1000:.2f} s\nn={m['latency']['n']}", 12)
    frontier = report.get("frontier_runs") or []
    fresh = next((run for run in frontier if run["label"] == "fresh-heldout-002"), None)
    heading(s, 4.12, "Question-conditioned vision model, fresh held-out set", w=9.1)
    if fresh:
        text(s, .45, 4.58, 9.1, .45,
             f"{fresh['model_id']}: {fresh['correct']}/{fresh['scorable']} correct ({percent(fresh['accuracy']['value'])}), "
             f"95% CI {ci(fresh['accuracy'])}. The interval includes the 25% chance reference, so this is not "
             f"below-chance performance; it is no reliable reading ability. {fresh['requested']} tasks, never published before this run.", 12, MUTED)
    else:
        text(s, .45, 4.58, 9.1, .45, "No question-conditioned run recorded.", 13, MUTED)
    notes(s, "Accuracy is correct divided by correct plus incorrect. Coverage is scorable divided by accepted tasks. Latency uses every recorded inference, including abstentions, and has a different denominator. Confidence intervals are Wilson 95%. Mirage decision form measures option discrimination; Mirage OCR measures option matching. These are not a model ranking. Both Mirage runs are historical and exclude the five tasks the current audit rejects. Test answers were previously disclosed. Explicit abstentions were recovered from immutable raw logs; they are not parse failures. The vision model received the image, the question and the options; on a freshly generated held-out set it answered 12 of 69 correctly, and the interval includes chance, so the honest claim is no reliable reading ability rather than below-chance performance.")

    s = slide(prs, "Estimated implementation cost", 11)
    stat(s, .45, 1.5, "0", "required paid API calls for the core pipeline", w=4.1)
    heading(s, 1.58, "Local resources", 5.1, 4.45)
    text(s, 5.1, 2.1, 4.45, 1.1, "CPU, memory, storage and Chromium.\nHardware and electricity are not costed.", 15)
    heading(s, 3.32, "Hosted inference is optional")
    text(s, .45, 3.85, 9.1, 1.0, "No hosted run was executed. No provider bill or total implementation cost is claimed. Usage and configured pricing can be recorded when a real run is made.", 17)
    notes(s, "Zero required API calls does not mean zero total cost. The implementation uses local compute. There is no verified cost estimate for developer time, infrastructure or hosted inference. A timeout can still be billable; missing usage is unknown, not free.")

    s = slide(prs, "Deliverables", 12)
    deliverables = [("Application", "Studio, task browser, evaluation and validation"), ("Source and reports", f"Private GitHub repository; {benchmark['benchmark_version']}"), ("Evidence", f"{tasks} archived tasks, manifest, split audit and parity"), ("Presentation", f"Editable PPTX/PDF; {data['demo']['duration_seconds']:.0f}-second captioned app recording")]
    for index, (name, detail) in enumerate(deliverables):
        y = 1.48 + index * .58
        text(s, .45, y, 2.35, .35, name, 14, bold=True)
        text(s, 2.95, y, 6.6, .4, detail, 14)
    box(s, .45, 4.12, 9.1, .88)
    text(s, .65, 4.26, 8.7, .6, "Submission blockers: human confirmation of four flagged tasks, approved repository access and portal upload.", 14, ORANGE, True)
    notes(s, f"Materialized Python/TypeScript parity passed on {data['parity']['tasks']} tasks with zero oracle or validation mismatches. Full seeded generator or identical rendering parity is not claimed. The repository remains private as requested; a public-repository requirement needs the owner's access decision. No portal submission or video hosting has been performed.")

    s = slide(prs, "", 13)
    picture(s, MEDIA / "image3.png", 0, 0, 10, 5.625, "Official Innodata closing artwork")
    text(s, .65, 4.78, 8.7, .35, "opsight-benchmark.vercel.app", 17, WHITE, True)
    notes(s, "Open Studio to run the project. Read Evaluation with its coverage and denominators. The next experimental steps are a genuine question-conditioned frontier run and independent human review. Both remain pending rather than being represented as completed evidence.")


def main() -> int:
    data = load_release()
    MEDIA.mkdir(exist_ok=True)
    with zipfile.ZipFile(TEMPLATE) as archive:
        for index in (1, 2, 3):
            (MEDIA / f"image{index}.png").write_bytes(archive.read(f"ppt/media/image{index}.png"))
    prs = Presentation(str(TEMPLATE))
    for slide_id in list(prs.slides._sldIdLst):
        prs.part.drop_rel(slide_id.rId)
        prs.slides._sldIdLst.remove(slide_id)
    build(prs, data)
    for item in prs.slides:
        transition = etree.Element(f"{{{P}}}transition", spd="fast")
        etree.SubElement(transition, f"{{{P}}}fade")
        timing = item._element.find(f"{{{P}}}timing")
        if timing is None:
            item._element.append(transition)
        else:
            item._element.insert(item._element.index(timing), transition)
    prs.core_properties.title = "OpsSight - The Silicon OGs"
    prs.core_properties.author = "Parthajit Das"
    prs.core_properties.subject = data["benchmark"]["benchmark_version"]
    prs.save(str(OUTPUT))
    receipt = {"deck_sha256": hashlib.sha256(OUTPUT.read_bytes()).hexdigest(),
               "slides": len(prs.slides), "sources": data["sources"],
               "benchmark": data["benchmark"]["benchmark_version"], "run": data["report"]["run_id"],
               "tests": data["tests"], "visual_review": "pending"}
    (RELEASE / "deck-build.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"Built {OUTPUT.name}: {len(prs.slides)} editable official-template slides")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
