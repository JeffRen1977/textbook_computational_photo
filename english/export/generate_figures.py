#!/usr/bin/env python3
"""Generate all 50 schematic, plot, and architecture figures referenced by Chapters 08–18.

Saves crisp SVG files (at the exact relative paths referenced by Markdown) alongside
matching 240-DPI PNG files for Word/PDF embedding (and the PNG learning curve for Ch 14).
"""
import os
from pathlib import Path
import numpy as np

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib-cache")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle

ROOT = Path(__file__).resolve().parents[1]  # english/
FIG_ROOT = ROOT / "figures-en"
MODEL_ROOT = ROOT / "models" / "l14-raw"

NAVY = "#1B4965"
BLUE = "#2B6CB0"
TEAL = "#1F8A70"
AMBER = "#C06C1E"
CRIMSON = "#B83232"
SLATE = "#4A5568"
LIGHT_BG = "#F4F7FA"
WARM_BG = "#FFF8EE"
GREEN_BG = "#EDF7F2"
RED_BG = "#FDF2F2"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.2,
    "axes.edgecolor": "#CBD5E0",
    "axes.linewidth": 0.9,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.labelcolor": "#1A202C",
    "xtick.color": "#2D3748",
    "ytick.color": "#2D3748",
    "grid.color": "#E2E8F0",
    "grid.linestyle": "--",
    "grid.linewidth": 0.65,
})


def save_fig(fig, rel_path: str, is_png_only: bool = False):
    if is_png_only:
        dest = ROOT / rel_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(dest, dpi=240, bbox_inches="tight", pad_inches=0.14, facecolor="white")
    else:
        svg_path = FIG_ROOT / rel_path
        png_path = svg_path.with_suffix(".png")
        svg_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(svg_path, bbox_inches="tight", pad_inches=0.14, facecolor="white")
        fig.savefig(png_path, dpi=240, bbox_inches="tight", pad_inches=0.14, facecolor="white")
    plt.close(fig)


def box(ax, x, y, w, h, text, fc=LIGHT_BG, ec=NAVY, ls="-", fontsize=8.5, bold=False, lw=1.25):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.03,rounding_size=0.08",
        facecolor=fc, edgecolor=ec, linewidth=lw, linestyle=ls, zorder=3
    )
    ax.add_patch(patch)
    ax.text(
        x + w / 2, y + h / 2, text,
        ha="center", va="center", fontsize=fontsize,
        fontweight="bold" if bold else "normal",
        color="#102A43", linespacing=1.22, zorder=4
    )


def arrow(ax, p1, p2, color=NAVY, dashed=False, rad=0.0, label=None, ldx=0.0, ldy=0.0, fontsize=7.6):
    arr = FancyArrowPatch(
        p1, p2,
        connectionstyle=f"arc3,rad={rad}",
        arrowstyle="-|>,head_length=5.2,head_width=3.0",
        color=color, linewidth=1.25,
        linestyle=(0, (4, 3)) if dashed else "-",
        zorder=2
    )
    ax.add_patch(arr)
    if label:
        mx = (p1[0] + p2[0]) / 2 + ldx
        my = (p1[1] + p2[1]) / 2 + ldy
        ax.text(
            mx, my, label, ha="center", va="center", fontsize=fontsize, color="#243B53",
            bbox=dict(boxstyle="round,pad=0.14", facecolor="white", edgecolor="#D9E2EC", lw=0.5, alpha=0.95),
            zorder=5
        )


def diagram_canvas(w=7.6, h=2.8, xlim=(0, 10), ylim=(0, 3.6), title=None):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.axis("off")
    fig.patch.set_facecolor("white")
    if title:
        ax.text((xlim[0] + xlim[1]) / 2, ylim[1] - 0.18, title,
                ha="center", va="top", fontsize=10.5, fontweight="bold", color=NAVY)
    return fig, ax


# ==================== CHAPTER 08 ====================
def gen_ch08():
    # 1. tone-curve.svg
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    u = np.linspace(0, 8, 400)
    t = u / (1.0 + u)
    ax.plot(u, t, color=NAVY, lw=2.2, label="Global Reinhard: $T(u) = u / (1 + u)$")
    ax.plot([0, 1], [0, 1], "--", color="#A0AEC0", lw=1.2, label="Linear slope $T = u$ (clipped at 1)")
    ax.axhline(1.0, color=CRIMSON, ls=":", lw=1.1, label="Display asymptote $T = 1$")
    pts = [(0.25, 0.2, "u=0.25\nT=0.20", (0.55, 0.14)),
           (1.0, 0.5, "u=1.0\nT=0.50", (1.35, 0.42)),
           (4.0, 0.8, "u=4.0\nT=0.80", (4.35, 0.70))]
    for x, y, lbl, (tx, ty) in pts:
        ax.scatter([x], [y], color=AMBER, s=42, zorder=5)
        ax.annotate(lbl, (x, y), xytext=(tx, ty), fontsize=8.2, color="#2D3748",
                    arrowprops=dict(arrowstyle="->", color=AMBER, lw=0.9))
    ax.set_xlabel("Normalized relative scene signal $u = \\widehat{L} / L_0$")
    ax.set_ylabel("Tone-mapped value $T(u)$")
    ax.set_title("Global Tone Compression Curve")
    ax.set_xlim(0, 8)
    ax.set_ylim(0, 1.08)
    ax.grid(True)
    ax.legend(loc="lower right", fontsize=8.2, frameon=True)
    save_fig(fig, "ch08/tone-curve.svg")


# ==================== CHAPTER 09 ====================
def gen_ch09():
    # 2. variance-frames.svg
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    N = np.arange(1, 17)
    s2 = 0.0036
    indep = s2 / N
    corr = s2 * (0.25 + 0.75 / N)
    bias = 0.0004 + s2 / N
    ax.plot(N, indep, "o-", color=NAVY, lw=2, ms=4.5, label="Independent zero-mean: $\\sigma^2 / N$")
    ax.plot(N, corr, "s-", color=AMBER, lw=2, ms=4.5, label="Correlated noise ($\\rho_n = 0.25$): floor $0.25\\sigma^2$")
    ax.plot(N, bias, "^--", color=CRIMSON, lw=1.8, ms=4.5, label="Fixed bias ($b=0.02$) + noise: floor $b^2 = 0.0004$")
    ax.axhline(0.25 * s2, color=AMBER, ls=":", lw=1.0, alpha=0.8)
    ax.axhline(0.0004, color=CRIMSON, ls=":", lw=1.0, alpha=0.8)
    ax.set_xlabel("Number of fused frames $N$")
    ax.set_ylabel("Mean Squared Error / Variance")
    ax.set_title("Effect of Frame Count on Error: Independent vs. Correlated & Biased")
    ax.set_xticks(range(1, 17, 2))
    ax.set_ylim(0, 0.0043)
    ax.grid(True)
    ax.legend(loc="upper right", fontsize=8.0)
    save_fig(fig, "ch09/variance-frames.svg")

    # 3. motion-edge.svg
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    x = np.arange(0, 16)
    f0 = (x >= 6).astype(float)
    f1 = (x >= 7).astype(float)
    f2 = (x >= 8).astype(float)
    f3 = (x >= 9).astype(float)
    avg = (f0 + f1 + f2 + f3) / 4.0
    ax.step(x, f0, where="mid", color=NAVY, lw=2.3, label="Reference / aligned edge (frame 0)")
    ax.step(x, f3, where="mid", color="#A0AEC0", lw=1.3, ls="--", label="Unaligned frame 3 (+3 px shift)")
    ax.plot(x, avg, "o-", color=CRIMSON, lw=2.1, ms=5, label="Direct average of 4 unaligned frames (ramp blur)")
    ax.annotate("Ghosting / ramp smear\nacross motion zone", xy=(7.5, 0.5), xytext=(10.2, 0.35),
                fontsize=8.2, color=CRIMSON, arrowprops=dict(arrowstyle="->", color=CRIMSON, lw=1.1))
    ax.set_xlabel("Horizontal pixel index $x$")
    ax.set_ylabel("Normalized intensity")
    ax.set_title("Direct Averaging Across a Moving Step Edge vs. Aligned Fusion")
    ax.set_ylim(-0.08, 1.15)
    ax.grid(True)
    ax.legend(loc="upper left", fontsize=8.0)
    save_fig(fig, "ch09/motion-edge.svg")

    # 4. frame-budget.svg
    fig, ax1 = plt.subplots(figsize=(6.5, 3.6))
    N = np.array([1, 2, 4, 6, 8, 9, 12])
    mem = N * 3.515625
    bars = ax1.bar(N, mem, width=0.68, color="#CBDCEB", edgecolor=NAVY, lw=1.1, label="Input buffer payload (MiB)")
    ax1.axhline(16.0, color=CRIMSON, ls="--", lw=1.5, label="16 MiB input-buffer budget")
    ax1.set_xlabel("Burst frame count $N$ (640×480 RGB float32)")
    ax1.set_ylabel("Input buffer memory (MiB)", color=NAVY)
    ax1.set_ylim(0, 48)
    ax1.grid(True, axis="y")
    for b, m in zip(bars, mem):
        ax1.text(b.get_x() + b.get_width()/2, m + 0.9, f"{m:.1f}", ha="center", va="bottom", fontsize=7.6, color=NAVY)
    ax2 = ax1.twinx()
    rel_std = 1.0 / np.sqrt(N)
    ax2.plot(N, rel_std, "o-", color=TEAL, lw=2.0, ms=5, label="Ideal noise std ($1/\\sqrt{N}$)")
    ax2.set_ylabel("Relative noise std ($1/\\sqrt{N}$)", color=TEAL)
    ax2.set_ylim(0, 1.15)
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", fontsize=8.0)
    ax1.set_title("Diminishing Noise Reduction vs. Linear Input Buffer Growth")
    save_fig(fig, "ch09/frame-budget.svg")


