#!/usr/bin/env python3
"""Hand-laid-out flow diagrams whose feedback loops the automatic Mermaid layout cannot route cleanly.

Each figure is drawn with explicit box positions and orthogonal (right-angle) arrows so that no
arrow crosses a box and every loop stays inside the canvas. Run from anywhere:

    python3 english/export/draw_custom_diagrams.py

Outputs (referenced from the chapter Markdown):
    figures-en/ch01/ch01_joint_capture_computation.png   (Figure 1-2)
    figures-en/ch01/ch01_controlled_single_change.png    (Figure 1-4)
    figures-en/ch04/ch04_af_teaching_state_machine.png   (Figure 4-3)
"""
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib-cache")
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from matplotlib.path import Path as MPath

ROOT = Path(__file__).resolve().parents[1] / "figures-en"
INK, FILL = "#1B4965", "#F4F7FA"
WARN_INK, WARN_FILL = "#A86A1F", "#FFF9EE"
GOOD_INK, GOOD_FILL = "#2E7D4F", "#EEF8F1"
BAD_INK, BAD_FILL = "#B23A3A", "#FDF0F0"
DASH = "#5C6F82"
TEXT = "#102A43"


class Canvas:
    def __init__(self, w, h, font=10.5):
        self.fig, self.ax = plt.subplots(figsize=(w, h), dpi=220)
        self.ax.set_xlim(0, w)
        self.ax.set_ylim(0, h)
        self.ax.set_aspect("equal")
        self.ax.axis("off")
        self.font = font
        self.boxes = {}

    def box(self, key, cx, cy, w, h, text, kind="main", bold=False):
        ink, fill, ls = {
            "main": (INK, FILL, "-"),
            "warn": (WARN_INK, WARN_FILL, "--"),
            "good": (GOOD_INK, GOOD_FILL, "-"),
            "bad": (BAD_INK, BAD_FILL, "-"),
        }[kind]
        self.ax.add_patch(FancyBboxPatch((cx - w / 2, cy - h / 2), w, h,
                                         boxstyle="round,pad=0.02,rounding_size=0.08",
                                         fc=fill, ec=ink, lw=1.4, ls=ls, zorder=3))
        self.ax.text(cx, cy, text, ha="center", va="center", fontsize=self.font, color=TEXT,
                     linespacing=1.25, zorder=4, fontweight="bold" if bold else "normal")
        self.boxes[key] = (cx, cy, w, h)

    def side(self, key, where, frac=0.5):
        """Point on a box edge. where in {'l','r','t','b'}; frac positions along that edge (0..1)."""
        cx, cy, w, h = self.boxes[key]
        if where == "l":
            return (cx - w / 2, cy - h / 2 + frac * h)
        if where == "r":
            return (cx + w / 2, cy - h / 2 + frac * h)
        if where == "t":
            return (cx - w / 2 + frac * w, cy + h / 2)
        return (cx - w / 2 + frac * w, cy - h / 2)

    def path(self, pts, dashed=False, label=None, label_at=None, label_ha="center", color=None):
        """Polyline through pts with an arrow head on the last segment."""
        color = color or (DASH if dashed else INK)
        ls = (0, (4, 3)) if dashed else "-"
        if len(pts) > 2:
            xs, ys = zip(*pts[:-1])
            self.ax.plot(xs, ys, color=color, lw=1.35, ls=ls, zorder=2, solid_capstyle="round")
        self.ax.add_patch(FancyArrowPatch(pts[-2], pts[-1], arrowstyle="-|>,head_length=6,head_width=3.4",
                                          color=color, lw=1.35, ls=ls, zorder=2, shrinkA=0, shrinkB=1))
        if label:
            x, y = label_at
            self.ax.text(x, y, label, ha=label_ha, va="center", fontsize=self.font - 1.5, color="#243B53",
                         zorder=5, linespacing=1.2,
                         bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="#D9E2EC", lw=0.6))

    def save(self, rel):
        dest = ROOT / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        self.fig.savefig(dest, dpi=220, bbox_inches="tight", pad_inches=0.12, facecolor="white")
        plt.close(self.fig)
        print("wrote", dest)


