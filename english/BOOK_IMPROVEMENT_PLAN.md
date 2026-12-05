# Book Improvement Plan — *Computational Photography on Android Systems* (English Edition)

*Last updated: 2026-12-04 (third pass). Scope: Chapters 1–18 in `english/chapters/` and Appendix A briefs in `english/projects/`.*

This plan has three goals:

1. **Consistency.** Every chapter follows the same conventions for tables, figures, equations, code links, and data links. The style rules in Section 1 apply everywhere, and `export/lint_book.py` enforces them.
2. **Reproducibility.** Students can find the code and captured data for every chapter from the chapter itself.
3. **Readability.** A student who has finished Chapter *N*−1 can read Chapter *N* without hitting unexplained jargon, dead links, or editorial leftovers.

---

## 1. Style Rules (apply to every chapter)

| Element | Rule | Example |
|---|---|---|
| **Table caption** | Italic line `*Table N-k: Description.*` placed **directly above** the table, separated by one blank line. Number tables 1, 2, 3 … in order of appearance within the chapter. | `*Table 18-1: Operating envelopes of …*` |
| **Table reference** | Mention every table in the prose **before** it appears ("Table 5-1 lists …"). A lead-in sentence that ends with a colon may name the table inline ("… yields (Table 13-1):"). | "Table 2-3 compares binning and remosaic." |
| **Figure caption** | Italic line `*Figure N-k: Description.*` placed **directly below** the image or Mermaid diagram, numbered in order of appearance. Write at least one full sentence that tells the student *what to look at*. | `*Figure 8-1: Global background alignment versus local subject motion. …*` |
| **Figure reference** | Mention every figure in the prose before or next to it. Image alt text is not a reference. | "Figure 4-1 shows the AF closed loop used in this chapter." |
| **Tables vs. figures** | A Markdown table is always a *Table*, even if it illustrates a concept. Do not caption a table as a figure. | Old "Figure 4-2" (a table) → Table 4-1 |
| **Display equation** | Visible LaTeX in a `$$ … $$` block on its own lines, numbered with `\tag{N-k}` in order. No hidden `<!-- equation-source -->` comments and no equation images. | `$$` / `\Delta_i = … \tag{18-1}` / `$$` |
| **Equation reference** | Introduce every numbered equation by number in its lead-in sentence: "… is given by Equation (5-3):". | |
| **Inline math** | `` $`…`$ `` (GitHub syntax; the exporter converts it). Use ASCII `'` and `-` inside math, not `′` or `−`. | `` $`C'`$ `` |
| **Chapter cross-reference** | "Chapter 7" or "Chapters 2–3" in prose. Do not write "CH07" (except inside dataset IDs such as `CH07-L07-V1`). | |
| **Chapter resources block** | Right before Section *N*.1, a `**Chapter resources**` list with three items: (1) companion code folder (relative link plus GitHub link) with its core modules, lab runner, and capture/analysis scripts; (2) captured data in the repository (`english/data/captures/chNN_<device>/`) plus the chapter report; (3) the chapter's Google Drive dataset folder plus the textbook data archive root. | See any chapter |
| **Links** | Relative links must resolve inside the repository. Do not link to non-repository material (instructor notes, editorial cards, planning files). | |
| **Drive archive root** | Use `https://drive.google.com/drive/folders/1CbyfWABftmKnuwg_DgoEf7HD7EhR10Cx`, without a `/u/0/` account index or a `?usp=` suffix. | |
| **End matter order** | *Chapter Summary and Comprehension Check → Homework (with classroom exercises) → Lab → Project → Key Terms → References and Further Reading*. | Chapter 9 |
| **Real-device sections** | Start with an "**In plain terms.**" paragraph (3–5 sentences, little code formatting) that says what was captured and which results matter. | Section 9.6.6 |
| **Alt text** | The first sentence of the figure caption, without the figure number. | |
| **Sentence length** | Under 5% of prose sentences over 40 words in each chapter (`lint_book.py --readability`). | |
| **Student-facing voice** | No drafting notes ("estimates await student trials"), translation artifacts ("the English source text …"), or revision history ("the original L13 …"). Say "Answer keys are provided to instructors separately." | |

