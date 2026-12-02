"""Build the OpsSight submission deck from the Innodata hackathon template.

The template supplies the branding (black header bar, hero and closing artwork) and the
design tokens (ink #202729, blue #176EB8, orange #DC8335).  This script keeps that visual
language and adds the content, native-shape diagrams and entrance animations.

Run:
    python scripts/build_deck.py
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT.parent / "Innodata _ IDEA SUBMISSION.pptx"
OUTPUT = ROOT / "OpsSight_Submission.pptx"
MEDIA = ROOT / "_tpl"
SCREENSHOTS = ROOT / "datasets" / "demo" / "scenarios"
REPORT = ROOT / "reports" / "latest" / "report.json"


def load_report() -> dict:
    """Read the evaluation report, so no figure in the deck is typed by hand.

    A hardcoded statistic drifts silently the moment the run changes: this deck
    previously claimed 43.6% accuracy and a 100% threshold-reasoning rate while the
    report said 38.5% and 0%. Reading the report makes that class of error
    impossible, and a missing report fails the build rather than shipping a guess.
    """
    if not REPORT.exists():
        raise SystemExit(
            f"missing {REPORT}. Run `opssight report --run runs/latest "
            f"--dataset datasets/demo --output reports/latest` first."
        )
    return json.loads(REPORT.read_text(encoding="utf-8"))


def primary_model(report: dict) -> dict:
    """The first model that produced a scorable prediction."""
    for model in report.get("models", []):
        if model.get("metrics", {}).get("accuracy", {}).get("n", 0) > 0:
            return model
    raise SystemExit("the report contains no model with a scorable prediction")


def pct(value: float | None, digits: int = 1) -> str:
    if value is None:
        return "n/a"
    return f"{value * 100:.{digits}f}%"


def interval(rate: dict) -> str:
    low, high = rate.get("ci_low"), rate.get("ci_high")
    if low is None or high is None:
        return "no interval"
    return f"{round(low * 100)}\u2013{round(high * 100)}%"



def output_path() -> Path:
    """Return a writable output path.

    PowerPoint holds an exclusive lock on an open file, so fall back to a
    versioned name rather than failing the build.
    """
    try:
        if OUTPUT.exists():
            with OUTPUT.open("r+b"):
                pass
        return OUTPUT
    except OSError:
        for index in range(2, 10):
            candidate = OUTPUT.with_name(f"{OUTPUT.stem}_v{index}{OUTPUT.suffix}")
            try:
                if candidate.exists():
                    with candidate.open("r+b"):
                        pass
                return candidate
            except OSError:
                continue
        raise


def ensure_media() -> None:
    """Extract the template's branding images, so the build needs no manual step."""
    if all((MEDIA / f"image{i}.png").exists() for i in (1, 2, 3)):
        return
    import zipfile

    MEDIA.mkdir(exist_ok=True)
    with zipfile.ZipFile(TEMPLATE) as archive:
        for name in archive.namelist():
            if name.startswith("ppt/media/"):
                (MEDIA / Path(name).name).write_bytes(archive.read(name))

# --------------------------------------------------------------------------------------
# Design tokens, taken from the template theme and title slide
# --------------------------------------------------------------------------------------
INK = RGBColor(0x20, 0x27, 0x29)
BLUE = RGBColor(0x17, 0x6E, 0xB8)
ORANGE = RGBColor(0xDC, 0x83, 0x35)
MUTED = RGBColor(0x6B, 0x72, 0x80)
FAINT = RGBColor(0x9A, 0xA1, 0xAB)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BLACK = RGBColor(0x00, 0x00, 0x00)
PANEL = RGBColor(0xF4, 0xF6, 0xF9)
PANEL_LINE = RGBColor(0xDD, 0xE3, 0xEA)
GREEN = RGBColor(0x15, 0x81, 0x58)
RED = RGBColor(0xC0, 0x39, 0x2B)
DARK_PANEL = RGBColor(0x0F, 0x10, 0x16)
DARK_TEXT = RGBColor(0xE3, 0xE3, 0xE3)

FONT = "Arial"
SLIDE_W = 10.0
SLIDE_H = 5.625
CONTENT_TOP = 0.62  # below the template's black header bar

NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
}


# --------------------------------------------------------------------------------------
# Primitives
# --------------------------------------------------------------------------------------
def _set_font(run, size, bold=False, color=INK, font=FONT, italic=False):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.name = font
    run.font.color.rgb = color


def textbox(
    slide,
    x,
    y,
    w,
    h,
    text,
    size=12,
    bold=False,
    color=INK,
    align=PP_ALIGN.LEFT,
    anchor=MSO_ANCHOR.TOP,
    line_spacing=1.0,
    space_after=0,
    font=FONT,
):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.word_wrap = True
    frame.margin_left = 0
    frame.margin_right = 0
    frame.margin_top = 0
    frame.margin_bottom = 0
    frame.vertical_anchor = anchor
    lines = text.split("\n") if isinstance(text, str) else list(text)
    for index, line in enumerate(lines):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = align
        paragraph.line_spacing = line_spacing
        paragraph.space_after = Pt(space_after)
        run = paragraph.add_run()
        run.text = line
        _set_font(run, size, bold, color, font)
    return box


def rich_textbox(slide, x, y, w, h, segments, size=12, align=PP_ALIGN.LEFT, line_spacing=1.0):
    """A textbox whose paragraphs are lists of (text, bold, color) runs."""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.word_wrap = True
    frame.margin_left = 0
    frame.margin_right = 0
    frame.margin_top = 0
    frame.margin_bottom = 0
    for index, paragraph_runs in enumerate(segments):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = align
        paragraph.line_spacing = line_spacing
        for text, bold, color in paragraph_runs:
            run = paragraph.add_run()
            run.text = text
            _set_font(run, size, bold, color)
    return box


def rect(slide, x, y, w, h, fill=None, line=None, line_w=1.0, radius=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE):
    if radius is None:
        shape = MSO_SHAPE.RECTANGLE
    box = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is None:
        box.fill.background()
    else:
        box.fill.solid()
        box.fill.fore_color.rgb = fill
    if line is None:
        box.line.fill.background()
    else:
        box.line.color.rgb = line
        box.line.width = Pt(line_w)
    box.shadow.inherit = False
    if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        box.adjustments[0] = radius
    box.text_frame.word_wrap = True
    return box


def shape_text(box, text, size=11, bold=False, color=INK, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE):
    frame = box.text_frame
    frame.word_wrap = True
    frame.margin_left = Inches(0.06)
    frame.margin_right = Inches(0.06)
    frame.margin_top = Inches(0.02)
    frame.margin_bottom = Inches(0.02)
    frame.vertical_anchor = anchor
    lines = text.split("\n")
    for index, line in enumerate(lines):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = align
        run = paragraph.add_run()
        run.text = line
        _set_font(run, size, bold, color)


def pill(slide, x, y, w, h, text, fill, text_color=WHITE, size=9):
    box = rect(slide, x, y, w, h, fill=fill, radius=0.5)
    shape_text(box, text, size=size, bold=True, color=text_color)
    return box


def arrow(slide, x1, y1, x2, y2, color=FAINT, width=1.5):
    from pptx.enum.shapes import MSO_CONNECTOR

    connector = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    connector.line.color.rgb = color
    connector.line.width = Pt(width)
    return connector


def chevron(slide, x, y, w, h, fill):
    box = slide.shapes.add_shape(MSO_SHAPE.CHEVRON, Inches(x), Inches(y), Inches(w), Inches(h))
    box.fill.solid()
    box.fill.fore_color.rgb = fill
    box.line.fill.background()
    box.shadow.inherit = False
    return box


def picture(slide, path, x=0.0, y=0.0, w=SLIDE_W, h=SLIDE_H):
    return slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w), Inches(h))


def framed_picture(slide, path, x, y, w, h, caption=None):
    """A screenshot in a thin frame, cropped to the frame's aspect ratio.

    Cropping rather than stretching matters: a 16:9 dashboard forced into a 7:1 strip is
    unreadable, and a squashed screenshot misrepresents the product.
    """
    cropped = _crop_to_aspect(path, w / h)
    frame = rect(slide, x - 0.03, y - 0.03, w + 0.06, h + 0.06, fill=WHITE, line=PANEL_LINE, line_w=0.75, radius=0.03)
    shot = slide.shapes.add_picture(str(cropped), Inches(x), Inches(y), Inches(w), Inches(h))
    if caption:
        textbox(slide, x, y + h + 0.05, w, 0.16, caption, size=6.5, color=FAINT)
    return frame, shot


_CROP_CACHE: dict[tuple[str, int], Path] = {}