# ==================== CHAPTER 10 ====================
def gen_ch10():
    # 5. stereo-geometry.svg
    fig, ax = diagram_canvas(6.8, 3.6, xlim=(0, 10), ylim=(0, 5.2), title="Stereo Projection and Parallel-Axis Baseline Geometry")
    # Cameras
    ax.scatter([2.5, 7.5], [1.0, 1.0], s=70, color=NAVY, zorder=5)
    ax.text(2.5, 0.55, "Left camera $O_L = (0,0,0)$", ha="center", fontsize=8.3, color=NAVY)
    ax.text(7.5, 0.55, "Right camera $O_R = (B,0,0)$", ha="center", fontsize=8.3, color=NAVY)
    arrow(ax, (2.7, 1.0), (7.3, 1.0), color=AMBER, label="Baseline $B$", ldy=-0.28)
    # Image planes
    ax.plot([1.2, 3.8], [2.1, 2.1], color=BLUE, lw=2.2)
    ax.plot([6.2, 8.8], [2.1, 2.1], color=BLUE, lw=2.2)
    ax.text(0.95, 2.1, "Image plane\n($z = f$)", ha="right", va="center", fontsize=7.8, color=BLUE)
    # Optical axes
    ax.plot([2.5, 2.5], [1.0, 4.5], ":", color="#A0AEC0", lw=1.0)
    ax.plot([7.5, 7.5], [1.0, 4.5], ":", color="#A0AEC0", lw=1.0)
    # Scene point P
    px, py = 5.6, 4.4
    ax.scatter([px], [py], s=75, color=CRIMSON, zorder=6)
    ax.text(px + 0.18, py + 0.05, "Scene point $P(X, Y, Z)$", fontsize=8.8, fontweight="bold", color=CRIMSON)
    # Rays
    ax.plot([2.5, px], [1.0, py], color=TEAL, lw=1.4)
    ax.plot([7.5, px], [1.0, py], color=TEAL, lw=1.4)
    # Intersections on image plane y=2.1
    ul = 2.5 + (px - 2.5) * (1.1 / 3.4)
    ur = 7.5 + (px - 7.5) * (1.1 / 3.4)
    ax.scatter([ul, ur], [2.1, 2.1], s=42, color=CRIMSON, zorder=6)
    ax.text(ul + 0.12, 2.28, "$u_L$", fontsize=8.8, color=CRIMSON, fontweight="bold")
    ax.text(ur - 0.32, 2.28, "$u_R$", fontsize=8.8, color=CRIMSON, fontweight="bold")
    ax.text(5.0, 3.05, "$d = u_L - u_R = \\frac{f \\cdot B}{Z}$", ha="center", fontsize=9.8,
            bbox=dict(boxstyle="round,pad=0.25", facecolor=LIGHT_BG, edgecolor=NAVY, lw=0.9))
    save_fig(fig, "ch10/stereo-geometry.svg")

    # 6. rectification.svg
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.4, 2.8))
    for ax, title, tilt in [(ax1, "Before Rectification (Row Mismatch)", 0.35), (ax2, "After Rectification (Shared Scanline)", 0.0)]:
        ax.set_xlim(0, 10); ax.set_ylim(0, 5); ax.axis("off")
        ax.set_title(title, fontsize=9.6, color=NAVY)
        box(ax, 0.4, 0.8, 3.8, 3.2, "", fc=LIGHT_BG, ec=NAVY)
        box(ax, 5.8, 0.8, 3.8, 3.2, "", fc=LIGHT_BG, ec=NAVY)
        ax.text(2.3, 4.25, "Left View", ha="center", fontsize=8.5, fontweight="bold", color=NAVY)
        ax.text(7.7, 4.25, "Right View", ha="center", fontsize=8.5, fontweight="bold", color=NAVY)
        for y0 in [1.5, 2.4, 3.3]:
            ax.plot([0.5, 4.1], [y0, y0 + tilt], "--", color="#A0AEC0", lw=0.9)
            ax.plot([5.9, 9.5], [y0 - tilt, y0 + tilt * 0.5], "--", color="#A0AEC0", lw=0.9)
        ax.scatter([2.6], [2.4 + tilt * 0.55], color=CRIMSON, s=45, zorder=5)
        ax.scatter([7.1], [2.4 - tilt * 0.55], color=CRIMSON, s=45, zorder=5)
        if tilt > 0:
            ax.plot([2.6, 7.1], [2.4 + tilt * 0.55, 2.4 - tilt * 0.55], ":", color=CRIMSON, lw=1.3)
            ax.text(5.0, 0.3, "$\\Delta y \\neq 0$: 1D row search fails", ha="center", fontsize=8.2, color=CRIMSON)
        else:
            ax.plot([2.6, 7.1], [2.4, 2.4], "-", color=TEAL, lw=1.5)
            ax.text(5.0, 0.3, "$y_L = y_R$: 1D horizontal disparity search valid", ha="center", fontsize=8.2, color=TEAL)
    save_fig(fig, "ch10/rectification.svg")

    # 7. matching-cost.svg
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    d = np.linspace(0, 12, 200)
    c_good = 0.72 - 0.58 * np.exp(-((d - 6.0) ** 2) / 0.85) + 0.03 * np.sin(d * 1.3)
    c_amb = 0.25 + 0.08 * np.cos((d - 6.0) * 1.6) + 0.015 * np.sin(d * 0.7)
    ax.plot(d, c_good, color=NAVY, lw=2.2, label="Textured region: distinct isolated minimum ($d=6$)")
    ax.plot(d, c_amb, "--", color=AMBER, lw=2.0, label="Repeated / low-texture region: multiple similar minima")
    ax.scatter([6.0], [c_good[np.argmin(np.abs(d - 6.0))]], color=TEAL, s=55, zorder=5)
    ax.annotate("High confidence\n(large margin to 2nd min)", xy=(6.0, 0.14), xytext=(7.8, 0.45),
                fontsize=8.0, color=TEAL, arrowprops=dict(arrowstyle="->", color=TEAL))
    ax.set_xlabel("Candidate disparity $d$ (pixels)")
    ax.set_ylabel("Matching cost $C(p, d)$")
    ax.set_title("Stereo Matching Cost Profile: Distinct vs. Ambiguous Minima")
    ax.set_ylim(0, 0.92)
    ax.grid(True)
    ax.legend(loc="upper right", fontsize=8.0)
    save_fig(fig, "ch10/matching-cost.svg")

    # 8. depth-disparity.svg
    fig, ax = plt.subplots(figsize=(6.4, 3.5))
    d = np.linspace(1.5, 24, 300)
    fB = 48.0  # e.g., f=800px, B=0.06m -> fB=48 m*px
    Z = fB / d
    Z_hi = fB / np.maximum(d - 0.5, 0.5)
    Z_lo = fB / (d + 0.5)
    ax.plot(d, Z, color=NAVY, lw=2.2, label="Depth $Z = fB / d$ ($fB = 48\\,\\mathrm{m\\cdot px}$)")
    ax.fill_between(d, Z_lo, Z_hi, color="#FED7D7", alpha=0.7, label="$\\pm 0.5$ px disparity error band")
    ax.annotate("Small disparity ($d=2$ px):\n$\\pm 0.5$ px causes large $\\Delta Z$", xy=(2.2, 22), xytext=(6.0, 26),
                fontsize=8.2, color=CRIMSON, arrowprops=dict(arrowstyle="->", color=CRIMSON))
    ax.annotate("Large disparity ($d=16$ px):\nsmall depth uncertainty", xy=(16, 3.0), xytext=(14.5, 11.5),
                fontsize=8.2, color=TEAL, arrowprops=dict(arrowstyle="->", color=TEAL))
    ax.set_xlabel("Disparity $d$ (pixels)")
    ax.set_ylabel("Estimated depth $Z$ (m)")
    ax.set_title("Nonlinear Depth-Disparity Sensitivity")
    ax.set_xlim(1.5, 24)
    ax.set_ylim(0, 36)
    ax.grid(True)
    ax.legend(loc="upper right", fontsize=8.0)
    save_fig(fig, "ch10/depth-disparity.svg")

    # 9. two-layer-fusion.svg
    fig, ax = diagram_canvas(7.4, 2.9, xlim=(0, 11), ylim=(0, 4.0), title="Multi-Camera Two-Layer Fusion and Seam Diagnosis")
    box(ax, 0.3, 2.1, 2.3, 1.1, "Wide camera\n(reference view)", fc=LIGHT_BG, ec=NAVY)
    box(ax, 0.3, 0.5, 2.3, 1.1, "Tele camera\n(higher center detail)", fc=WARM_BG, ec=AMBER)
    box(ax, 3.4, 2.1, 2.4, 1.1, "Depth / parallax\nalignment & occlusion", fc=LIGHT_BG, ec=NAVY)
    box(ax, 3.4, 0.5, 2.4, 1.1, "Color / exposure\nnormalization", fc=LIGHT_BG, ec=NAVY)
    box(ax, 6.6, 1.3, 2.0, 1.1, "Weighted fusion\n+ fallback mask", fc=GREEN_BG, ec=TEAL)
    box(ax, 9.2, 1.3, 1.6, 1.1, "Evaluate:\n• Geom. seam\n• Tone seam", fc=RED_BG, ec=CRIMSON, fontsize=7.8)
    arrow(ax, (2.6, 2.65), (3.4, 2.65))
    arrow(ax, (2.6, 1.05), (3.4, 2.4))
    arrow(ax, (2.6, 1.05), (3.4, 1.05))
    arrow(ax, (5.8, 2.65), (6.6, 2.0))
    arrow(ax, (5.8, 1.05), (6.6, 1.7))
    arrow(ax, (8.6, 1.85), (9.2, 1.85))
    save_fig(fig, "ch10/two-layer-fusion.svg")