def figure_1_2():
    """Joint design of capture and computation, with evaluation feeding back to both designs."""
    c = Canvas(14.2, 5.0, font=10.5)
    y = 2.55
    c.box("task", 1.4, 4.25, 2.45, 0.8, "Task and\nconstraints", bold=True)
    c.box("cap", 1.4, y, 2.45, 1.25, "Capture design\nexposure, frame count,\nviewpoint, timing")
    c.box("data", 4.05, y, 2.0, 0.9, "Captured data\nand metadata")
    c.box("model", 6.85, y, 2.1, 0.9, "Model and\nprocessing method")
    c.box("prior", 7.75, 4.25, 2.1, 0.8, "Parameters or\nlearned prior")
    c.box("out", 9.75, y, 2.2, 0.9, "Target image or\nphotographic function")
    c.box("eval", 12.75, y, 2.25, 1.1, "Evaluation:\nbenefits, failures,\nand costs")

    c.path([c.side("task", "b"), c.side("cap", "t")])
    c.path([c.side("cap", "r"), c.side("data", "l")])
    c.path([c.side("data", "r"), c.side("model", "l")])
    px, py = c.side("prior", "b", 0.5)
    c.path([(px, py), (px, c.side("model", "t")[1])])
    # Task also constrains the method: route above, enter the model box from its top-left
    tx, ty = c.side("task", "r")
    mx, my = c.side("model", "t", 0.15)
    c.path([(tx, ty), (mx, ty), (mx, my)])
    c.path([c.side("model", "r"), c.side("out", "l")])
    c.path([c.side("out", "r"), c.side("eval", "l")])

    # Feedback loops (dashed) below the main row
    ex, ey = c.side("eval", "b", 0.35)
    ex2, _ = c.side("eval", "b", 0.65)
    mbx, mby = c.side("model", "b")
    cbx, cby = c.side("cap", "b")
    c.path([(ex, ey), (ex, 1.25), (mbx, 1.25), (mbx, mby)], dashed=True,
           label="revise the method", label_at=(9.75, 1.25))
    c.path([(ex2, ey), (ex2, 0.45), (cbx, 0.45), (cbx, cby)], dashed=True,
           label="revise the capture", label_at=(4.05, 0.45))
    c.save("ch01/ch01_joint_capture_computation.png")


def figure_1_4():
    """Controlled single-change design and how an extra change creates confounding."""
    c = Canvas(14.0, 5.6, font=10.5)
    c.box("x", 1.5, 3.75, 2.85, 1.0, "Same input,\nsame evaluation regions", bold=True)
    c.box("a", 5.05, 4.65, 2.9, 0.8, "Baseline: setting A")
    c.box("b", 5.05, 2.85, 2.9, 0.9, "Change: vary only\nthe target factor")
    c.box("d", 8.75, 3.75, 2.6, 1.05, "Standardize crop,\ndisplay, and evaluation")
    c.box("e", 12.35, 3.75, 2.7, 1.05, "Report benefits,\ndegradations, and\nlimitations by region", kind="good")
    c.box("u", 5.05, 0.75, 2.9, 0.95, "If input, exposure, or\nscaling also changes", kind="warn")
    c.box("cf", 12.35, 0.75, 2.7, 1.15, "Confounded result:\ndifferences cannot all be\nattributed to the target", kind="bad")

    x0, y0 = c.side("x", "r")
    c.path([(x0, y0), (3.2, y0), (3.2, 4.65), c.side("a", "l")])
    c.path([(3.2, y0), (3.2, 2.85), c.side("b", "l")])
    ax_, ay = c.side("a", "r")
    bx_, by = c.side("b", "r")
    c.path([(ax_, ay), (7.1, ay), (7.1, 3.95), (c.side("d", "l")[0], 3.95)])
    c.path([(bx_, by), (7.1, by), (7.1, 3.55), (c.side("d", "l")[0], 3.55)])
    c.path([c.side("d", "r"), c.side("e", "l")])
    # Uncontrolled extra change enters the "change" arm and leads to a confounded result
    c.path([c.side("u", "t"), c.side("b", "b")], dashed=True, color=WARN_INK,
           label="mixed into\nthe change", label_at=(6.05, 1.8), label_ha="left")
    c.path([c.side("u", "r"), c.side("cf", "l")], dashed=True, color=BAD_INK,
           label="then the report is no longer a fair comparison", label_at=(8.75, 0.75))
    c.save("ch01/ch01_controlled_single_change.png")