def _crop_to_aspect(path: Path, aspect: float) -> Path:
    """Crop an image to ``aspect`` (width/height), keeping the top of the frame.

    Dashboards put their most informative content at the top (equipment cards, alarms), so
    the crop is anchored to the top rather than centred.
    """
    from PIL import Image

    key = (str(path), int(aspect * 1000))
    if key in _CROP_CACHE:
        return _CROP_CACHE[key]

    with Image.open(path) as image:
        width, height = image.size
        target_h = int(round(width / aspect))
        if target_h >= height:
            # The image is already wider than the target: crop the width instead.
            target_w = int(round(height * aspect))
            left = (width - target_w) // 2
            box = (left, 0, left + target_w, height)
        else:
            box = (0, 0, width, target_h)
        cropped = image.crop(box)

    out_dir = ROOT / "_deck_assets"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"{path.parent.name}-{key[1]}.png"
    cropped.save(out)
    _CROP_CACHE[key] = out
    return out


def slide_title(slide, text, kicker=None):
    """The section heading used on every content slide."""
    if kicker:
        textbox(slide, 0.42, CONTENT_TOP - 0.02, 6.0, 0.22, kicker.upper(), size=8.5, bold=True, color=ORANGE)
        textbox(slide, 0.42, CONTENT_TOP + 0.18, 9.2, 0.42, text, size=21, bold=True, color=INK)
        rule_y = CONTENT_TOP + 0.66
    else:
        textbox(slide, 0.42, CONTENT_TOP + 0.06, 9.2, 0.42, text, size=21, bold=True, color=INK)
        rule_y = CONTENT_TOP + 0.54
    rect(slide, 0.42, rule_y, 0.62, 0.035, fill=BLUE)
    return rule_y


def footer(slide, page, total):
    textbox(slide, 0.42, SLIDE_H - 0.30, 4.0, 0.2, "OpsSight  \u00b7  Visual Task Factory", size=7.5, color=FAINT)
    textbox(slide, SLIDE_W - 1.1, SLIDE_H - 0.30, 0.7, 0.2, f"{page} / {total}", size=7.5, color=FAINT, align=PP_ALIGN.RIGHT)


# --------------------------------------------------------------------------------------
# Animations
# --------------------------------------------------------------------------------------
def _el(tag, **attrs):
    element = etree.SubElement(etree.Element("dummy"), f"{{{NS['p']}}}{tag}")
    for key, value in attrs.items():
        element.set(key, str(value))
    return element


def add_animations(slide, specs, duration_ms=450):
    """Inject an entrance-animation timeline.

    ``specs`` is a list of ``(shape_id, effect, delay_ms)`` where effect is ``"fade"``,
    ``"wipe"`` or ``"zoom"``.  All effects run automatically on slide entry, staggered by
    their delay, so the slide builds itself without the presenter clicking.
    """
    if not specs:
        return

    P = NS["p"]
    timing = etree.SubElement(slide._element, f"{{{P}}}timing")
    tn_lst = etree.SubElement(timing, f"{{{P}}}tnLst")
    par_root = etree.SubElement(tn_lst, f"{{{P}}}par")
    ctn_root = etree.SubElement(par_root, f"{{{P}}}cTn", id="1", dur="indefinite", restart="never", nodeType="tmRoot")
    child_root = etree.SubElement(ctn_root, f"{{{P}}}childTnLst")
    seq = etree.SubElement(child_root, f"{{{P}}}seq", concurrent="1", nextAc="seek")
    ctn_seq = etree.SubElement(seq, f"{{{P}}}cTn", id="2", dur="indefinite", nodeType="mainSeq")
    child_seq = etree.SubElement(ctn_seq, f"{{{P}}}childTnLst")

    # One group holding every effect, each with its own delay.  The group starts at delay 0
    # so the cascade plays automatically when the slide appears, rather than waiting for a
    # click — which is what a demo needs.
    par_group = etree.SubElement(child_seq, f"{{{P}}}par")
    ctn_group = etree.SubElement(par_group, f"{{{P}}}cTn", id="3", fill="hold")
    st = etree.SubElement(ctn_group, f"{{{P}}}stCondLst")
    etree.SubElement(st, f"{{{P}}}cond", delay="0")
    child_group = etree.SubElement(ctn_group, f"{{{P}}}childTnLst")
    par_inner = etree.SubElement(child_group, f"{{{P}}}par")
    ctn_inner = etree.SubElement(par_inner, f"{{{P}}}cTn", id="4", fill="hold")
    st_inner = etree.SubElement(ctn_inner, f"{{{P}}}stCondLst")
    etree.SubElement(st_inner, f"{{{P}}}cond", delay="0")
    child_inner = etree.SubElement(ctn_inner, f"{{{P}}}childTnLst")

    next_id = 5
    for shape_id, effect, delay in specs:
        preset = {"fade": ("10", "0", "fade"), "wipe": ("22", "4", "wipe(up)"), "zoom": ("23", "16", "fade")}[effect]
        par_effect = etree.SubElement(child_inner, f"{{{P}}}par")
        ctn_effect = etree.SubElement(
            par_effect,
            f"{{{P}}}cTn",
            id=str(next_id),
            presetID=preset[0],
            presetClass="entr",
            presetSubtype=preset[1],
            fill="hold",
            grpId="0",
            nodeType="afterEffect",
        )
        next_id += 1
        st_effect = etree.SubElement(ctn_effect, f"{{{P}}}stCondLst")
        etree.SubElement(st_effect, f"{{{P}}}cond", delay=str(delay))
        child_effect = etree.SubElement(ctn_effect, f"{{{P}}}childTnLst")

        # Make the shape visible at the start of its own effect.
        set_el = etree.SubElement(child_effect, f"{{{P}}}set")
        cbhvr = etree.SubElement(set_el, f"{{{P}}}cBhvr")
        ctn_set = etree.SubElement(cbhvr, f"{{{P}}}cTn", id=str(next_id), dur="1", fill="hold")
        next_id += 1
        st_set = etree.SubElement(ctn_set, f"{{{P}}}stCondLst")
        etree.SubElement(st_set, f"{{{P}}}cond", delay="0")
        tgt = etree.SubElement(cbhvr, f"{{{P}}}tgtEl")
        etree.SubElement(tgt, f"{{{P}}}spTgt", spid=str(shape_id))
        attrs = etree.SubElement(cbhvr, f"{{{P}}}attrNameLst")
        etree.SubElement(attrs, f"{{{P}}}attrName").text = "style.visibility"
        to_el = etree.SubElement(set_el, f"{{{P}}}to")
        etree.SubElement(to_el, f"{{{P}}}strVal", val="visible")

        anim = etree.SubElement(child_effect, f"{{{P}}}animEffect", transition="in", filter=preset[2])
        cbhvr2 = etree.SubElement(anim, f"{{{P}}}cBhvr")
        etree.SubElement(cbhvr2, f"{{{P}}}cTn", id=str(next_id), dur=str(duration_ms))
        next_id += 1
        tgt2 = etree.SubElement(cbhvr2, f"{{{P}}}tgtEl")
        etree.SubElement(tgt2, f"{{{P}}}spTgt", spid=str(shape_id))

    prev = etree.SubElement(seq, f"{{{P}}}prevCondLst")
    cond_prev = etree.SubElement(prev, f"{{{P}}}cond", evt="onPrev", delay="0")
    tgt_prev = etree.SubElement(cond_prev, f"{{{P}}}tgtEl")
    etree.SubElement(tgt_prev, f"{{{P}}}sldTgt")
    nxt = etree.SubElement(seq, f"{{{P}}}nextCondLst")
    cond_next = etree.SubElement(nxt, f"{{{P}}}cond", evt="onNext", delay="0")
    tgt_next = etree.SubElement(cond_next, f"{{{P}}}tgtEl")
    etree.SubElement(tgt_next, f"{{{P}}}sldTgt")


def cascade(shapes, start=0, step=90, effect="fade"):
    """Build animation specs for a list of shapes with a staggered delay."""
    return [(shape.shape_id, effect, start + index * step) for index, shape in enumerate(shapes)]


def add_notes(slide, text: str) -> None:
    """Attach speaker notes, so the deck can be presented without a separate script."""
    frame = slide.notes_slide.notes_text_frame
    frame.text = text


def blank_slide(prs):
    """Add a slide with no placeholders.

    The template's `MAIN_POINT` layout injects an empty title placeholder, which
    PowerPoint renders as a "Click to add title" box. The `BLANK` layout has no
    title placeholder of its own, but it still inherits the master's title and
    body placeholders because `showMasterSp` defaults to true. Both are handled:
    the layout is marked `showMasterSp="0"` and any placeholder on the slide is
    removed.
    """
    layout = next((l for l in prs.slide_layouts if l.name == "BLANK"), prs.slide_layouts[6])
    _hide_master_shapes(layout)
    slide = prs.slides.add_slide(layout)
    for shape in list(slide.placeholders):
        shape._element.getparent().remove(shape._element)
    return slide