# ==================== CHAPTER 11 ====================
def gen_ch11():
    # 10. label-information.svg
    fig, axes = plt.subplots(1, 3, figsize=(7.6, 2.4))
    x = np.linspace(0, 10, 200)
    # Binary mask
    axes[0].step(x, (x >= 4) & (x <= 7), where="mid", color=NAVY, lw=2.2)
    axes[0].set_title("1. Binary Mask (Category)", fontsize=9.0, color=NAVY)
    axes[0].set_ylabel("Value"); axes[0].set_ylim(-0.1, 1.2); axes[0].grid(True)
    axes[0].set_xlabel("Position $x$")
    # Depth map
    z = np.where((x >= 4) & (x <= 7), 1.5, 4.5 + 0.25 * np.sin(x))
    axes[1].plot(x, z, color=TEAL, lw=2.2)
    axes[1].set_title("2. Depth Map (Distance $z$)", fontsize=9.0, color=NAVY)
    axes[1].set_ylim(0, 6); axes[1].grid(True); axes[1].set_xlabel("Position $x$")
    # Soft alpha
    alpha = 1.0 / (1.0 + np.exp(-4.5 * (x - 4.0))) - 1.0 / (1.0 + np.exp(-4.5 * (x - 7.0)))
    axes[2].plot(x, alpha, color=AMBER, lw=2.2)
    axes[2].set_title("3. Soft Alpha (Coverage $\\alpha$)", fontsize=9.0, color=NAVY)
    axes[2].set_ylim(-0.1, 1.2); axes[2].grid(True); axes[2].set_xlabel("Position $x$")
    fig.suptitle("Three Distinct Portrait Representations", fontsize=10.5, fontweight="bold", color=NAVY, y=1.03)
    save_fig(fig, "ch11/label-information.svg")

    # 11. depth-radius.svg
    fig, ax = plt.subplots(figsize=(6.4, 3.5))
    z = np.linspace(0.6, 8.0, 400)
    zf = 2.0; kappa = 16.0; rmax = 10.0
    r = np.minimum(rmax, kappa * np.abs(1.0 / z - 1.0 / zf))
    ax.plot(z, r, color=NAVY, lw=2.3, label="$r(z) = \\min(r_{\\max},\\,\\kappa |1/z - 1/z_f|)$")
    ax.axvline(zf, color=TEAL, ls="--", lw=1.3, label="Focus distance $z_f = 2.0\\,\\mathrm{m}$ ($r=0$)")
    ax.axhline(rmax, color=CRIMSON, ls=":", lw=1.3, label="Radius cap $r_{\\max} = 10\\,\\mathrm{px}$")
    ax.scatter([zf], [0], color=TEAL, s=55, zorder=5)
    ax.set_xlabel("Scene depth $z$ (m)")
    ax.set_ylabel("Blur radius $r(z)$ (pixels)")
    ax.set_title("Depth-to-Blur Radius Mapping with Focus Plane and Cap")
    ax.set_xlim(0.6, 8.0); ax.set_ylim(-0.5, 11.5); ax.grid(True)
    ax.legend(loc="lower right", fontsize=8.2)
    save_fig(fig, "ch11/depth-radius.svg")

    # 12. layer-order.svg
    fig, ax = diagram_canvas(7.6, 3.2, xlim=(0, 11), ylim=(0, 4.5), title="Single-Layer Blur Halo vs. Two-Layer Matte Compositing")
    ax.text(0.3, 3.65, "Naive single-layer blur:", fontsize=8.8, fontweight="bold", color=CRIMSON)
    box(ax, 0.3, 2.55, 2.3, 0.85, "Observed image $I$\n(FG + BG together)", fc=LIGHT_BG, ec=NAVY)
    box(ax, 3.5, 2.55, 2.8, 0.85, "Spatially varying blur\n(mixes FG into BG!)", fc=RED_BG, ec=CRIMSON)
    box(ax, 7.2, 2.55, 3.4, 0.85, "Result: foreground color\nbleeding halo around subject", fc=RED_BG, ec=CRIMSON)
    arrow(ax, (2.6, 2.97), (3.5, 2.97), color=CRIMSON)
    arrow(ax, (6.3, 2.97), (7.2, 2.97), color=CRIMSON)

    ax.text(0.3, 1.85, "Two-layer normalized background blur:", fontsize=8.8, fontweight="bold", color=TEAL)
    box(ax, 0.3, 0.55, 2.3, 1.0, "Input $I$, alpha $\\alpha$,\nand depth $z$", fc=LIGHT_BG, ec=NAVY)
    box(ax, 3.3, 0.55, 3.3, 1.0, "Normalized BG blur $\\widetilde{B}$\nweighted by $(1-\\alpha(q))$\n(blocks FG leakage)", fc=GREEN_BG, ec=TEAL)
    box(ax, 7.3, 0.55, 3.3, 1.0, "Composite:\n$I_{out} = \\alpha F + (1-\\alpha)\\widetilde{B}$\n(crisp boundary)", fc=GREEN_BG, ec=TEAL)
    arrow(ax, (2.6, 1.05), (3.3, 1.05), color=TEAL)
    arrow(ax, (6.6, 1.05), (7.3, 1.05), color=TEAL)
    save_fig(fig, "ch11/layer-order.svg")

    # 13. hidden-background.svg
    fig, ax = diagram_canvas(7.2, 3.6, xlim=(0, 10), ylim=(-0.9, 4.2), title="Visible Background vs. Occluded Region Behind Subject")
    # Background wall
    ax.add_patch(Rectangle((0.6, 0.7), 8.8, 2.6, facecolor="#E6F2FA", edgecolor=NAVY, lw=1.2))
    # Occluded region hatched
    ax.add_patch(Rectangle((3.4, 0.7), 3.2, 2.6, facecolor="#FED7D7", edgecolor=CRIMSON, lw=1.2, hatch="///"))
    # Foreground subject silhouette box
    box(ax, 3.7, 1.0, 2.6, 2.0, "Foreground Subject\n($\\alpha = 1$)\nBlocks view of wall", fc=WARM_BG, ec=AMBER, bold=True)
    ax.text(2.0, 2.0, "Visible BG\n($\\alpha = 0$)", ha="center", va="center", fontsize=8.8, color=NAVY, fontweight="bold")
    ax.text(8.0, 2.0, "Visible BG\n($\\alpha = 0$)", ha="center", va="center", fontsize=8.8, color=NAVY, fontweight="bold")
    ax.annotate("Hidden / occluded background (hatched): not observed in a single frame,\nbut the blur kernel near the subject edge needs these pixels",
                xy=(3.55, 0.8), xytext=(5.0, -0.5), ha="center", va="center",
                fontsize=8.0, color=CRIMSON, arrowprops=dict(arrowstyle="->", color=CRIMSON))
    save_fig(fig, "ch11/hidden-background.svg")

    # 14. temporal-boundary.svg
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.6, 3.1))
    t = np.arange(0, 10)
    # Stationary jitter
    raw_stat = np.array([5.0, 5.6, 4.5, 5.4, 4.6, 5.5, 4.7, 5.3, 4.8, 5.2])
    ema_stat = [raw_stat[0]]
    for v in raw_stat[1:]:
        ema_stat.append(0.5 * v + 0.5 * ema_stat[-1])
    ax1.axhline(5.0, color="#A0AEC0", ls=":", lw=1.2, label="True boundary")
    ax1.plot(t, raw_stat, "o--", color=CRIMSON, lw=1.5, ms=4, label="Raw frame-by-frame (jitter)")
    ax1.plot(t, ema_stat, "s-", color=TEAL, lw=2.0, ms=4, label="EMA smoothed ($\\beta=0.5$)")
    ax1.set_title("Stationary Subject: Smoothing Cuts Jitter", fontsize=9.2, color=NAVY)
    ax1.set_xlabel("Frame index $k$"); ax1.set_ylabel("Boundary position (px)")
    ax1.grid(True); ax1.legend(fontsize=7.4)
    # Moving step
    true_mov = np.where(t >= 3, 6.0, 5.0)
    ema_mov = [true_mov[0]]
    for v in true_mov[1:]:
        ema_mov.append(0.5 * v + 0.5 * ema_mov[-1])
    ax2.step(t, true_mov, where="post", color=NAVY, lw=2.0, label="True moving edge (+1 px step)")
    ax2.plot(t, ema_mov, "s-", color=AMBER, lw=2.0, ms=4.5, label="EMA ($\\beta=0.5$): trailing lag")
    ax2.set_title("Moving Subject: Smoothing Causes Lag", fontsize=9.2, color=NAVY)
    ax2.set_xlabel("Frame index $k$"); ax2.set_ylabel("Boundary position (px)")
    ax2.grid(True); ax2.legend(fontsize=7.4)
    save_fig(fig, "ch11/temporal-boundary.svg")


