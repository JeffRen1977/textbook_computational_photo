#!/usr/bin/env python3
"""Render Mermaid flowchart diagrams (LR / TD / TB) to crisp publication-grade PNGs."""
from collections import defaultdict, deque
import os
from pathlib import Path
import re
import textwrap

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib-cache")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch


NODE_RE = re.compile(r'([A-Za-z0-9_]+)\s*\[\s*(?:"([^"]+)"|([^\]]+))\s*\]')
EDGE_RE = re.compile(
    r'([A-Za-z0-9_]+(?:\s*\[\s*(?:"[^"]+"|[^\]]+)\s*\])?)'
    r'\s*(-->|-\.->)\s*'
    r'(?:\|\s*(?:"([^"]+)"|([^|]+))\s*\|\s*)?'
    r'([A-Za-z0-9_]+(?:\s*\[\s*(?:"[^"]+"|[^\]]+)\s*\])?)'
)


def parse_mermaid(code: str):
    lines = [ln.strip() for ln in code.strip().splitlines() if ln.strip() and not ln.strip().startswith("%%")]
    direction = "LR"
    if lines and lines[0].lower().startswith(("flowchart", "graph")):
        parts = lines[0].split()
        if len(parts) > 1:
            direction = parts[1].upper()
        lines = lines[1:]

    nodes = {}
    node_order = []
    edges = []

    def register_node(token: str):
        m = NODE_RE.fullmatch(token.strip())
        if m:
            nid = m.group(1)
            raw = (m.group(2) if m.group(2) is not None else m.group(3)).strip()
            label = raw.replace("<br/>", "\n").replace("<br>", "\n")
            if nid not in nodes:
                node_order.append(nid)
            nodes[nid] = label
            return nid
        nid = token.strip()
        if nid not in nodes:
            node_order.append(nid)
            nodes[nid] = nid
        return nid

    for line in lines:
        if "-->" in line or "-.->" in line:
            pos = 0
            cur_src = None
            while True:
                m = EDGE_RE.search(line, pos)
                if not m:
                    break
                src = register_node(m.group(1)) if cur_src is None else cur_src
                arrow = m.group(2)
                elabel = (m.group(3) or m.group(4) or "").replace("<br/>", "\n").replace("<br>", "\n").strip()
                dst = register_node(m.group(5))
                edges.append((src, dst, arrow == "-.->", elabel))
                cur_src = dst
                pos = m.start(5)
                rest = line[m.end():].lstrip()
                if not rest.startswith(("-->", "-.->")):
                    break
        else:
            if NODE_RE.fullmatch(line):
                register_node(line)

    return direction, node_order, nodes, edges


def wrap_label(label: str, max_chars: int = 20) -> str:
    wrapped = []
    for part in label.split("\n"):
        part = part.strip()
        if not part:
            continue
        lines = textwrap.wrap(part, width=max_chars, break_long_words=False)
        wrapped.extend(lines or [part])
    return "\n".join(wrapped)


def assign_layers(node_order, edges):
    solid_adj = defaultdict(list)
    solid_indeg = {n: 0 for n in node_order}
    for u, v, dashed, _ in edges:
        if not dashed and u != v:
            solid_adj[u].append(v)
            solid_indeg[v] += 1

    visited, in_stack = set(), set()
    dag_adj = defaultdict(list)
    dag_indeg = {n: 0 for n in node_order}

    def dfs(u):
        visited.add(u)
        in_stack.add(u)
        for v in solid_adj[u]:
            if v in in_stack:
                continue
            dag_adj[u].append(v)
            dag_indeg[v] += 1
            if v not in visited:
                dfs(v)
        in_stack.remove(u)

    roots = [n for n in node_order if solid_indeg[n] == 0] or [node_order[0]]
    for r in roots:
        if r not in visited:
            dfs(r)
    for n in node_order:
        if n not in visited:
            dfs(n)

    layer = {n: 0 for n in node_order}
    q = deque([n for n in node_order if dag_indeg[n] == 0])
    indeg_copy = dict(dag_indeg)
    while q:
        u = q.popleft()
        for v in dag_adj[u]:
            layer[v] = max(layer[v], layer[u] + 1)
            indeg_copy[v] -= 1
            if indeg_copy[v] == 0:
                q.append(v)

    solid_nodes = {u for u, v, d, _ in edges if not d} | {v for u, v, d, _ in edges if not d}
    for n in node_order:
        if n not in solid_nodes:
            targets = [v for u, v, _, _ in edges if u == n and v in solid_nodes]
            sources = [u for u, v, _, _ in edges if v == n and u in solid_nodes]
            if targets and not sources:
                layer[n] = max(0, min(layer[t] for t in targets) - 1) if len(targets) == 1 else int(sum(layer[t] for t in targets) / len(targets))
            elif sources and not targets:
                layer[n] = int(sum(layer[s] for s in sources) / len(sources))
            elif sources and targets:
                layer[n] = int(sum(layer[s] for s in sources + targets) / len(sources + targets))

    return layer, solid_nodes


