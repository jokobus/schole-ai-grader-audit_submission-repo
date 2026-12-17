"""Shared helpers for analysis scripts: reference labels, tables (CSV/MD/LaTeX), and IEEE plots."""
import math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from grader_audit import labels, paths

# Colorblind-safe Okabe-Ito palette
PALETTE = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#000000"]


def reference(batch: str, reference_run: str | None = None, human_mode: str = "auto"):
    """Return (reference series, description).

    Priority:
      1. Explicit silver-standard AI run (--reference-run, e.g. for batch_all N=2,089).
      2. Majority vote when >=3 human raters exist (batch1 n=50).
      3. When 2 human raters exist (batch2): unanimous agreement subset if human_mode=='unanimous',
         named column if human_mode matches a rater, else first rater column (flagged not a full GT).
    """
    if reference_run:
        ai = labels.load_ai(batch)
        if reference_run not in ai.columns:
            raise SystemExit(f"reference run '{reference_run}' not found for {batch}")
        s = ai[reference_run].dropna()
        return s, f"validated silver standard '{reference_run}' (n={len(s)})"

    human = labels.load_human(batch)
    if human.shape[1] >= 3:
        return labels.human_majority(human).dropna(), f"majority of {human.shape[1]} human raters"
    if human.shape[1] == 2:
        c0, c1 = human.columns[0], human.columns[1]
        if human_mode == "unanimous":
            both = human[[c0, c1]].dropna()
            agree = both[both[c0] == both[c1]][c0]
            return agree, f"unanimous 2-rater human subset ({c0}=={c1}, n={len(agree)}/{len(both)})"
        if human_mode in human.columns:
            s = human[human_mode].dropna()
            return s, f"single human rater '{human_mode}' only (not a multi-rater ground truth)"
        return human[c0].dropna(), f"single human rater '{c0}' only (not a multi-rater ground truth)"
    if human.shape[1] == 1:
        col = human.columns[0]
        return human[col].dropna(), f"single human rater '{col}' only (not a multi-rater ground truth)"
    raise SystemExit(f"no human labels found for {batch}")


def _tex_escape(s: str) -> str:
    s = str(s)
    for old, new in [("\\", "\\textbackslash{}"), ("_", "\\_"), ("%", "\\%"), ("&", "\\&"), ("#", "\\#")]:
        s = s.replace(old, new)
    return s


def df_to_booktabs(df: pd.DataFrame, caption: str = "", label: str = "") -> str:
    cols = list(df.columns)
    align = "l" + "r" * max(0, len(cols) - 1)
    lines = ["\\begin{table}[t]", "\\centering", "\\small"]
    if caption:
        lines.append(f"\\caption{{{_tex_escape(caption)}}}")
    if label:
        lines.append(f"\\label{{{label}}}")
    lines.append(f"\\begin{{tabular}}{{{align}}}")
    lines.append("\\toprule")
    lines.append(" & ".join(_tex_escape(c) for c in cols) + " \\\\")
    lines.append("\\midrule")
    for _, row in df.iterrows():
        lines.append(" & ".join(_tex_escape(row[c]) for c in cols) + " \\\\")
    lines.append("\\bottomrule")
    lines.append("\\end{tabular}")
    lines.append("\\end{table}")
    return "\n".join(lines) + "\n"


def save_table(df: pd.DataFrame, name: str, title: str, note: str = "", label: str = ""):
    paths.RESULTS.mkdir(parents=True, exist_ok=True)
    paths.TABLES.mkdir(parents=True, exist_ok=True)
    df.to_csv(paths.TABLES / f"{name}.csv", index=False)
    md = f"# {title}\n\n{note}\n\n" + df.to_markdown(index=False)
    (paths.TABLES / f"{name}.md").write_text(md + "\n", encoding="utf-8")
    tex = df_to_booktabs(df, caption=f"{title}. {note}".strip(), label=label or f"tab:{name}")
    (paths.TABLES / f"{name}.tex").write_text(tex, encoding="utf-8")


def setup_ieee_plot(two_col: bool = True, height: float = 2.6):
    plt.rcParams.update({
        "font.family": "serif",
        "font.size": 8,
        "axes.titlesize": 8.5,
        "axes.labelsize": 8,
        "xtick.labelsize": 7.5,
        "ytick.labelsize": 7.5,
        "legend.fontsize": 7,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "figure.dpi": 150,
    })
    width = 7.0 if two_col else 3.45
    return width, height