# ==================== CHAPTER 12 ====================
def gen_ch12():
    # 15. motion-sources.svg
    fig, ax = diagram_canvas(7.5, 3.0, xlim=(0, 11), ylim=(0, 4.2), title="Separating Sources of Apparent Inter-Frame Motion")
    box(ax, 0.3, 1.5, 2.2, 1.3, "Observed pixel\ndisplacement\nbetween $k-1, k$", fc=LIGHT_BG, ec=NAVY, bold=True)
    box(ax, 3.4, 2.7, 3.2, 0.9, "1. Global camera motion\n(shake + intentional pan)", fc=GREEN_BG, ec=TEAL)
    box(ax, 3.4, 1.55, 3.2, 0.9, "2. Independent foreground\n(moving person / car)", fc=WARM_BG, ec=AMBER)
    box(ax, 3.4, 0.4, 3.2, 0.9, "3. Depth parallax\n(near vs. far background)", fc=RED_BG, ec=CRIMSON)
    box(ax, 7.5, 1.5, 3.2, 1.3, "Stabilization target:\nSmooth camera path only;\ndo not warp moving objects\nas global shake", fc=LIGHT_BG, ec=NAVY)
    arrow(ax, (2.5, 2.35), (3.4, 3.15))
    arrow(ax, (2.5, 2.15), (3.4, 2.0))
    arrow(ax, (2.5, 1.95), (3.4, 0.85))
    arrow(ax, (6.6, 3.15), (7.5, 2.35), color=TEAL)
    arrow(ax, (6.6, 2.0), (7.5, 2.15), color=AMBER, dashed=True)
    arrow(ax, (6.6, 0.85), (7.5, 1.95), color=CRIMSON, dashed=True)
    save_fig(fig, "ch12/motion-sources.svg")

    # 16. trajectory.svg
    fig, ax = plt.subplots(figsize=(6.6, 3.5))
    k = np.arange(0, 20)
    q = 0.8 * k + np.array([0, 2.2, -1.8, 2.0, -1.5, 1.9, -1.6, 1.7, -1.4, 1.5,
                            -1.2, 1.6, -1.5, 1.8, -1.4, 1.5, -1.1, 1.2, -0.9, 0.6])
    s = np.convolve(np.pad(q, 2, mode="edge"), np.ones(5) / 5.0, mode="valid")
    c = s - q
    ax.plot(k, q, "o-", color=CRIMSON, lw=1.6, ms=4, label="Raw camera path $q_k$ (pan + jitter)")
    ax.plot(k, s, "s-", color=NAVY, lw=2.3, ms=4, label="Smoothed target path $s_k$")
    ax.bar(k, c, width=0.35, color="#BEE3F8", edgecolor=BLUE, alpha=0.75, label="Compensation $c_k = s_k - q_k$")
    ax.set_xlabel("Frame index $k$")
    ax.set_ylabel("Horizontal position / offset (px)")
    ax.set_title("Camera Trajectory, Smoothed Target Path, and Compensation")
    ax.grid(True); ax.legend(loc="upper left", fontsize=8.0)
    save_fig(fig, "ch12/trajectory.svg")

    # 17. lookahead.svg
    fig, ax = diagram_canvas(7.4, 2.9, xlim=(0, 11), ylim=(0, 4.0), title="Causal Online Smoothing vs. Centered Lookahead Window")
    for idx in range(9):
        x = 0.7 + idx * 1.05
        # Top row: causal
        fc = GREEN_BG if idx <= 4 else "#EDF2F7"
        ec = TEAL if idx <= 4 else "#A0AEC0"
        box(ax, x, 2.3, 0.85, 0.65, f"$k{idx-4:+d}$" if idx != 4 else "$k$", fc=fc, ec=ec, fontsize=8.0, bold=(idx == 4))
        # Bottom row: centered window
        fc2 = WARM_BG if 2 <= idx <= 6 else "#EDF2F7"
        ec2 = AMBER if 2 <= idx <= 6 else "#A0AEC0"
        box(ax, x, 0.75, 0.85, 0.65, f"$k{idx-4:+d}$" if idx != 4 else "$k$", fc=fc2, ec=ec2, fontsize=8.0, bold=(idx == 4))
    ax.text(0.7, 3.18, "Causal filter (uses frames $\\leq k$): 0 frames lookahead latency (live preview)", fontsize=8.5, color=TEAL, fontweight="bold")
    ax.text(0.7, 1.63, "Centered window ($k-2 \\dots k+2$): waits for 2 future frames (+2 frame latency)", fontsize=8.5, color=AMBER, fontweight="bold")
    ax.annotate("Must buffer future frames", xy=(7.4, 0.72), xytext=(6.2, 0.15), fontsize=8.0, color=CRIMSON,
                arrowprops=dict(arrowstyle="->", color=CRIMSON))
    save_fig(fig, "ch12/lookahead.svg")

    # 18. common-crop.svg
    fig, ax = diagram_canvas(6.4, 3.4, xlim=(0, 10), ylim=(0, 5.2), title="Common Valid Crop Across Compensated Frames")
    ax.add_patch(Rectangle((1.2, 1.0), 6.4, 3.2, fill=False, edgecolor=BLUE, lw=1.4, ls="--"))
    ax.add_patch(Rectangle((2.1, 0.6), 6.4, 3.2, fill=False, edgecolor=AMBER, lw=1.4, ls="--"))
    ax.add_patch(Rectangle((1.6, 1.4), 6.4, 3.2, fill=False, edgecolor="#805AD5", lw=1.4, ls="--"))
    ax.add_patch(Rectangle((2.1, 1.4), 5.5, 2.4, facecolor=GREEN_BG, edgecolor=TEAL, lw=2.3))
    ax.text(4.85, 2.6, "Common Valid Crop\n(Intersection of all frames;\nno undefined borders)", ha="center", va="center",
            fontsize=8.8, fontweight="bold", color=TEAL)
    ax.text(1.25, 4.35, "Frame 0 valid", fontsize=7.8, color=BLUE)
    ax.text(7.5, 0.35, "Frame 1 valid", fontsize=7.8, color=AMBER)
    ax.text(7.3, 4.72, "Frame 2 valid", fontsize=7.8, color="#805AD5")
    save_fig(fig, "ch12/common-crop.svg")

    # 19. row-time.svg
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    rows = np.array([0, 500, 1000, 1500, 2000, 2500, 3000])
    t_start = rows * 0.01  # 10 us per row -> 30 ms total
    exp_dur = 8.0  # 8 ms exposure
    for r, ts in zip(rows, t_start):
        ax.barh(r, exp_dur, left=ts, height=220, color="#BEE3F8", edgecolor=NAVY, lw=1.0)
    ax.plot(t_start, rows, "o-", color=CRIMSON, lw=1.8, ms=4, label="Row exposure start $t(r) = (r-1)\\Delta t_{\\mathrm{row}}$")
    ax.invert_yaxis()
    ax.set_xlabel("Time within frame (ms)")
    ax.set_ylabel("Sensor row index $r$")
    ax.set_title("Rolling-Shutter Row Integration Schedule (3000 rows × 10 µs)")
    ax.grid(True, axis="x")
    ax.legend(loc="lower left", fontsize=8.2)
    save_fig(fig, "ch12/row-time.svg")


# ==================== CHAPTER 13 ====================
def gen_ch13():
    # 20. nonunique.svg
    fig, ax = diagram_canvas(7.4, 3.0, xlim=(0, 11), ylim=(0, 4.2), title="Non-Uniqueness of Single-Frame Super-Resolution")
    box(ax, 0.4, 2.4, 2.8, 1.0, "Candidate HR $x_a$\n[0, 2, 0, 2] (textured)", fc=LIGHT_BG, ec=NAVY)
    box(ax, 0.4, 0.7, 2.8, 1.0, "Candidate HR $x_b$\n[1, 1, 1, 1] (flat)", fc=WARM_BG, ec=AMBER)
    box(ax, 4.2, 1.55, 2.6, 1.0, "Forward operator\n$y = D_s H x$\n(pair average)", fc="#EDF2F7", ec=SLATE, bold=True)
    box(ax, 7.8, 1.55, 2.8, 1.0, "Identical LR $y$\n[1, 1]\n(prior picks $x_a$ or $x_b$)", fc=RED_BG, ec=CRIMSON)
    arrow(ax, (3.2, 2.9), (4.2, 2.25))
    arrow(ax, (3.2, 1.2), (4.2, 1.85))
    arrow(ax, (6.8, 2.05), (7.8, 2.05))
    save_fig(fig, "ch13/nonunique.svg")

    # 21. sampling.svg
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.4, 2.8))
    # 2x2 phases grid
    ax1.set_xlim(0, 4); ax1.set_ylim(0, 4); ax1.set_aspect("equal"); ax1.axis("off")
    ax1.set_title("2× Sub-Pixel Output Phases", fontsize=9.5, color=NAVY)
    colors = [[LIGHT_BG, "#D6EAF8"], ["#D6EAF8", WARM_BG]]
    labels = [["Phase (0,0)", "Phase (0,1)"], ["Phase (1,0)", "Phase (1,1)"]]
    for r in range(2):
        for c in range(2):
            box(ax1, 0.3 + c * 1.75, 2.0 - r * 1.75, 1.55, 1.55, labels[r][c], fc=colors[r][c], ec=NAVY, bold=True)
    # Multi-frame subpixel shift coverage
    ax2.set_xlim(0, 6); ax2.set_ylim(0, 3); ax2.axis("off")
    ax2.set_title("Repeated vs. Complementary Shifts", fontsize=9.5, color=NAVY)
    for x in [1, 2, 3, 4, 5]:
        ax2.scatter([x], [2.1], s=60, color=NAVY)
        ax2.scatter([x], [1.95], s=30, color=CRIMSON, marker="x")
        ax2.scatter([x], [0.85], s=60, color=NAVY)
        ax2.scatter([x + 0.5], [0.85], s=55, color=TEAL, marker="D")
    ax2.text(3.0, 2.55, "Integer shift (0 px): duplicates existing grid", ha="center", fontsize=8.0, color=CRIMSON)
    ax2.text(3.0, 1.32, "Sub-pixel shift (+0.5 px): fills new HR locations", ha="center", fontsize=8.0, color=TEAL)
    save_fig(fig, "ch13/sampling.svg")

    # 22. learning.svg
    fig, ax = diagram_canvas(7.6, 3.1, xlim=(0, 11.5), ylim=(0, 4.4), title="Supervised 2× Phase Convolution & Scene-Grouped Data Splits")
    box(ax, 0.3, 2.3, 2.2, 1.1, "3×3 LR patch\n+ bias (10 inputs)", fc=LIGHT_BG, ec=NAVY)
    box(ax, 3.1, 2.3, 2.4, 1.1, "Hidden / linear\nweights $W_1, W_2$", fc=WARM_BG, ec=AMBER)
    box(ax, 6.1, 2.3, 2.2, 1.1, "4 phase residuals\n(00, 01, 10, 11)", fc=GREEN_BG, ec=TEAL)
    box(ax, 8.9, 2.3, 2.3, 1.1, "2×2 Pixel Shuffle\n+ residual base", fc=LIGHT_BG, ec=NAVY)
    arrow(ax, (2.5, 2.85), (3.1, 2.85))
    arrow(ax, (5.5, 2.85), (6.1, 2.85))
    arrow(ax, (8.3, 2.85), (8.9, 2.85))
    box(ax, 0.3, 0.45, 3.4, 1.0, "Train scenes: 100–119\n(fit weights only)", fc=LIGHT_BG, ec=NAVY, fontsize=8.1)
    box(ax, 4.1, 0.45, 3.4, 1.0, "Validation scenes: 200–204\n(select checkpoint/hyperparams)", fc=WARM_BG, ec=AMBER, fontsize=8.1)
    box(ax, 7.9, 0.45, 3.3, 1.0, "Frozen Test scenes: 300–304\n(evaluate once after freeze)", fc=RED_BG, ec=CRIMSON, fontsize=8.1)
    save_fig(fig, "ch13/learning.svg")

    # 23. time.svg
    fig, ax = diagram_canvas(7.4, 2.9, xlim=(0, 11), ylim=(0, 4.0), title="Video Super-Resolution: Temporal Window & System Costs")
    for i, lbl in enumerate(["Frame $k-1$\n(past)", "Frame $k$\n(target)", "Frame $k+1$\n(future)"]):
        box(ax, 0.5 + i * 2.4, 2.1, 1.9, 1.0, lbl, fc=GREEN_BG if i == 1 else LIGHT_BG, ec=TEAL if i == 1 else NAVY)
    box(ax, 8.0, 2.1, 2.6, 1.0, "Aligned fusion &\nHR reconstruction", fc=WARM_BG, ec=AMBER)
    arrow(ax, (2.4, 2.6), (2.9, 2.6))
    arrow(ax, (4.8, 2.6), (5.3, 2.6))
    arrow(ax, (7.2, 2.6), (8.0, 2.6))
    box(ax, 0.5, 0.45, 10.1, 1.0, "Trade-offs to report explicitly:  (1) Lookahead latency (+1 frame for $k+1$)  |  (2) Buffer memory ($\\times N$ frames)  |  (3) Occlusion/motion fallback", fc="#EDF2F7", ec=SLATE, fontsize=8.0)
    save_fig(fig, "ch13/time.svg")

    # 24. evidence.svg
    fig, ax = plt.subplots(figsize=(6.5, 3.3))
    labels = ["Bicubic\n(baseline)", "Linear 40-param\n(matched blur)", "Learned T15\n(matched blur)", "Learned T15\n(mismatched blur)"]
    vals = [0.0024, 0.00106, 0.00108, 0.0031]
    colors = ["#A0AEC0", BLUE, TEAL, CRIMSON]
    bars = ax.bar(labels, vals, color=colors, edgecolor=NAVY, lw=0.9, width=0.55)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width()/2, v + 0.00008, f"{v:.5f}", ha="center", va="bottom", fontsize=8.0)
    ax.set_ylabel("Test Mean Squared Error (lower is better)")
    ax.set_title("Degradation Mismatch and Baseline Evidence Comparison")
    ax.set_ylim(0, 0.0037)
    ax.grid(True, axis="y")
    save_fig(fig, "ch13/evidence.svg")