**Check before every export:**

```sh
python3 english/export/lint_book.py          # must report 0 issues (export.py also runs it)
python3 english/export/lint_book.py --readability   # sentence-length report
python3 english/export/export.py             # then rebuild DOCX/PDF
```

---

## 2. Completed in the First Pass

| Area | Problem found | Fix applied |
|---|---|---|
| **Equations** | All 95 display equations and 80 inline equations (Chapter 3) pointed to images in `../figures/equations/`, a folder that does not exist, so every equation was broken in Markdown viewers. | Converted them to visible `$$…$$` / `` $`…`$ `` math, which renders on GitHub and VS Code. DOCX/PDF export is unchanged (verified: same OMML equation counts for every chapter). |
| **Equation references** | 48 of 95 numbered equations were never cited by number. | Added "Equation (N-k)" to every lead-in sentence. All 95 are now referenced. |
| **Table captions** | 77 tables: 22 had captions *below*, 13 above, and 42 had **none**. Separators varied (`:`, `.`, space). Chapter 1 had two "Table 1-2" captions, and its numbers were out of order. | Every table now has `*Table N-k: …*` above it, numbered sequentially. I wrote 42 new captions, including Chapter 18's Tables 18-1 and 18-2. |
| **Mislabeled tables** | Six tables were captioned or headed as *figures* (Ch 4 "Figures 4-2, 4-4", Ch 5 "Figure 5-2", Ch 6 "Figure 6-2", Ch 8 "Figures 8-1, 8-2"). Chapter 10's caption was embedded in a header cell ("Table 10-1 / field"). | Converted them to properly captioned tables and fixed the header cells. |
| **Figure numbering** | Gaps and out-of-order numbers (Ch 4, 5, 6, 17), four uncaptioned diagrams or images (Ch 8 ×2, Ch 10, Ch 14 "Figure L14-RAW"), and Chapter 8's prose pointing at the wrong figures. | Renumbered every figure sequentially and wrote the missing captions. All cross-references were updated book-wide, including companion-code comments and the `CH05_REPORT.md` reference. |
| **Unreferenced tables/figures** | 118 tables and figures were never mentioned in the prose. | Added a short, hand-written introducing sentence for each. Now 0 are unreferenced. |
| **Stale number inside an image** | The Chapter 5 closed-loop AE plot title said "(Table 5-2)", but that table is now Table 5-3. | Re-rendered that title line in the PNG with the same font (the RAW frames needed to regenerate the plot are only in the Drive archive). Also updated `analyze_ch05.py` so future regenerations are correct. |
| **Code and data links** | Link styles varied by chapter. Chapters 15 and 18 had no data links, and four chapters lacked an archive-root link. | Added a uniform **Chapter resources** block to all 18 chapters (code, in-repo data, Drive folder, archive root). |
| **Dead links** | 25 links pointed to files that do not exist (`editorial/`, `teacher/`, `units/`, `tools/camlab/`, `student/`, `models/t15/`, `../../planning/`, …). | Removed them or redirected them to the real companion code or chapter reports. Now 0 broken links. |
| **Factual inconsistency** | Chapter 5 said "no device capture was performed for this chapter", but `ch05_p26` exists. | Rewrote the paragraph to point to `capture_ch05.py` and the dataset. |
| **Missing reference list** | Chapter 13 cited SRCNN, perception–distortion, and BasicVSR (and used Keys bicubic) but had no references section. | Added "References and Further Reading". |
| **Editorial leftovers** | "These estimates await student trials" in 12 chapter openings, "English source EN04", "the teacher's answers are maintained separately…", "historical L04 route". | Removed or rewritten in student-facing language. |
| **Cross-reference style** | "CH07", "Ch. 01", and "Chapter 7" were mixed. | 112 `CHxx` references normalized to "Chapter N" / "Chapters a–b". |
| **Tooling** | Nothing enforced the conventions. | Added `export/lint_book.py` (checks T1–T2, F1–F2, R1, E1–E3, L1–L2). All 18 chapters pass, and all 18 export cleanly to DOCX. |