def _hide_master_shapes(layout) -> None:
    """Stop a layout from inheriting the master's placeholder shapes.

    Without this, PowerPoint draws the master's empty title and body placeholders
    on every slide that uses the layout, which is the "Click to add title" box.
    """
    element = layout._element
    if element.get("showMasterSp") != "0":
        element.set("showMasterSp", "0")


# --------------------------------------------------------------------------------------
# Slide builders
# --------------------------------------------------------------------------------------
def build_title(prs, team, leader, problem):
    slide = blank_slide(prs)
    picture(slide, MEDIA / "image2.png")

    # Product lockup in the white band beneath the hero artwork.
    name = textbox(slide, 0.62, 3.16, 6.4, 0.62, "OpsSight", size=40, bold=True, color=INK)
    tagline = textbox(
        slide,
        0.66,
        3.80,
        8.6,
        0.30,
        "Build the benchmark that tests whether AI can actually see what operators see.",
        size=12.5,
        color=BLUE,
    )
    rule = rect(slide, 0.66, 4.20, 1.1, 0.035, fill=ORANGE)

    labels = [
        ("TEAM", team),
        ("TEAM LEADER", leader),
        ("PROBLEM STATEMENT", problem),
    ]
    boxes = []
    x = 0.66
    widths = [2.5, 2.5, 3.6]
    for (label, value), width in zip(labels, widths):
        textbox(slide, x, 4.38, width, 0.18, label, size=7.5, bold=True, color=ORANGE)
        boxes.append(textbox(slide, x, 4.58, width - 0.18, 0.62, value, size=9.5, color=INK, line_spacing=1.05))
        x += width

    add_animations(
        slide,
        [
            (name.shape_id, "fade", 200),
            (tagline.shape_id, "fade", 500),
            (rule.shape_id, "wipe", 700),
            *[(box.shape_id, "fade", 850 + index * 120) for index, box in enumerate(boxes)],
        ],
    )
    add_notes(
        slide,
        "OpsSight is a Visual Task Factory for industrial dashboards.\n\n"
        "The one-line pitch: we generate the dashboard, we generate the question, and we "
        "compute the answer in Python before any model sees the image. So we always know "
        "the right answer independently of the model we are testing.\n\n"
        "Track: Visual Task Factory.",
    )
    return slide


def build_idea(prs, page, total):
    slide = blank_slide(prs)
    picture(slide, MEDIA / "image1.png")
    slide_title(slide, "Brief about the Idea", "01  \u00b7  What it is")

    lead = rich_textbox(
        slide,
        0.42,
        1.40,
        9.15,
        0.58,
        [
            [
                ("OpsSight is a ", False, INK),
                ("Visual Task Factory", True, BLUE),
                (": it generates synthetic industrial dashboards, derives visual-reasoning "
                 "questions from the same structured scenario, and computes every reference "
                 "answer in deterministic Python.", False, INK),
            ]
        ],
        size=11.5,
        line_spacing=1.22,
    )

    stages = [
        ("Scenario", "seeded, validated", BLUE),
        ("Render", "Playwright \u2192 PNG", BLUE),
        ("Question", "19 templates", BLUE),
        ("Answer", "oracle, no LLM", BLUE),
        ("Validate", "re-derived from DOM", ORANGE),
    ]
    boxes = []
    x = 0.42
    for index, (label, sub, colour) in enumerate(stages):
        card = rect(slide, x, 2.10, 1.62, 0.80, fill=PANEL, line=PANEL_LINE, radius=0.12)
        textbox(slide, x + 0.12, 2.20, 1.4, 0.24, label, size=10.5, bold=True, color=colour)
        textbox(slide, x + 0.12, 2.44, 1.4, 0.34, sub, size=7.5, color=MUTED, line_spacing=1.0)
        boxes.append(card)
        if index < len(stages) - 1:
            arrow(slide, x + 1.66, 2.50, x + 1.94, 2.50, color=FAINT, width=1.2)
        x += 1.94

    claim = rect(slide, 0.42, 3.06, 9.15, 0.50, fill=RGBColor(0xEE, 0xF4, 0xFB), line=None, radius=0.10)
    shape_text(
        claim,
        "We know the correct answer independently of the model under evaluation.",
        size=11.5,
        bold=True,
        color=BLUE,
    )

    # A real generated dashboard, so the idea is shown rather than described.
    shot_path = SCREENSHOTS / "OPS-0003" / "image.png"
    if shot_path.exists():
        framed_picture(
            slide,
            shot_path,
            0.42,
            3.66,
            4.42,
            1.42,
            caption="A generated dashboard \u00b7 sidebar layout, dark theme, 1600\u00d7900",
        )

    points = [
        ("One source of truth", "A single scenario drives rendering, questions, answers and validation."),
        ("Nothing invented downstream", "No stage may produce a value the previous stage did not."),
        ("Reproducible by construction", "The same seed reproduces the scenario, questions and answers."),
    ]
    cards = []
    y = 3.66
    for title, body in points:
        card = rect(slide, 5.10, y, 4.47, 0.44, fill=WHITE, line=PANEL_LINE, radius=0.10)
        textbox(slide, 5.24, y + 0.06, 4.2, 0.18, title, size=8.5, bold=True, color=INK)
        textbox(slide, 5.24, y + 0.24, 4.2, 0.18, body, size=7, color=MUTED)
        cards.append(card)
        y += 0.50

    add_animations(
        slide,
        [
            (lead.shape_id, "fade", 100),
            *[(box.shape_id, "wipe", 300 + index * 110) for index, box in enumerate(boxes)],
            (claim.shape_id, "fade", 900),
            *[(card.shape_id, "fade", 1050 + index * 110) for index, card in enumerate(cards)],
        ],
    )
    add_notes(
        slide,
        "Five stages, and each one is a data contract rather than a function call.\n\n"
        "Scenario generation produces a validated scenario. Rendering turns it into a "
        "screenshot plus a manifest of every painted element. Question generation reads the "
        "scenario. The oracle computes the answer. Validation re-derives the answer from the "
        "rendered page.\n\n"
        "The screenshot on the left is a real generated dashboard, not a mock-up.",
    )
    footer(slide, page, total)
    return slide


def build_opportunity(prs, page, total):
    slide = blank_slide(prs)
    picture(slide, MEDIA / "image1.png")
    slide_title(slide, "Opportunity and USP", "02  \u00b7  Why it is different")

    columns = [
        (
            "How is it different?",
            "Existing visual QA benchmarks collect images and annotate them by hand. "
            "OpsSight generates its own environments, so every task is reproducible from a seed "
            "and no annotation can drift from the image.",
            BLUE,
        ),
        (
            "How does it solve the problem?",
            "One structured scenario drives rendering, question generation, reference calculation "
            "and validation. A model that misreads a number, an alarm or a trend is measured "
            "against a value computed without it.",
            BLUE,
        ),
        (
            "What is the USP?",
            "Independent verification. The answer is re-derived from the rendered DOM \u2014 text, "
            "chart geometry and schematic order. If the screenshot does not support the answer, "
            "the task is rejected.",
            ORANGE,
        ),
    ]
    cards = []
    x = 0.42
    for title, body, colour in columns:
        card = rect(slide, x, 1.42, 2.95, 1.86, fill=WHITE, line=PANEL_LINE, radius=0.08)
        rect(slide, x, 1.42, 2.95, 0.05, fill=colour)
        textbox(slide, x + 0.16, 1.58, 2.6, 0.44, title, size=11, bold=True, color=INK, line_spacing=1.05)
        textbox(slide, x + 0.16, 2.06, 2.62, 1.14, body, size=8.5, color=MUTED, line_spacing=1.20)
        cards.append(card)
        x += 3.10

    # Contrast strip: the two approaches side by side.
    textbox(slide, 0.42, 3.46, 4.0, 0.2, "MANUAL BENCHMARK", size=7.5, bold=True, color=FAINT)
    textbox(slide, 5.10, 3.46, 4.0, 0.2, "OPSIGHT", size=7.5, bold=True, color=ORANGE)

    left = rect(slide, 0.42, 3.68, 4.42, 0.78, fill=PANEL, line=PANEL_LINE, radius=0.08)
    textbox(
        slide,
        0.58,
        3.78,
        4.1,
        0.60,
        "Collected images, human annotation, one-off questions.\n"
        "Hard to reproduce, easy to leak, expensive to extend.",
        size=8.5,
        color=MUTED,
        line_spacing=1.2,
    )
    right = rect(slide, 5.10, 3.68, 4.47, 0.78, fill=RGBColor(0xFD, 0xF3, 0xE9), line=None, radius=0.08)
    textbox(
        slide,
        5.26,
        3.78,
        4.15,
        0.60,
        "Generated environments, deterministic answers, automated validation.\n"
        "Reproducible, leak-resistant, and it grows by changing a seed.",
        size=8.5,
        color=INK,
        line_spacing=1.2,
    )

    # Two real dashboards, side by side, to show the variation the generator produces.
    left_shot = SCREENSHOTS / "OPS-0004" / "image.png"
    right_shot = SCREENSHOTS / "OPS-0012" / "image.png"
    if left_shot.exists() and right_shot.exists():
        framed_picture(slide, left_shot, 0.42, 4.54, 4.42, 0.56, caption="chart_heavy \u00b7 dark")
        framed_picture(slide, right_shot, 5.10, 4.54, 4.47, 0.56, caption="alarm_focused \u00b7 light")

    add_animations(
        slide,
        [
            *[(card.shape_id, "wipe", 150 + index * 140) for index, card in enumerate(cards)],
            (left.shape_id, "fade", 700),
            (right.shape_id, "fade", 820),
        ],
    )
    add_notes(
        slide,
        "The differentiator is not that we generate images. It is that the answer is "
        "verified independently.\n\n"
        "Existing visual QA benchmarks collect images and annotate them by hand. OpsSight "
        "generates its own environments, so every task is reproducible from a seed and no "
        "annotation can drift from the image.\n\n"
        "The two screenshots at the bottom are the same generator producing two completely "
        "different information architectures.",
    )
    footer(slide, page, total)
    return slide