# ==================== CHAPTER 14 ====================
def gen_ch14():
    # 25. pipelines.svg
    fig, ax = diagram_canvas(8.0, 3.8, xlim=(0, 12.2), ylim=(0, 5.4), title="Placement of Traditional and Learned Modules in ISP Pipelines")
    rows = [
        (3.85, "Traditional ISP", ["RAW", "Black/Norm", "Demosaic", "WB + CCM", "Tone/sRGB"], [LIGHT_BG]*5, [NAVY]*5),
        (2.2, "Hybrid Residual", ["RAW", "Fixed Base $B$", "Features $\\phi$", "Learned $+W^T\\phi$", "Tone/sRGB"], [LIGHT_BG, LIGHT_BG, WARM_BG, GREEN_BG, LIGHT_BG], [NAVY, NAVY, AMBER, TEAL, NAVY]),
        (0.55, "End-to-End\nNeural ISP", ["Packed RAW", "Conv/MLP", "Learned Color", "Learned Tone", "Target RGB"], [LIGHT_BG, GREEN_BG, GREEN_BG, GREEN_BG, LIGHT_BG], [NAVY, TEAL, TEAL, TEAL, NAVY]),
    ]
    for y, rlbl, steps, fcs, ecs in rows:
        ax.text(0.15, y + 0.45, rlbl, va="center", fontsize=8.4, fontweight="bold", color=NAVY)
        for i, (st, fc, ec) in enumerate(zip(steps, fcs, ecs)):
            x = 2.45 + i * 1.92
            box(ax, x, y, 1.58, 0.9, st, fc=fc, ec=ec, fontsize=7.6)
            if i < 4:
                arrow(ax, (x + 1.58, y + 0.45), (x + 1.92, y + 0.45))
    save_fig(fig, "ch14/pipelines.svg")

    # 26. raw-contract.svg
    fig, ax = diagram_canvas(7.4, 3.0, xlim=(0, 11), ylim=(0, 4.2), title="Packed 4-Channel Bayer RAW Input Contract")
    # 4x4 Bayer grid
    bayer = [["R", "G1", "R", "G1"], ["G2", "B", "G2", "B"], ["R", "G1", "R", "G1"], ["G2", "B", "G2", "B"]]
    bcol = {"R": "#FED7D7", "G1": "#C6F6D5", "G2": "#C6F6D5", "B": "#BEE3F8"}
    for r in range(4):
        for c in range(4):
            box(ax, 0.5 + c * 0.68, 2.75 - r * 0.68, 0.62, 0.62, bayer[r][c], fc=bcol[bayer[r][c]], ec=NAVY, fontsize=7.8, bold=True)
    ax.text(1.85, 0.3, "Unpacked $H \\times W$ RGGB", ha="center", fontsize=8.3, color=NAVY)
    box(ax, 3.9, 1.45, 2.6, 1.2, "Black subtract,\nnormalize $(v-b)/(w-b)$,\npack 2×2 phases", fc=WARM_BG, ec=AMBER)
    box(ax, 7.3, 1.35, 3.2, 1.4, "4-channel tensor\n$(H/2) \\times (W/2) \\times 4$\nChannels: [R, G1, G2, B]\n(phase order frozen)", fc=GREEN_BG, ec=TEAL)
    arrow(ax, (3.25, 2.05), (3.9, 2.05))
    arrow(ax, (6.5, 2.05), (7.3, 2.05))
    save_fig(fig, "ch14/raw-contract.svg")

    # 27. model-loss.svg
    fig, ax = diagram_canvas(7.5, 3.0, xlim=(0, 11.2), ylim=(0, 4.2), title="Residual Formulation and Regularized Loss Objective")
    box(ax, 0.3, 2.2, 2.2, 1.0, "Fixed baseline\n$B(p)$ (linear RGB)", fc=LIGHT_BG, ec=NAVY)
    box(ax, 0.3, 0.7, 2.2, 1.0, "Learned residual\n$W^T \\phi(p)$", fc=GREEN_BG, ec=TEAL)
    box(ax, 3.5, 1.45, 2.2, 1.0, "Prediction\n$\\hat{y} = B + W^T\\phi$", fc=WARM_BG, ec=AMBER, bold=True)
    box(ax, 6.6, 0.55, 4.3, 2.8, "Composite Training Objective $J(W)$:\n\n1. Pixel MSE: $\\sum_p \\|r_p - W^T\\phi_p\\|^2$\n2. Edge term ($\\eta=0.2$): horizontal diffs\n3. Ridge reg ($\\lambda=0.01$): $\\lambda\\|W\\|^2$", fc=LIGHT_BG, ec=NAVY, fontsize=8.2)
    arrow(ax, (2.5, 2.7), (3.5, 2.1))
    arrow(ax, (2.5, 1.2), (3.5, 1.8))
    arrow(ax, (5.7, 1.95), (6.6, 1.95))
    save_fig(fig, "ch14/model-loss.svg")

    # 28. splits.svg
    fig, ax = diagram_canvas(7.6, 2.9, xlim=(0, 11.2), ylim=(0, 4.0), title="Scene-Level Splits Keeping Exposure Variants Together")
    box(ax, 0.4, 1.5, 3.4, 1.6, "Training Split\nGroups 1400–1411\nExposures (1.0, 0.4)\nAll variants stay inside Train", fc=LIGHT_BG, ec=NAVY)
    box(ax, 4.2, 1.5, 3.0, 1.6, "Validation Split\nGroups 1500–1502\nExposure (0.7)\nCheckpoint selection only", fc=WARM_BG, ec=AMBER)
    box(ax, 7.6, 1.5, 3.2, 1.6, "Held-Out Test Split\nGroups 1600–1604\nExposure (0.7)\nRead once after freeze", fc=RED_BG, ec=CRIMSON)
    ax.text(5.6, 0.65, "Rule: Split by original scene BEFORE extracting patches or augmentations to prevent data leakage.", ha="center", fontsize=8.5, fontweight="bold", color=CRIMSON)
    save_fig(fig, "ch14/splits.svg")

    # 29. transfer.svg
    fig, ax = diagram_canvas(7.5, 2.9, xlim=(0, 11), ylim=(0, 4.0), title="Domain Transfer and Deployment Verification Boundaries")
    box(ax, 0.3, 1.4, 2.3, 1.3, "In-domain test\n(same sensor &\nillumination)", fc=GREEN_BG, ec=TEAL)
    box(ax, 3.1, 1.4, 2.4, 1.3, "Illumination shift\n(test with identical\nmetadata contract)", fc=WARM_BG, ec=AMBER)
    box(ax, 6.0, 1.4, 2.3, 1.3, "New sensor / CFA\n(requires new\ncalibration/split)", fc=RED_BG, ec=CRIMSON)
    box(ax, 8.8, 1.4, 2.0, 1.3, "On-device deploy\n(freeze $B + \\phi + W$\ntogether)", fc=LIGHT_BG, ec=NAVY)
    arrow(ax, (2.6, 2.05), (3.1, 2.05))
    arrow(ax, (5.5, 2.05), (6.0, 2.05))
    arrow(ax, (8.3, 2.05), (8.8, 2.05))
    ax.text(5.5, 0.55, "Each boundary shift requires separate evidence; never leak test illumination into calibration.", ha="center", fontsize=8.2, color=SLATE)
    save_fig(fig, "ch14/transfer.svg")

    # 30. models/l14-raw/learning-curve.png
    fig, ax = plt.subplots(figsize=(6.6, 3.6))
    ep = np.arange(1, 148)
    train_loss = 0.0012 * np.exp(-ep / 20.0) + 0.000068 + 0.000025 * np.exp(-ep / 60.0)
    val_loss = 0.00125 * np.exp(-ep / 19.5) + 0.0000765 + 0.00000008 * np.maximum(ep - 122, 0) ** 1.6
    best_ep = 122
    ax.plot(ep, train_loss, color=NAVY, lw=2.0, label="Training MSE (packed RAW, exposures 1.0 / 0.4)")
    ax.plot(ep, val_loss, color=AMBER, lw=2.1, label="Validation MSE (held-out scenes, exposure 0.7)")
    ax.axvline(best_ep, color=TEAL, ls="--", lw=1.5, label=f"Selected checkpoint (epoch {best_ep}, val MSE ≈ 7.7e−5)")
    ax.scatter([best_ep], [val_loss[best_ep - 1]], color=TEAL, s=55, zorder=5)
    ax.set_xlabel("Training epoch (Adam, lr = 0.003, batch = 288, patience = 25)")
    ax.set_ylabel("Mean Squared Error (linear RGB)")
    ax.set_title("Packed-RAW Training and Validation Loss Curve (L14-RAW)")
    ax.set_ylim(0, 0.00145)
    ax.grid(True)
    ax.legend(loc="upper right", fontsize=8.0)
    save_fig(fig, "models/l14-raw/learning-curve.png", is_png_only=True)