---

## 2b. Completed in the Second Pass (2026-12-04)

| Area | Change |
|---|---|
| **Drive archive** | The owner shared the archive root and chapter folders as "Anyone with the link: Viewer"; the root and `ch05_p26` folders were confirmed as link-viewable. |
| **Exports rebuilt** | The full DOCX and PDF, plus all 18 per-chapter DOCX files (including the previously missing `chapter-15.docx`), were rebuilt and passed the exporter's own verification (chapter headings, code lines, list numbering, images, PDF page bounds). |
| **Exporter fixes** | PDF: inline code is now typeset as escaped `\texttt` with break points instead of `\lstinline`, which failed on Unicode such as `DN/e⁻` and inside captions; superscripts, Greek letters, `∝`, `×`, `→`, and similar characters are mapped to safe forms. The verifier now accepts ordered lists that continue at a later number. |
| **Dropped code blocks** | Two Lab L12 command blocks indented inside a list were silently missing from the DOCX; they were moved to column 0 and now appear in every format. |
| **Chapter summaries** | Chapters 4–18 now have "Chapter Summary and Comprehension Check" (a one-paragraph summary plus three self-test questions), matching Chapters 1–3. The former one-line "Comprehension check:" in Chapters 4–12 was folded into these questions. Chapter 18's questions include numeric answers built on Worked examples 18-3, 18-6, and 18-13. Real-device claims in the summaries were checked against the chapters' own tables. |
| **Key Terms tables** | Chapters 7–18 now have a captioned, referenced three-column Key Terms table. In Chapters 7–12 it replaces the run-in definition paragraph. |
| **Figure captions** | 25 terse captions in Chapters 13–17 (and Figure 1-5) now say what the figure shows and what to notice, written from the figures' actual labels. |
| **Plain-language lead-ins** | Sections 16.6.5 and 17.6.5 start with an "In plain terms" paragraph that lists the five results that matter before the dense measurement list. |
| **Citations** | Correction to item 7 of the first plan: Chapters 8–12 already cite each `[Rnn-k]` entry in the text. The real gaps were filled: Chapter 13 now marks `[1]`–`[4]`; Chapter 14 gained a reference list (DeepISP, Learning to See in the Dark, Adam) with markers; Chapter 15 gained a reference list of the official documents it relies on (Android camera HAL, Qualcomm AI Engine Direct, CHI/CamX, IM SDK) with markers; and Chapter 18 marks `[R18-1]`–`[R18-4]` in Sections 18.2–18.5. Circular "full citations are listed in this chapter's references" sentences inside reference sections (Chapters 3, 4, 5, 12) were removed. |

---

## 3. Improvement Items and Status

Status key: ✅ Done · ⬜ Open. Each item keeps its original number.

