# Combined Microsoft Word and PDF Export

Run from the repository root (or any working directory):

```sh
python3 english/export/lint_book.py        # must report 0 issues before exporting
python3 english/export/generate_figures.py
python3 english/export/export.py
python3 english/export/export.py --check
python3 english/export/inspect_export.py
```

## What It Builds

The exporter reads the 18 ordered English chapters in `english/chapters/` (`Chapter 01` through `Chapter 18`) and the four integrated project briefs in `english/projects/` (`P01` through `P04`, exported as **Appendix A: Integrated Project Briefs**). It produces:

- `mobile-computational-photography.docx`: A styled Microsoft Word document with a title page, a live two-level Table of Contents field (`w:updateFields=true`), chapter page breaks, navy styled headings, shaded tables with repeating header rows, shaded monospace code blocks with exact indentation, independently restarted ordered lists, all 20 rendered Mermaid diagrams, all 50 chapter figures, and all display/inline equations.
- `mobile-computational-photography.pdf`: A publication-grade PDF compiled via Pandoc and XeLaTeX (`Georgia` serif body, `Helvetica Neue` headings, `Menlo` monospace code) with real native AMS LaTeX math, a clickable two-level Table of Contents with exact page numbers, running headers, and all rendered figures and diagrams.
- `manifest.json`: Checksums, tool versions, asset counts, and automated verification results.
- `reference.docx`: Editable Word style template (auto-created if absent and retained on subsequent runs).

## Helper Scripts

- `generate_figures.py`: Deterministically generates all 50 schematic, architectural, and data-plot figures referenced by Chapters 08–18 under `english/figures-en/` (SVG + 240-DPI PNG) and `english/models/l14-raw/learning-curve.png`.
- `render_diagrams.py`: Renders all 20 Mermaid `flowchart` diagrams from Chapters 01–10 to high-DPI PNG images.
- `lint_book.py`: Checks every chapter against the book style rules in `english/BOOK_IMPROVEMENT_PLAN.md`: table captions above tables, figure captions below figures, sequential numbering, every table/figure/equation referenced in the prose, visible `$$` math, no broken links, and a **Chapter resources** block.
- `inspect_export.py`: Renders a representative contact sheet (`inspection/contact.png`), five high-resolution detail proofs (`contents.png`, `diagram.png`, `equation.png`, `training_figure.png`, `java_code.png`), and `inspection/report.json`.

## Dependencies

- Python 3 with `python-docx`, `Pillow`, `matplotlib`, and `lxml`
- `pandoc` and `xelatex` (TeX Live)
- Poppler utilities (`pdfinfo`, `pdftotext`, `pdftoppm`)

## Automated Checks

`export.py` verifies both outputs before saving: DOCX archive integrity, all 18 ordered chapters and Appendix A sections, all 234 worked examples, exact code-block line/indentation preservation, embedded image counts and descriptions, table counts, ordered-list restarts, live TOC field, unresolved bookmark detection, PDF page count, populated TOC page numbers, and zero PDF text-bounds violations.
