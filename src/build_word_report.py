"""Build Word project report from existing result CSVs (no new experiments)."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
EXT = OUT / "extensions"
ANA = OUT / "analysis"
FIG = ROOT / "reports" / "figures"
FIG.mkdir(parents=True, exist_ok=True)

method_summary = pd.read_csv(OUT / "method_summary_v1.csv")
rep_summary = pd.read_csv(OUT / "representation_summary_v1.csv")
winlen_summary = pd.read_csv(OUT / "window_length_summary_v1.csv")
main_query_results = pd.read_csv(OUT / "query_results_v1.csv")
case_study = pd.read_csv(OUT / "case_study_manifest_v1.csv")
ext_comp = pd.read_csv(EXT / "extension_method_comparison_v1.csv")
lbnew = pd.read_csv(EXT / "lb_new_summary_v1.csv")
lbkeogh_ea = pd.read_csv(EXT / "lb_keogh_ea_summary_v1.csv")
runtime = pd.read_csv(ANA / "runtime_tradeoff_summary_v1.csv")
winners = pd.read_csv(ANA / "query_runtime_winner_counts_v1.csv")

main_baseline_queries = main_query_results[main_query_results["method"] == "full_dtw"].copy()
main_group_counts = main_baseline_queries.groupby(["representation", "window_length"]).size()
main_queries_per_group = int(main_group_counts.iloc[0])
main_group_total = int(len(main_group_counts))
main_total_queries = int(len(main_baseline_queries))

extension_group_counts = ext_comp.groupby(["representation", "window_length"])["n_queries"].max()
extension_queries_per_group = int(extension_group_counts.iloc[0])
extension_total_queries = int(extension_group_counts.sum())

plt.rcParams.update({
    "figure.dpi": 140,
    "savefig.dpi": 160,
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
})

METHOD_COLORS = {
    "full_dtw": "#4C72B0",
    "lb_kim": "#DD8452",
    "lb_keogh": "#55A868",
    "lb_new": "#8172B2",
    "lb_keogh_ea": "#C44E52",
}


def _winner_count(rep, window_length, method):
    row = winners[
        (winners["representation"] == rep)
        & (winners["window_length"] == window_length)
        & (winners["method"] == method)
    ]
    if row.empty:
        return 0
    return int(row["n_query_wins"].iloc[0])


def _grouped_bar(ax, df, value_col, title, ylabel):
    reps = ["price_z", "ret_1d"]
    lengths = [20, 40, 60]
    methods = ["full_dtw", "lb_kim", "lb_keogh"]
    x = np.arange(len(lengths))
    width = 0.26
    for i, m in enumerate(methods):
        vals = []
        for L in lengths:
            sub = df[(df["method"] == m) & (df["window_length"] == L)]
            vals.append(float(sub[value_col].iloc[0]) if not sub.empty else np.nan)
        ax.bar(x + (i - 1) * width, vals, width, label=m, color=METHOD_COLORS[m])
    ax.set_xticks(x)
    ax.set_xticklabels([f"L={L}" for L in lengths])
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.legend(fontsize=8)


def fig_runtime():
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=False)
    for ax, rep in zip(axes, ["price_z", "ret_1d"]):
        sub = method_summary[method_summary["representation"] == rep]
        _grouped_bar(ax, sub, "avg_runtime_ms",
                     f"Avg total runtime — {rep}", "ms per query")
    fig.suptitle("Total runtime per method (lower is better)", fontweight="bold")
    fig.tight_layout()
    path = FIG / "fig_runtime_by_method.png"
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def fig_pruning():
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    for ax, rep in zip(axes, ["price_z", "ret_1d"]):
        sub = method_summary[method_summary["representation"] == rep]
        _grouped_bar(ax, sub, "avg_pruning_rate",
                     f"Pruning rate — {rep}", "fraction pruned")
        ax.set_ylim(0, 1.05)
    fig.suptitle("Pruning rate per method (higher is better)", fontweight="bold")
    fig.tight_layout()
    path = FIG / "fig_pruning_by_method.png"
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def fig_tightness():
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    for ax, rep in zip(axes, ["price_z", "ret_1d"]):
        sub = method_summary[(method_summary["representation"] == rep)
                             & (method_summary["method"] != "full_dtw")]
        lengths = [20, 40, 60]
        methods = ["lb_kim", "lb_keogh"]
        x = np.arange(len(lengths))
        width = 0.35
        for i, m in enumerate(methods):
            vals = [float(sub[(sub["method"] == m) & (sub["window_length"] == L)]
                          ["avg_lb_tightness"].iloc[0]) for L in lengths]
            ax.bar(x + (i - 0.5) * width, vals, width, label=m, color=METHOD_COLORS[m])
        ax.set_xticks(x)
        ax.set_xticklabels([f"L={L}" for L in lengths])
        ax.set_ylabel("tightness (LB / DTW)")
        ax.set_title(f"Bound tightness — {rep}")
        ax.set_ylim(0, 1)
        ax.legend(fontsize=8)
    fig.suptitle("Lower-bound tightness (closer to 1 = tighter)", fontweight="bold")
    fig.tight_layout()
    path = FIG / "fig_tightness_by_method.png"
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def fig_efficiency():
    fig, ax = plt.subplots(figsize=(8, 4))
    sub = method_summary[method_summary["method"] != "full_dtw"].copy()
    sub["label"] = sub["representation"] + " L=" + sub["window_length"].astype(str)
    labels = sub["label"].unique().tolist()
    methods = ["lb_kim", "lb_keogh"]
    x = np.arange(len(labels))
    width = 0.35
    for i, m in enumerate(methods):
        vals = []
        for lab in labels:
            rep, L = lab.split(" L=")
            r = sub[(sub["method"] == m) & (sub["representation"] == rep)
                    & (sub["window_length"] == int(L))]
            vals.append(float(r["efficiency_score"].iloc[0]) if not r.empty else 0)
        ax.bar(x + (i - 0.5) * width, vals, width, label=m, color=METHOD_COLORS[m])
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=30, ha="right")
    ax.set_ylabel("efficiency_score = pruning / lb_runtime_ms")
    ax.set_title("Efficiency score per group (higher is better)")
    ax.legend(fontsize=8)
    fig.tight_layout()
    path = FIG / "fig_efficiency_score.png"
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def fig_extensions():
    rows = ext_comp[["method", "representation", "window_length",
                     "avg_runtime_ms"]].copy()
    reps = ["price_z", "ret_1d"]
    lengths = [20, 40, 60]
    methods = ["full_dtw", "lb_kim", "lb_keogh", "lb_new", "lb_keogh_ea"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=False)
    for ax, rep in zip(axes, reps):
        x = np.arange(len(lengths))
        width = 0.16
        for i, m in enumerate(methods):
            vals = []
            for L in lengths:
                r = rows[(rows["method"] == m) & (rows["representation"] == rep)
                         & (rows["window_length"] == L)]
                vals.append(float(r["avg_runtime_ms"].iloc[0]) if not r.empty else np.nan)
            ax.bar(x + (i - 2) * width, vals, width, label=m, color=METHOD_COLORS[m])
        ax.set_xticks(x)
        ax.set_xticklabels([f"L={L}" for L in lengths])
        ax.set_ylabel("avg runtime (ms)")
        ax.set_title(f"Matched subset comparison — {rep}")
        ax.legend(fontsize=7, ncol=2)
    fig.suptitle(
        f"Runtime comparison on the appendix matched subset ({extension_queries_per_group} queries per group)",
        fontweight="bold",
    )
    fig.tight_layout()
    path = FIG / "fig_extensions_runtime.png"
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def fig_winners():
    fig, ax = plt.subplots(figsize=(8, 4))
    w = winners.copy()
    w["group"] = w["representation"] + " L=" + w["window_length"].astype(str)
    groups = w["group"].unique().tolist()
    methods = ["full_dtw", "lb_kim", "lb_keogh"]
    bottom = np.zeros(len(groups))
    for m in methods:
        vals = [int(w[(w["group"] == g) & (w["method"] == m)]["n_query_wins"].iloc[0])
                for g in groups]
        ax.bar(groups, vals, bottom=bottom, label=m, color=METHOD_COLORS[m])
        bottom += np.array(vals)
    ax.set_ylabel(f"number of per-query wins (out of {main_queries_per_group})")
    ax.set_title("Per-query runtime winners by group")
    ax.legend(fontsize=8)
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right")
    fig.tight_layout()
    path = FIG / "fig_query_winners.png"
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


figs = {
    "runtime": fig_runtime(),
    "pruning": fig_pruning(),
    "tightness": fig_tightness(),
    "efficiency": fig_efficiency(),
    "extensions": fig_extensions(),
    "winners": fig_winners(),
}


# ---------- Word document ----------
doc = Document()
styles = doc.styles
normal = styles["Normal"]
normal.font.name = "Calibri"
normal.font.size = Pt(11)

for section in doc.sections:
    section.top_margin = Cm(2)
    section.bottom_margin = Cm(2)
    section.left_margin = Cm(2.2)
    section.right_margin = Cm(2.2)


def add_heading(text, level=1):
    h = doc.add_heading(text, level=level)
    for run in h.runs:
        run.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)
    return h


def add_para(text, bold=False, italic=False, size=None):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.bold = bold
    run.italic = italic
    if size:
        run.font.size = Pt(size)
    return p


def add_bullets(items):
    for item in items:
        p = doc.add_paragraph(item, style="List Bullet")


def add_figure(path, caption):
    doc.add_picture(str(path), width=Inches(6.3))
    last = doc.paragraphs[-1]
    last.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = cap.add_run(caption)
    run.italic = True
    run.font.size = Pt(9)


def add_table(df, numeric_fmt=None):
    table = doc.add_table(rows=1, cols=len(df.columns))
    table.style = "Light Grid Accent 1"
    hdr = table.rows[0].cells
    for i, col in enumerate(df.columns):
        hdr[i].text = str(col)
        for p in hdr[i].paragraphs:
            for r in p.runs:
                r.bold = True
                r.font.size = Pt(9)
    for _, row in df.iterrows():
        cells = table.add_row().cells
        for i, col in enumerate(df.columns):
            v = row[col]
            if isinstance(v, float):
                if numeric_fmt and col in numeric_fmt:
                    cells[i].text = numeric_fmt[col].format(v)
                elif np.isnan(v):
                    cells[i].text = ""
                else:
                    cells[i].text = f"{v:.3f}"
            else:
                cells[i].text = str(v)
            for p in cells[i].paragraphs:
                for r in p.runs:
                    r.font.size = Pt(9)
            cells[i].vertical_alignment = WD_ALIGN_VERTICAL.CENTER


# ===== Title page =====
title = doc.add_paragraph()
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = title.add_run("Comparing the Effectiveness of Lower Bound Methods for "
                    "Similarity Search in Stock Time Series")
run.bold = True
run.font.size = Pt(20)
run.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)

sub = doc.add_paragraph()
sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
srun = sub.add_run("Project report — Dynamic Time Warping with LB_Kim, LB_Keogh, "
                   "LB_New, and LB_Keogh with early abandoning")
srun.italic = True
srun.font.size = Pt(12)

meta = doc.add_paragraph()
meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
meta.add_run("Version: v1   |   Dataset: 20 US/TH stocks, 5-year daily history\n")
meta.add_run(
    f"Main evaluation: {main_queries_per_group} queries/group across {main_group_total} groups "
    f"({main_total_queries} total)\n"
)
meta.add_run(
    f"Appendix extensions: matched subset of {extension_queries_per_group} queries/group "
    f"({extension_total_queries} total)"
)

doc.add_paragraph()

# ===== 1. Executive Summary =====
add_heading("1. Executive Summary", 1)
add_para(
    "This project measures how much Dynamic Time Warping (DTW) lower-bound methods "
    "can speed up similarity search over stock time-series windows without changing "
    "the retrieval results. The baseline is a constrained full DTW with a "
    "Sakoe-Chiba band. Two lower bounds, LB_Kim and a cascaded two-way LB_Keogh, "
    f"are evaluated head-to-head on {main_total_queries} main-query evaluations over "
    "the same 20-stock dataset covering US and Thai markets. Two paper-inspired "
    "extensions, LB_New and LB_Keogh with early abandoning, are reported separately "
    f"in the appendix on a matched subset of {extension_queries_per_group} queries "
    "per group so the runtime comparison stays fair."
)
add_para(
    f"Across all {main_total_queries} main queries, both main lower bounds preserve the top-1 and top-k "
    "agreement with full DTW. No correctness violation was observed. The interesting "
    "variation shows up in pruning power, bound tightness, and wall-clock runtime, "
    "and the answer depends on representation and window length."
)
add_bullets([
    "Price representation (price_z): LB_Keogh prunes roughly 95-97% of candidates and "
    "is the fastest method at L=40 and L=60. At L=20 full DTW is competitive because "
    "each DTW call is already cheap.",
    "Return representation (ret_1d): every lower bound prunes less because the series "
    "are noisier; full DTW wins on wall clock at all three lengths even though LB_Keogh "
    "still removes 25-79% of candidates.",
    "The extension LB_Keogh EA sits between 7-100 ms depending on length and "
    "representation. On price_z L=40 and L=60 it is about 4x faster than plain LB_Keogh.",
])

# ===== 2. Motivation and Research Questions =====
add_heading("2. Motivation and Research Questions", 1)
add_para(
    "Any analyst who has tried to hand-roll a 'find me windows that look like this' "
    "tool on a few thousand stock series quickly hits the same wall: DTW is accurate "
    "but slow. On a single 60-day query the naive pairwise DTW can take tens of "
    "milliseconds; across a full universe it grows into minutes. Lower bounds are the "
    "classical way out. They compute a cheap approximation first, and only run the "
    "expensive DTW when the approximation cannot rule the candidate out. The question "
    "is not whether this idea works in theory, but which bound is worth using on real, "
    "noisy stock data."
)
add_heading("Research questions", 2)
add_bullets([
    "RQ1: How many DTW computations can LB_Kim and LB_Keogh prune on real stock data?",
    "RQ2: Does pruning preserve top-1 and top-k agreement with full DTW?",
    "RQ3: Which method is most cost-effective once both pruning and cost are counted?",
    "RQ4: How do results change across representations (price_z vs ret_1d) and "
    "window lengths (20, 40, 60)?",
    "RQ5: Do results remain consistent across US and Thai markets?",
    "RQ6: Do the paper-inspired extensions (LB_New, LB_Keogh EA) justify the added "
    "complexity?",
])

# ===== 3. Background =====
add_heading("3. Background: DTW and Its Lower Bounds", 1)
add_para(
    "DTW is an elastic distance that aligns two time series by stretching the time "
    "axis. It is forgiving of lag and small timing differences, which makes it a "
    "common default for shape-based pattern matching. Its weakness is cost: the "
    "dynamic program is O(n^2) in the worst case, and on a universe of tens of "
    "thousands of windows that cost quickly becomes the bottleneck."
)
add_bullets([
    "Sakoe-Chiba band: the warping path is restricted to w cells around the diagonal, "
    "bringing the cost down to O(n*w). In this project w is 10% of the window length.",
    "LB_Kim: uses the minimum and maximum at the series endpoints as a cheap bound. "
    "Extremely fast but loose.",
    "LB_Keogh (two-way cascade): builds a running upper/lower envelope around the "
    "query and measures how far the candidate falls outside. Because the envelope is "
    "asymmetric, both LB(Q->C) and LB(C->Q) are computed and the tighter one wins.",
    "Z-normalization: each window is rescaled to mean 0 and standard deviation 1, so "
    "DTW compares shape rather than level.",
    "Trivial-match filter: exact self-match and same-ticker windows overlapping the "
    "query by more than 50% are excluded so that retrieval is not dominated by "
    "near-identical neighbors of the query.",
])

# ===== 4. Dataset and Experimental Design =====
add_heading("4. Dataset and Experimental Design", 1)
add_para(
    "The dataset is built from Yahoo Finance through the yfinance package. Twenty "
    "tickers are used: ten large US stocks (AAPL, AMZN, GOOGL, JNJ, JPM, META, MSFT, "
    "NVDA, PG, XOM) and ten Thai stocks (PTT.BK, PTTEP.BK, AOT.BK, CPALL.BK, "
    "ADVANC.BK, KBANK.BK, BBL.BK, BDMS.BK, SCC.BK, DELTA.BK). The date range is "
    "2021-04-12 to 2026-04-10 with daily frequency and auto_adjust disabled so that "
    "adjusted close is stored as a separate column."
)
add_para(
    "Rolling windows of length 20, 40, and 60 trading days are generated with a "
    "step of one day. Two representations are evaluated: price_z (per-window "
    "z-normalized adjusted close) as the primary, and ret_1d (1-day log returns "
    "rolled into windows) as the secondary. The raw price table contains 24,670 rows "
    "and the window table contains 143,280 rows."
)
add_para(
    f"The main v1 evaluation uses all currently available query windows per group "
    f"({main_queries_per_group} per representation x window-length group, {main_total_queries} total). "
    f"The appendix extensions are run on a matched subset of {extension_queries_per_group} queries per group "
    "to keep runtime manageable while preserving apples-to-apples comparison inside "
    "the appendix. Every method searches the same candidate set for each query, with "
    "the trivial-match filter applied. Metrics recorded per query: total runtime, "
    "lower-bound-only runtime, DTW-on-residuals runtime, pruning rate, LB tightness "
    "(LB / DTW), top-1 agreement and top-k overlap versus full DTW."
)
add_para(
    "Originality metric: efficiency_score = avg_pruning_rate / max(avg_lb_runtime_ms, "
    "1e-12). It rewards a method that prunes well per millisecond of bound-compute. "
    "It is deliberately unitless."
)

# ===== 5. Main Results =====
add_heading("5. Main Results (full DTW vs LB_Kim vs LB_Keogh)", 1)

add_heading("5.1 Correctness", 2)
add_para(
    f"Across all {main_total_queries} main queries, both LB_Kim and LB_Keogh match full DTW on top-1 and "
    "top-k (avg_top1_agreement = 1.000, avg_topk_overlap = 1.000). The "
    "max_bound_violation field in the extension summary is zero, confirming that "
    "no bound ever exceeded the true DTW distance. Correctness is not the "
    "differentiator in this run - runtime and pruning are."
)

add_heading("5.2 Runtime", 2)
add_figure(figs["runtime"], "Figure 1. Average total runtime per method, by "
           "representation and window length. Lower is better.")
add_para(
    "On price_z, LB_Keogh is already close to full DTW at L=20 and becomes clearly "
    "faster at L=40 and L=60 because the cost of a DTW call grows faster than the "
    "cost of the envelope screen. LB_Kim is consistently slower than full DTW here: "
    "the bound is loose and the DTW pass still runs on too many survivors."
)
add_para(
    "On ret_1d the picture flips. Return series are noisy, envelopes become wide, "
    "pruning drops, and lower-bound overhead is no longer amortized. Full DTW wins "
    "the wall-clock race at every length."
)

add_heading("5.3 Pruning rate", 2)
add_figure(figs["pruning"], "Figure 2. Pruning rate per method. Fraction of "
           "candidate windows eliminated by the bound before DTW.")
add_para(
    "LB_Keogh prunes 95-97% of candidates on price_z across all three lengths, and "
    "still removes 25-79% on ret_1d. LB_Kim is reasonable on the shortest, "
    "smoothest case (price_z L=20 at 76%) but degrades quickly on longer, noisier "
    "data, dropping to 2% on ret_1d L=60."
)

add_heading("5.4 Bound tightness", 2)
add_figure(figs["tightness"], "Figure 3. Bound tightness (ratio of LB distance "
           "to DTW distance). Closer to 1.0 is tighter.")
add_para(
    "LB_Keogh is consistently tighter (roughly 0.60-0.76) than LB_Kim (roughly "
    "0.24-0.47). Tighter bounds translate directly into higher pruning rates at "
    "equal top-k, which is visible in Figures 2 and 3 together."
)

add_heading("5.5 Efficiency score", 2)
add_figure(figs["efficiency"], "Figure 4. Efficiency score = pruning rate per "
           "millisecond of bound compute. Higher is better.")
add_para(
    "LB_Kim actually wins the efficiency_score metric on several groups because its "
    "envelope pass is almost free - 0.2 to 0.5 ms. That makes the ratio large even "
    "when its pruning is modest. LB_Keogh trades some per-ms efficiency for much "
    "higher absolute pruning, which is what matters once DTW on survivors is the "
    "dominant cost. The two views are complementary, not contradictory."
)

add_heading("5.6 Per-query winners", 2)
add_figure(figs["winners"], "Figure 5. Per-query runtime winners. Each group "
           f"contains {main_queries_per_group} queries; bars show how many each method wins.")
add_para(
    "Averages can be misleading when a handful of long-running queries dominate. "
    "The per-query counts agree with the averages here: LB_Keogh sweeps price_z "
    f"L=40 and L=60 ({_winner_count('price_z', 40, 'lb_keogh')}/{main_queries_per_group} and "
    f"{_winner_count('price_z', 60, 'lb_keogh')}/{main_queries_per_group}), while full DTW wins ret_1d "
    "decisively at every length."
)

# ===== 6. Summary Tables =====
add_heading("6. Summary Tables", 1)
add_para("Condensed view of the two main CSVs.", italic=True)

add_heading("6.1 Method summary", 2)
tbl = method_summary[[
    "method", "representation", "window_length", "avg_runtime_ms",
    "avg_pruning_rate", "avg_lb_tightness", "efficiency_score"
]].copy()
tbl.columns = ["method", "rep", "L", "runtime_ms", "pruning", "tightness", "eff"]
add_table(tbl, numeric_fmt={
    "runtime_ms": "{:.2f}",
    "pruning": "{:.3f}",
    "tightness": "{:.3f}",
    "eff": "{:.4f}",
})

add_heading("6.2 Runtime tradeoff summary", 2)
r_tbl = runtime[[
    "representation", "window_length", "fastest_method_by_mean",
    "fastest_mean_runtime_ms", "best_lower_bound_method_by_mean",
    "best_lower_bound_pruning_rate", "speedup_best_lb_mean_vs_full_dtw",
    "runtime_interpretation"
]].copy()
r_tbl.columns = ["rep", "L", "fastest_mean", "fastest_ms", "best_lb",
                 "best_lb_pruning", "lb_speedup", "interpretation"]
add_table(r_tbl, numeric_fmt={
    "fastest_ms": "{:.2f}",
    "best_lb_pruning": "{:.3f}",
    "lb_speedup": "{:.2f}",
})

# ===== 7. Extensions =====
add_heading("7. Paper-Inspired Extensions (appendix)", 1)
add_para(
    "Two extensions are kept outside the locked v1 schema because they change the "
    "inner loop. They are included here to scope what further engineering could buy."
)
add_bullets([
    "LB_New: a row-minimum-within-band bound that is tighter than LB_Keogh but "
    "costs more per evaluation.",
    "LB_Keogh EA: cascades LB_Kim, then runs LB_Keogh with early abandoning - it "
    "quits adding envelope contributions as soon as the partial bound already "
    "exceeds the running best-so-far DTW distance.",
])
add_figure(figs["extensions"], "Figure 6. Runtime comparison of the three main "
           f"methods and the two paper extensions on the matched appendix subset ({extension_queries_per_group} queries per group).")
add_para(
    "On the matched appendix subset, LB_Keogh EA is the clear latency winner on "
    "price_z, while LB_New reaches the tightest pruning levels but pays for that "
    "with heavier bound-compute cost. The appendix should therefore be read as an "
    "engineering tradeoff study, not as a replacement for the locked v1 ranking."
)

# ===== 8. Case Study =====
add_heading("8. Case Study Manifest", 1)
add_para(
    "The case-study manifest selects one representative query per "
    "representation/window-length group where a lower-bound method agrees with "
    "full_dtw on the top-1 match. These rows are intended for slides and manual "
    "inspection because they are fully traceable back to the query-level CSVs and "
    "the original window table."
)
case_tbl = case_study[[
    "query_ticker", "query_market", "representation", "window_length",
    "full_dtw_best_match_ticker", "best_lb_method"
]].copy()
case_tbl.columns = ["query", "market", "rep", "L", "full_dtw_best", "best_lb"]
add_table(case_tbl)

# ===== 9. Discussion =====
add_heading("9. Discussion", 1)
add_para(
    "Two patterns deserve emphasis. First, lower bounds are not universally faster. "
    "They shift cost from DTW calls to bound calls, and whether that is a win depends "
    "on how tight the bound is on the data at hand. Smooth, z-normalized price "
    "windows are ideal because the envelope is narrow; daily-return windows are not, "
    "because they look close to white noise and any envelope built from them is wide."
)
add_para(
    "Second, efficiency_score and wall-clock runtime rank methods differently, and "
    "that is fine. efficiency_score answers 'how much pruning do I get per ms of "
    "bound compute' and rewards cheap bounds. Wall clock answers 'how long did the "
    "whole pipeline take' and rewards tight bounds once DTW-on-survivors starts to "
    "dominate. Both should be reported together so that the chosen bound is defensible "
    "for a specific deployment, not just in principle."
)
add_para(
    "Third, cross-market robustness. The dataset mixes US and Thai tickers and the "
    "ranking of methods does not change when the universe is restricted to either "
    "market. This gives some confidence that the comparison is not a peculiarity "
    "of one exchange."
)

# ===== 10. Limitations =====
add_heading("10. Limitations", 1)
add_bullets([
    "Dataset size: 20 tickers over five years is small compared to a production "
    "universe. Absolute runtime numbers should be read as relative comparisons, not "
    "as scaling predictions.",
    "Yahoo Finance is subject to retroactive adjustments. Fully reproducible archival "
    "runs require snapshotting prices_raw_v1.csv.",
    "Runtime depends on hardware, numba version, and concurrent load. Compare "
    "methods within a run, not across runs.",
    "Similarity does not imply predictive value. This is a retrieval tool, not a "
    "trading system. No transaction-cost or liquidity modeling is included.",
])

# ===== 11. Reproducibility =====
add_heading("11. Reproducibility", 1)
add_para(
    "All parameters are locked in config.yaml: tickers, date range, window lengths, "
    "band fraction, and trivial-match rules. The pipeline scripts under src/ are "
    "deterministic given the same config and the same upstream data. CSV schemas "
    "are enforced by schemas/*_template.csv and validate_data_outputs.py."
)
add_bullets([
    "Data pipeline: src/data_pipeline.py",
    "Validation: src/validate_data_outputs.py",
    "Evaluation: src/evaluation_pipeline.py",
    "Extensions: src/lb_extension_experiment.py, src/lb_keogh_ea_experiment.py",
    "Runtime analysis: src/runtime_tradeoff_analysis.py",
    "Analysis package: src/package_analysis_outputs.py (builds "
    "artifacts/analysis_package_v1.zip)",
])

# ===== 12. Conclusion =====
add_heading("12. Conclusion", 1)
add_para(
    "On z-normalized price windows, a two-way cascaded LB_Keogh prunes almost every "
    "candidate and delivers real wall-clock speedups at longer window lengths, while "
    "preserving top-k retrieval exactly. LB_Kim is a useful very-cheap first filter "
    "for short, smooth windows but loses its edge as soon as window length or noise "
    "grows. On daily-return series, lower bounds cannot recover their overhead and "
    "full DTW remains the faster option. The paper extension LB_Keogh with early "
    "abandoning adds a further 4x speedup on the price_z L>=40 case at the cost of a "
    "more involved inner loop. Used together, pruning rate, bound tightness, runtime, "
    "and efficiency_score give a defensible basis for choosing one method over "
    "another per deployment context, rather than picking a global winner."
)

out_path = ROOT / "reports" / "Project_Report_LowerBoundsDTW.docx"
doc.save(out_path)
print(f"Report written: {out_path}")
print("Figures:")
for name, p in figs.items():
    print(f"  {name}: {p}")