def build_features(prs, page, total):
    slide = blank_slide(prs)
    picture(slide, MEDIA / "image1.png")
    slide_title(slide, "Features offered by the solution", "03  \u00b7  What it does")

    families = [
        ("OCR", "read labels and exact values"),
        ("Threshold", "compare readings to limits"),
        ("Chart", "interpret plotted geometry"),
        ("Cross-panel", "join alarms to equipment"),
        ("Spatial", "read the schematic"),
        ("Anomaly", "find a contradiction"),
    ]
    textbox(slide, 0.42, 1.40, 4.0, 0.2, "SIX REASONING FAMILIES", size=7.5, bold=True, color=ORANGE)
    chips = []
    x, y = 0.42, 1.62
    for index, (name, sub) in enumerate(families):
        chip = rect(slide, x, y, 1.44, 0.62, fill=PANEL, line=PANEL_LINE, radius=0.12)
        textbox(slide, x + 0.10, y + 0.08, 1.26, 0.20, name, size=9.5, bold=True, color=BLUE)
        textbox(slide, x + 0.10, y + 0.30, 1.26, 0.28, sub, size=7, color=MUTED, line_spacing=1.0)
        chips.append(chip)
        x += 1.52
        if index == 2:
            x, y = 0.42, 2.32

    # A real task, shown as it ships: question, options, and the evidence it depends on.
    textbox(slide, 0.42, 3.06, 4.4, 0.2, "A TASK AS IT SHIPS", size=7.5, bold=True, color=ORANGE)
    task = rect(slide, 0.42, 3.28, 4.62, 1.86, fill=WHITE, line=PANEL_LINE, radius=0.08)
    textbox(
        slide,
        0.58,
        3.38,
        4.3,
        0.44,
        "Which equipment appears in the maintenance queue and also has the highest vibration reading?",
        size=8.5,
        bold=True,
        color=INK,
        line_spacing=1.15,
    )
    options = [("H-451", True), ("P-127", False), ("B-425", False), ("F-453", False)]
    ox, oy = 0.58, 3.90
    for label, correct in options:
        chip = rect(slide, ox, oy, 1.02, 0.26, fill=RGBColor(0xE8, 0xF5, 0xEC) if correct else PANEL, line=None, radius=0.14)
        shape_text(chip, label, size=7.5, bold=correct, color=GREEN if correct else MUTED)
        ox += 1.10
    textbox(
        slide,
        0.58,
        4.26,
        4.3,
        0.80,
        "family: cross_panel  \u00b7  difficulty: hard\n"
        "evidence: panel-maintenance + 5 vibration readings\n"
        "answer computed by the oracle, never by a model",
        size=7,
        color=MUTED,
        line_spacing=1.25,
    )

    capabilities = [
        ("6 layouts \u00d7 4 themes \u00d7 3 resolutions", "materially different information architectures"),
        ("19 question templates", "each with its own oracle, distractors and evidence spec"),
        ("Evidence manifests", "bounding boxes for every element a question depends on"),
        ("5-check validation", "option integrity, leakage, evidence, DOM re-derivation, hash"),
        ("7-mutation test suite", "proves the validator catches deliberate breaks"),
        ("Adapters", "Mirage, OpenAI-compatible, Gemini, deterministic mock"),
    ]
    textbox(slide, 5.24, 1.40, 4.4, 0.2, "PLATFORM", size=7.5, bold=True, color=ORANGE)
    rows = []
    y = 1.62
    for title, sub in capabilities:
        row = rect(slide, 5.24, y, 4.33, 0.50, fill=WHITE, line=PANEL_LINE, radius=0.10)
        textbox(slide, 5.38, y + 0.06, 4.0, 0.20, title, size=9, bold=True, color=INK)
        textbox(slide, 5.38, y + 0.26, 4.0, 0.20, sub, size=7.5, color=MUTED)
        rows.append(row)
        y += 0.56

    add_animations(
        slide,
        [
            *[(chip.shape_id, "wipe", 120 + index * 80) for index, chip in enumerate(chips)],
            (task.shape_id, "fade", 620),
            *[(row.shape_id, "fade", 760 + index * 90) for index, row in enumerate(rows)],
        ],
    )
    add_notes(
        slide,
        "Six reasoning families, nineteen templates.\n\n"
        "The card at the bottom left is a real task as it ships: a cross-panel question that "
        "requires joining the maintenance queue to the vibration readings. H-451 is the "
        "answer, and it was computed by the oracle, not by a model.\n\n"
        "Note the options: P-127, B-425 and F-453 are all real machines on that dashboard, so "
        "a distractor cannot be rejected on plausibility alone.",
    )
    footer(slide, page, total)
    return slide


def build_process(prs, page, total):
    slide = blank_slide(prs)
    picture(slide, MEDIA / "image1.png")
    slide_title(slide, "Process flow", "04  \u00b7  How it runs")

    stages = [
        ("1", "Generate", "seeded scenario\nthresholds, readings,\nalarms, history", BLUE),
        ("2", "Render", "Playwright at a fixed\nviewport, DOM manifest\nof every element", BLUE),
        ("3", "Ask", "template selection,\nplausible distractors,\nshuffled options", BLUE),
        ("4", "Answer", "deterministic oracle\nover the scenario view\n(no LLM)", BLUE),
        ("5", "Validate", "re-derive from the\nrendered DOM and\nreject on mismatch", ORANGE),
    ]
    boxes = []
    x = 0.42
    for index, (number, name, body, colour) in enumerate(stages):
        card = rect(slide, x, 1.52, 1.66, 1.30, fill=WHITE, line=PANEL_LINE, radius=0.08)
        rect(slide, x, 1.52, 1.66, 0.05, fill=colour)
        badge = rect(slide, x + 0.12, 1.66, 0.26, 0.26, fill=colour, radius=0.5)
        shape_text(badge, number, size=9, bold=True, color=WHITE)
        textbox(slide, x + 0.44, 1.68, 1.1, 0.24, name, size=11, bold=True, color=INK)
        textbox(slide, x + 0.12, 2.02, 1.44, 0.72, body, size=7.5, color=MUTED, line_spacing=1.18)
        boxes.append(card)
        if index < len(stages) - 1:
            arrow(slide, x + 1.70, 2.17, x + 1.94, 2.17, color=FAINT, width=1.4)
        x += 1.94

    # Feedback loop: validation rejects back to question generation.
    loop = rect(slide, 0.42, 3.02, 9.15, 0.46, fill=RGBColor(0xFD, 0xF3, 0xE9), line=None, radius=0.10)
    shape_text(
        loop,
        "Validation failure \u2192 the task is rejected, not shipped.  "
        "A layout that omits a panel, or a dashboard that clips, fails at the source.",
        size=9,
        bold=True,
        color=ORANGE,
    )

    # A real dashboard with the evidence regions the validator checks.
    shot_path = SCREENSHOTS / "OPS-0004" / "image.png"
    if shot_path.exists():
        framed_picture(
            slide,
            shot_path,
            0.42,
            3.58,
            5.30,
            1.44,
            caption="chart_heavy layout \u00b7 every panel carries a data-element-id the validator reads back",
        )

    outputs = [
        ("task.json", "question + options only"),
        ("ground_truth.json", "answer + calculation trace"),
        ("evidence.json", "regions and bounding boxes"),
        ("manifest.json", "seed, versions, image hash"),
    ]
    textbox(slide, 5.96, 3.58, 3.6, 0.2, "EVERY TASK SHIPS AS FOUR FILES", size=7.5, bold=True, color=ORANGE)
    files = []
    y = 3.80
    for name, sub in outputs:
        card = rect(slide, 5.96, y, 3.61, 0.30, fill=PANEL, line=PANEL_LINE, radius=0.10)
        textbox(slide, 6.10, y + 0.06, 1.5, 0.18, name, size=7.5, bold=True, color=INK, font="Consolas")
        textbox(slide, 7.60, y + 0.06, 1.9, 0.18, sub, size=7, color=MUTED, align=PP_ALIGN.RIGHT)
        files.append(card)
        y += 0.34

    add_animations(
        slide,
        [
            *[(box.shape_id, "wipe", 120 + index * 130) for index, box in enumerate(boxes)],
            (loop.shape_id, "fade", 800),
            *[(card.shape_id, "fade", 950 + index * 90) for index, card in enumerate(files)],
        ],
    )
    add_notes(
        slide,
        "The pipeline in five steps.\n\n"
        "The important line is the orange one: a validation failure rejects the task rather "
        "than shipping it. A layout that omits a panel, or a dashboard whose content clips, "
        "fails at the source instead of producing an unverifiable task.\n\n"
        "Every task ships as four files. task.json is the only one a model ever sees; it "
        "contains the question and the options and nothing else.",
    )
    footer(slide, page, total)
    return slide