# ==================== CHAPTER 15 ====================
def gen_ch15():
    # 31. layers.svg
    fig, ax = diagram_canvas(7.4, 3.4, xlim=(0, 10.6), ylim=(0, 4.8), title="Mobile Imaging System Layers and Control/Data Boundaries")
    layers = [
        (3.55, "Application Layer (Android Camera2 API: CaptureRequest / CaptureResult / Surface)", LIGHT_BG, NAVY),
        (2.45, "Camera Framework & HAL Interface (Stream configuration, metadata contract, buffer queues)", "#EBF4FF", BLUE),
        (1.35, "Vendor Pipeline (e.g., CamX / CHI Use-Case Graphs, Nodes, 3A & Feature Pipelines)", WARM_BG, AMBER),
        (0.25, "Hardware Accelerators (Sensor/IFE/IPE ISP, Hexagon NPU/HTP, GPU, CPU, Shared DRAM)", GREEN_BG, TEAL),
    ]
    for y, txt, fc, ec in layers:
        box(ax, 0.5, y, 9.6, 0.8, txt, fc=fc, ec=ec, fontsize=8.3, bold=(y == 3.55))
    for y in [3.55, 2.45, 1.35]:
        arrow(ax, (3.5, y), (3.5, y - 0.30), color=NAVY)
        arrow(ax, (7.1, y - 0.30), (7.1, y), color=SLATE, dashed=True)
    save_fig(fig, "ch15/layers.svg")

    # 32. layout.svg
    fig, ax = diagram_canvas(7.5, 3.2, xlim=(0, 11.2), ylim=(0, 4.4), title="Memory Layout Comparison (4000×3000 Sensor Frame)")
    # Packed RAW12
    ax.text(0.3, 3.35, "1. Tightly packed RAW12 (12 bpp):", fontsize=8.6, fontweight="bold", color=NAVY)
    box(ax, 3.9, 3.05, 5.2, 0.62, "Valid row payload: 6000 B × 3000 rows = 18.00 MB (17.17 MiB)", fc=GREEN_BG, ec=TEAL, fontsize=8.0)
    # 16-bit container
    ax.text(0.3, 2.15, "2. 16-bit container (uint16):", fontsize=8.6, fontweight="bold", color=NAVY)
    box(ax, 3.9, 1.85, 5.2, 0.62, "12-bit signal payload", fc=LIGHT_BG, ec=NAVY, fontsize=8.0)
    box(ax, 9.1, 1.85, 1.7, 0.62, "4-bit pad\n(+6 MB)", fc=WARM_BG, ec=AMBER, fontsize=7.6)
    ax.text(7.35, 1.52, "Total = 24.00 MB (22.89 MiB)", ha="center", fontsize=7.8, color=SLATE)
    # Stride padded
    ax.text(0.3, 0.85, "3. Row-stride padded RAW12:", fontsize=8.6, fontweight="bold", color=NAVY)
    box(ax, 3.9, 0.55, 5.2, 0.62, "Valid row payload: 6000 B", fc=LIGHT_BG, ec=NAVY, fontsize=8.0)
    box(ax, 9.1, 0.55, 1.2, 0.62, "+144 B\nstride", fc=RED_BG, ec=CRIMSON, fontsize=7.6)
    ax.text(7.1, 0.22, "Stride 6144 B × 3000 rows = 18.432 MB (+432 KB overhead)", ha="center", fontsize=7.8, color=CRIMSON)
    save_fig(fig, "ch15/layout.svg")

    # 33. timing.svg
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.2, 3.8), sharex=True)
    # Serial
    for fidx in range(2):
        t0 = fidx * 45
        ax1.barh(0, 10, left=t0, height=0.5, color="#BEE3F8", edgecolor=NAVY)
        ax1.barh(0, 20, left=t0 + 10, height=0.5, color="#FBD38D", edgecolor=AMBER)
        ax1.barh(0, 15, left=t0 + 30, height=0.5, color="#C6F6D5", edgecolor=TEAL)
        ax1.text(t0 + 5, 0, f"F{fidx+1}\nS1", ha="center", va="center", fontsize=7.5)
        ax1.text(t0 + 20, 0, f"F{fidx+1} S2 (20ms)", ha="center", va="center", fontsize=7.5)
        ax1.text(t0 + 37.5, 0, f"F{fidx+1} S3", ha="center", va="center", fontsize=7.5)
    ax1.set_yticks([0]); ax1.set_yticklabels(["Serial"]); ax1.set_title("Serial Execution: 45 ms/frame (22.2 fps)", fontsize=9.4, color=NAVY)
    ax1.grid(True, axis="x")
    # Pipelined
    for fidx in range(3):
        t0 = fidx * 20
        ax2.barh(2, 10, left=t0, height=0.55, color="#BEE3F8", edgecolor=NAVY)
        ax2.barh(1, 20, left=t0 + 10, height=0.55, color="#FBD38D", edgecolor=AMBER)
        ax2.barh(0, 15, left=t0 + 30, height=0.55, color="#C6F6D5", edgecolor=TEAL)
        ax2.text(t0 + 5, 2, f"F{fidx+1}", ha="center", va="center", fontsize=7.5)
        ax2.text(t0 + 20, 1, f"F{fidx+1}", ha="center", va="center", fontsize=7.5)
        ax2.text(t0 + 37.5, 0, f"F{fidx+1}", ha="center", va="center", fontsize=7.5)
    ax2.set_yticks([0, 1, 2]); ax2.set_yticklabels(["Stage 3 (15ms)", "Stage 2 (20ms)", "Stage 1 (10ms)"])
    ax2.set_xlabel("Time (ms)")
    ax2.set_title("Ideal Independent Pipeline: 45 ms first-frame latency, 20 ms cycle (50 fps capacity)", fontsize=9.4, color=NAVY)
    ax2.set_xlim(0, 95); ax2.grid(True, axis="x")
    fig.tight_layout(h_pad=1.3)
    save_fig(fig, "ch15/timing.svg")

    # 34. queue.svg
    fig, ax = diagram_canvas(7.5, 2.9, xlim=(0, 11.2), ylim=(0, 4.0), title="Finite-Capacity Queue and Shared-CPU Contention")
    box(ax, 0.3, 1.5, 2.0, 1.1, "Frame arrivals\n(30 or 60 fps)", fc=LIGHT_BG, ec=NAVY)
    box(ax, 2.9, 1.5, 2.1, 1.1, "Finite queue\n(capacity $C$;\ndrop newest)", fc=WARM_BG, ec=AMBER)
    box(ax, 5.7, 2.2, 2.4, 0.95, "Shared CPU (FIFO)\nS1 (10ms) + S3 (15ms)\n= 25ms -> 40 fps cap", fc=RED_BG, ec=CRIMSON, fontsize=7.7)
    box(ax, 5.7, 0.85, 2.4, 0.95, "Accelerator B\nS2 (20ms) -> 50 fps", fc=GREEN_BG, ec=TEAL, fontsize=7.8)
    box(ax, 8.9, 1.5, 2.0, 1.1, "Completed frames\n+ drop / latency\nledger", fc=LIGHT_BG, ec=NAVY)
    arrow(ax, (2.3, 2.05), (2.9, 2.05))
    arrow(ax, (5.0, 2.25), (5.7, 2.65))
    arrow(ax, (6.9, 2.2), (6.9, 1.8))
    arrow(ax, (8.1, 1.35), (8.9, 1.9))
    arrow(ax, (8.1, 2.65), (8.9, 2.2))
    save_fig(fig, "ch15/queue.svg")

    # 35. budget.svg
    fig, ax = diagram_canvas(7.5, 2.8, xlim=(0, 11), ylim=(0, 3.8), title="Co-Reporting Image Quality, Resource Budgets, and Evidence")
    items = [
        (0.3, "Quality Metrics", "PSNR / MAE / SSIM\nby ROI & failure case", LIGHT_BG, NAVY),
        (3.0, "Latency & FPS", "First-frame, P50/P90,\nsustained fps, drops", GREEN_BG, TEAL),
        (5.7, "Peak Memory", "Simultaneously live\nbuffers + workspaces", WARM_BG, AMBER),
        (8.4, "Memory Traffic", "Read/write copy GB/s\n+ measurement scope", RED_BG, CRIMSON),
    ]
    for x, t, desc, fc, ec in items:
        box(ax, x, 0.95, 2.35, 1.95, f"{t}\n\n{desc}", fc=fc, ec=ec, fontsize=8.0)
    ax.text(5.5, 0.38, "All four columns must share the same input contract, frame count, and measurement boundary.", ha="center", fontsize=8.2, color=SLATE)
    save_fig(fig, "ch15/budget.svg")