| # | Priority | Item | Status | What was done / what remains |
|---|---|---|---|---|
| 1 | P0 | Make the Google Drive data archive viewable | ✅ Done | Root and chapter folders are "Anyone with the link: Viewer" (verified 2026-12-04). |
| 2 | P0 | Rebuild the DOCX/PDF exports | ✅ Done | Full-book DOCX/PDF and all 18 per-chapter DOCX files rebuilt and verified (including the previously missing `chapter-15.docx`). Rebuilt again after the third pass. |
| 3 | P1 | Key Terms tables for Chapters 7–18 | ✅ Done | Three-column, captioned, referenced tables in every chapter. |
| 4 | P1 | End-of-chapter summaries for Chapters 4–18 | ✅ Done | "Chapter Summary and Comprehension Check" (summary paragraph + self-test questions) in every chapter. |
| 5 | P1 | Expand terse figure captions | ✅ Done | 25 captions in Chapters 13–17 plus Figure 1-5 now state what the figure shows and what to notice. |
| 6 | P1 | Make real-device sections easier to read | ✅ Done | Every real-device section (Chapters 1–14, 16, 17) opens with an "In plain terms" paragraph that lists the results that matter. Secondary numbers were **not** moved into the chapter reports, because tables and figures cite them; the lead-ins give students a readable entry point. Revisit only if reviewers still find these sections too dense. |
| 7 | P1 | Inline citations | ✅ Done | Chapters 8–12 already cited every entry; Chapters 13, 14, 15, and 18 now cite theirs, and Chapters 14–15 gained reference lists. |
| 8 | P1 | Remove revision-history language | ✅ Done | "Original L13/L14", "the new L14-RAW route", and "the original L09 specification" now describe two current routes (the core route and the advanced/L14-RAW route) in Chapters 9, 13, and 14. |
| 9 | P1 | Split long sentences | ✅ Done | Every chapter now has under 5% of sentences over 40 words. Chapter 18 went from 22.2% to 4.0% (average length 29.6 → 23.3 words), and Chapter 2 from 8.8% to 4.8%; Chapters 4, 7, 9, and 16 were brought under 5%. About 37 sentences book-wide still exceed 60 words, mostly device-measurement lists inside real-device sections. Check with `python3 english/export/lint_book.py --readability`. |
| 10 | P1 | Chapter 18 learning aids | ✅ Done | Summary, Key Terms, and four concept checks with numeric answers (Worked examples 18-3, 18-6, 18-10, 18-13). |
| 11 | P2 | Devices and datasets table in Chapter 1 | ✅ Done | New Section 1.6.3 and Table 1-5 map every chapter to its device (Qualcomm `p26` or Pixel 11 Pro XL `Pixel`) and dataset. Section 1.6.2 no longer says that T1 means Snapdragon devices only. |
| 12 | P2 | Standardize end-matter headings | ✅ Done | The standard order is the one most chapters already used (see Section 1). Chapters 14 and 15 were reordered to match, and Chapter 14's out-of-order subsections (14.6.5 before 14.6.4) were renumbered. Chapter 18 has no lab: *18.7 Synthesis and reading → Summary → Key Terms*. |
| 13 | P2 | "Chapter N" in prose | ✅ Done | "Ch 08"-style references in Chapter 16 were fixed, and 63 zero-padded references ("Chapter 05") were normalized to "Chapter 5" across the book. |
| 14 | P2 | Descriptive alt text | ✅ Done | All 69 chapter images now use the first sentence of their caption as alt text, without the figure number. |
| 15 | P2 | Apply these rules to the Chinese edition (`../chinese/`) | ⬜ Open | Not started. This is a separate pass over 18 Chinese chapter files and needs a decision on whether the Chinese edition should mirror the English numbering, summaries, and Key Terms exactly. |
| 16 | P2 | Run the linter automatically | ✅ Done | `export.py` runs `lint_book.py` first and stops on any issue (`--skip-lint` overrides). `lint_book.py --readability` reports sentence-length statistics. |

### Fourth pass: review feedback (2026-12-04)