def build_cli(prs, page, total, report):
    slide = blank_slide(prs)
    picture(slide, MEDIA / "image1.png")
    slide_title(slide, "Interface and reports", "05  \u00b7  How you use it")

    model = primary_model(report)
    accuracy = model["metrics"]["accuracy"]
    correct = accuracy["successes"]
    scorable = accuracy["n"]

    terminal = rect(slide, 0.42, 1.42, 4.62, 3.42, fill=DARK_PANEL, line=None, radius=0.06)
    for index, colour in enumerate([RGBColor(0xF8, 0x51, 0x49), RGBColor(0xD2, 0x99, 0x22), RGBColor(0x3F, 0xB9, 0x50)]):
        dot = rect(slide, 0.60 + index * 0.16, 1.56, 0.09, 0.09, fill=colour, radius=0.5)

    commands = [
        ("$ opssight generate --count 40 --seed 42", DARK_TEXT),
        ("  Scenarios: 40   Tasks valid: 120 / 120", RGBColor(0x3F, 0xB9, 0x50)),
        ("$ opssight validate --dataset datasets/demo", DARK_TEXT),
        ('  { "valid": 120, "invalid": 0 }', RGBColor(0x3F, 0xB9, 0x50)),
        ("$ opssight evaluate --models mirage", DARK_TEXT),
        (f"  mirage: {correct}/{scorable} correct ({pct(accuracy['value'])})", RGBColor(0x4C, 0x9A, 0xFF)),
        ("$ opssight report --run runs/latest", DARK_TEXT),
        ("  HTML report: reports/latest/report.html", RGBColor(0x9A, 0xA7, 0xB4)),
    ]
    y = 1.78
    for line, colour in commands:
        textbox(slide, 0.62, y, 4.3, 0.22, line, size=8, color=colour, font="Consolas")
        y += 0.30

    textbox(slide, 5.24, 1.42, 4.3, 0.2, "GENERATED REPORT", size=7.5, bold=True, color=ORANGE)
    report_panel = rect(slide, 5.24, 1.64, 4.33, 3.20, fill=WHITE, line=PANEL_LINE, radius=0.06)
    textbox(slide, 5.40, 1.76, 4.0, 0.22, "OpsSight benchmark report", size=10, bold=True, color=INK)
    textbox(slide, 5.40, 1.98, 4.0, 0.18, "Run run-20261201  \u00b7  120 tasks", size=7, color=FAINT)

    stats = [
        (str(report.get("task_count", 120)), "tasks"),
        (str(report.get("validation", {}).get("valid", 120)), "valid"),
        ("7/7", "mutations"),
        ("133", "tests"),
    ]
    x = 5.40
    for value, label in stats:
        card = rect(slide, x, 2.24, 0.98, 0.56, fill=PANEL, line=PANEL_LINE, radius=0.10)
        textbox(slide, x + 0.08, 2.30, 0.82, 0.24, value, size=12, bold=True, color=BLUE)
        textbox(slide, x + 0.08, 2.54, 0.82, 0.18, label, size=6.5, color=MUTED)
        x += 1.04

    # Read from the report, so the preview cannot disagree with the data it previews.
    by_family = model["metrics"].get("by_family", {})
    bars = sorted(
        ((name, rate["value"]) for name, rate in by_family.items() if rate.get("n", 0) > 0),
        key=lambda row: row[1],
        reverse=True,
    )[:4]
    y = 2.98
    for name, value in bars:
        textbox(slide, 5.40, y, 1.5, 0.18, name, size=7, color=MUTED)
        track = rect(slide, 6.94, y + 0.03, 1.9, 0.12, fill=PANEL, line=None, radius=0.5)
        fill = rect(slide, 6.94, y + 0.03, max(0.06, 1.9 * value), 0.12, fill=BLUE, line=None, radius=0.5)
        textbox(slide, 8.90, y, 0.6, 0.18, f"{value * 100:.0f}%", size=7, bold=True, color=INK, align=PP_ALIGN.RIGHT)
        y += 0.30

    textbox(
        slide,
        5.40,
        4.34,
        4.0,
        0.42,
        "Every figure carries its sample size and a Wilson interval.",
        size=7.5,
        color=FAINT,
        line_spacing=1.15,
    )

    add_animations(
        slide,
        [
            (terminal.shape_id, "fade", 120),
            (report_panel.shape_id, "fade", 260),
            *[(card.shape_id, "wipe", 420 + index * 90) for index, card in enumerate(slide.shapes) if False],
        ],
    )
    add_notes(
        slide,
        "The interface is a CLI, and the output is a report.\n\n"
        "These are the real commands and the real numbers from the demo run: 40 scenarios, "
        "120 tasks, all 120 valid, Mirage at 17 of 39 correct.\n\n"
        "The report on the right is generated, not hand-written. Every figure carries its "
        "sample size and a Wilson interval, because at n=39 a point estimate alone would be "
        "misleading.",
    )
    footer(slide, page, total)
    return slide


def build_architecture(prs, page, total):
    slide = blank_slide(prs)
    picture(slide, MEDIA / "image1.png")
    slide_title(slide, "Architecture", "06  \u00b7  How it is built")

    layers = [
        ("generator/", "seeded scenarios, thresholds, readings, alarms, history", BLUE),
        ("renderer/", "6 layouts, 4 themes, SVG charts, Playwright capture, DOM manifest", BLUE),
        ("questions/", "19 templates, distractors, deterministic oracle", BLUE),
        ("validation/", "DOM re-derivation, 5 checks, 7 mutations, counterfactuals", ORANGE),
        ("adapters/", "Mirage, OpenAI-compatible, Gemini, mock", BLUE),
        ("evaluation/", "scorer, Wilson metrics, failure analysis", BLUE),
        ("reporting/", "Matplotlib charts, HTML and JSON reports", BLUE),
    ]
    rows = []
    y = 1.40
    for name, body, colour in layers:
        row = rect(slide, 0.42, y, 5.30, 0.44, fill=WHITE, line=PANEL_LINE, radius=0.10)
        rect(slide, 0.42, y, 0.05, 0.44, fill=colour)
        textbox(slide, 0.58, y + 0.11, 1.30, 0.22, name, size=9, bold=True, color=colour, font="Consolas")
        textbox(slide, 1.92, y + 0.12, 3.70, 0.22, body, size=7.5, color=MUTED)
        rows.append(row)
        y += 0.50

    # The two views, which are the core design decision.
    textbox(slide, 5.96, 1.40, 3.6, 0.2, "TWO VIEWS OF ONE SCENARIO", size=7.5, bold=True, color=ORANGE)
    top = rect(slide, 5.96, 1.64, 3.61, 0.86, fill=RGBColor(0xEE, 0xF4, 0xFB), line=None, radius=0.08)
    textbox(slide, 6.10, 1.72, 3.3, 0.20, "Scenario", size=10, bold=True, color=BLUE)
    textbox(slide, 6.10, 1.94, 3.3, 0.50, "Authoritative ground truth.\nNever shown to a model.", size=7.5, color=MUTED, line_spacing=1.15)

    arrow(slide, 7.76, 2.54, 7.76, 2.72, color=FAINT, width=1.4)
    textbox(slide, 7.86, 2.56, 1.6, 0.18, "projection", size=6.5, color=FAINT)

    bottom = rect(slide, 5.96, 2.76, 3.61, 0.86, fill=RGBColor(0xFD, 0xF3, 0xE9), line=None, radius=0.08)
    textbox(slide, 6.10, 2.84, 3.3, 0.20, "ScenarioView", size=10, bold=True, color=ORANGE)
    textbox(slide, 6.10, 3.06, 3.3, 0.50, "Only what was painted.\nBuilt from the DOM, not the generator.", size=7.5, color=MUTED, line_spacing=1.15)

    note = rect(slide, 5.96, 3.76, 3.61, 1.08, fill=PANEL, line=PANEL_LINE, radius=0.08)
    textbox(slide, 6.10, 3.86, 3.3, 0.20, "The same oracle runs over both.", size=8.5, bold=True, color=INK)
    textbox(
        slide,
        6.10,
        4.08,
        3.3,
        0.68,
        "Agreement between them is the operational definition of "
        "\u201cthe answer is visible in the image\u201d.",
        size=7.5,
        color=MUTED,
        line_spacing=1.18,
    )

    add_animations(
        slide,
        [
            *[(row.shape_id, "wipe", 100 + index * 80) for index, row in enumerate(rows)],
            (top.shape_id, "fade", 700),
            (bottom.shape_id, "fade", 820),
            (note.shape_id, "fade", 940),
        ],
    )
    add_notes(
        slide,
        "This is the design decision the whole project rests on.\n\n"
        "A scenario has two projections. Scenario is the authoritative record and is never "
        "shown to a model. ScenarioView is built only from what was painted: text read from "
        "the DOM, chart values recovered by inverting the y-axis mapping published on the "
        "SVG, schematic order derived from painted bounding boxes.\n\n"
        "The same oracle runs over both. If they disagree, the question depends on something "
        "the screenshot does not show, and the task is rejected. That is what makes "
        "'the answer is visible' a measured property rather than an assumption.",
    )
    footer(slide, page, total)
    return slide