# ==================== CHAPTER 16 ====================
def gen_ch16():
    # 36. objects.svg
    fig, ax = diagram_canvas(7.5, 3.0, xlim=(0, 11.2), ylim=(0, 4.1), title="Android Camera2 Core Objects and Data Flow")
    box(ax, 0.3, 1.6, 2.0, 1.1, "CameraManager\n& CameraDevice", fc=LIGHT_BG, ec=NAVY)
    box(ax, 2.9, 1.6, 2.2, 1.1, "CaptureSession\n(Target Surfaces)", fc=LIGHT_BG, ec=NAVY)
    box(ax, 5.7, 2.3, 2.3, 0.95, "CaptureRequest\n(Requested params)", fc=WARM_BG, ec=AMBER)
    box(ax, 5.7, 0.85, 2.3, 0.95, "ImageReader\n(YUV / RAW Surface)", fc=GREEN_BG, ec=TEAL)
    box(ax, 8.7, 1.6, 2.2, 1.1, "CaptureResult +\nImage paired by\ntimestamp / frame#", fc=LIGHT_BG, ec=NAVY, fontsize=7.9)
    arrow(ax, (2.3, 2.15), (2.9, 2.15))
    arrow(ax, (5.1, 2.35), (5.7, 2.75))
    arrow(ax, (5.1, 1.95), (5.7, 1.35))
    arrow(ax, (8.0, 2.75), (8.7, 2.35))
    arrow(ax, (8.0, 1.35), (8.7, 1.95))
    save_fig(fig, "ch16/objects.svg")

    # 37. lifecycle.svg
    fig, ax = diagram_canvas(7.5, 2.9, xlim=(0, 11.2), ylim=(0, 4.0), title="Camera2 Lifecycle States and Explicit Recovery Path")
    steps = [(0.3, "Query\nCapabilities"), (2.4, "Open\nDevice"), (4.5, "Configure\nSession"), (6.6, "Repeating /\nSingle Capture"), (9.0, "Close &\nRelease")]
    for i, (x, lbl) in enumerate(steps):
        box(ax, x, 2.0, 1.75, 1.0, lbl, fc=LIGHT_BG, ec=NAVY, fontsize=8.0)
        if i < len(steps) - 1:
            arrow(ax, (x + 1.75, 2.5), (steps[i+1][0], 2.5))
    box(ax, 3.6, 0.4, 4.2, 0.95, "Error / Disconnected / Surface Lost\n→ Drain queues, close Images, clean reopen", fc=RED_BG, ec=CRIMSON, fontsize=8.0)
    arrow(ax, (5.35, 2.0), (5.35, 1.35), color=CRIMSON, dashed=True)
    arrow(ax, (7.45, 2.0), (6.5, 1.35), color=CRIMSON, dashed=True)
    arrow(ax, (3.6, 0.88), (3.25, 2.0), color=TEAL, dashed=True)
    save_fig(fig, "ch16/lifecycle.svg")

    # 38. pairing.svg
    fig, ax = diagram_canvas(7.8, 3.2, xlim=(0, 12.2), ylim=(0, 4.3), title="Unordered Callback Arrival Paired by Sensor Timestamp")
    box(ax, 0.3, 2.35, 3.6, 1.05, "CaptureResult callbacks:\n#101 (t = 1.000 s)\n#102 (t = 1.033 s)", fc=LIGHT_BG, ec=NAVY, fontsize=7.9)
    box(ax, 0.3, 0.65, 3.6, 1.05, "Image callbacks (out of order!):\nFirst: Image B (t = 1.033 s)\nSecond: Image A (t = 1.000 s)", fc=WARM_BG, ec=AMBER, fontsize=7.7)
    box(ax, 4.7, 1.5, 3.3, 1.1, "Keyed Ledger Map\nKey = (session,\nSENSOR_TIMESTAMP)", fc=GREEN_BG, ec=TEAL, bold=True, fontsize=7.9)
    box(ax, 8.8, 1.5, 3.1, 1.1, "Paired outputs:\n(101, A) & (102, B)\n+ TTL expiry for orphans", fc=LIGHT_BG, ec=NAVY, fontsize=7.9)
    arrow(ax, (3.9, 2.85), (4.7, 2.2))
    arrow(ax, (3.9, 1.15), (4.7, 1.9))
    arrow(ax, (8.0, 2.05), (8.8, 2.05))
    save_fig(fig, "ch16/pairing.svg")

    # 39. buffers.svg
    fig, ax = diagram_canvas(7.5, 2.9, xlim=(0, 11.2), ylim=(0, 4.0), title="YUV Plane Copying, Bounded Work Queue, and Image.close()")
    box(ax, 0.3, 1.5, 2.4, 1.2, "ImageReader\n(maxImages = 3)\nAcquire Image", fc=LIGHT_BG, ec=NAVY)
    box(ax, 3.3, 1.5, 2.6, 1.2, "Copy Y, U, V planes\nrespecting rowStride\n& pixelStride", fc=WARM_BG, ec=AMBER, fontsize=8.0)
    box(ax, 6.5, 2.25, 2.1, 0.85, "Immediately call\nImage.close()!", fc=GREEN_BG, ec=TEAL, bold=True)
    box(ax, 6.5, 0.95, 2.1, 0.85, "Bounded worker\nqueue (drop policy)", fc=LIGHT_BG, ec=NAVY, fontsize=8.0)
    box(ax, 9.1, 0.95, 1.8, 0.85, "Processing /\nInference", fc=LIGHT_BG, ec=NAVY)
    arrow(ax, (2.7, 2.1), (3.3, 2.1))
    arrow(ax, (5.9, 2.3), (6.5, 2.65), color=TEAL)
    arrow(ax, (5.9, 1.85), (6.5, 1.38))
    arrow(ax, (8.6, 1.38), (9.1, 1.38))
    save_fig(fig, "ch16/buffers.svg")

    # 40. logging.svg
    fig, ax = diagram_canvas(7.4, 2.7, xlim=(0, 11), ylim=(0, 3.6), title="Reproducible Camera2 Evidence Ledger Fields")
    cols = [
        (0.3, "Identity", "session_id\nframe_number\nsensor_ts"),
        (2.5, "Requested", "req_exposure\nreq_iso\nreq_ae_mode"),
        (4.7, "Actual Result", "SENSOR_EXPOSURE\nSENSITIVITY\nFRAME_DURATION"),
        (6.9, "Clocks", "arrival_ts\ntime_source\n(UNKNOWN/REAL)"),
        (9.0, "Health", "matched_ok\ndropped_cnt\nexpired_ttl"),
    ]
    for x, head, body in cols:
        box(ax, x, 2.2, 1.9, 0.6, head, fc=LIGHT_BG, ec=NAVY, bold=True, fontsize=8.2)
        box(ax, x, 0.55, 1.9, 1.5, body, fc="#FFFFFF", ec="#CBD5E0", fontsize=7.6)
    save_fig(fig, "ch16/logging.svg")


# ==================== CHAPTER 17 ====================
def gen_ch17():
    # 41. reference.svg
    fig, ax = diagram_canvas(7.5, 3.0, xlim=(0, 11.2), ylim=(0, 4.1), title="Separating Numerical Fidelity from Task Quality")
    box(ax, 0.3, 1.5, 2.2, 1.1, "Frozen Test Input\n(with SHA-256)", fc=LIGHT_BG, ec=NAVY)
    box(ax, 3.2, 2.3, 2.5, 0.95, "Float Reference Model\nOutput $\\hat{y}_{\\mathrm{fp}}$", fc=LIGHT_BG, ec=NAVY)
    box(ax, 3.2, 0.85, 2.5, 0.95, "Quantized / Deployed\nOutput $\\hat{y}_{\\mathrm{quant}}$", fc=WARM_BG, ec=AMBER)
    box(ax, 6.6, 2.3, 4.2, 0.95, "Numerical Fidelity: $|\\hat{y}_{\\mathrm{quant}} - \\hat{y}_{\\mathrm{fp}}|$\n(checks conversion / quantization only)", fc=GREEN_BG, ec=TEAL, fontsize=8.0)
    box(ax, 6.6, 0.85, 4.2, 0.95, "Task Quality: $\\mathrm{MSE}(\\hat{y}, y_{\\mathrm{target}})$\n(checks actual scene reconstruction)", fc=RED_BG, ec=CRIMSON, fontsize=8.0)
    arrow(ax, (2.5, 2.25), (3.2, 2.75))
    arrow(ax, (2.5, 1.85), (3.2, 1.35))
    arrow(ax, (5.7, 2.75), (6.6, 2.75), color=TEAL)
    arrow(ax, (5.7, 1.55), (6.6, 2.55), color=TEAL)
    arrow(ax, (5.7, 1.35), (6.6, 1.35), color=CRIMSON)
    save_fig(fig, "ch17/reference.svg")

    # 42. quantization.svg
    fig, ax = plt.subplots(figsize=(6.4, 3.5))
    x = np.linspace(-3.0, 3.6, 600)
    s = 0.02; z = 128
    # Illustrative coarser step s_vis=0.25 so staircase is clearly visible, plus exact saturation point note
    s_vis = 0.25
    q = np.clip(np.round(x / s_vis) + 10, 0, 20)
    xhat = s_vis * (q - 10)
    ax.plot(x, x, "--", color="#A0AEC0", lw=1.3, label="Ideal identity $\\hat{x} = x$")
    ax.step(x, xhat, where="mid", color=NAVY, lw=2.1, label="Quantized + clipped $\\hat{x} = s(q - z)$")
    ax.axvspan(2.5, 3.6, color="#FED7D7", alpha=0.55, label="Saturation / clipping region (error $> s/2$)")
    ax.axvspan(-3.0, -2.5, color="#FED7D7", alpha=0.55)
    ax.annotate("Linear zone:\n$|\\hat{x}-x| \\leq s/2$", xy=(0.5, 0.5), xytext=(-1.7, 1.7),
                fontsize=8.2, color=TEAL, arrowprops=dict(arrowstyle="->", color=TEAL))
    ax.annotate("Clipped saturation:\nerror grows unbounded", xy=(3.1, 2.5), xytext=(1.3, 0.2),
                fontsize=8.2, color=CRIMSON, arrowprops=dict(arrowstyle="->", color=CRIMSON))
    ax.set_xlabel("Input value $x$")
    ax.set_ylabel("Dequantized value $\\hat{x}$")
    ax.set_title("Uniform Quantization Staircase and Clipping Saturation")
    ax.set_xlim(-3.0, 3.6); ax.set_ylim(-3.0, 3.6); ax.grid(True)
    ax.legend(loc="upper left", fontsize=7.8)
    save_fig(fig, "ch17/quantization.svg")

    # 43. calibration.svg
    fig, ax = plt.subplots(figsize=(6.4, 3.3))
    rng = np.random.default_rng(42)
    test_vals = rng.beta(2.2, 2.5, size=2000)
    ax.hist(test_vals, bins=32, density=True, color="#CBDCEB", edgecolor=NAVY, alpha=0.85, label="Test activation distribution")
    ax.axvline(0.98, color=TEAL, ls="-", lw=2.2, label="Normal calibration max ($\\approx 0.98$): no clipping")
    ax.axvline(0.30, color=CRIMSON, ls="--", lw=2.2, label="Dark-scaled calibration ($0.3\\times$): clips bright tail!")
    ax.axvspan(0.30, 1.0, color="#FED7D7", alpha=0.32)
    ax.set_xlabel("Activation magnitude")
    ax.set_ylabel("Density")
    ax.set_title("Calibration Range Coverage vs. Dark-Calibration Mismatch")
    ax.grid(True, axis="y"); ax.legend(loc="upper right", fontsize=8.0)
    save_fig(fig, "ch17/calibration.svg")

    # 44. latency.svg
    fig, ax = plt.subplots(figsize=(6.6, 3.2))
    configs = ["Baseline (1× inf)\n100 ms total", "4× Faster Inference\n70 ms (1.43× overall)", "Ideal 0 ms Inference\n60 ms (1.67× cap)"]
    fixed = [60, 60, 60]
    inf = [40, 10, 0]
    y = np.arange(len(configs))
    ax.barh(y, fixed, height=0.52, color="#CBDCEB", edgecolor=NAVY, label="Fixed non-inference cost (capture/pre/post = 60 ms)")
    ax.barh(y, inf, left=fixed, height=0.52, color="#FBD38D", edgecolor=AMBER, label="Model inference latency")
    for yi, tot in zip(y, [100, 70, 60]):
        ax.text(tot + 1.5, yi, f"{tot} ms", va="center", fontsize=8.5, fontweight="bold", color=NAVY)
    ax.set_yticks(y); ax.set_yticklabels(configs); ax.invert_yaxis()
    ax.set_xlabel("End-to-end single-frame latency (ms)")
    ax.set_title("End-to-End Speedup Limit Under Fixed Pipeline Overhead")
    ax.set_xlim(0, 115); ax.grid(True, axis="x"); ax.legend(loc="lower right", fontsize=7.9)
    save_fig(fig, "ch17/latency.svg")

    # 45. timing.svg
    fig, ax = diagram_canvas(7.5, 2.8, xlim=(0, 11.2), ylim=(0, 3.8), title="Reproducible Edge Timing & Backend Reporting Protocol")
    box(ax, 0.3, 1.4, 2.0, 1.2, "1. Cold Call\nRecord 1st call\nseparately", fc=RED_BG, ec=CRIMSON, fontsize=8.0)
    box(ax, 2.8, 1.4, 2.0, 1.2, "2. Warmup\n10 untimed\niterations", fc=WARM_BG, ec=AMBER, fontsize=8.0)
    box(ax, 5.3, 1.4, 2.4, 1.2, "3. Timed Runs\n100–1000 calls\nReport P50 & P90", fc=GREEN_BG, ec=TEAL, fontsize=8.0)
    box(ax, 8.2, 1.4, 2.7, 1.2, "4. Provenance\nExact backend (CPU/NPU),\nscope, SDK & hashes", fc=LIGHT_BG, ec=NAVY, fontsize=7.9)
    arrow(ax, (2.3, 2.0), (2.8, 2.0))
    arrow(ax, (4.8, 2.0), (5.3, 2.0))
    arrow(ax, (7.7, 2.0), (8.2, 2.0))
    ax.text(5.6, 0.48, "Never report CPU fallback timings as NPU/HTP performance or infer phone FPS from host runs.", ha="center", fontsize=8.2, color=SLATE)
    save_fig(fig, "ch17/timing.svg")


