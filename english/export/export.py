#!/usr/bin/env python3
"""Export all 18 canonical English chapters and Appendix A (project briefs) into
one Microsoft Word document (.docx) and one typeset PDF (.pdf).

Run from any directory:
    python3 english/export/export.py
    python3 english/export/export.py --check
"""
from __future__ import annotations
import argparse
from collections import Counter
import copy
from datetime import datetime, timezone
import hashlib
from html import escape
import importlib.metadata
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import unquote
import zipfile

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib-cache")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.mathtext import math_to_image

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Inches, Pt, RGBColor
from lxml import etree, html as lxml_html
from PIL import Image

SCRIPT_DIR = Path(__file__).resolve().parent
ENGLISH_ROOT = SCRIPT_DIR.parent
REPO_ROOT = ENGLISH_ROOT.parent
NAME = "mobile-computational-photography"
APPENDIX_TITLE = "Appendix A: Integrated Project Briefs"

sys.path.insert(0, str(SCRIPT_DIR))
from render_diagrams import render_mermaid


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def discover_sources():
    chapters_dir = ENGLISH_ROOT / "chapters"
    chapters = sorted(chapters_dir.glob("Chapter [0-9][0-9]: *.md"))
    nums = [int(re.search(r"Chapter (\d\d):", p.name).group(1)) for p in chapters]
    if len(chapters) != 18 or nums != list(range(1, 19)):
        raise ValueError(f"Expected 18 ordered chapters in {chapters_dir}, found {len(chapters)}")
    projects_dir = ENGLISH_ROOT / "projects"
    projects = sorted(projects_dir.glob("P[0-9][0-9]: *.md"))
    if not projects:
        raise ValueError(f"No project briefs found in {projects_dir}")
    return chapters, projects


def field(paragraph, instruction: str, fallback: str = ""):
    for tag, value in [
        ("begin", None),
        ("instruction", instruction),
        ("separate", None),
        ("text", fallback),
        ("end", None),
    ]:
        run = OxmlElement("w:r")
        if tag == "instruction":
            node = OxmlElement("w:instrText")
            node.set(qn("xml:space"), "preserve")
            node.text = value
        elif tag == "text":
            node = OxmlElement("w:t")
            node.text = value
        else:
            node = OxmlElement("w:fldChar")
            node.set(qn("w:fldCharType"), tag)
        run.append(node)
        paragraph._p.append(run)


def set_cell_shading(cell, fill_hex: str):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex)
    tcPr.append(shd)


def set_paragraph_shading(paragraph, fill_hex: str):
    pPr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex)
    pPr.append(shd)


def create_template(path: Path):
    document = Document()
    section = document.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11.0)
    section.top_margin = section.bottom_margin = Inches(0.75)
    section.left_margin = section.right_margin = Inches(0.75)
    section.header_distance = section.footer_distance = Inches(0.32)

    normal = document.styles["Normal"]
    normal.font.name = "Helvetica Neue"
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = RGBColor(0x1A, 0x20, 0x2C)
    normal.paragraph_format.line_spacing = 1.18
    normal.paragraph_format.space_after = Pt(6.5)
    normal.paragraph_format.widow_control = True

    for level, size, before in [(1, 19, 14), (2, 14, 14), (3, 12, 10), (4, 10.5, 8)]:
        s = document.styles[f"Heading {level}"]
        s.font.name = "Helvetica Neue"
        s.font.size = Pt(size)
        s.font.bold = True
        s.font.color.rgb = RGBColor.from_string("183B56")
        s.paragraph_format.keep_with_next = True
        s.paragraph_format.space_before = Pt(before)
        s.paragraph_format.space_after = Pt(6)
    document.styles["Heading 1"].paragraph_format.page_break_before = True

    title_style = document.styles["Title"]
    title_style.font.name = "Helvetica Neue"
    title_style.font.size = Pt(26)
    title_style.font.bold = True
    title_style.font.color.rgb = RGBColor.from_string("183B56")

    subtitle_style = document.styles["Subtitle"]
    subtitle_style.font.name = "Helvetica Neue"
    subtitle_style.font.size = Pt(14)
    subtitle_style.font.color.rgb = RGBColor.from_string("4A5568")

    caption_style = document.styles["Caption"]
    caption_style.font.name = "Helvetica Neue"
    caption_style.font.size = Pt(9)
    caption_style.font.italic = True
    caption_style.font.color.rgb = RGBColor.from_string("4A5568")
    caption_style.paragraph_format.space_before = Pt(2)
    caption_style.paragraph_format.space_after = Pt(8)

    for name, size in [("Code Block", 8.5), ("Inline Code", 9.0)]:
        s = document.styles.add_style(
            name,
            WD_STYLE_TYPE.PARAGRAPH if name == "Code Block" else WD_STYLE_TYPE.CHARACTER,
        )
        s.font.name = "Menlo"
        s.font.size = Pt(size)
        if name == "Code Block":
            s.paragraph_format.space_after = Pt(0)
            s.paragraph_format.space_before = Pt(0)
            s.paragraph_format.line_spacing = 1.08
            s.paragraph_format.left_indent = Inches(0.18)
            s.paragraph_format.keep_with_next = False

    for name in ("List Bullet", "List Number"):
        document.styles[name].paragraph_format.space_after = Pt(3)

    header = section.header.paragraphs[0]
    hrun = header.add_run("COMPUTATIONAL PHOTOGRAPHY ON ANDROID SYSTEMS · ENGLISH EDITION")
    hrun.font.name = "Helvetica Neue"
    hrun.font.size = Pt(8)
    hrun.font.color.rgb = RGBColor.from_string("718096")

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    field(footer, " PAGE ", "1")

    settings = OxmlElement("w:updateFields")
    settings.set(qn("w:val"), "true")
    document.settings.element.append(settings)

    document.core_properties.title = "Computational Photography on Android Systems"
    document.core_properties.author = "Computational Photography on Android Systems Textbook Project"
    document.core_properties.created = datetime(2026, 12, 3, tzinfo=timezone.utc)
    document.save(path)


def normalize_mathtext_line(tex: str) -> str:
    tex = tex.strip()
    if r"\begin{cases}" in tex:
        m = re.search(r"\\begin\{cases\}(.*?)\\end\{cases\}", tex, re.S)
        if m:
            rows = [r.strip().replace("&", r"\quad ") for r in m.group(1).strip().split(r"\\") if r.strip()]
            rep = r"\left\{ " + r";\quad ".join(rows) + r" \right."
            tex = tex[: m.start()] + rep + tex[m.end() :]
    for env, lbr, rbr in [("bmatrix", "[", "]"), ("pmatrix", "(", ")")]:
        if rf"\begin{{{env}}}" in tex:
            m = re.search(rf"\\begin\{{{env}\}}(.*?)\\end\{{{env}\}}", tex, re.S)
            if m:
                rows = [
                    ", ".join(c.strip() for c in r.split("&"))
                    for r in m.group(1).strip().split(r"\\")
                    if r.strip()
                ]
                rep = lbr + " ; ".join(rows) + rbr
                tex = tex[: m.start()] + rep + tex[m.end() :]

    subs = [
        (r"\\text\{", r"\\mathrm{"),
        (r"\\operatorname\{", r"\\mathrm{"),
        (r"\\mathsf\{", r"\\mathrm{"),
        (r"\\mathsf\s+([A-Za-z0-9])", r"\\mathrm{\1}"),
        (r"\{\\rm\s+([^}]+)\}", r"\\mathrm{\1}"),
        (r"\\rm\s+([A-Za-z0-9]+)", r"\\mathrm{\1}"),
        (r"\\lvert", "|"),
        (r"\\rvert", "|"),
        (r"\\lVert", r"\|"),
        (r"\\rVert", r"\|"),
        (r"\\bigl", ""),
        (r"\\bigr", ""),
        (r"\\Bigl", ""),
        (r"\\Bigr", ""),
        (r"\\big", ""),
        (r"\\Big", ""),
        (r"\\widehat", r"\\hat"),
        (r"\\widetilde", r"\\tilde"),
        (r"\\overline", r"\\bar"),
        (r"\\arg\\min", r"\\mathrm{argmin}"),
        (r"\\arg\\max", r"\\mathrm{argmax}"),
        (r"\\bmod\b", r"\\mathrm{mod}\\ "),
        (r"\\le(?![a-zA-Z])", r"\\leq"),
        (r"\\ge(?![a-zA-Z])", r"\\geq"),
        (r"\\qquad", r"\\quad\\quad "),
        (r"\\,", " "),
        (r"\\;", " "),
        (r"\\:", " "),
        (r"\\!", ""),
        (r"\\dots", r"\\ldots"),
        (r"\\tfrac", r"\\frac"),
        (r"\\dfrac", r"\\frac"),
        (r"\\sqrt\s+([A-Za-z0-9])", r"\\sqrt{\1}"),
        ("′", "'"),
        ("−", "-"),
        ("×", r"\\times "),
        ("·", r"\\cdot "),
    ]
    for old, new in subs:
        tex = re.sub(old, new, tex)

    # Fix single-token \frac arguments including nested braces like \frac{q_{k-1}+q_k+q_{k+1}}3
    tex = re.sub(r"\\frac([0-9A-Za-z])([0-9A-Za-z])", r"\\frac{\1}{\2}", tex)
    tex = re.sub(r"\\frac([0-9A-Za-z])\{", r"\\frac{\1}{", tex)
    # Match balanced {...} after \frac followed immediately by a single digit/letter
    out = []
    i = 0
    while i < len(tex):
        if tex.startswith(r"\frac{", i):
            j = i + 5
            depth = 0
            while j < len(tex):
                if tex[j] == "{":
                    depth += 1
                elif tex[j] == "}":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            if j < len(tex) and j + 1 < len(tex) and tex[j + 1].isalnum():
                out.append(tex[i : j + 1] + "{" + tex[j + 1] + "}")
                i = j + 2
                continue
        out.append(tex[i])
        i += 1
    return "".join(out)


