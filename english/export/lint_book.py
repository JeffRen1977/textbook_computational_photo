#!/usr/bin/env python3
"""Lint the English chapters against the book's figure/table/equation/link conventions.

Run from the repository root (or anywhere):

    python3 english/export/lint_book.py            # all chapters
    python3 english/export/lint_book.py --chapter 18

Conventions enforced (see english/BOOK_IMPROVEMENT_PLAN.md, "Style Rules"):
  T1  Every Markdown table has a caption line `*Table N-k: ...*` directly ABOVE it.
  T2  Table numbers are sequential within the chapter and use the chapter number.
  F1  Every image / Mermaid diagram has a caption `*Figure N-k: ...*` directly BELOW it.
  F2  Figure numbers are sequential within the chapter and use the chapter number.
  R1  Every table and figure is referenced in the prose ("Table N-k", "Figure N-k").
  E1  Numbered display equations use \\tag{N-k}, sequential within the chapter.
  E2  Every numbered equation is referenced in the prose ("Equation (N-k)").
  E3  No hidden `equation-source` comments or equation images (use visible $$...$$).
  L1  Every relative link and image target exists on disk.
  L2  The chapter has a "**Chapter resources**" block with code and data links.
With --readability it also prints sentence-length statistics (informational, never fails).
Exit status is 1 if any check fails.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from urllib.parse import unquote

ENG = Path(__file__).resolve().parents[1]
TCAP = re.compile(r"^\*Table (\d+)-(\d+): .+\*$")
FCAP = re.compile(r"^\*Figure (\d+)-(\d+): .+\*$")
ANYCAP = re.compile(r"^\*{1,2}(Table|Figure) ")


def tables(lines):
    out, i, fence = [], 0, False
    while i < len(lines):
        if lines[i].startswith("```"):
            fence = not fence
        if (not fence and lines[i].lstrip().startswith("|") and i + 1 < len(lines)
                and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1])):
            s = i
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                i += 1
            out.append(s)
            continue
        i += 1
    return out


def figures(lines):
    """Return (start_line, caption_search_line) for every image or Mermaid block."""
    out, fence, i = [], False, 0
    while i < len(lines):
        l = lines[i]
        if l.startswith("```mermaid"):
            j = i + 1
            while not lines[j].startswith("```"):
                j += 1
            out.append((i, j + 1))
            i = j + 1
            continue
        if l.startswith("```"):
            fence = not fence
        elif not fence and re.match(r"^\s*(!\[|<img)", l):
            out.append((i, i + 1))
        i += 1
    return out


def nonblank(lines, i, step):
    while 0 <= i < len(lines) and not lines[i].strip():
        i += step
    return i


def lint(path: Path) -> list[str]:
    ch = int(re.search(r"Chapter (\d+)", path.name).group(1))
    text = path.read_text()
    L = text.split("\n")
    errs: list[str] = []
    prose = [l for l in L if not ANYCAP.match(l) and not l.lstrip().startswith(("![", "<img"))]
    prose_text = "\n".join(prose)

    # Tables
    nums = []
    for s in tables(L):
        a = nonblank(L, s - 1, -1)
        m = TCAP.match(L[a]) if a >= 0 else None
        if not m:
            errs.append(f"T1 line {s+1}: table has no '*Table {ch}-k: ...*' caption directly above")
        else:
            nums.append((int(m.group(1)), int(m.group(2)), s))
    for k, (c, n, s) in enumerate(nums, 1):
        if (c, n) != (ch, k):
            errs.append(f"T2 line {s+1}: Table {c}-{n} should be Table {ch}-{k}")

    # Figures
    nums = []
    for start, after in figures(L):
        b = nonblank(L, after, 1)
        m = FCAP.match(L[b]) if b < len(L) else None
        if not m:
            errs.append(f"F1 line {start+1}: figure/diagram has no '*Figure {ch}-k: ...*' caption directly below")
        else:
            nums.append((int(m.group(1)), int(m.group(2)), start))
    for k, (c, n, s) in enumerate(nums, 1):
        if (c, n) != (ch, k):
            errs.append(f"F2 line {s+1}: Figure {c}-{n} should be Figure {ch}-{k}")

    # References to tables/figures
    for l in L:
        m = re.match(r"^\*(Table|Figure) (\d+-\d+): ", l)
        if m:
            kind, num = m.groups()
            pat = rf"\b{kind}s?\s+(?:[\d\-a-z]+\s*(?:,|/|and|&|–)\s*)*{re.escape(num)}(?!\d)"
            if not re.search(pat, prose_text):
                errs.append(f"R1: {kind} {num} is never referenced in the prose")

    # Equations
    if "equation-source" in text or "figures/equations/" in text:
        errs.append("E3: hidden equation-source comment or equation image found; use visible $$...$$ math")
    tags = re.findall(r"\\tag\{([^}]*)\}", text)
    for k, t in enumerate(tags, 1):
        if t != f"{ch}-{k}":
            errs.append(f"E1: equation tag ({t}) should be ({ch}-{k})")
    body = re.sub(r"\$\$.*?\$\$", "", text, flags=re.S)
    for t in tags:
        if not re.search(rf"(Equations?|Eq\.)\s*\(?{re.escape(t)}\)?|\({re.escape(t)}\)", body):
            errs.append(f"E2: Equation ({t}) is never referenced in the prose")

    # Links
    for ref in re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'src="([^"]+)"', text):
        if ref.startswith(("http://", "https://", "mailto:", "#")):
            continue
        target = (path.parent / unquote(ref.split("#")[0])).resolve()
        if not target.exists():
            errs.append(f"L1: broken link target {ref}")
    if "**Chapter resources**" not in text:
        errs.append("L2: missing '**Chapter resources**' block (companion code + captured data links)")
    return errs


def readability(path: Path) -> tuple[int, float, float, int]:
    """Sentence count, mean words per sentence, % over 40 words, count over 60 words (prose only)."""
    text = re.sub(r"```.*?```", "", path.read_text(), flags=re.S)
    text = re.sub(r"\$\$.*?\$\$", "", text, flags=re.S)
    lengths = []
    for line in text.split("\n"):
        if not line.strip() or line.startswith(("|", "#", "![", "*Figure", "*Table", "<")):
            continue
        line = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", line)
        for s in re.split(r"(?<=[.!?])\s+(?=[A-Z*(\[])", line):
            n = len(s.split())
            if n >= 3:
                lengths.append(n)
    if not lengths:
        return 0, 0.0, 0.0, 0
    return (len(lengths), sum(lengths) / len(lengths),
            100 * sum(n > 40 for n in lengths) / len(lengths), sum(n > 60 for n in lengths))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--chapter", type=int)
    ap.add_argument("--readability", action="store_true",
                    help="Also report sentence-length statistics (target: under 5%% of sentences over 40 words)")
    args = ap.parse_args()
    files = sorted((ENG / "chapters").glob("Chapter *.md"))
    if args.chapter:
        files = [f for f in files if f.name.startswith(f"Chapter {args.chapter:02d}")]
    total = 0
    for f in files:
        errs = lint(f)
        total += len(errs)
        status = "OK" if not errs else f"{len(errs)} issue(s)"
        print(f"{f.name[:11]}: {status}")
        for e in errs:
            print(f"    {e}")
        if args.readability:
            n, mean, over40, over60 = readability(f)
            flag = "  <- above 5% target" if over40 >= 5 else ""
            print(f"    readability: {n} sentences, mean {mean:.1f} words, "
                  f"{over40:.1f}% over 40, {over60} over 60{flag}")
    print(f"\n{len(files)} chapter(s) checked, {total} issue(s).")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