def figure_4_3():
    """Minimal teaching AF state machine with search loop, budget exit, lock, and restart."""
    c = Canvas(11.0, 13.2, font=11)
    cx = 5.2
    rows = {"idle": 12.4, "search": 10.9, "wait": 9.4, "obs": 7.9, "upd": 6.4, "conf": 4.9}
    c.box("idle", cx, rows["idle"], 3.4, 0.75, "Idle", bold=True)
    c.box("search", cx, rows["search"], 4.2, 0.9, "Search: select an\nunmeasured position")
    c.box("wait", cx, rows["wait"], 4.2, 0.9, "Issue command and\nwait for stabilization")
    c.box("obs", cx, rows["obs"], 4.2, 0.9, "Valid observation\nand frame pairing")
    c.box("upd", cx, rows["upd"], 4.2, 0.9, "Update cache\nand candidate")
    c.box("conf", cx, rows["conf"], 4.2, 0.9, "Return candidate and\nconfirm independently")
    c.box("lock", 2.6, 2.9, 3.3, 0.85, "Teaching lock", kind="good", bold=True)
    c.box("fail", 8.1, 2.9, 3.3, 0.85, "Hold or report failure", kind="bad", bold=True)
    c.box("restart", 2.6, 0.9, 3.3, 0.9, "Restart and clear\nexpired cache")

    for a, b in [("idle", "search"), ("search", "wait"), ("wait", "obs"), ("obs", "upd")]:
        c.path([c.side(a, "b"), c.side(b, "t")])
    c.path([c.side("upd", "b"), c.side("conf", "t")], label="search complete",
           label_at=(cx + 0.15, (rows["upd"] + rows["conf"]) / 2), label_ha="left")

    # Search loop: Update -> Search on the left (inner lane)
    ux, uy = c.side("upd", "l")
    sx, sy = c.side("search", "l", 0.3)
    c.path([(ux, uy), (2.35, uy), (2.35, sy), (sx, sy)],
           label="search still needed\nand budget sufficient", label_at=(2.35, 8.65))
    # Budget exhausted: Search -> Fail on the right
    rx, ry = c.side("search", "r")
    fx, fy = c.side("fail", "t", 0.75)
    c.path([(rx, ry), (fx, ry), (fx, fy)], label="budget\nexhausted", label_at=(fx, 7.9))
    # Confirmation outcomes
    kx, ky = c.side("conf", "b", 0.3)
    lx, ly = c.side("lock", "t", 0.5)
    c.path([(kx, ky), (kx, 3.9), (lx, 3.9), (lx, ly)], label="evidence meets\nthe protocol",
           label_at=(lx - 0.15, 3.9), label_ha="right")
    kx2, ky2 = c.side("conf", "b", 0.7)
    f2x, f2y = c.side("fail", "t", 0.3)
    c.path([(kx2, ky2), (kx2, 3.9), (f2x, 3.9), (f2x, f2y)], label="insufficient\nevidence",
           label_at=(f2x + 0.15, 3.9), label_ha="left")
    # Lock -> Restart -> Search (outer left lane)
    c.path([c.side("lock", "b"), c.side("restart", "t")], label="subject changes or\npersistent invalidity",
           label_at=(2.8, 1.9), label_ha="left")
    rlx, rly = c.side("restart", "l")
    s2x, s2y = c.side("search", "l", 0.7)
    c.path([(rlx, rly), (0.45, rly), (0.45, s2y), (s2x, s2y)], label="restart", label_at=(0.45, 6.4))
    c.save("ch04/ch04_af_teaching_state_machine.png")


if __name__ == "__main__":
    figure_1_2()
    figure_1_4()
    figure_4_3()
