# Combined Microsoft Word and PDF export

Run from the English repository root:

```sh
python book/exports/export.py
python book/exports/export.py --check
python book/exports/inspect_export.py
```

The exporter reads the 18 canonical Markdown files in `book/chapters-en` and Appendix A directly from `book/projects`: the project overview, P01–P04 briefs, and evidence template. The [complete Markdown contents](../CONTENTS.md) links to these sources. It produces only `mobile-computational-photography.docx`, its LibreOffice-rendered `mobile-computational-photography.pdf`, and `manifest.json`. It creates no chapter-level DOCX files. `reference.docx` supplies editable shared styles, letter page dimensions, fonts, margins, headers and page numbering; it is created automatically if absent and retained on subsequent runs. Customize this template and rerun to change book formatting. Use `--template PATH`, `--output DIRECTORY`, `--libreoffice PATH`, or `--uno-python PATH` for another environment. The script works from any current directory.

The DOCX includes a title page, a live two-level contents table with updated page numbers/hyperlinks, 18 ordered chapters, chapter page breaks, headings, styled tables with repeated headers, code with exact indentation, rendered Mermaid diagrams and embedded figures/equations with descriptions. Included chapter links use bookmarks; external references remain hyperlinks; references to separately distributed code/answers/data are labeled accordingly. Complete instructor programs are excluded. Equations retain the manuscript's rendered image representation; they are not editable Office Math objects.

LibreOffice runs with a fresh temporary profile over local UNO IPC, updates the contents/fields and produces both the final DOCX and PDF. It requires local IPC permission; the restricted agent sandbox required an approved execution outside that sandbox. Normal local execution needs no network, Microsoft Word installation or existing merged DOCX. The PDF is rendered from the same Writer document saved as the combined DOCX. Different Word/LibreOffice versions or font installations can change pagination; a Microsoft Word application inspection was not performed.

Dependencies: Python 3.12, python-docx, Markdown, BeautifulSoup4, Pillow, Matplotlib, CairoSVG (for uncached SVGs), LibreOffice Writer with Python UNO bindings, Poppler `pdfinfo`/`pdftotext`, and Fontconfig `fc-match`. Install these in a coherent environment. Matching, checksum-verified SVG raster assets from the existing manuscript build are reused when available; changed/new SVGs are rendered afresh. This host has a mixed system/user CFFI installation, so uncached SVG conversion may require the coherent package selection documented in `book/publication/manuscript/README.md`. The manifest records actual package/converter versions and font paths.

The script checks all 18 chapter identities/order, all 234 worked examples, embedded image counts/descriptions, tables, exact code text/indentation, native contents fields/rendered page numbers, student/instructor separation, PDF structure and text bounds. It saves final artifacts only after these checks succeed. `--check` also verifies current source/template/script and output hashes. Office conversion is not claimed to produce byte-identical ZIP/PDF files across runs.

The current local export manifest records a 339-page PDF including Appendix A, 530 embedded images/equations, 75 tables, 115 preserved code lines and 32 independently restarted ordered lists. `inspection/report.json` and the contact/detail images record sampled render inspection. Independent editorial review, Microsoft Word application inspection, physical proof and publication acceptance remain separate.