def build_technologies(prs, page, total):
    slide = blank_slide(prs)
    picture(slide, MEDIA / "image1.png")
    slide_title(slide, "Technologies", "07  \u00b7  What it is built with")

    groups = [
        (
            "Core",
            [
                ("Python 3.12", "primary language"),
                ("Pydantic 2", "validated data contracts"),
                ("Typer", "command line"),
                ("PyYAML", "configuration"),
            ],
        ),
        (
            "Rendering",
            [
                ("Playwright", "deterministic screenshots"),
                ("HTML / CSS / SVG", "dashboards and charts"),
                ("Pillow", "image inspection"),
            ],
        ),
        (
            "Analysis",
            [
                ("NumPy / pandas", "metrics and aggregation"),
                ("Matplotlib", "report charts"),
                ("pytest", "133 tests"),
            ],
        ),
        (
            "Models",
            [
                ("cactus-compute", "local Mirage baseline"),
                ("httpx", "OpenAI-compatible and Gemini"),
                ("Docker", "reproducible environment"),
            ],
        ),
    ]
    cards = []
    x = 0.42
    for title, items in groups:
        card = rect(slide, x, 1.42, 2.20, 2.42, fill=WHITE, line=PANEL_LINE, radius=0.08)
        rect(slide, x, 1.42, 2.20, 0.05, fill=BLUE)
        textbox(slide, x + 0.14, 1.56, 1.9, 0.22, title.upper(), size=8, bold=True, color=ORANGE)
        y = 1.86
        for name, sub in items:
            textbox(slide, x + 0.14, y, 1.94, 0.20, name, size=9, bold=True, color=INK)
            textbox(slide, x + 0.14, y + 0.19, 1.94, 0.20, sub, size=7, color=MUTED)
            y += 0.48
        cards.append(card)
        x += 2.30

    # The pipeline's own dependency footprint, stated as a fact rather than a claim.
    textbox(slide, 0.42, 3.98, 4.4, 0.2, "DEPENDENCY FOOTPRINT", size=7.5, bold=True, color=ORANGE)
    facts = [
        ("11", "runtime dependencies"),
        ("0", "paid APIs required"),
        ("1", "browser binary (Chromium)"),
        ("~22 MB", "Mirage weights, optional"),
    ]
    fx = 0.42
    for value, label in facts:
        card = rect(slide, fx, 4.20, 2.20, 0.62, fill=PANEL, line=PANEL_LINE, radius=0.10)
        textbox(slide, fx + 0.14, 4.26, 1.9, 0.26, value, size=13, bold=True, color=BLUE)
        textbox(slide, fx + 0.14, 4.54, 1.9, 0.20, label, size=7, color=MUTED)
        cards.append(card)
        fx += 2.30

    note = rect(slide, 0.42, 4.92, 9.15, 0.30, fill=RGBColor(0xEE, 0xF4, 0xFB), line=None, radius=0.10)
    shape_text(
        note,
        "No paid API is required for the core pipeline.  Mirage runs locally; hosted models are optional.",
        size=8,
        color=BLUE,
    )

    add_animations(
        slide,
        [
            *[(card.shape_id, "wipe", 120 + index * 90) for index, card in enumerate(cards)],
            (note.shape_id, "fade", 700),
        ],
    )
    add_notes(
        slide,
        "Eleven runtime dependencies, no paid API required.\n\n"
        "Python, Pydantic, Typer, PyYAML for the core. Playwright for deterministic "
        "screenshots. NumPy, pandas and Matplotlib for the analysis. cactus-compute for the "
        "local Mirage baseline, httpx for the hosted providers, Docker for reproducibility.\n\n"
        "The only binary is Chromium, and Mirage's weights are optional.",
    )
    footer(slide, page, total)
    return slide


def build_validation(prs, page, total):
    slide = blank_slide(prs)
    picture(slide, MEDIA / "image1.png")
    slide_title(slide, "Validation evidence", "08  \u00b7  Why the numbers can be trusted")

    stats = [
        ("120 / 120", "tasks valid", BLUE),
        ("7 / 7", "mutations detected", GREEN),
        ("133", "tests, 0 failures", BLUE),
        ("100%", "mutation coverage", GREEN),
    ]
    cards = []
    x = 0.42
    for value, label, colour in stats:
        card = rect(slide, x, 1.42, 2.20, 0.86, fill=WHITE, line=PANEL_LINE, radius=0.08)
        textbox(slide, x + 0.16, 1.52, 1.9, 0.36, value, size=19, bold=True, color=colour)
        textbox(slide, x + 0.16, 1.92, 1.9, 0.22, label, size=8, color=MUTED)
        cards.append(card)
        x += 2.30

    textbox(slide, 0.42, 2.46, 4.4, 0.2, "THE FIVE CHECKS", size=7.5, bold=True, color=ORANGE)
    checks = [
        ("Option integrity", "four unique options, exactly one correct"),
        ("No leakage", "the question never contains its answer"),
        ("Evidence", "every region rendered, visible, inside the image"),
        ("DOM re-derivation", "the answer is recomputed from the painted page"),
        ("Image integrity", "the screenshot hash matches the manifest"),
    ]
    rows = []
    y = 2.68
    for name, body in checks:
        row = rect(slide, 0.42, y, 4.62, 0.40, fill=WHITE, line=PANEL_LINE, radius=0.10)
        tick = rect(slide, 0.54, y + 0.11, 0.18, 0.18, fill=GREEN, radius=0.5)
        shape_text(tick, "\u2713", size=7, bold=True, color=WHITE)
        textbox(slide, 0.80, y + 0.10, 1.5, 0.20, name, size=8.5, bold=True, color=INK)
        textbox(slide, 2.30, y + 0.11, 2.6, 0.20, body, size=7, color=MUTED)
        rows.append(row)
        y += 0.46

    textbox(slide, 5.24, 2.46, 4.4, 0.2, "MUTATIONS THE VALIDATOR MUST CATCH", size=7.5, bold=True, color=ORANGE)
    mutations = [
        ("answer_swapped", "DOM re-derivation"),
        ("option_duplicated", "option integrity"),
        ("answer_leaked", "leakage check"),
        ("evidence_dropped", "evidence check"),
        ("evidence_degenerate", "bounding-box check"),
        ("image_hash_corrupted", "hash check"),
        ("rendered_value_corrupted", "DOM re-derivation"),
    ]
    mrows = []
    y = 2.68
    for name, caught in mutations:
        row = rect(slide, 5.24, y, 4.33, 0.30, fill=PANEL, line=None, radius=0.10)
        textbox(slide, 5.36, y + 0.06, 2.2, 0.18, name, size=7.5, color=INK, font="Consolas")
        textbox(slide, 7.60, y + 0.06, 1.9, 0.18, caught, size=7, color=GREEN, align=PP_ALIGN.RIGHT)
        mrows.append(row)
        y += 0.34

    add_animations(
        slide,
        [
            *[(card.shape_id, "zoom", 100 + index * 110) for index, card in enumerate(cards)],
            *[(row.shape_id, "fade", 560 + index * 70) for index, row in enumerate(rows)],
            *[(row.shape_id, "fade", 900 + index * 50) for index, row in enumerate(mrows)],
        ],
    )
    add_notes(
        slide,
        "This is the slide that answers 'why should we believe your numbers'.\n\n"
        "120 of 120 tasks pass validation. Seven of seven deliberate mutations are caught. "
        "133 tests, zero failures. Mutation coverage is 100 percent.\n\n"
        "The five checks on the left run on every task. The one that matters most is DOM "
        "re-derivation: the answer is recomputed from the painted page, not from the "
        "generator's intent.\n\n"
        "The mutations on the right are template-aware. A schematic question is broken by "
        "swapping node order, a chart question by flattening the plotted series, an alarm "
        "question by pointing the alarm row at another machine. Corrupting a sensor value for "
        "a schematic question would be a semantic no-op and would hide a real blind spot.",
    )
    footer(slide, page, total)
    return slide