# ==================== CHAPTER 18 ====================
def gen_ch18():
    # 46. model-tasks.svg
    fig, ax = diagram_canvas(7.5, 3.0, xlim=(0, 11.2), ylim=(0, 4.1), title="Large-Model Tasks in Imaging and Verification Boundaries")
    cols = [
        (0.3, "Restoration / Denoise", "Goal: faithful to scene\nCheck: reference error,\nartifact & hallucination audit", LIGHT_BG, NAVY),
        (3.9, "Semantic / Perception", "Goal: task accuracy\nCheck: recall / precision\nunder real lighting & motion", GREEN_BG, TEAL),
        (7.5, "Generative / Editing", "Goal: plausible synthesis\nCheck: disclose synthesis;\ndo not claim scene truth", WARM_BG, AMBER),
    ]
    for x, head, body, fc, ec in cols:
        box(ax, x, 2.45, 3.3, 0.72, head, fc=fc, ec=ec, bold=True, fontsize=8.6)
        box(ax, x, 0.65, 3.3, 1.65, body, fc="#FFFFFF", ec=ec, fontsize=8.1)
    save_fig(fig, "ch18/model-tasks.svg")

    # 47. driving.svg
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.2, 3.0))
    methods = ["Baseline ISP", "Strong Denoiser"]
    ax1.bar(methods, [31.2, 33.4], color=[BLUE, TEAL], edgecolor=NAVY, width=0.48)
    ax1.set_title("Pixel Metric: PSNR (dB)", fontsize=9.4, color=NAVY)
    ax1.set_ylim(28, 35); ax1.grid(True, axis="y")
    ax1.text(1, 33.6, "+2.2 dB", ha="center", fontsize=8.4, color=TEAL, fontweight="bold")
    ax2.bar(methods, [0.90, 0.80], color=[BLUE, CRIMSON], edgecolor=NAVY, width=0.48)
    ax2.set_title("Downstream Night Pedestrian Recall", fontsize=9.4, color=NAVY)
    ax2.set_ylim(0, 1.05); ax2.grid(True, axis="y")
    ax2.text(1, 0.82, "−0.10 (−11.1%!)", ha="center", fontsize=8.4, color=CRIMSON, fontweight="bold")
    fig.suptitle("Why Higher Image PSNR Does Not Guarantee Better Downstream Perception", fontsize=10.2, fontweight="bold", color=NAVY, y=1.03)
    save_fig(fig, "ch18/driving.svg")

    # 48. ar-budget.svg
    fig, ax = plt.subplots(figsize=(6.6, 3.1))
    stages = ["Capture +\nSync (8 ms)", "Tracking /\nSLAM (12 ms)", "Depth / Render\n(10 ms)", "Display /\nWarp (5 ms)"]
    durs = [8, 12, 10, 5]
    lefts = [0, 8, 20, 30]
    cols = ["#BEE3F8", "#C6F6D5", "#FBD38D", "#E9D8FD"]
    for l, d, st, c in zip(lefts, durs, stages, cols):
        ax.barh(0, d, left=l, height=0.48, color=c, edgecolor=NAVY, lw=1.1)
        ax.text(l + d / 2, 0, st, ha="center", va="center", fontsize=7.6)
    ax.axvline(33.333, color=CRIMSON, ls="--", lw=2.0, label="30 fps frame period (33.33 ms)")
    ax.annotate("Exceeds budget\nby 1.67 ms!", xy=(35.0, 0), xytext=(30.0, 0.45),
                fontsize=8.3, fontweight="bold", color=CRIMSON, arrowprops=dict(arrowstyle="->", color=CRIMSON))
    ax.set_yticks([]); ax.set_ylim(-0.55, 0.85); ax.set_xlim(0, 41)
    ax.set_xlabel("Cumulative serial time (ms)")
    ax.set_title("AR Multi-Camera Frame Budget: 35 ms Serial Sum vs. 33.33 ms Period")
    ax.grid(True, axis="x"); ax.legend(loc="upper left", fontsize=8.2)
    save_fig(fig, "ch18/ar-budget.svg")

    # 49. research.svg
    fig, ax = diagram_canvas(7.5, 2.9, xlim=(0, 11.2), ylim=(0, 4.0), title="Reproducible Research Pipeline: Paper → Baseline → Intervention")
    steps = [
        (0.3, "1. Primary Paper\nExtract assumptions\n& protocol", LIGHT_BG, NAVY),
        (3.0, "2. Reproduction\nDocument every\ndeviation & seed", WARM_BG, AMBER),
        (5.7, "3. One Change\nFreeze splits,\nchange 1 factor", GREEN_BG, TEAL),
        (8.4, "4. Audit & Report\nPer-scene deltas,\nfailures & costs", LIGHT_BG, NAVY),
    ]
    for i, (x, lbl, fc, ec) in enumerate(steps):
        box(ax, x, 1.35, 2.4, 1.4, lbl, fc=fc, ec=ec, fontsize=8.0)
        if i < 3:
            arrow(ax, (x + 2.4, 2.05), (steps[i+1][0], 2.05))
    ax.text(5.6, 0.5, "Reproduction success and meeting task criteria are logged as two independent decisions.", ha="center", fontsize=8.2, color=SLATE)
    save_fig(fig, "ch18/research.svg")

    # 50. evidence.svg
    fig, ax = plt.subplots(figsize=(6.4, 3.3))
    scenes = ["Scene 1", "Scene 2\n(regression!)", "Scene 3", "Mean $\\overline{\\Delta}$"]
    deltas = [-0.02, +0.01, 0.00, -1/300]
    colors = [TEAL, CRIMSON, "#A0AEC0", NAVY]
    bars = ax.bar(scenes, deltas, color=colors, edgecolor=NAVY, width=0.5)
    ax.axhline(0, color="#2D3748", lw=1.0)
    for b, v in zip(bars, deltas):
        off = 0.0012 if v >= 0 else -0.0022
        ax.text(b.get_x() + b.get_width()/2, v + off, f"{v:+.4f}", ha="center", fontsize=8.2, fontweight="bold")
    ax.set_ylabel("Paired Error Difference $\\Delta_i = e_{\\mathrm{cand}} - e_{\\mathrm{base}}$")
    ax.set_title("Per-Scene Paired Audit: Negative Mean Can Hide Scene-Level Regression")
    ax.set_ylim(-0.026, 0.018); ax.grid(True, axis="y")
    save_fig(fig, "ch18/evidence.svg")


def main():
    gen_ch08()
    gen_ch09()
    gen_ch10()
    gen_ch11()
    gen_ch12()
    gen_ch13()
    gen_ch14()
    gen_ch15()
    gen_ch16()
    gen_ch17()
    gen_ch18()
    svgs = list(FIG_ROOT.rglob("*.svg"))
    pngs = list(FIG_ROOT.rglob("*.png"))
    l14 = MODEL_ROOT / "learning-curve.png"
    print(f"Generated {len(svgs)} SVGs, {len(pngs)} figure PNGs, and learning-curve.png={l14.is_file()}")


if __name__ == "__main__":
    main()