def render_latex_png(raw_tex: str, dest: Path, display: bool = False, dpi: int = 240):
    if dest.exists():
        return
    tex = raw_tex.strip()
    tag = None
    m = re.search(r"\\tag\{([^}]+)\}", tex)
    if m:
        tag = m.group(1)
        tex = (tex[: m.start()] + tex[m.end() :]).strip()

    # Multi-line aligned / cases environments rendered stacked cleanly
    if r"\begin{aligned}" in tex:
        m = re.search(r"\\begin\{aligned\}(.*?)\\end\{aligned\}", tex, re.S)
        body = m.group(1).strip() if m else tex
        rows = [normalize_mathtext_line(r.replace("&", " ")) for r in body.split(r"\\") if r.strip()]
        fig, ax = plt.subplots(figsize=(6.4, 0.42 * len(rows) + 0.16), dpi=dpi)
        ax.axis("off")
        fig.patch.set_facecolor("white")
        for idx, row in enumerate(rows):
            y = 1.0 - (idx + 0.5) / len(rows)
            suffix = rf"\qquad ({tag})" if (tag and idx == len(rows) // 2) else ""
            ax.text(0.5, y, f"${row}{suffix}$", ha="center", va="center", fontsize=11.5, color="#102A43")
        plt.savefig(dest, dpi=dpi, bbox_inches="tight", pad_inches=0.06, facecolor="white")
        plt.close(fig)
        return

    norm = normalize_mathtext_line(tex)
    if tag:
        norm = norm + rf"\qquad ({tag})"
    if display:
        fig, ax = plt.subplots(figsize=(6.4, 0.6), dpi=dpi)
        ax.axis("off")
        fig.patch.set_facecolor("white")
        ax.text(0.5, 0.5, f"${norm}$", ha="center", va="center", fontsize=11.8, color="#102A43")
        plt.savefig(dest, dpi=dpi, bbox_inches="tight", pad_inches=0.06, facecolor="white")
        plt.close(fig)
    else:
        math_to_image(f"${norm}$", str(dest), dpi=200, format="png", color="#102A43")


OMML_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
etree.register_namespace("m", OMML_NS)


def ensure_math_settings(document: Document):
    """Ensure word/settings.xml configures Cambria Math and display-math defaults."""
    settings_el = document.settings.element
    if settings_el.find(f"{{{OMML_NS}}}mathPr") is not None:
        return
    math_pr = etree.Element(f"{{{OMML_NS}}}mathPr")
    for tag, val in [
        ("mathFont", "Cambria Math"),
        ("brkBin", "before"),
        ("brkBinSub", "--"),
        ("smallFrac", "0"),
        ("dispDef", None),
        ("lMargin", "0"),
        ("rMargin", "0"),
        ("defJc", "centerGroup"),
        ("wrapIndent", "1440"),
        ("intLim", "subSup"),
        ("naryLim", "undOvr"),
    ]:
        el = etree.SubElement(math_pr, f"{{{OMML_NS}}}{tag}")
        if val is not None:
            el.set(f"{{{OMML_NS}}}val", val)
    settings_el.append(math_pr)


def normalize_tex_for_omml(raw_tex: str) -> str:
    """Normalize LaTeX math for Pandoc texmath -> native Word OMML conversion."""
    tex = raw_tex.strip()
    tag = None
    m = re.search(r"\\tag\{([^}]+)\}", tex)
    if m:
        tag = m.group(1)
        tex = (tex[: m.start()] + tex[m.end() :]).strip()
    subs = [
        (r"\{\\rm\s+([^}]+)\}", r"\\mathrm{\1}"),
        (r"\\rm\s+([A-Za-z0-9]+)", r"\\mathrm{\1}"),
        (r"\\mathsf\s+([A-Za-z0-9])", r"\\mathsf{\1}"),
        (r"\\frac([0-9A-Za-z])([0-9A-Za-z])", r"\\frac{\1}{\2}"),
        (r"\\frac([0-9A-Za-z])\{", r"\\frac{\1}{"),
        (r"\\sqrt\s+([A-Za-z0-9])", r"\\sqrt{\1}"),
        ("′", "'"),
        ("−", "-"),
        ("×", r"\\times "),
        ("·", r"\\cdot "),
    ]
    for old, new in subs:
        tex = re.sub(old, new, tex)
    # Fix \frac{...}3 single-token denominator
    out, i = [], 0
    while i < len(tex):
        if tex.startswith(r"\frac{", i):
            j, depth = i + 5, 0
            while j < len(tex):
                if tex[j] == "{":
                    depth += 1
                elif tex[j] == "}":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            if j < len(tex) and j + 1 < len(tex) and tex[j + 1].isalnum():
                out.append(tex[i : j + 1] + "{" + tex[j + 1] + "}")
                i = j + 2
                continue
        out.append(tex[i])
        i += 1
    tex = "".join(out)
    if tag:
        tex = tex + r" \qquad \text{(" + tag + r")}"
    return tex


OMML_STOP_TOKENS = {"=", ",", "+", "-", "\u2212", "<", ">", "\u2264", "\u2265", "\u2248", "\u2260", "\u221d", ";", ".", "\u2261"}


def clean_pandoc_omml(el):
    """Fix two Pandoc OMML habits that Word renders badly.

    1. Zero-width-space runs (from ``\\!`` and from hidden n-ary superscripts) show up in Word as
       stray gaps or placeholder boxes; drop them.
    2. Pandoc puts only the first factor of a sum inside the n-ary body (``\\sum_i w_i x_i`` becomes
       Σ(w_i) x_i). Move the rest of the summand, up to the next relation or separator, into the body.
    """
    mr, mt, me = f"{{{OMML_NS}}}r", f"{{{OMML_NS}}}t", f"{{{OMML_NS}}}e"
    for r in list(el.iter(mr)):
        t = r.find(mt)
        if t is not None and (t.text or "").strip("\u200b") == "" and "\u200b" in (t.text or ""):
            r.getparent().remove(r)

    def run_text(node):
        if node.tag != mr:
            return None
        t = node.find(mt)
        return (t.text or "") if t is not None else ""

    for nary in list(el.iter(f"{{{OMML_NS}}}nary")):
        body = nary.find(me)
        if body is None:
            continue
        parent = nary.getparent()
        idx = list(parent).index(nary)
        # Pandoc may emit "(" and ")" as plain runs (even leaving only "(" in the body), so track nesting
        body_text = "".join(body.itertext())
        depth = body_text.count("(") + body_text.count("[") - body_text.count(")") - body_text.count("]")
        while idx + 1 < len(parent):
            nxt = parent[idx + 1]
            txt = run_text(nxt)
            if depth == 0:
                wide_space = txt is not None and txt.strip() == "" and not set(txt) <= set("\u2009\u200a\u2006\u2005")
                if txt is not None and (txt.strip() in OMML_STOP_TOKENS or wide_space):
                    break
                if nxt.tag == f"{{{OMML_NS}}}nary":
                    break
            all_text = "".join(nxt.itertext())
            depth += all_text.count("(") + all_text.count("[") - all_text.count(")") - all_text.count("]")
            body.append(nxt)  # lxml moves the node
            if depth < 0:
                break
    return el


def style_omml_runs(el, size_half_pt: int = 21, color_hex: str | None = None):
    """Apply Cambria Math font, size (half-points), and optional text color to all m:r runs."""
    for mr in el.iter(f"{{{OMML_NS}}}r"):
        w_rpr = mr.find(f"{{{W_NS}}}rPr")
        if w_rpr is None:
            w_rpr = etree.Element(f"{{{W_NS}}}rPr")
            m_rpr = mr.find(f"{{{OMML_NS}}}rPr")
            insert_at = list(mr).index(m_rpr) + 1 if m_rpr is not None else 0
            mr.insert(insert_at, w_rpr)
        rfonts = w_rpr.find(f"{{{W_NS}}}rFonts")
        if rfonts is None:
            rfonts = etree.SubElement(w_rpr, f"{{{W_NS}}}rFonts")
        rfonts.set(f"{{{W_NS}}}ascii", "Cambria Math")
        rfonts.set(f"{{{W_NS}}}hAnsi", "Cambria Math")
        for sz_tag in ("sz", "szCs"):
            sz = w_rpr.find(f"{{{W_NS}}}{sz_tag}")
            if sz is None:
                sz = etree.SubElement(w_rpr, f"{{{W_NS}}}{sz_tag}")
            sz.set(f"{{{W_NS}}}val", str(size_half_pt))
        if color_hex:
            col = w_rpr.find(f"{{{W_NS}}}color")
            if col is None:
                col = etree.SubElement(w_rpr, f"{{{W_NS}}}color")
            col.set(f"{{{W_NS}}}val", color_hex)


def latex_batch_to_omml(formulas: list[tuple[bool, str]], work: Path) -> list[etree._Element]:
    """Convert a batch of (is_display, raw_tex) formulas to native Word OMML elements via Pandoc."""
    if not formulas:
        return []
    md_blocks = []
    for idx, (is_display, raw_tex) in enumerate(formulas):
        tex = normalize_tex_for_omml(raw_tex)
        if is_display:
            md_blocks.append(f"OMMLMARKER_{idx}\n\n$$\n{tex}\n$$\n")
        else:
            md_blocks.append(f"OMMLMARKER_{idx} ${tex}$\n")
    tmp_docx = work / f"omml-batch-{hashlib.sha256(''.join(md_blocks).encode()).hexdigest()[:12]}.docx"
    proc = subprocess.run(
        ["pandoc", "-f", "markdown+tex_math_dollars", "-t", "docx", "-o", str(tmp_docx)],
        input="\n".join(md_blocks),
        text=True,
        capture_output=True,
        check=True,
    )
    if proc.stderr.strip():
        raise ValueError(f"Pandoc OMML conversion warning:\n{proc.stderr.strip()}")

    with zipfile.ZipFile(tmp_docx) as z:
        tree = etree.fromstring(z.read("word/document.xml"))
    ns = {"w": W_NS, "m": OMML_NS}
    paras = tree.xpath("//w:body/w:p", namespaces=ns)
    results: list[etree._Element | None] = [None] * len(formulas)
    i = 0
    while i < len(paras):
        p = paras[i]
        txt = "".join(p.xpath("./w:r/w:t/text()", namespaces=ns)).strip()
        m = re.match(r"OMMLMARKER_(\d+)\b", txt)
        if m:
            idx = int(m.group(1))
            is_display = formulas[idx][0]
            if is_display:
                # Next paragraph holds the m:oMathPara
                if i + 1 < len(paras):
                    mp = paras[i + 1].find(f"{{{OMML_NS}}}oMathPara")
                    if mp is not None:
                        results[idx] = clean_pandoc_omml(copy.deepcopy(mp))
                        i += 2
                        continue
            else:
                om = p.find(f"{{{OMML_NS}}}oMath")
                if om is not None:
                    results[idx] = clean_pandoc_omml(copy.deepcopy(om))
        i += 1

    missing = [idx for idx, el in enumerate(results) if el is None]
    if missing:
        sample = formulas[missing[0]][1]
        raise ValueError(f"Failed to convert {len(missing)} formulas to OMML (first: {sample!r})")
    return results


def markdown_to_html(md_text: str) -> str:
    proc = subprocess.run(
        ["pandoc", "-f", "gfm+raw_html", "-t", "html5", "--wrap=none"],
        input=md_text,
        text=True,
        capture_output=True,
        check=True,
    )
    return proc.stdout


class DocxExporter:
    def __init__(self, document: Document, work: Path, chapters: list[Path], projects: list[Path]):
        self.document = document
        self.work = work
        self.chapters = {p.resolve(): i + 1 for i, p in enumerate(chapters)}
        self.projects = {p.resolve(): i + 1 for i, p in enumerate(projects)}
        self.anchors = {p: (f"ch{n:02}", n) for p, n in self.chapters.items()}
        self.anchors.update({p: (f"appA-p{n:02}", 100 + n) for p, n in self.projects.items()})
        self.inputs = {}
        self.images = []
        self.links = []
        self.expected = Counter()
        self.units = []
        self.omml_elements = []
        ensure_math_settings(document)

        self.numbering = document.part.numbering_part.element
        abstract_ids = [int(n.get(qn("w:abstractNumId"))) for n in self.numbering.findall(qn("w:abstractNum"))]
        self.abstract_id = max(abstract_ids, default=-1) + 1
        abstract = OxmlElement("w:abstractNum")
        abstract.set(qn("w:abstractNumId"), str(self.abstract_id))
        level = OxmlElement("w:lvl")
        level.set(qn("w:ilvl"), "0")
        for tag, value in [("start", "1"), ("numFmt", "decimal"), ("lvlText", "%1."), ("lvlJc", "left")]:
            item = OxmlElement("w:" + tag)
            item.set(qn("w:val"), value)
            level.append(item)
        abstract.append(level)
        first_num = self.numbering.find(qn("w:num"))
        if first_num is not None:
            self.numbering.insert(list(self.numbering).index(first_num), abstract)
        else:
            self.numbering.append(abstract)

    def new_list(self, start: int = 1) -> int:
        ids = [int(n.get(qn("w:numId"))) for n in self.numbering.findall(qn("w:num"))]
        identity = max(ids, default=0) + 1
        num = OxmlElement("w:num")
        num.set(qn("w:numId"), str(identity))
        abstract = OxmlElement("w:abstractNumId")
        abstract.set(qn("w:val"), str(self.abstract_id))
        num.append(abstract)
        override = OxmlElement("w:lvlOverride")
        override.set(qn("w:ilvl"), "0")
        value = OxmlElement("w:startOverride")
        value.set(qn("w:val"), str(start))
        override.append(value)
        num.append(override)
        self.numbering.append(num)
        return identity

    def record(self, path: Path):
        self.inputs[str(path.relative_to(REPO_ROOT))] = sha(path)

    def resolve_asset(self, src: str, source: Path) -> Path:
        p = Path(src)
        if p.is_absolute() and p.is_file():
            return p
        original = (source.parent / unquote(src)).resolve()
        if original.suffix.lower() == ".svg":
            png_sib = original.with_suffix(".png")
            if png_sib.is_file():
                self.record(png_sib)
                return png_sib
        if original.is_file():
            self.record(original)
            return original
        raise ValueError(f"Missing figure: {source}: {src}")

    def prepare_docx_html(self, source: Path):
        text = source.read_text()
        self.record(source)
        for m in re.finditer(r"```([^\n]*)\n(.*?)```", text, re.S):
            if m.group(1).strip() != "mermaid":
                self.expected["code_lines"] += len(m.group(2).rstrip("\n").splitlines())

        chapter_formulas: list[tuple[bool, str]] = []
        base_idx = len(self.omml_elements)

        def register_formula(is_display: bool, raw_tex: str) -> str:
            idx = base_idx + len(chapter_formulas)
            chapter_formulas.append((is_display, raw_tex))
            if is_display:
                self.expected["display_equations"] += 1
                return f'\n<span class="omml-display" data-idx="{idx}"></span>\n'
            self.expected["inline_tex"] += 1
            return f'<span class="omml-inline" data-idx="{idx}"></span>'

        # 1. Replace display equation-source comments + following image tag with native Word OMML
        text = re.sub(
            r"<!--\s*equation-source\s*\$\$(.*?)\$\$\s*-->\s*(?:!\[[^\]]*\]\([^)]+\)|<img[^>]+>)",
            lambda m: register_formula(True, m.group(1).strip()),
            text,
            flags=re.S,
        )

        # 2. Replace inline-equation-source comments + following <img> with native Word OMML
        text = re.sub(
            r"<!--\s*inline-equation-source\s*\$`([^`]+)`\$\s*-->\s*<img[^>]+>",
            lambda m: register_formula(False, m.group(1).strip()),
            text,
            flags=re.S,
        )

        # Strip remaining HTML comments
        text = re.sub(r"<!--.*?-->", "", text, flags=re.S)

        # 3. Render Mermaid blocks to PNG
        def repl_mermaid(m):
            code = m.group(1)
            dest = self.work / f"diagram-{hashlib.sha256(code.encode()).hexdigest()[:16]}.png"
            alt = render_mermaid(code, dest)
            self.expected["diagrams"] += 1
            return f'<img src="{dest}" alt="{escape(alt, quote=True)}" class="block-image" />'

        text = re.sub(r"```mermaid\n(.*?)```", repl_mermaid, text, flags=re.S)

        # 4. Convert standalone $$...$$ and $`...`$ inline math outside code fences to native Word OMML
        parts = re.split(r"(```.*?```)", text, flags=re.S)
        new_parts = []
        for i, part in enumerate(parts):
            if i % 2:
                new_parts.append(part)
            else:
                part = re.sub(
                    r"(?m)^\$\$\s*\n(.*?)\n\$\$\s*$",
                    lambda m: register_formula(True, m.group(1).strip()),
                    part,
                    flags=re.S,
                )
                part = re.sub(
                    r"\$`([^`\n]+)`\$",
                    lambda m: register_formula(False, m.group(1).strip()),
                    part,
                )
                new_parts.append(part)
        text = "".join(new_parts)

        # Batch-convert all chapter formulas to native Word OMML in one Pandoc invocation
        if chapter_formulas:
            self.omml_elements.extend(latex_batch_to_omml(chapter_formulas, self.work))

        html_str = markdown_to_html(text)
        fragment = lxml_html.fromstring(f"<div>{html_str}</div>")
        self.expected["tables"] += len(fragment.xpath(".//table"))
        self.expected["ordered_lists"] += len(fragment.xpath(".//ol"))
        self.expected["images"] += len(fragment.xpath(".//img"))
        return fragment

    def add_picture(self, paragraph, elem, source: Path, max_width_pt: float = 490.0):
        src = elem.get("src", "")
        alt = (elem.get("alt") or "").strip() or Path(src).stem
        asset = self.resolve_asset(src, source)
        w_px, h_px = Image.open(asset).size
        classes = (elem.get("class") or "").split()
        is_inline = "inline-math" in classes
        is_display_eq = "display-equation" in classes
        run = paragraph.add_run()
        if is_inline:
            height = min(15.5, max(10.5, h_px * 72.0 / 200.0 * 0.92))
            width = min(max_width_pt, height * w_px / max(h_px, 1))
            height = width * h_px / max(w_px, 1)
        elif is_display_eq:
            width = min(max_width_pt, w_px * 72.0 / 240.0)
            height = width * h_px / max(w_px, 1)
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        else:
            width = min(max_width_pt, w_px * 72.0 / 220.0)
            height = width * h_px / max(w_px, 1)
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if height > 460:
            width *= 460.0 / height
            height = 460.0
        pic = run.add_picture(str(asset), width=Pt(width), height=Pt(height))
        pic._inline.docPr.set("descr", alt)
        self.images.append(
            {
                "source": str(source.relative_to(REPO_ROOT)),
                "description": alt[:160],
                "sha256": sha(asset),
                "inline": is_inline,
            }
        )

    def add_hyperlink(self, paragraph, elem, source: Path):
        href = elem.get("href", "")
        text = "".join(elem.itertext())
        target, _, fragment = href.partition("#")
        link = OxmlElement("w:hyperlink")
        if href.startswith(("http://", "https://", "mailto:")):
            link.set(qn("r:id"), paragraph.part.relate_to(href, RT.HYPERLINK, is_external=True))
            kind = "external"
        else:
            path = (source.parent / unquote(target)).resolve() if target else source.resolve()
            if path in self.anchors and not fragment:
                link.set(qn("w:anchor"), self.anchors[path][0])
                kind = "chapter bookmark" if path in self.chapters else "appendix bookmark"
            elif target.endswith("projects/README.md"):
                link.set(qn("w:anchor"), "appA")
                kind = "appendix bookmark"
            elif "figures-en/" in target:
                # Figure cross-reference inside prose -> render as clean plain text
                paragraph.add_run(text)
                self.links.append({"source": str(source.relative_to(REPO_ROOT)), "href": href, "disposition": "inline figure reference"})
                return
            elif "companion/" in target and path.exists():
                # Companion code file/dir present in english/companion/ -> render cleanly without 'separate' suffix
                paragraph.add_run(text)
                self.links.append({"source": str(source.relative_to(REPO_ROOT)), "href": href, "disposition": "repository companion code"})
                return
            else:
                kind = (
                    "separate instructor material"
                    if any(part in path.parts for part in ("teacher", "instructor", "editorial"))
                    else "separate companion material"
                )
                paragraph.add_run(f"{text} ({kind})")
                self.links.append({"source": str(source.relative_to(REPO_ROOT)), "href": href, "disposition": kind})
                return

        run = OxmlElement("w:r")
        rPr = OxmlElement("w:rPr")
        rStyle = OxmlElement("w:rStyle")
        rStyle.set(qn("w:val"), "Hyperlink")
        rPr.append(rStyle)
        run.append(rPr)
        t = OxmlElement("w:t")
        t.text = text
        run.append(t)
        link.append(run)
        paragraph._p.append(link)
        self.links.append({"source": str(source.relative_to(REPO_ROOT)), "href": href, "disposition": kind})

    def add_omml(self, paragraph, elem, size_half_pt: int = 21, color_hex: str | None = None):
        idx = int(elem.get("data-idx"))
        classes = (elem.get("class") or "").split()
        is_display = "omml-display" in classes
        node = copy.deepcopy(self.omml_elements[idx])
        style_omml_runs(node, size_half_pt=size_half_pt, color_hex=color_hex)
        if is_display:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_before = Pt(6)
            paragraph.paragraph_format.space_after = Pt(6)
        paragraph._p.append(node)

    def emit_inline(self, paragraph, elem, source: Path, bold=False, italic=False, code=False, max_width_pt=490.0):
        def add_text(val):
            if not val:
                return
            cleaned = re.sub(r"\s+", " ", val)
            run = paragraph.add_run(cleaned)
            run.bold = bold
            run.italic = italic
            if code:
                run.style = "Inline Code"

        if elem.text:
            add_text(elem.text)
        for child in elem:
            tag = child.tag
            classes = (child.get("class") or "").split() if isinstance(tag, str) else []
            if tag == "span" and ("omml-inline" in classes or "omml-display" in classes):
                self.add_omml(paragraph, child)
            elif tag == "img":
                self.add_picture(paragraph, child, source, max_width_pt)
            elif tag == "a":
                self.add_hyperlink(paragraph, child, source)
            elif tag == "br":
                paragraph.add_run().add_break()
            else:
                self.emit_inline(
                    paragraph,
                    child,
                    source,
                    bold=bold or tag in ("strong", "b"),
                    italic=italic or tag in ("em", "i"),
                    code=code or tag == "code",
                    max_width_pt=max_width_pt,
                )
            if child.tail:
                add_text(child.tail)

    def emit_blocks(self, container, nodes, source: Path, heading_shift: int = 0, depth: int = 0):
        for elem in nodes:
            if not isinstance(elem.tag, str):
                continue
            tag = elem.tag.lower()
            if re.fullmatch(r"h[1-6]", tag):
                path = source.resolve()
                level = int(tag[1]) + heading_shift
                p = container.add_paragraph(style=f"Heading {min(level, 4)}")
                self.emit_inline(p, elem, source)
                if tag == "h1" and path in self.anchors:
                    name, n = self.anchors[path]
                    start = OxmlElement("w:bookmarkStart")
                    start.set(qn("w:id"), str(n))
                    start.set(qn("w:name"), name)
                    end = OxmlElement("w:bookmarkEnd")
                    end.set(qn("w:id"), str(n))
                    p._p.insert(0, start)
                    p._p.append(end)
                    unit = {"chapter": self.chapters[path]} if path in self.chapters else {"appendix": "A"}
                    self.units.append(
                        {
                            **unit,
                            "source": str(source.relative_to(REPO_ROOT)),
                            "title": p.text,
                            "level": level,
                            "sha256": sha(source),
                        }
                    )
            elif tag == "pre":
                code_text = "".join(elem.itertext()).rstrip("\n")
                for raw in code_text.splitlines():
                    p = container.add_paragraph(style="Code Block")
                    set_paragraph_shading(p, "F4F7FA")
                    p.add_run(raw or " ")
                spacer = container.add_paragraph()
                spacer.paragraph_format.space_after = Pt(4)
            elif tag in ("ul", "ol"):
                list_id = self.new_list(int(elem.get("start", 1))) if tag == "ol" else None
                for item in elem.xpath("./li"):
                    p = container.add_paragraph(style="List Number" if tag == "ol" else "List Bullet")
                    p.paragraph_format.left_indent = Inches(0.28 + 0.20 * depth)
                    if list_id is not None:
                        p.paragraph_format.first_line_indent = Inches(-0.18)
                        numbering = p._p.get_or_add_pPr().get_or_add_numPr()
                        numbering.get_or_add_ilvl().val = 0
                        numbering.get_or_add_numId().val = list_id
                    # Handle inline text + nested lists/paragraphs inside <li>
                    if item.text and item.text.strip():
                        p.add_run(re.sub(r"\s+", " ", item.text))
                    for ch in item:
                        ctag = ch.tag.lower() if isinstance(ch.tag, str) else ""
                        if ctag in ("ul", "ol"):
                            self.emit_blocks(container, [ch], source, heading_shift, depth + 1)
                        elif ctag == "p":
                            self.emit_inline(p, ch, source)
                        else:
                            cclasses = (ch.get("class") or "").split() if isinstance(ch.tag, str) else []
                            if ctag == "span" and ("omml-inline" in cclasses or "omml-display" in cclasses):
                                self.add_omml(p, ch)
                            elif ctag == "img":
                                self.add_picture(p, ch, source)
                            elif ctag == "a":
                                self.add_hyperlink(p, ch, source)
                            else:
                                self.emit_inline(
                                    p,
                                    ch,
                                    source,
                                    bold=ctag in ("strong", "b"),
                                    italic=ctag in ("em", "i"),
                                    code=ctag == "code",
                                )
                        if ch.tail and ch.tail.strip():
                            p.add_run(re.sub(r"\s+", " ", ch.tail))
            elif tag == "table":
                rows = elem.xpath(".//tr")
                if not rows:
                    continue
                columns = max(len(r.xpath("./th|./td")) for r in rows)
                table = container.add_table(rows=0, cols=columns)
                table.style = "Table Grid"
                table.autofit = False
                col_w_in = 7.0 / columns
                for col in table.columns:
                    col.width = Inches(col_w_in)
                for row_idx, row in enumerate(rows):
                    cells = table.add_row().cells
                    is_header = bool(row.xpath("./th"))
                    if is_header:
                        repeat = OxmlElement("w:tblHeader")
                        table.rows[-1]._tr.get_or_add_trPr().append(repeat)
                    for cell, content in zip(cells, row.xpath("./th|./td")):
                        cell.width = Inches(col_w_in)
                        if is_header:
                            set_cell_shading(cell, "183B56")
                        elif row_idx % 2 == 0:
                            set_cell_shading(cell, "F8FAFC")
                        p = cell.paragraphs[0]
                        p.paragraph_format.space_before = Pt(3.5)
                        p.paragraph_format.space_after = Pt(3.5)
                        self.emit_inline(
                            p,
                            content,
                            source,
                            bold=is_header,
                            max_width_pt=490.0 / columns - 12,
                        )
                        for run in p.runs:
                            run.font.size = Pt(8.8)
                            if is_header:
                                run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                        style_omml_runs(
                            p._p,
                            size_half_pt=18,
                            color_hex="FFFFFF" if is_header else None,
                        )
                spacer = container.add_paragraph()
                spacer.paragraph_format.space_after = Pt(4)
            elif tag == "p":
                p = container.add_paragraph()
                self.emit_inline(p, elem, source)
                text = "".join(elem.itertext()).strip()
                has_img = bool(elem.xpath(".//img"))
                if text.startswith(("Figure ", "Table ")) and bool(elem.xpath(".//em")):
                    p.style = "Caption"
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                elif has_img and not text:
                    p.paragraph_format.keep_with_next = True
            elif tag == "blockquote":
                for sub in elem:
                    p = container.add_paragraph()
                    p.paragraph_format.left_indent = Inches(0.35)
                    set_paragraph_shading(p, "F4F7FA")
                    self.emit_inline(p, sub, source, italic=True)
            elif tag == "hr":
                p = container.add_paragraph("—")
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif tag == "img":
                self.add_picture(container.add_paragraph(), elem, source)
            elif tag == "span" and "omml-display" in (elem.get("class") or "").split():
                self.add_omml(container.add_paragraph(), elem)
            elif tag in ("figure", "div", "section", "thead", "tbody"):
                self.emit_blocks(container, list(elem), source, heading_shift, depth)


def prepare_latex_markdown(chapters: list[Path], projects: list[Path], work: Path) -> Path:
    """Assemble a clean Pandoc+XeLaTeX Markdown manuscript with native AMS math and rendered PNGs."""
    chunks = []

    def transform_chapter_text(source: Path, heading_shift: int = 0) -> str:
        text = source.read_text()

        # 1. Restore real LaTeX display equations from <!-- equation-source $$...$$ -->
        def repl_disp(m):
            inner = m.group(1).strip()
            # Keep \tag{...} inside equation/aligned cleanly for AMS LaTeX
            return f"\n$$\n{inner}\n$$\n"

        text = re.sub(
            r"<!--\s*equation-source\s*\$\$(.*?)\$\$\s*-->\s*(?:!\[[^\]]*\]\([^)]+\)|<img[^>]+>)",
            repl_disp,
            text,
            flags=re.S,
        )

        # 2. Restore real LaTeX inline equations from <!-- inline-equation-source $`...`$ -->
        def repl_inl(m):
            inner = m.group(1).strip().replace("′", "'").replace("−", "-")
            return f"${inner}$"

        text = re.sub(
            r"<!--\s*inline-equation-source\s*\$`([^`]+)`\$\s*-->\s*<img[^>]+>",
            repl_inl,
            text,
            flags=re.S,
        )

        # Strip remaining HTML comments
        text = re.sub(r"<!--.*?-->", "", text, flags=re.S)

        # 3. Render Mermaid diagrams to PNG and reference absolute path
        def repl_mermaid(m):
            code = m.group(1)
            dest = work / f"diagram-{hashlib.sha256(code.encode()).hexdigest()[:16]}.png"
            render_mermaid(code, dest)
            return f"\n\\begin{{center}}\n\\includegraphics{{\\detokenize{{{dest}}}}}\n\\end{{center}}\n"

        text = re.sub(r"```mermaid\n(.*?)```", repl_mermaid, text, flags=re.S)

        # 4. Convert $`...`$ inline math to standard Pandoc $...$ outside code fences
        parts = re.split(r"(```.*?```)", text, flags=re.S)
        def convert_bt(part):
            return re.sub(r"\$`([^`\n]+)`\$", lambda m: f"${m.group(1).strip()}$", part)
        text = "".join(part if i % 2 else convert_bt(part) for i, part in enumerate(parts))

        # 5. Resolve chapter figure images (../figures-en/...svg -> absolute .png, ../models/...png -> absolute .png)
        def repl_img(m):
            alt, src = m.group(1), m.group(2)
            resolved = (source.parent / unquote(src)).resolve()
            if resolved.suffix.lower() == ".svg":
                png_sib = resolved.with_suffix(".png")
                if png_sib.is_file():
                    resolved = png_sib
            return f"\n\\begin{{center}}\n\\includegraphics{{\\detokenize{{{resolved}}}}}\n\\end{{center}}\n"

        text = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", repl_img, text)

        # 6. Resolve relative links cleanly for PDF
        def repl_link(m):
            label, href = m.group(1), m.group(2)
            if href.startswith(("http://", "https://", "mailto:", "#")):
                return m.group(0)
            if "figures-en/" in href:
                return label
            if "companion/" in href and (source.parent / unquote(href)).resolve().is_file():
                return label
            if "Chapter" in unquote(href) and "18" in unquote(href):
                return f"{label} (Chapter 18)"
            if "projects/README.md" in href:
                return f"{label} (Appendix A)"
            kind = (
                "separate instructor material"
                if any(k in href for k in ("teacher/", "instructor/", "editorial/"))
                else "separate companion material"
            )
            return f"{label} ({kind})"

        text = re.sub(r"(?<!!)\[([^\]]+)\]\(([^)]+)\)", repl_link, text)

        # 7. Shift heading levels if needed (e.g. projects under Appendix A)
        if heading_shift:
            lines = []
            in_code = False
            for ln in text.splitlines():
                if ln.strip().startswith("```"):
                    in_code = not in_code
                if not in_code and re.match(r"^#{1,5}\s", ln):
                    ln = "#" * heading_shift + ln
                lines.append(ln)
            text = "\n".join(lines)

        # 7b. Render inline code as escaped raw \texttt{} instead of Pandoc's \lstinline.
        # \lstinline is fragile inside arguments (italic captions, table cells, emphasis) and
        # cannot typeset unicode-math glyphs such as superscript minus; \texttt has neither problem.
        # Unicode inside the converted span is then mapped by step 8 like any other prose.
        def latex_escape_code(code: str) -> str:
            code = code.replace("\\|", "|")
            out = []
            for c in code:
                out.append({
                    "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "$": r"\$", "&": r"\&",
                    "#": r"\#", "_": r"\_", "%": r"\%", "~": r"\textasciitilde{}",
                    "^": r"\textasciicircum{}", "|": r"\textbar{}", "<": r"\textless{}", ">": r"\textgreater{}",
                }.get(c, c))
            return "".join(out)

        def inline_code_to_texttt(segment: str) -> str:
            tokens = re.split(r"(\$\$.*?\$\$|`[^`\n]+`|\$[^$\n]+\$)", segment, flags=re.S)
            for idx in range(1, len(tokens), 2):
                tok = tokens[idx]
                if tok.startswith("`"):
                    body = latex_escape_code(tok[1:-1])
                    # allow line breaks inside long identifiers, paths, and URLs
                    body = re.sub(r"(\\_|/|\.|=|,)", lambda m: m.group(1) + r"\allowbreak{}", body)
                    tokens[idx] = r"\texttt{" + body + "}"
            return "".join(tokens)

        parts_ic = re.split(r"(```.*?```)", text, flags=re.S)
        text = "".join(part if i % 2 else inline_code_to_texttt(part) for i, part in enumerate(parts_ic))

        # 8. Map Unicode math/Greek/sub/superscript glyphs via \ensuremath{} (never conflicts with Pandoc $ rules)
        UNICODE_MATH_MAP = {
            "¹": r"\ensuremath{^{1}}",
            "²": r"\ensuremath{^{2}}",
            "⁴": r"\ensuremath{^{4}}",
            "⁵": r"\ensuremath{^{5}}",
            "⁸": r"\ensuremath{^{8}}",
            "⁹": r"\ensuremath{^{9}}",
            "∝": r"\ensuremath{\propto}",
            "ᵀ": r"\ensuremath{^{\mathsf{T}}}",
            "⊙": r"\ensuremath{\odot}",
            "≤": r"\ensuremath{\leq}",
            "≥": r"\ensuremath{\geq}",
            "≈": r"\ensuremath{\approx}",
            "∈": r"\ensuremath{\in}",
            "→": r"\ensuremath{\rightarrow}",
            "∓": r"\ensuremath{\mp}",
            "√": r"\ensuremath{\surd}",
            "′": r"\ensuremath{'}",
            "−": r"\ensuremath{-}",
            "⁰": r"\ensuremath{^{0}}",
            "⁶": r"\ensuremath{^{6}}",
            "⁻": r"\ensuremath{^{-}}",
            "₀": r"\ensuremath{_{0}}",
            "₁": r"\ensuremath{_{1}}",
            "₂": r"\ensuremath{_{2}}",
            "₄": r"\ensuremath{_{4}}",
            "Δ": r"\ensuremath{\Delta}",
            "Σ": r"\ensuremath{\Sigma}",
            "Φ": r"\ensuremath{\Phi}",
            "Ω": r"\ensuremath{\Omega}",
            "α": r"\ensuremath{\alpha}",
            "β": r"\ensuremath{\beta}",
            "δ": r"\ensuremath{\delta}",
            "ε": r"\ensuremath{\varepsilon}",
            "η": r"\ensuremath{\eta}",
            "κ": r"\ensuremath{\kappa}",
            "λ": r"\ensuremath{\lambda}",
            "μ": r"\ensuremath{\mu}",
            "π": r"\ensuremath{\pi}",
            "ρ": r"\ensuremath{\rho}",
            "σ": r"\ensuremath{\sigma}",
            "φ": r"\ensuremath{\varphi}",
        }

        def replace_prose_unicode(segment: str) -> str:
            # Split by inline/display math and inline code so we never double-wrap math
            tokens = re.split(r"(\$\$.*?\$\$|\$[^$\n]+\$|`[^`\n]+`)", segment, flags=re.S)
            for idx in range(0, len(tokens), 2):
                s = tokens[idx]
                for ch, rep in UNICODE_MATH_MAP.items():
                    if ch in s:
                        s = s.replace(ch, rep)
                tokens[idx] = s
            return "".join(tokens)

        parts2 = re.split(r"(```.*?```)", text, flags=re.S)
        text = "".join(part if i % 2 else replace_prose_unicode(part) for i, part in enumerate(parts2))

        return text.strip()

    for ch in chapters:
        chunks.append("\\clearpage\n\n" + transform_chapter_text(ch, heading_shift=0))

    # Appendix A header + P01..P04
    app_intro = (
        f"\\clearpage\n\n# {APPENDIX_TITLE}\n\n"
        "This appendix collects the four integrated project briefs (P01–P04) that connect "
        "the textbook chapters to end-to-end engineering design, multi-frame reconstruction, "
        "mobile camera applications, edge AI deployment, and reproducible research.\n"
    )
    chunks.append(app_intro)
    for proj in projects:
        chunks.append(transform_chapter_text(proj, heading_shift=1))

    combined_md = work / "combined.md"
    combined_md.write_text("\n\n".join(chunks) + "\n")
    return combined_md


def build_pdf_xelatex(combined_md: Path, out_pdf: Path, work: Path):
    header_tex = work / "header.tex"
    header_tex.write_text(
        r"""\usepackage{amsmath,amssymb}
\usepackage{booktabs,longtable,array}
\usepackage{xcolor}
\usepackage{fancyhdr}
\usepackage{graphicx}
\usepackage{etoolbox}
\usepackage{listings}
\usepackage{microtype}

\definecolor{NavyHead}{HTML}{183B56}
\definecolor{SubText}{HTML}{4A5568}
\definecolor{CodeBg}{HTML}{F4F7FA}
\definecolor{RuleGray}{HTML}{CBD5E0}

\setcounter{secnumdepth}{0}
\setcounter{tocdepth}{2}

% Constrain graphics cleanly so no figure overflows a page
\makeatletter
\def\maxwidth{\ifdim\Gin@nat@width>0.94\linewidth 0.94\linewidth\else\Gin@nat@width\fi}
\def\maxheight{\ifdim\Gin@nat@height>0.44\textheight 0.44\textheight\else\Gin@nat@height\fi}
\makeatother
\setkeys{Gin}{width=\maxwidth,height=\maxheight,keepaspectratio}

% Clean headers and footers
\pagestyle{fancy}
\fancyhf{}
\fancyhead[L]{\footnotesize\sffamily\color{SubText} COMPUTATIONAL PHOTOGRAPHY ON ANDROID SYSTEMS}
\fancyhead[R]{\footnotesize\sffamily\color{SubText} \leftmark}
\fancyfoot[R]{\footnotesize\sffamily\color{SubText} \thepage}
\renewcommand{\headrulewidth}{0.4pt}
\renewcommand{\headrule}{\hbox to\headwidth{\color{RuleGray}\leaders\hrule height \headrulewidth\hfill}}
\renewcommand{\sectionmark}[1]{\markboth{#1}{}}

% Color and style headings cleanly without requiring titlesec
\makeatletter
\renewcommand\section{\@startsection {section}{1}{\z@}%
  {-2.2ex \@plus -0.5ex \@minus -.2ex}%
  {1.2ex \@plus .2ex}%
  {\normalfont\sffamily\LARGE\bfseries\color{NavyHead}\raggedright}}
\renewcommand\subsection{\@startsection{subsection}{2}{\z@}%
  {-1.8ex\@plus -0.4ex \@minus -.2ex}%
  {0.8ex \@plus .2ex}%
  {\normalfont\sffamily\Large\bfseries\color{NavyHead}\raggedright}}
\renewcommand\subsubsection{\@startsection{subsubsection}{3}{\z@}%
  {-1.4ex\@plus -0.3ex \@minus -.2ex}%
  {0.5ex \@plus .2ex}%
  {\normalfont\sffamily\large\bfseries\color{NavyHead}\raggedright}}
\makeatother

% Clean wrapped code listings
\lstset{
  basicstyle=\ttfamily\footnotesize,
  backgroundcolor=\color{CodeBg},
  frame=single,
  rulecolor=\color{RuleGray},
  breaklines=true,
  breakatwhitespace=false,
  columns=fullflexible,
  keepspaces=true,
  showstringspaces=false,
  xleftmargin=6pt,
  xrightmargin=6pt,
  aboveskip=8pt,
  belowskip=8pt,
  % unicode-math treats these glyphs as math-only; map them to text-safe forms inside code
  literate=
    {⁻}{{\textsuperscript{-}}}1 {¹}{{\textsuperscript{1}}}1 {²}{{\textsuperscript{2}}}1
    {⁴}{{\textsuperscript{4}}}1 {⁵}{{\textsuperscript{5}}}1 {⁶}{{\textsuperscript{6}}}1
    {⁸}{{\textsuperscript{8}}}1 {⁹}{{\textsuperscript{9}}}1
    {₀}{{\textsubscript{0}}}1 {₁}{{\textsubscript{1}}}1 {−}{{-}}1
    {→}{{\ensuremath{\rightarrow}}}1 {×}{{\ensuremath{\times}}}1 {±}{{\ensuremath{\pm}}}1
    {≈}{{\ensuremath{\approx}}}1 {≥}{{\ensuremath{\geq}}}1 {≤}{{\ensuremath{\leq}}}1
    {√}{{\ensuremath{\surd}}}1 {∈}{{\ensuremath{\in}}}1 {µ}{{\ensuremath{\mu}}}1
    {Δ}{{\ensuremath{\Delta}}}1 {Φ}{{\ensuremath{\Phi}}}1 {α}{{\ensuremath{\alpha}}}1
    {β}{{\ensuremath{\beta}}}1 {η}{{\ensuremath{\eta}}}1 {κ}{{\ensuremath{\kappa}}}1
    {λ}{{\ensuremath{\lambda}}}1 {ρ}{{\ensuremath{\rho}}}1 {σ}{{\ensuremath{\sigma}}}1
    {τ}{{\ensuremath{\tau}}}1 {∝}{{\ensuremath{\propto}}}1
}

% Prevent overfull boxes cleanly across long identifiers and URLs
\sloppy
\setlength{\emergencystretch}{4em}
\setlength{\parskip}{5pt}
\setlength{\parindent}{0pt}
\def\UrlBreaks{\do\/\do-\do_\do.\do:\do?\do=\do&}
\AtBeginDocument{\renewcommand{\texttt}[1]{{\ttfamily\hyphenchar\font=`\-\relax #1}}}
"""
    )

    before_body = work / "before_body.tex"
    before_body.write_text(
        r"""\begin{titlepage}
\thispagestyle{empty}
\vspace*{1.6in}
{\sffamily\Huge\bfseries\color{NavyHead} Computational Photography\\[4pt] on Android Systems\par}
\vspace{0.25in}
{\sffamily\Large\color{SubText} Principles, Algorithms, and Mobile Imaging Practice\par}
\vspace{0.35in}
{\color{RuleGray}\rule{\textwidth}{1.2pt}\par}
\vspace{0.35in}
{\large Combined English Textbook Edition · 18 Chapters and Appendix A (Integrated Project Briefs)\par}
\vspace{0.2in}
{\color{SubText} Includes complete mathematical formulations, conceptual diagrams, worked examples with reasoning and transfer exercises, laboratory specifications, and integrated project briefs.\par}
\vfill
{\sffamily\small\color{SubText} Generated from canonical Markdown sources in \texttt{english/chapters/} and \texttt{english/projects/}.\par}
\end{titlepage}
\tableofcontents
"""
    )

    xelatex = shutil.which("xelatex") or "/Library/TeX/texbin/xelatex"
    cmd = [
        "pandoc",
        str(combined_md),
        "-f",
        "markdown+tex_math_dollars+pipe_tables+fenced_code_blocks+link_attributes",
        "--pdf-engine",
        xelatex,
        "--syntax-highlighting=idiomatic",
        "-V",
        "documentclass=article",
        "-V",
        "geometry:letterpaper,top=0.88in,bottom=0.82in,left=0.78in,right=0.78in,headheight=14pt,headsep=16pt",
        "-V",
        "fontsize=10.5pt",
        "-V",
        "linestretch=1.16",
        "-V",
        "mainfont=Georgia",
        "-V",
        "sansfont=Helvetica Neue",
        "-V",
        "monofont=Menlo",
        "-V",
        "colorlinks=true",
        "-V",
        "linkcolor=NavyHead",
        "-V",
        "urlcolor=NavyHead",
        "-H",
        str(header_tex),
        "-B",
        str(before_body),
        "-o",
        str(out_pdf),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if res.returncode != 0 or not out_pdf.is_file():
        raise RuntimeError(f"Pandoc/XeLaTeX PDF generation failed:\n{res.stdout}\n{res.stderr}")


def verify(docx_path: Path, pdf_path: Path, units: list[dict], expected: dict) -> dict:
    ns = {
        "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
        "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    }
    with zipfile.ZipFile(docx_path) as z:
        bad = z.testzip()
        if bad:
            raise ValueError("Corrupt DOCX part: " + bad)
        tree = etree.fromstring(z.read("word/document.xml"))
        body = tree.find("w:body", ns)
        paragraphs = body.findall("w:p", ns)
        titles, sections = [], []
        for p in paragraphs:
            style = p.find("w:pPr/w:pStyle", ns)
            if style is not None and style.get(qn("w:val")) == "Heading1":
                titles.append("".join(p.itertext()))
            if style is not None and style.get(qn("w:val")) == "Heading2":
                sections.append("".join(p.itertext()))
        top = [u for u in units if u.get("level", 1) == 1]
        if len(titles) != len(top) or sum("chapter" in u for u in top) != 18:
            raise ValueError(f"Expected 18 chapter headings + Appendix A ({len(top)}), found {len(titles)}")
        for unit, title in zip(top, titles):
            if unit["title"] not in title:
                raise ValueError(f"Chapter heading mismatch: {unit['title']} vs {title}")
        for unit in units:
            if unit.get("level") == 2 and not any(unit["title"] in t for t in sections):
                raise ValueError("Missing appendix section: " + unit["title"])

        code_paragraphs = tree.xpath('//w:body/w:p[w:pPr/w:pStyle/@w:val="CodeBlock"]', namespaces=ns)
        actual_code = ["".join(p.xpath(".//w:t/text()", namespaces=ns)) for p in code_paragraphs]
        expected_code = []
        for unit in units:
            if not unit.get("source"):
                continue
            source_text = (REPO_ROOT / unit["source"]).read_text()
            for block in re.finditer(r"```([^\n]*)\n(.*?)```", source_text, re.S):
                if block.group(1).strip() != "mermaid":
                    expected_code.extend(line or " " for line in block.group(2).rstrip("\n").splitlines())
        if actual_code != expected_code or len(actual_code) != expected["code_lines"]:
            raise ValueError(f"Code lines differ: actual={len(actual_code)} vs expected={len(expected_code)}")

        words = " ".join(tree.xpath("//w:t/text()", namespaces=ns))
        for n in range(1, 19):
            prev_pos = -1
            for i in range(1, 14):
                marker = f"Worked example {n}-{i}:"
                pos = words.find(marker)
                if pos == -1:
                    raise ValueError(f"Missing {marker} in DOCX")
                if pos <= prev_pos:
                    raise ValueError(f"Out-of-order {marker} in DOCX")
                prev_pos = pos

        list_ids = set(
            tree.xpath(
                '//w:body/w:p[w:pPr/w:pStyle/@w:val="ListNumber"]/w:pPr/w:numPr/w:numId/@w:val',
                namespaces=ns,
            )
        )
        numbering = etree.fromstring(z.read("word/numbering.xml"))
        restart_ids = set(
            numbering.xpath('w:num[w:lvlOverride/w:startOverride]/@w:numId', namespaces=ns)
        )
        restarts = len(restart_ids & list_ids)
        if restarts != expected["ordered_lists"]:
            raise ValueError(f"Expected {expected['ordered_lists']} list restarts, found {restarts}")

        pictures = tree.xpath("//wp:docPr", namespaces=ns)
        if len(pictures) != expected["images"] or not all(p.get("descr") for p in pictures):
            raise ValueError(f"Picture count/descriptions mismatch: {len(pictures)} vs {expected['images']}")

        tables = len(body.findall("w:tbl", ns))
        if tables != expected["tables"]:
            raise ValueError(f"Table count mismatch: {tables} vs {expected['tables']}")

        if "flowchart LR" in words or "flowchart TD" in words:
            raise ValueError("Raw Mermaid leaked into DOCX")
        if "def mean_filter(values, radius)" in words:
            raise ValueError("Complete instructor reference leaked")
        if not tree.xpath('//w:instrText[contains(text(),"TOC")]', namespaces=ns):
            raise ValueError("Live TOC field missing in DOCX")

        bookmarks = set(tree.xpath("//w:bookmarkStart/@w:name", namespaces=ns))
        anchors = set(tree.xpath("//w:hyperlink/@w:anchor", namespaces=ns))
        if anchors - bookmarks:
            raise ValueError("Unresolved Word bookmarks: " + str(anchors - bookmarks))

        omml_ns = {"m": OMML_NS}
        omml_all = tree.xpath("//m:oMath", namespaces=omml_ns)
        omml_disp = tree.xpath("//m:oMathPara", namespaces=omml_ns)
        expected_omml_total = expected["display_equations"] + expected["inline_tex"]
        if len(omml_all) != expected_omml_total or len(omml_disp) != expected["display_equations"]:
            raise ValueError(
                f"OMML equation count mismatch: {len(omml_all)} total / {len(omml_disp)} display "
                f"vs expected {expected_omml_total} / {expected['display_equations']}"
            )

    # Verify PDF with Poppler
    info = subprocess.check_output(["pdfinfo", str(pdf_path)], text=True)
    pages = int(re.search(r"^Pages:\s+(\d+)", info, re.M).group(1))
    with tempfile.TemporaryDirectory(prefix="book-pdf-check-") as tmp:
        txt_path = Path(tmp) / "text.txt"
        subprocess.run(["pdftotext", "-layout", str(pdf_path), str(txt_path)], check=True)
        pdf_text = txt_path.read_text()
        pdf_flat = re.sub(r"\s+", " ", pdf_text)
        for n in range(1, 19):
            if f"Worked example {n}-13:" not in pdf_flat:
                raise ValueError(f"Device example {n}-13 absent from PDF")
        if not re.search(r"Chapter 01:.*?\d+\s*$", pdf_text, re.M):
            raise ValueError("PDF Table of Contents page numbers not populated")
        bounds_path = Path(tmp) / "bounds.xhtml"
        subprocess.run(["pdftotext", "-bbox", str(pdf_path), str(bounds_path)], check=True)
        pdf_ns = {"x": "http://www.w3.org/1999/xhtml"}
        bounds_tree = etree.parse(str(bounds_path))
        oob = []
        for p_idx, page in enumerate(bounds_tree.xpath("//x:page", namespaces=pdf_ns), 1):
            for word in page.xpath("x:word", namespaces=pdf_ns):
                x0, x1 = float(word.get("xMin")), float(word.get("xMax"))
                y0, y1 = float(word.get("yMin")), float(word.get("yMax"))
                if x0 < 36 or x1 > 578 or y0 < 18 or y1 > 775:
                    oob.append((p_idx, word.text, round(x0, 1), round(x1, 1)))
        if oob:
            raise ValueError(f"PDF text outside page bounds ({len(oob)} words), first 5: {oob[:5]}")

    return {
        "chapters": 18,
        "appendices": [APPENDIX_TITLE],
        "appendix_sections": sum("appendix" in u and u.get("level") == 2 for u in units),
        "worked_examples": 234,
        "omml_display_equations": len(omml_disp),
        "omml_inline_formulas": len(omml_all) - len(omml_disp),
        "embedded_pictures": len(pictures),
        "tables": tables,
        "pdf_pages": pages,
        "contents_docx": "live Word TOC field (auto-updates on open in Word/LibreOffice)",
        "contents_pdf": "typeset clickable Table of Contents with exact page numbers",
        "instructor_solution_separation": "passed",
        "code_lines_preserved": len(actual_code),
        "independent_ordered_lists": restarts,
        "pdf_text_bounds_violations": 0,
        "pdf_renderer": "Pandoc + XeLaTeX (Georgia / Helvetica Neue / Menlo, native AMS math)",
    }


def run(output: Path, reference: Path):
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    # Ensure generated figures exist
    if not (ENGLISH_ROOT / "figures-en" / "ch08" / "tone-curve.png").is_file():
        print("Generating chapter figures first...", flush=True)
        subprocess.run([sys.executable, str(SCRIPT_DIR / "generate_figures.py")], check=True)

    if not reference.exists():
        create_template(reference)

    chapters, projects = discover_sources()

    with tempfile.TemporaryDirectory(prefix="book-export-") as tmp:
        work = Path(tmp)
        document = Document(reference)
        for child in list(document.element.body):
            if child.tag != qn("w:sectPr"):
                document.element.body.remove(child)

        # Title page
        p_t = document.add_paragraph("Computational Photography on Android Systems", style="Title")
        p_t.paragraph_format.space_before = Pt(72)
        document.add_paragraph("Principles, Algorithms, and Mobile Imaging Practice", style="Subtitle")
        document.add_paragraph(
            "Combined English Textbook Edition · 18 Chapters and Appendix A (Integrated Project Briefs)"
        )
        document.add_paragraph(
            "Includes mathematical formulations, rendered conceptual diagrams, worked examples with reasoning and transfer notes, laboratory specifications, and project briefs."
        )
        document.add_page_break()
        document.add_paragraph("Contents", style="Title")
        field(
            document.add_paragraph(),
            ' TOC \\o "1-2" \\h \\z \\u ',
            "Right-click and choose Update Field in Microsoft Word to populate page numbers.",
        )

        builder = DocxExporter(document, work, chapters, projects)
        for n, source in enumerate(chapters, 1):
            print(f"Preparing chapter {n:02}/18: {source.name}", flush=True)
            frag = builder.prepare_docx_html(source)
            builder.emit_blocks(document, list(frag), source, heading_shift=0)

        # Appendix A top-level heading + bookmark
        p_app = document.add_paragraph(style="Heading 1")
        p_app.add_run(APPENDIX_TITLE)
        b_start = OxmlElement("w:bookmarkStart")
        b_start.set(qn("w:id"), "100")
        b_start.set(qn("w:name"), "appA")
        b_end = OxmlElement("w:bookmarkEnd")
        b_end.set(qn("w:id"), "100")
        p_app._p.insert(0, b_start)
        p_app._p.append(b_end)
        builder.units.append({"appendix": "A", "source": "", "title": APPENDIX_TITLE, "level": 1})
        document.add_paragraph(
            "This appendix collects the four integrated project briefs (P01–P04) connecting the textbook chapters to end-to-end engineering design, multi-frame reconstruction, mobile camera applications, edge AI deployment, and reproducible research."
        )
        for proj in projects:
            print(f"Preparing appendix A: {proj.name}", flush=True)
            frag = builder.prepare_docx_html(proj)
            builder.emit_blocks(document, list(frag), proj, heading_shift=1)

        final_docx = work / f"{NAME}.docx"
        document.save(final_docx)

        print("Building typeset PDF via Pandoc + XeLaTeX...", flush=True)
        combined_md = prepare_latex_markdown(chapters, projects, work)
        final_pdf = work / f"{NAME}.pdf"
        build_pdf_xelatex(combined_md, final_pdf, work)

        print("Verifying DOCX and PDF outputs...", flush=True)
        checked = verify(final_docx, final_pdf, builder.units, builder.expected)

        tools = {n: importlib.metadata.version(n) for n in ["python-docx", "Pillow", "matplotlib", "lxml"]}
        tools["python"] = sys.version
        tools["pandoc"] = subprocess.check_output(["pandoc", "--version"], text=True).splitlines()[0]
        xelatex = shutil.which("xelatex") or "/Library/TeX/texbin/xelatex"
        tools["xelatex"] = subprocess.check_output([xelatex, "--version"], text=True).splitlines()[0]

        record = {
            "schema": "combined-word-pdf-export-v2",
            "scope": "18 canonical English chapters and Appendix A (P01–P04 project briefs)",
            "source_chapters": builder.units,
            "inputs": builder.inputs,
            "scripts": {
                str(p.relative_to(REPO_ROOT)): sha(p)
                for p in [Path(__file__), SCRIPT_DIR / "render_diagrams.py", SCRIPT_DIR / "generate_figures.py"]
            },
            "template": {"path": str(reference.relative_to(REPO_ROOT)), "sha256": sha(reference)},
            "tools": tools,
            "expected_content": dict(builder.expected),
            "verification": checked,
            "images": builder.images,
            "links": builder.links,
            "outputs": {
                p.name: {"sha256": sha(p), "bytes": p.stat().st_size}
                for p in [final_docx, final_pdf]
            },
        }
        for p in [final_docx, final_pdf]:
            shutil.copy2(p, output / p.name)
        (output / "manifest.json").write_text(json.dumps(record, indent=2) + "\n")
        print(json.dumps(checked, indent=2), flush=True)
        print(f"Saved {output / final_docx.name} and {output / final_pdf.name}", flush=True)


def run_single_chapter(chapter_num: int, output: Path, reference: Path) -> Path:
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if not (ENGLISH_ROOT / "figures-en" / "ch08" / "tone-curve.png").is_file():
        print("Generating chapter figures first...", flush=True)
        subprocess.run([sys.executable, str(SCRIPT_DIR / "generate_figures.py")], check=True)

    if not reference.exists():
        create_template(reference)

    chapters, projects = discover_sources()
    if not (1 <= chapter_num <= len(chapters)):
        raise ValueError(f"Chapter number must be between 1 and {len(chapters)}, got {chapter_num}")
    source = chapters[chapter_num - 1]

    with tempfile.TemporaryDirectory(prefix=f"chapter-{chapter_num:02}-export-") as tmp:
        work = Path(tmp)
        document = Document(reference)
        for child in list(document.element.body):
            if child.tag != qn("w:sectPr"):
                document.element.body.remove(child)
        # Single-chapter export starts directly on Page 1 without a leading page break.
        document.styles["Heading 1"].paragraph_format.page_break_before = False

        builder = DocxExporter(document, work, chapters, projects)
        print(f"Preparing chapter {chapter_num:02}/{len(chapters)}: {source.name}", flush=True)
        frag = builder.prepare_docx_html(source)
        builder.emit_blocks(document, list(frag), source, heading_shift=0)

        out_path = output / f"chapter-{chapter_num:02}.docx"
        document.save(out_path)

    # Verify sequential worked examples, native Word OMML equations, and embedded content
    ns = {
        "w": W_NS,
        "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
        "m": OMML_NS,
    }
    with zipfile.ZipFile(out_path) as z:
        tree = etree.fromstring(z.read("word/document.xml"))
        words = " ".join(tree.xpath("//w:t/text()", namespaces=ns))
        prev_pos = -1
        for i in range(1, 14):
            marker = f"Worked example {chapter_num}-{i}:"
            pos = words.find(marker)
            if pos == -1:
                raise ValueError(f"Missing {marker} in {out_path.name}")
            if pos <= prev_pos:
                raise ValueError(f"Out-of-order {marker} in {out_path.name}")
            prev_pos = pos
        pictures = tree.xpath("//wp:docPr", namespaces=ns)
        tables = len(tree.find("w:body", ns).findall("w:tbl", ns))
        omml_all = tree.xpath("//m:oMath", namespaces=ns)
        omml_disp = tree.xpath("//m:oMathPara", namespaces=ns)
        expected_total = builder.expected["display_equations"] + builder.expected["inline_tex"]
        if len(omml_all) != expected_total or len(omml_disp) != builder.expected["display_equations"]:
            raise ValueError(
                f"OMML count mismatch: {len(omml_all)} total / {len(omml_disp)} display "
                f"vs expected {expected_total} / {builder.expected['display_equations']}"
            )

    summary = {
        "chapter": chapter_num,
        "source": str(source.relative_to(REPO_ROOT)),
        "output": str(out_path),
        "bytes": out_path.stat().st_size,
        "worked_examples": "13/13 sequential",
        "omml_display_equations": len(omml_disp),
        "omml_inline_formulas": len(omml_all) - len(omml_disp),
        "embedded_figures_and_diagrams": len(pictures),
        "tables": tables,
    }
    print(json.dumps(summary, indent=2), flush=True)
    return out_path


def check(output: Path):
    record = json.loads((output / "manifest.json").read_text())
    for name, digest in {**record["inputs"], **record["scripts"]}.items():
        if sha(REPO_ROOT / name) != digest:
            raise ValueError("Input changed since export: " + name)
    tpl_path = REPO_ROOT / record["template"]["path"]
    if sha(tpl_path) != record["template"]["sha256"]:
        raise ValueError("Word template changed")
    for name, info in record["outputs"].items():
        if sha(output / name) != info["sha256"]:
            raise ValueError("Export changed: " + name)
    report = verify(
        output / f"{NAME}.docx",
        output / f"{NAME}.pdf",
        record["source_chapters"],
        record["expected_content"],
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=SCRIPT_DIR)
    parser.add_argument("--template", type=Path, default=SCRIPT_DIR / "reference.docx")
    parser.add_argument(
        "--chapter",
        type=int,
        default=None,
        help="Export only a single chapter (1-18) to chapter-NN.docx without building the full book",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify existing outputs and current input hashes without rebuilding",
    )
    parser.add_argument(
        "--skip-lint",
        action="store_true",
        help="Do not run lint_book.py (style rules for captions, numbering, references, and links) before exporting",
    )
    args = parser.parse_args()
    if not args.check and not args.skip_lint:
        lint_cmd = [sys.executable, str(SCRIPT_DIR / "lint_book.py")]
        if args.chapter is not None:
            lint_cmd += ["--chapter", str(args.chapter)]
        if subprocess.run(lint_cmd).returncode != 0:
            sys.exit("lint_book.py reported style issues; fix them or pass --skip-lint.")
    if args.check:
        check(args.output.resolve())
    elif args.chapter is not None:
        run_single_chapter(args.chapter, args.output, args.template.resolve())
    else:
        run(args.output, args.template.resolve())