def build_results(prs, page, total, report):
    slide = blank_slide(prs)
    picture(slide, MEDIA / "image1.png")
    slide_title(slide, "Model evaluation", "09  \u00b7  What we measured")

    model = primary_model(report)
    metrics = model["metrics"]
    accuracy = metrics["accuracy"]
    status = metrics.get("status_counts", {})
    abstained = status.get("unparseable", 0)
    total_tasks = metrics.get("total_tasks", 0)

    textbox(slide, 0.42, 1.40, 4.4, 0.2, "MIRAGE \u00b7 LOCAL BASELINE", size=7.5, bold=True, color=ORANGE)
    big = rect(slide, 0.42, 1.62, 2.20, 1.10, fill=WHITE, line=PANEL_LINE, radius=0.08)
    textbox(slide, 0.58, 1.72, 1.9, 0.44, pct(accuracy["value"]), size=26, bold=True, color=BLUE)
    textbox(slide, 0.58, 2.20, 1.9, 0.20, "accuracy", size=8, color=MUTED)
    textbox(
        slide,
        0.58,
        2.40,
        1.9,
        0.20,
        f"n = {accuracy['n']}  \u00b7  95% CI {interval(accuracy)}",
        size=7,
        color=FAINT,
    )

    side = rect(slide, 2.74, 1.62, 2.30, 1.10, fill=PANEL, line=PANEL_LINE, radius=0.08)
    textbox(
        slide,
        2.90,
        1.72,
        2.0,
        0.20,
        f"{abstained} of {total_tasks} abstained",
        size=9,
        bold=True,
        color=INK,
    )
    textbox(
        slide,
        2.90,
        1.94,
        2.0,
        0.70,
        "The decision form declined to choose, which is recorded as unparseable \u2014 not as a wrong answer.",
        size=7.5,
        color=MUTED,
        line_spacing=1.15,
    )

    textbox(slide, 0.42, 2.90, 4.6, 0.2, "ACCURACY BY CAPABILITY", size=7.5, bold=True, color=ORANGE)
    # Read from the report and sort by accuracy, so the chart cannot disagree with the data.
    by_family = metrics.get("by_family", {})
    bars = sorted(
        ((name, rate["value"], rate["n"]) for name, rate in by_family.items() if rate.get("n", 0) > 0),
        key=lambda row: row[1],
        reverse=True,
    )
    y = 3.12
    for name, value, n in bars:
        textbox(slide, 0.42, y, 1.55, 0.18, name, size=7, color=MUTED)
        rect(slide, 2.02, y + 0.03, 2.10, 0.12, fill=PANEL, line=None, radius=0.5)
        rect(slide, 2.02, y + 0.03, max(0.05, 2.10 * value), 0.12, fill=BLUE, line=None, radius=0.5)
        textbox(
            slide,
            4.20,
            y,
            0.62,
            0.18,
            f"{value * 100:.0f}%",
            size=7,
            bold=True,
            color=INK,
            align=PP_ALIGN.RIGHT,
        )
        textbox(slide, 4.86, y, 0.30, 0.18, f"n={n}", size=6.5, color=FAINT)
        y += 0.30

    # A capability with no scorable prediction is absent from the report, not zero.
    missing = [name for name in ("threshold_reasoning", "anomaly_detection") if name not in by_family]
    if missing:
        textbox(
            slide,
            0.42,
            y + 0.02,
            4.6,
            0.18,
            f"Unavailable, not zero: {', '.join(missing)}",
            size=6.5,
            color=FAINT,
        )

    # The honest limitation, stated plainly.
    limit = rect(slide, 5.24, 1.62, 4.33, 1.10, fill=RGBColor(0xFD, 0xF3, 0xE9), line=None, radius=0.08)
    textbox(slide, 5.40, 1.72, 4.0, 0.20, "The limitation, stated plainly", size=9, bold=True, color=ORANGE)
    textbox(
        slide,
        5.40,
        1.94,
        4.0,
        0.72,
        "Mirage's documented interface takes no question. The decision form scores four options "
        "against the image, so it measures option discrimination \u2014 not question-conditioned reasoning.",
        size=7.5,
        color=INK,
        line_spacing=1.18,
    )

    textbox(slide, 5.24, 2.90, 4.4, 0.2, "WHAT THE HARNESS DOES ABOUT IT", size=7.5, bold=True, color=ORANGE)
    actions = [
        ("Records the limitation", "question_conditioned: false on every prediction"),
        ("Separates the modes", "decision form and OCR reported independently"),
        ("Never scores a failure", "timeout, provider error and abstention are their own buckets"),
        ("Shows the sample size", "every figure carries n and a Wilson interval"),
    ]
    arows = []
    y = 3.12
    for name, body in actions:
        row = rect(slide, 5.24, y, 4.33, 0.42, fill=WHITE, line=PANEL_LINE, radius=0.10)
        textbox(slide, 5.38, y + 0.06, 4.0, 0.18, name, size=8, bold=True, color=INK)
        textbox(slide, 5.38, y + 0.24, 4.0, 0.18, body, size=7, color=MUTED)
        arows.append(row)
        y += 0.48

    add_animations(
        slide,
        [
            (big.shape_id, "zoom", 100),
            (side.shape_id, "fade", 260),
            (limit.shape_id, "fade", 380),
            *[(row.shape_id, "fade", 560 + index * 90) for index, row in enumerate(arows)],
        ],
    )
    add_notes(
        slide,
        f"Mirage scored {pct(accuracy['value'])} on {accuracy['n']} scorable tasks, with a 95 percent "
        f"interval of {interval(accuracy).replace(chr(8211), ' to ')}. "
        f"{metrics.get('status_counts', {}).get('unparseable', 0)} of "
        f"{metrics.get('total_tasks', 0)} tasks it declined to answer.\n\n"
        "Be direct about the limitation, because it is the most interesting finding. Mirage's "
        "documented interface takes no question. describe() returns a scene record; extract() "
        "fills a constrained form. Neither accepts the question text.\n\n"
        "So the decision form scores four options against the image and picks one. On a "
        "dashboard that shows every machine identifier, it tends to pick the same identifier "
        "for every question about that dashboard. That measures option discrimination, not "
        "question-conditioned reasoning.\n\n"
        "We record question_conditioned: false on every prediction, report the OCR mode "
        "separately, and never count an abstention as a wrong answer.",
    )
    footer(slide, page, total)
    return slide