| Feedback | Status | What was done |
|---|---|---|
| Book title | ✅ Done | *Computational Photography on Android Systems* on the title page, running headers, and DOCX properties (`export/export.py`). Output file names are unchanged. |
| Devices named as Android phones, not "Qualcomm" | ✅ Done | Device descriptions now say "`p26` Android reference phone" and "Google Pixel 11 Pro XL". Chapters 15–17 were retitled (*Mobile Imaging System Architecture and Resource Budgets*, *Android Camera Applications in Practice*, *Edge AI Deployment and Performance Analysis on Android*) and their files renamed. Vendor names remain only where they name a real tool or chip (QNN / Qualcomm AI Engine Direct, Hexagon, Adreno, CamX/CHI, Snapdragon 8 Gen 3 retail phone) and in citations of vendor documents. |
| Remove `kodiak` / `vienna` codenames | ✅ Done | Removed from all chapters and figure labels. Pixel datasets are now named `chNN_google` everywhere: Google Drive folders (renamed by the author), repository folders `data/captures/chNN_google/`, file names, and companion code paths (Labs L07, L08, L09, and L11 re-verified). Raw device metadata (`device_info.json`, build fingerprints) is left as recorded. Files *inside* the Drive folders still carry old names (e.g. `ch12_kodiak_dataset.tar.gz`), so the book refers to "the `.tar.gz` archive in the `chNN_google` folder". |
| Equations 4-2, 5-1, 5-4, 6-5, 7-2, 8-2, 11-3 in Word | ✅ Done | `export.py` now removes zero-width-space runs that Pandoc emits for `\!` and sums, and moves the full summand into each Σ (`clean_pandoc_omml`). |
| Equation 7-6 | ✅ Done | Was correct but printed as "HW 3 9"; now `R = H × W × 3 × 9 × (s + 1[α≠0])`, with every term explained and a numeric check (41,472). |
| Figures 1-2, 1-4, 4-3 | ✅ Done | Redrawn with explicit layout and right-angle arrows (`export/draw_custom_diagrams.py`); no arrows cross boxes and loops stay inside the canvas. The automatic Mermaid renderer was also fixed to draw straight arrows between neighboring columns (improves Figures 1-1, 4-2, 6-1, 8-2, 9-4). |
| Figure 11-4 text overlap | ✅ Done | Annotation moved below the diagram (`generate_figures.py`). |
| Reference style in Chapters 8–14, 18 | ✅ Done | All chapters now use `[N]` markers and `[N] SURNAME I. *Title*. Venue, year.` entries, matching Chapters 1–7. |

### Possible next steps

- Item 15 (Chinese edition), if the two editions should stay in sync.
- Split the remaining ~37 sentences over 60 words, mostly in measurement lists.
- A book-wide glossary that merges the 18 Key Terms tables into an appendix.
- A student pilot: ask a few students to read one chapter and mark every sentence they had to reread. That is a better readability signal than sentence length alone.

---

## 4. Per-Chapter Notes

| Ch | Changes made | Next change |
|---|---|---|
| 1 | Tables 1-1…1-7 sequential and referenced; resources block | — (all planned items done; see Section 3) |
| 2 | 12 tables captioned above; H07 data table captioned | — (all planned items done; see Section 3) |
| 3 | 80 inline equations restored to visible math | — (all planned items done; see Section 3) |
| 4 | Two mislabeled "figures" are now Tables 4-1 and 4-3; dead CamLab link replaced with `capture_ch04.py`; summary added | — (all planned items done; see Section 3) |
| 5 | Timeline table is now Table 5-2; device-capture contradiction fixed; summary added | — (all planned items done; see Section 3) |
| 6 | Input-label table is now Table 6-2; Figures 6-2/6-3 renumbered; summary added | — (all planned items done; see Section 3) |
| 7 | Lab input and procedure tables captioned; summary, key terms added | — (all planned items done; see Section 3) |
| 8 | Tables 8-1/8-2 and Figures 8-1/8-2 created; all prose references corrected; summary, key terms added | — (all planned items done; see Section 3) |
| 9 | Results and homework tables captioned; summary, key terms added | — (all planned items done; see Section 3) |
| 10 | Fusion pipeline diagram is now Figure 10-6; real-device figures are 10-7/10-8; summary, key terms added | — (all planned items done; see Section 3) |
| 11 | Captions and references complete; summary, key terms added | — (all planned items done; see Section 3) |
| 12 | Results, exercise index, and homework tables captioned; summary, key terms added | — (all planned items done; see Section 3) |
| 13 | References section added; Table 13-4 caption rewritten; summary, key terms added | — (all planned items done; see Section 3) |
| 14 | "Figure L14-RAW" is now Figure 14-8; dead student/model-card links replaced; summary, key terms added | — (all planned items done; see Section 3) |
| 15 | Resources block notes that no capture is needed; summary, key terms added | — (all planned items done; see Section 3) |
| 16 | Captions and references complete; summary, key terms added | — (all planned items done; see Section 3) |
| 17 | Figures renumbered 17-1…17-8 in order of appearance; summary, key terms added | — (all planned items done; see Section 3) |
| 18 | Tables 18-1 and 18-2 captioned above and referenced; resources block; summary, key terms added | — (all planned items done; see Section 3) |