def render_mermaid(code: str, dest: Path, dpi: int = 220) -> str:
    direction, node_order, nodes, edges = parse_mermaid(code)
    if not node_order:
        raise ValueError("Empty Mermaid diagram")

    is_vertical = direction in ("TD", "TB")
    layer, solid_nodes = assign_layers(node_order, edges)
    max_layer = max(layer.values(), default=0)

    by_layer = defaultdict(list)
    aux_nodes = []
    for n in node_order:
        if not is_vertical and n not in solid_nodes and len(solid_nodes) > 0:
            aux_nodes.append(n)
        else:
            by_layer[layer[n]].append(n)

    wrap_w = 18 if (not is_vertical and max_layer >= 5) else (22 if not is_vertical else 36)
    wrapped = {n: wrap_label(nodes[n], max_chars=wrap_w) for n in node_order}
    box_w, box_h = {}, {}
    for n, txt in wrapped.items():
        lines = txt.splitlines()
        max_len = max((len(l) for l in lines), default=8)
        if not is_vertical:
            w = max(1.85, 0.112 * max_len + 0.56)
            h = max(0.74, 0.27 * len(lines) + 0.34)
        else:
            w = max(3.0, min(5.4, 0.105 * max_len + 0.65))
            h = max(0.66, 0.27 * len(lines) + 0.32)
        box_w[n] = w
        box_h[n] = h

    coords = {}
    if not is_vertical:
        # Per-gap horizontal spacing: wider where labeled edges cross
        y_gap = 0.48
        layer_x = {}
        x_cursor = 0.0
        for lyr in range(max_layer + 1):
            ns = by_layer[lyr]
            col_w = max((box_w[n] for n in ns), default=1.9)
            layer_x[lyr] = x_cursor + col_w / 2.0
            # Check if any edge from this layer to next has a label
            has_lbl = any(
                el and layer[u] == lyr and layer[v] == lyr + 1
                for u, v, _, el in edges
            )
            gap = 1.45 if has_lbl else 0.58
            x_cursor += col_w + gap

        min_main_y = 0.0
        for lyr in range(max_layer + 1):
            ns = by_layer[lyr]
            if not ns:
                continue
            total_h = sum(box_h[n] for n in ns) + y_gap * (len(ns) - 1)
            y_top = total_h / 2.0
            for n in ns:
                cy = y_top - box_h[n] / 2.0
                coords[n] = (layer_x[lyr], cy)
                min_main_y = min(min_main_y, cy - box_h[n] / 2.0)
                y_top -= box_h[n] + y_gap

        if aux_nodes:
            has_aux_lbl = any(el and (u in aux_nodes or v in aux_nodes) for u, v, _, el in edges)
            aux_y = min_main_y - (1.45 if has_aux_lbl else 1.05) - max(box_h[n] for n in aux_nodes) / 2.0
            desired = []
            for n in aux_nodes:
                nbrs = [v for u, v, _, _ in edges if u == n and v in coords] + [u for u, v, _, _ in edges if v == n and u in coords]
                tx = sum(coords[m][0] for m in nbrs) / len(nbrs) if nbrs else x_cursor / 2.0
                desired.append((tx, n))
            desired.sort(key=lambda t: t[0])
            placed_x = []
            for tx, n in desired:
                cx = tx
                if placed_x:
                    prev_x, prev_n = placed_x[-1]
                    min_x = prev_x + box_w[prev_n] / 2.0 + box_w[n] / 2.0 + 0.75
                    cx = max(cx, min_x)
                placed_x.append((cx, n))
                coords[n] = (cx, aux_y)
    else:
        y_gap = 0.62
        x_gap = 0.60
        y_cursor = 0.0
        for lyr in range(max_layer + 1):
            ns = by_layer[lyr]
            if not ns:
                continue
            row_h = max(box_h[n] for n in ns)
            total_w = sum(box_w[n] for n in ns) + x_gap * (len(ns) - 1)
            x_left = -total_w / 2.0
            cy = y_cursor - row_h / 2.0
            for n in ns:
                cx = x_left + box_w[n] / 2.0
                coords[n] = (cx, cy)
                x_left += box_w[n] + x_gap
            y_cursor -= row_h + y_gap

    xs_min = min(coords[n][0] - box_w[n] / 2.0 for n in node_order) - 0.65
    xs_max = max(coords[n][0] + box_w[n] / 2.0 for n in node_order) + 0.65
    ys_min = min(coords[n][1] - box_h[n] / 2.0 for n in node_order) - 0.85
    ys_max = max(coords[n][1] + box_h[n] / 2.0 for n in node_order) + 0.95

    span_x = xs_max - xs_min
    span_y = ys_max - ys_min
    # Keep 1 data unit = ~0.85..1.0 inches, capping figure width at 13.5 in (with crisp scaled fonts)
    unit_in = min(0.95, 13.5 / max(span_x, 1.0))
    fig_w = max(5.4, span_x * unit_in)
    fig_h = max(2.2, span_y * unit_in)
    font_pt = max(6.8, 9.2 * unit_in)
    edge_pt = max(6.0, 7.6 * unit_in)

    fig, ax = plt.subplots(figsize=(fig_w, fig_h), dpi=dpi)
    ax.set_xlim(xs_min, xs_max)
    ax.set_ylim(ys_min, ys_max)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.patch.set_facecolor("white")

    # Draw boxes
    for n in node_order:
        cx, cy = coords[n]
        w, h = box_w[n], box_h[n]
        is_aux = (not is_vertical) and (n in aux_nodes)
        fc = "#F4F7FA" if not is_aux else "#FFF9EE"
        ec = "#1B4965" if not is_aux else "#A86A1F"
        ls = "-" if not is_aux else "--"
        patch = FancyBboxPatch(
            (cx - w / 2.0, cy - h / 2.0), w, h,
            boxstyle="round,pad=0.04,rounding_size=0.10",
            facecolor=fc, edgecolor=ec, linewidth=1.3, linestyle=ls, zorder=3
        )
        ax.add_patch(patch)
        ax.text(
            cx, cy, wrapped[n],
            ha="center", va="center",
            fontsize=font_pt, color="#102A43", family="DejaVu Sans",
            linespacing=1.22, zorder=4
        )

    # Detect bidirectional pairs so we curve them apart cleanly
    edge_pairs = {(u, v) for u, v, _, _ in edges}

    for u, v, dashed, elabel in edges:
        x1, y1 = coords[u]
        x2, y2 = coords[v]
        w1, h1 = box_w[u], box_h[u]
        w2, h2 = box_w[v], box_h[v]
        color = "#5C6F82" if dashed else "#1B4965"
        style = (0, (4, 3)) if dashed else "-"
        is_bidir = (v, u) in edge_pairs

        rad = 0.0
        lbl_dx, lbl_dy = 0.0, 0.0
        if not is_vertical:
            forward_col = (layer.get(v, 0) == layer.get(u, 0) + 1) and x2 - x1 > (w1 + w2) / 2.0
            if forward_col and abs(y1 - y2) >= 0.15 and v not in aux_nodes and u not in aux_nodes:
                # Adjacent columns at different heights: straight right-edge -> left-edge link
                p1 = (x1 + w1 / 2.0 + 0.05, y1)
                p2 = (x2 - w2 / 2.0 - 0.05, y2)
                lbl_dy = 0.2
            elif abs(y1 - y2) < 0.15 and x2 > x1:
                if layer[v] - layer[u] > 1:
                    # Skip edge over intermediate box(es): connect top-to-top
                    p1 = (x1, y1 + h1 / 2.0 + 0.05)
                    p2 = (x2, y2 + h2 / 2.0 + 0.05)
                    rad = -0.24
                else:
                    p1 = (x1 + w1 / 2.0 + 0.05, y1)
                    p2 = (x2 - w2 / 2.0 - 0.05, y2)
                    lbl_dy = 0.24
            elif x2 < x1 - 0.1 and abs(y1 - y2) < 0.35:
                p1 = (x1, y1 - h1 / 2.0 - 0.05)
                p2 = (x2, y2 - h2 / 2.0 - 0.05)
                rad = -0.24
            elif y1 < y2 - 0.35:
                off = 0.35 if is_bidir else 0.0
                p1 = (x1 + off, y1 + h1 / 2.0 + 0.05)
                p2 = (x2 + off, y2 - h2 / 2.0 - 0.05)
                if is_bidir:
                    rad = 0.26
                    lbl_dx = 0.62
                elif abs(x2 - x1) > 1.5:
                    rad = 0.12 if x2 > x1 else -0.12
                    lbl_dx = 0.35 if x2 > x1 else -0.45
            elif y1 > y2 + 0.35:
                if x2 > x1 + 0.35 and (v not in aux_nodes):
                    p1 = (x1 + w1 / 2.0 + 0.05, y1)
                    p2 = (x2 - w2 / 2.0 - 0.05, y2)
                else:
                    off = -0.35 if is_bidir else 0.0
                    p1 = (x1 + off, y1 - h1 / 2.0 - 0.05)
                    p2 = (x2 + off, y2 + h2 / 2.0 + 0.05)
                    if is_bidir:
                        rad = 0.26
                        lbl_dx = -0.55
                    elif abs(x2 - x1) > 1.5:
                        rad = -0.10 if x2 > x1 else 0.10
            else:
                p1 = (x1 + w1 / 2.0 + 0.05, y1) if x2 >= x1 else (x1 - w1 / 2.0 - 0.05, y1)
                p2 = (x2 - w2 / 2.0 - 0.05, y2) if x2 >= x1 else (x2 + w2 / 2.0 + 0.05, y2)
        else:
            if y2 < y1 - 0.1:
                p1 = (x1, y1 - h1 / 2.0 - 0.05)
                p2 = (x2, y2 + h2 / 2.0 + 0.05)
            elif y2 > y1 + 0.1:
                p1 = (x1 + w1 / 2.0 + 0.05, y1)
                p2 = (x2 + w2 / 2.0 + 0.05, y2)
                rad = -0.35
            else:
                p1 = (x1 + w1 / 2.0 + 0.05, y1) if x2 > x1 else (x1 - w1 / 2.0 - 0.05, y1)
                p2 = (x2 - w2 / 2.0 - 0.05, y2) if x2 > x1 else (x2 + w2 / 2.0 + 0.05, y2)

        arrow = FancyArrowPatch(
            p1, p2,
            connectionstyle=f"arc3,rad={rad}",
            arrowstyle="-|>,head_length=5.5,head_width=3.2",
            color=color, linewidth=1.25, linestyle=style, zorder=2, clip_on=False
        )
        ax.add_patch(arrow)

        if elabel:
            mx = (p1[0] + p2[0]) / 2.0 + lbl_dx
            my = (p1[1] + p2[1]) / 2.0 + lbl_dy
            if rad != 0.0 and not is_bidir:
                dx, dy = p2[0] - p1[0], p2[1] - p1[1]
                mx += -dy * rad * 0.45
                my += dx * rad * 0.45
            ax.text(
                mx, my, wrap_label(elabel, 16),
                ha="center", va="center", fontsize=edge_pt, color="#243B53",
                bbox=dict(boxstyle="round,pad=0.14", facecolor="white", edgecolor="#D9E2EC", linewidth=0.5, alpha=0.95),
                zorder=5
            )

    dest.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(dest, dpi=dpi, bbox_inches="tight", pad_inches=0.14, facecolor="white")
    plt.close(fig)

    summary_nodes = "; ".join(nodes[n].replace("\n", " ") for n in node_order[:6])
    return f"Flowchart diagram: {summary_nodes}"


if __name__ == "__main__":
    ch_dir = Path(__file__).resolve().parents[1] / "chapters"
    out_dir = Path("/tmp/test_mermaids")
    out_dir.mkdir(parents=True, exist_ok=True)
    count = 0
    for f in sorted(ch_dir.glob("*.md")):
        for i, m in enumerate(re.finditer(r"```mermaid\n(.*?)```", f.read_text(), re.S), 1):
            dest = out_dir / f"{f.name[:10].replace(' ', '_')}_{i}.png"
            render_mermaid(m.group(1), dest)
            count += 1
    print(f"Rendered {count} Mermaid diagrams to {out_dir}")