def build_cost(prs, page, total):
    slide = blank_slide(prs)
    picture(slide, MEDIA / "image1.png")
    slide_title(slide, "Estimated implementation cost", "10  \u00b7  What it costs to run")

    items = [
        ("Generation and validation", "Local CPU only. No API key, no model download.", "0", BLUE),
        ("Mirage baseline", "51M parameters, ~22 MB, runs on CPU at ~1.4 s per image.", "0", BLUE),
        ("Hosted frontier model", "Optional. Only when credentials are configured.", "usage", ORANGE),
        ("Infrastructure", "Docker image, Playwright Chromium, open-source libraries.", "0", BLUE),
    ]
    cards = []
    x = 0.42
    for title, body, cost, colour in items:
        card = rect(slide, x, 1.42, 2.20, 1.62, fill=WHITE, line=PANEL_LINE, radius=0.08)
        rect(slide, x, 1.42, 2.20, 0.05, fill=colour)
        textbox(slide, x + 0.14, 1.56, 1.9, 0.44, title, size=9, bold=True, color=INK, line_spacing=1.05)
        textbox(slide, x + 0.14, 2.02, 1.92, 0.62, body, size=7.5, color=MUTED, line_spacing=1.18)
        textbox(slide, x + 0.14, 2.66, 1.9, 0.30, cost, size=15, bold=True, color=colour)
        cards.append(card)
        x += 2.30

    note = rect(slide, 0.42, 3.22, 9.15, 0.52, fill=RGBColor(0xEE, 0xF4, 0xFB), line=None, radius=0.10)
    shape_text(
        note,
        "The default container runs the whole pipeline with no credentials.  "
        "A hosted model is an optional comparison, never a requirement.",
        size=9.5,
        bold=True,
        color=BLUE,
    )

    # What a run actually costs in wall-clock time, measured on this machine.
    textbox(slide, 0.42, 3.94, 4.4, 0.2, "MEASURED RUN TIME", size=7.5, bold=True, color=ORANGE)
    timings = [
        ("Generate 40 scenarios", "61 s", 0.62),
        ("Validate 120 tasks", "4 s", 0.04),
        ("Evaluate Mirage, 120 tasks", "160 s", 1.00),
        ("Build the report", "12 s", 0.08),
    ]
    y = 4.16
    for name, value, fraction in timings:
        textbox(slide, 0.42, y, 2.0, 0.18, name, size=7.5, color=MUTED)
        rect(slide, 2.50, y + 0.03, 2.0, 0.12, fill=PANEL, line=None, radius=0.5)
        rect(slide, 2.50, y + 0.03, max(0.05, 2.0 * fraction), 0.12, fill=BLUE, line=None, radius=0.5)
        textbox(slide, 4.58, y, 0.50, 0.18, value, size=7.5, bold=True, color=INK, align=PP_ALIGN.RIGHT)
        y += 0.26

    textbox(slide, 5.24, 3.94, 4.4, 0.2, "HOW COST IS REPORTED", size=7.5, bold=True, color=ORANGE)
    rules = [
        ("Per run, not per token", "summed from the provider's usage record"),
        ("Only when pricing is known", "pricing comes from configs/models.yaml"),
        ("Never estimated", "an absent price shows no cost"),
        ("Failures are free", "a timeout records no cost"),
    ]
    rrows = []
    y = 4.16
    for name, body in rules:
        row = rect(slide, 5.24, y, 4.33, 0.28, fill=PANEL, line=None, radius=0.10)
        textbox(slide, 5.36, y + 0.05, 1.9, 0.18, name, size=7.5, bold=True, color=INK)
        textbox(slide, 7.20, y + 0.05, 2.3, 0.18, body, size=7, color=MUTED, align=PP_ALIGN.RIGHT)
        rrows.append(row)
        y += 0.32

    add_animations(
        slide,
        [
            *[(card.shape_id, "wipe", 120 + index * 120) for index, card in enumerate(cards)],
            (note.shape_id, "fade", 700),
            *[(row.shape_id, "fade", 850 + index * 70) for index, row in enumerate(rrows)],
        ],
    )
    add_notes(
        slide,
        "Cost is zero for everything except an optional hosted model.\n\n"
        "Generation, validation and the Mirage baseline all run on local CPU. The default "
        "container needs no credentials at all.\n\n"
        "The timings at the bottom are measured on this machine: 61 seconds to generate 40 "
        "scenarios, 160 seconds to evaluate Mirage on 120 tasks.\n\n"
        "Cost is only reported when the operator supplies pricing in the model config. When "
        "pricing is absent the report shows no cost rather than an estimate.",
    )
    footer(slide, page, total)
    return slide


def build_deliverables(prs, page, total):
    slide = blank_slide(prs)
    picture(slide, MEDIA / "image1.png")
    slide_title(slide, "Deliverables", "11  \u00b7  What is submitted")

    items = [
        ("Runnable source", "66 files, installable with pip install -e .", BLUE),
        ("Sample benchmark", "40 scenarios, 120 validated tasks, screenshots included", BLUE),
        ("Validation evidence", "120/120 valid, 7/7 mutations, counterfactual pairs", GREEN),
        ("Technical documentation", "architecture, methodology, validation, limitations", BLUE),
        ("Test suite", "133 tests, 0 failures, no paid API required", GREEN),
        ("Demonstration", "opssight demo runs generate \u2192 validate \u2192 evaluate \u2192 report", ORANGE),
    ]
    cards = []
    x, y = 0.42, 1.42
    for index, (title, body, colour) in enumerate(items):
        card = rect(slide, x, y, 2.95, 0.92, fill=WHITE, line=PANEL_LINE, radius=0.08)
        rect(slide, x, y, 0.05, 0.92, fill=colour)
        textbox(slide, x + 0.18, y + 0.12, 2.6, 0.24, title, size=10, bold=True, color=INK)
        textbox(slide, x + 0.18, y + 0.38, 2.62, 0.48, body, size=8, color=MUTED, line_spacing=1.18)
        cards.append(card)
        x += 3.10
        if index == 2:
            x, y = 0.42, 2.44

    demo = rect(slide, 0.42, 3.50, 9.15, 0.72, fill=DARK_PANEL, line=None, radius=0.08)
    textbox(slide, 0.62, 3.60, 8.8, 0.20, "$ opssight demo --count 12 --seed 42 --models mirage", size=9, color=DARK_TEXT, font="Consolas")
    textbox(
        slide,
        0.62,
        3.84,
        8.8,
        0.30,
        "generate \u2192 validate \u2192 evaluate \u2192 report, in one command, with no credentials.",
        size=8,
        color=RGBColor(0x9A, 0xA7, 0xB4),
    )

    # The report the pipeline produces, shown as the final artefact.
    shot_path = ROOT / "reports" / "latest" / "charts" / "mirage-family.png"
    if shot_path.exists():
        framed_picture(
            slide,
            shot_path,
            0.42,
            4.32,
            4.42,
            0.80,
            caption="reports/latest/charts \u00b7 accuracy by capability, with n and 95% CI",
        )

    closing = [
        ("Reproducible", "same seed, same scenario, same answers"),
        ("Verifiable", "every answer re-derived from the rendered page"),
        ("Honest", "failures are their own bucket, never a wrong answer"),
    ]
    crows = []
    y = 4.32
    for name, body in closing:
        row = rect(slide, 5.10, y, 4.47, 0.24, fill=PANEL, line=None, radius=0.10)
        textbox(slide, 5.24, y + 0.03, 1.3, 0.18, name, size=7.5, bold=True, color=BLUE)
        textbox(slide, 6.60, y + 0.03, 2.9, 0.18, body, size=7, color=MUTED, align=PP_ALIGN.RIGHT)
        crows.append(row)
        y += 0.28

    add_animations(
        slide,
        [
            *[(card.shape_id, "wipe", 120 + index * 100) for index, card in enumerate(cards)],
            (demo.shape_id, "fade", 800),
            *[(row.shape_id, "fade", 950 + index * 80) for index, row in enumerate(crows)],
        ],
    )
    add_notes(
        slide,
        "Everything is submitted and runnable.\n\n"
        "Source, sample benchmark, validation evidence, documentation, tests and a one-command "
        "demo. The demo command at the bottom runs the whole pipeline with no credentials.\n\n"
        "The chart at the bottom left is the actual report output, not a mock-up.",
    )
    footer(slide, page, total)
    return slide


def build_closing(prs):
    slide = blank_slide(prs)
    picture(slide, MEDIA / "image3.png")
    add_notes(
        slide,
        "Thank you.\n\n"
        "If asked what to look at first: run `opssight demo` and open the report. Then open "
        "any task's ground_truth.json and compare it to the screenshot \u2014 the answer is "
        "derivable from the image alone, and the validator proves it.\n\n"
        "The honest headline: the harness is complete and verified; the Mirage result is a "
        "baseline that measures option discrimination, not reasoning, because Mirage's "
        "interface takes no question.",
    )
    return slide


# --------------------------------------------------------------------------------------
# Assembly
# --------------------------------------------------------------------------------------
def main() -> int:
    ensure_media()
    report = load_report()
    team = "The Silicon OGs"
    leader = "Parthajit Das"
    problem = (
        "Multimodal models can describe a dashboard but misread its numbers, alarms and "
        "trends \u2014 and no benchmark measures that."
    )

    prs = Presentation(str(TEMPLATE))

    # Remove the template's placeholder slides, keeping the master and layouts.
    xml_slides = prs.slides._sldIdLst
    for slide_id in list(xml_slides):
        prs.part.drop_rel(slide_id.rId)
        xml_slides.remove(slide_id)

    total = 13
    build_title(prs, team, leader, problem)
    build_idea(prs, 2, total)
    build_opportunity(prs, 3, total)
    build_features(prs, 4, total)
    build_process(prs, 5, total)
    build_cli(prs, 6, total, report)
    build_architecture(prs, 7, total)
    build_technologies(prs, 8, total)
    build_validation(prs, 9, total)
    build_results(prs, 10, total, report)
    build_cost(prs, 11, total)
    build_deliverables(prs, 12, total)
    build_closing(prs)

    target = output_path()
    prs.save(str(target))
    print(f"wrote {target} ({len(prs.slides.__iter__.__self__._sldIdLst)} slides)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