def save_figure(fig, name: str, tight: bool = True):
    paths.FIGURES.mkdir(parents=True, exist_ok=True)
    if tight:
        fig.tight_layout()
    fig.savefig(paths.FIGURES / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(paths.FIGURES / f"{name}.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def fmt_ci(lo, hi):
    if lo != lo or hi != hi:
        return "[nan, nan]"
    return f"[{lo:.2f}, {hi:.2f}]"


def pretty_batch_title(batch: str) -> str:
    return {
        "batch1": "n=50 dev",
        "batch2": "n=50 held-out",
        "batch100": "n=100",
        "batch_all": "N=2,089",
    }.get(batch, batch)


def pretty_run_name(run: str, cfg: dict | None = None, short: bool = False) -> str:
    """Format an internal run ID cleanly for plots and tables without underscores/slugs."""
    r = str(run).strip()
    if r in ("r1", "r2", "r3"):
        return f"Rater {r[1:]}"
    if r.startswith("production__prod"):
        return "Production" if short else "Production (live)"

    parts = r.split("__")
    raw_model = parts[0]
    raw_prompt = parts[1] if len(parts) > 1 else ""

    if short:
        model_map = {
            "gemini-4-neon": "4 Neon",
            "gemini-3.5-flash": "3.5 Flash",
            "gemini-2.5-flash": "2.5 Flash",
            "ext-haiku-4.5": "Haiku 4.5",
            "ext-gemini-2.5": "2.5 (ext)",
            "ext-gpt-5-nano": "GPT-5 Nano",
            "ext-consensus": "Ext. Cons.",
        }
        prompt_map = {
            "untuned_baseline": "Mean.",
            "calibrated_gt": "Cal.",
            "conceptual": "Conc.",
            "loose_maryam": "Lenient",
            "standard": "Std.",
            "strict": "Strict",
            "multi_agent_indep_optref": "MA-opt",
            "multi_agent_indep_noref": "MA-noref",
            "multi_agent_reviewed": "MA-rev",
            "n2_audit": "Audit",
        }
    else:
        model_map = {
            "gemini-4-neon": "Gemini 4 Neon",
            "gemini-3.5-flash": "Gemini 3.5 Flash",
            "gemini-2.5-flash": "Gemini 2.5 Flash",
            "ext-haiku-4.5": "Haiku 4.5",
            "ext-gemini-2.5": "Gemini 2.5 (ext)",
            "ext-gpt-5-nano": "GPT-5 Nano (ext)",
            "ext-consensus": "Ext. Consensus",
        }
        prompt_map = {
            "untuned_baseline": "Meaning-first",
            "calibrated_gt": "Calibrated",
            "conceptual": "Conceptual",
            "loose_maryam": "Lenient rubric",
            "standard": "Standard rubric",
            "strict": "Strict rubric",
            "multi_agent_indep_optref": "Multi-agent (opt. ref)",
            "multi_agent_indep_noref": "Multi-agent (no ref)",
            "multi_agent_reviewed": "Multi-agent (reviewed)",
            "n2_audit": "Audit prompt",
        }

    mdl = model_map.get(raw_model, raw_model)
    prm = prompt_map.get(raw_prompt, raw_prompt.replace("_", " ").title() if raw_prompt else "")

    thk = (cfg or {}).get("thinking_level")
    thk_map = {"LOW": "Low", "MEDIUM": "Med", "MED": "Med", "HIGH": "High", "XHIGH": "XHigh"}
    thk_lbl = thk_map.get(str(thk).upper(), "") if thk else ""
    if not thk_lbl:
        low_r = r.lower()
        for tok, lbl in [("_xhigh", "XHigh"), ("_medium", "Med"), ("_med", "Med"), ("_high", "High"), ("_low", "Low")]:
            if tok in low_r:
                thk_lbl = lbl
                break

    temp = (cfg or {}).get("temperature")
    is_t0 = (temp == 0.0) or ("__t0.0" in r)
    tags: list[str] = []
    if thk_lbl:
        tags.append(thk_lbl)
    elif raw_model == "gemini-2.5-flash" and not short:
        tags.append("def.")
    if is_t0:
        tags.append("T=0.0")
    for k in (2, 3, 4, 5):
        if r.endswith(f"__run{k}"):
            tags.append(f"r{k}" if short else f"run{k}")
            break

    suffix = f" ({', '.join(tags)})" if tags else ""
    if not prm:
        return f"{mdl}{suffix}"
    sep = ": " if short else " \u2014 "
    return f"{mdl}{sep}{prm}{suffix}"


def _segments_intersect(
    a: tuple[float, float],
    b: tuple[float, float],
    c: tuple[float, float],
    d: tuple[float, float],
) -> bool:
    """Return True if closed 2D segments ab and cd intersect."""
    ax, ay = a
    bx, by = b
    cx, cy = c
    dx, dy = d
    if max(ax, bx) < min(cx, dx) or max(cx, dx) < min(ax, bx):
        return False
    if max(ay, by) < min(cy, dy) or max(cy, dy) < min(ay, by):
        return False

    def _orient(p: tuple[float, float], q: tuple[float, float], r: tuple[float, float]) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    def _on_seg(p: tuple[float, float], q: tuple[float, float], r: tuple[float, float]) -> bool:
        return min(p[0], r[0]) <= q[0] <= max(p[0], r[0]) and min(p[1], r[1]) <= q[1] <= max(p[1], r[1])

    o1, o2, o3, o4 = _orient(a, b, c), _orient(a, b, d), _orient(c, d, a), _orient(c, d, b)
    if (o1 > 0) != (o2 > 0) and (o3 > 0) != (o4 > 0):
        return True
    eps = 1e-9
    return (
        (abs(o1) <= eps and _on_seg(a, c, b))
        or (abs(o2) <= eps and _on_seg(a, d, b))
        or (abs(o3) <= eps and _on_seg(c, a, d))
        or (abs(o4) <= eps and _on_seg(c, b, d))
    )


def _seg_intersects_rect(
    p1: tuple[float, float],
    p2: tuple[float, float],
    rect: tuple[float, float, float, float],
) -> bool:
    """Return True if segment p1-p2 touches or passes through axis-aligned rect."""
    x0, y0, x1, y1 = rect
    if (x0 <= p1[0] <= x1 and y0 <= p1[1] <= y1) or (x0 <= p2[0] <= x1 and y0 <= p2[1] <= y1):
        return True
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return any(_segments_intersect(p1, p2, corners[i], corners[(i + 1) % 4]) for i in range(4))


def _point_seg_dist(qx: float, qy: float, x1: float, y1: float, x2: float, y2: float) -> float:
    """Minimum Euclidean distance from point (qx, qy) to segment (x1, y1)-(x2, y2)."""
    dx, dy = x2 - x1, y2 - y1
    denom = dx * dx + dy * dy
    if denom <= 1e-12:
        return math.hypot(qx - x1, qy - y1)
    t = max(0.0, min(1.0, ((qx - x1) * dx + (qy - y1) * dy) / denom))
    return math.hypot(qx - (x1 + t * dx), qy - (y1 + t * dy))


def place_annotations_clean(
    ax,
    items: list[tuple[float, float, str]],
    all_points: list[tuple[float, float]],
    xlim: tuple[float, float],
    ylim: tuple[float, float],
    fontsize: float = 5.6,
):
    """Place non-overlapping pill annotations within plot bounds using rendered pixel extents."""
    fig = ax.figure
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    fig.tight_layout()
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    ax_bb = ax.get_window_extent(renderer)
    leg = ax.get_legend()
    leg_bb = leg.get_window_extent(renderer) if (leg is not None and leg.get_visible()) else None
    pt_px = [ax.transData.transform((px, py)) for px, py in all_points]
    pt_to_px = fig.dpi / 72.0

    # Rich offset grid in display points including wider horizontal fan-out candidates
    xs = [0, 18, -18, 36, -36, 56, -56, 78, -78, 100, -100, 130, -130, 155, -155, 180, -180]
    ys = [16, -18, 0, 25, -25, 32, -34, 50, -50, 72, -72, 92, -92, -112]
    offsets = sorted([(dx, dy) for dx in xs for dy in ys if abs(dx) + abs(dy) >= 14],
                     key=lambda d: d[0] * d[0] + d[1] * d[1])

    pill_bbox = {"boxstyle": "round,pad=0.18", "facecolor": "white", "edgecolor": "#cccccc", "lw": 0.45, "alpha": 0.94}
    arrow_kw = {"arrowstyle": "->", "color": "#444444", "lw": 0.75, "shrinkA": 1, "shrinkB": 5}
    placed_bbs: list[tuple[float, float, float, float]] = []
    placed_arrows: list[tuple[float, float, float, float]] = []

    for px, py, lbl in items:
        px_disp, py_disp = ax.transData.transform((px, py))
        probe = ax.annotate(
            lbl, (px, py), xytext=(0, 0), textcoords="offset points",
            ha="center", va="center", fontsize=fontsize, bbox=pill_bbox,
        )
        fig.canvas.draw()
        probe_bb = probe.get_window_extent(renderer)
        w_px = float(probe_bb.width)
        h_px = float(probe_bb.height)
        probe.remove()

        best_cost = float("inf")
        best_xytext = offsets[0]
        best_rect = (px_disp - w_px / 2, py_disp - h_px / 2, px_disp + w_px / 2, py_disp + h_px / 2)
        best_arrow = (px_disp, py_disp, px_disp, py_disp)
        pad = 4.0

        for dx, dy in offsets:
            cx = px_disp + dx * pt_to_px
            cy = py_disp + dy * pt_to_px
            rx0, ry0, rx1, ry1 = cx - w_px / 2, cy - h_px / 2, cx + w_px / 2, cy + h_px / 2

            out_x = max(0.0, ax_bb.x0 + 4.0 - rx0) + max(0.0, rx1 - (ax_bb.x1 - 4.0))
            out_y = max(0.0, ax_bb.y0 + 4.0 - ry0) + max(0.0, ry1 - (ax_bb.y1 - 4.0))
            cost = 0.0015 * (dx * dx + dy * dy) + 800.0 * (out_x + out_y)

            if leg_bb is not None:
                lox = max(0.0, min(rx1 + pad, leg_bb.x1) - max(rx0 - pad, leg_bb.x0))
                loy = max(0.0, min(ry1 + pad, leg_bb.y1) - max(ry0 - pad, leg_bb.y0))
                if lox > 0 and loy > 0:
                    cost += 3000.0 + 30.0 * lox * loy

            for ox0, oy0, ox1, oy1 in placed_bbs:
                ox = max(0.0, min(rx1 + pad, ox1 + pad) - max(rx0 - pad, ox0 - pad))
                oy = max(0.0, min(ry1 + pad, oy1 + pad) - max(ry0 - pad, oy0 - pad))
                if ox > 0 and oy > 0:
                    cost += 8000.0 + 50.0 * ox * oy
                if _seg_intersects_rect((cx, cy), (px_disp, py_disp), (ox0 - 5.0, oy0 - 5.0, ox1 + 5.0, oy1 + 5.0)):
                    cost += 12000.0

            cand_rect_pad = (rx0 - 5.0, ry0 - 5.0, rx1 + 5.0, ry1 + 5.0)
            for ax0, ay0, ax1, ay1 in placed_arrows:
                if _segments_intersect((cx, cy), (px_disp, py_disp), (ax0, ay0), (ax1, ay1)):
                    cost += 12000.0
                if _seg_intersects_rect((ax0, ay0), (ax1, ay1), cand_rect_pad):
                    cost += 12000.0

            for qx, qy in pt_px:
                if (rx0 - 7.0) <= qx <= (rx1 + 7.0) and (ry0 - 7.0) <= qy <= (ry1 + 7.0):
                    cost += 400.0
                if math.hypot(qx - px_disp, qy - py_disp) > 2.0:
                    if _point_seg_dist(qx, qy, cx, cy, px_disp, py_disp) < 10.0:
                        cost += 650.0

            if cost < best_cost:
                best_cost = cost
                best_xytext = (dx, dy)
                best_rect = (rx0, ry0, rx1, ry1)
                best_arrow = (cx, cy, px_disp, py_disp)

        placed_bbs.append(best_rect)
        placed_arrows.append(best_arrow)
        ax.annotate(
            lbl, (px, py), xytext=best_xytext, textcoords="offset points",
            ha="center", va="center", fontsize=fontsize, bbox=pill_bbox, arrowprops=arrow_kw, zorder=5,
        )
