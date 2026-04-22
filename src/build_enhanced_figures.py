"""Enhanced five-method figures on a matched appendix subset.

The locked v1 scope remains ``full_dtw``, ``lb_kim``, and ``lb_keogh``.
However, for analysis and presentation it is still useful to compare the two
appendix extensions (``lb_new`` and ``lb_keogh_ea``) alongside the main methods.

To keep that comparison correct, these figures align all five methods to the
same query subset: the intersection of the extension experiments. This avoids
mixing 500-query main summaries with 50-query appendix summaries.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
EXT = OUT / "extensions"
FIG = ROOT / "reports" / "figures"
FIG.mkdir(parents=True, exist_ok=True)

METHOD_ORDER = ["full_dtw", "lb_kim", "lb_keogh", "lb_new", "lb_keogh_ea"]
METHOD_COLORS = {
    "full_dtw": "#4C72B0",
    "lb_kim": "#DD8452",
    "lb_keogh": "#55A868",
    "lb_new": "#8C564B",
    "lb_keogh_ea": "#17A2B8",
}
WINDOW_LENGTHS = [20, 40, 60]
KEY_COLUMNS = ["representation", "window_length", "query_window_id"]

plt.rcParams.update(
    {
        "figure.dpi": 140,
        "savefig.dpi": 160,
        "font.size": 10,
        "axes.titlesize": 10.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
    }
)


def _load_matched_per_query() -> pd.DataFrame:
    main = pd.read_csv(OUT / "query_results_v1.csv").copy()
    lb_new = pd.read_csv(EXT / "lb_new_query_results_v1.csv").copy()
    lb_keogh_ea = pd.read_csv(EXT / "lb_keogh_ea_query_results_v1.csv").copy()

    matched_keys = (
        lb_new.loc[:, KEY_COLUMNS]
        .drop_duplicates()
        .merge(
            lb_keogh_ea.loc[:, KEY_COLUMNS].drop_duplicates(),
            on=KEY_COLUMNS,
            how="inner",
            validate="one_to_one",
        )
    )
    if matched_keys.empty:
        raise ValueError("No shared query subset found between LB_New and LB_Keogh EA results.")

    main = main.merge(matched_keys, on=KEY_COLUMNS, how="inner")
    main = main[main["method"].isin(["full_dtw", "lb_kim", "lb_keogh"])].copy()

    lb_new = lb_new.merge(matched_keys, on=KEY_COLUMNS, how="inner")
    lb_keogh_ea = lb_keogh_ea.merge(matched_keys, on=KEY_COLUMNS, how="inner")
    lb_keogh_ea["lb_runtime_ms"] = np.nan

    per_query = pd.concat([main, lb_new, lb_keogh_ea], ignore_index=True, sort=False)
    per_query["window_length"] = per_query["window_length"].astype(int)
    return per_query


def _agg(per_query: pd.DataFrame, rep: str, window_length: int, metric: str) -> pd.DataFrame:
    sub = per_query[
        (per_query["representation"] == rep)
        & (per_query["window_length"] == window_length)
    ]
    agg = sub.groupby("method")[metric].agg(["median", "mean", "std", "count"]).reindex(METHOD_ORDER)
    return agg


def _bar_with_error(ax, agg: pd.DataFrame, ylabel: str, title: str) -> None:
    methods = agg.index.tolist()
    medians = agg["median"].to_numpy(dtype=float)
    stds = agg["std"].to_numpy(dtype=float)
    x = np.arange(len(methods))
    colors = [METHOD_COLORS[method] for method in methods]
    is_nan = np.isnan(medians)
    valid_x = x[~is_nan]
    valid_vals = medians[~is_nan]
    valid_stds = stds[~is_nan]
    valid_colors = [color for color, nan_flag in zip(colors, is_nan) if not nan_flag]

    if len(valid_x) > 0:
        ax.bar(valid_x, valid_vals, color=valid_colors, edgecolor="black", linewidth=0.6)
    for xi, val, std in zip(valid_x, valid_vals, valid_stds):
        if not np.isnan(std):
            ax.errorbar(xi, val, yerr=std, color="black", capsize=3, linewidth=0.9)
    for xi, val, nan_flag in zip(x, medians, is_nan):
        if nan_flag:
            ax.text(
                xi,
                0.01 * max(ax.get_ylim()[1], 1.0),
                "n/a",
                ha="center",
                va="bottom",
                fontsize=7,
                color="#666666",
            )
        else:
            label = f"{val:.2f}" if val < 10 else f"{val:.1f}"
            ax.text(xi, val, label, ha="center", va="bottom", fontsize=7.5)

    ax.set_xticks(x)
    ax.set_xticklabels(methods, rotation=22, ha="right", fontsize=8.5)
    ax.set_ylabel(ylabel)
    ax.set_title(title)


def build_performance_grid(per_query: pd.DataFrame, rep: str) -> Path:
    metrics = [
        ("runtime_ms", "runtime (ms, median per query)", "Total runtime"),
        ("lb_runtime_ms", "LB runtime (ms, median per query)", "LB pre-filter runtime"),
        ("pruning_rate", "pruning rate", "Pruning rate"),
    ]
    fig, axes = plt.subplots(
        nrows=len(metrics),
        ncols=len(WINDOW_LENGTHS),
        figsize=(11, 10),
        constrained_layout=True,
    )

    for row, (metric, ylabel, metric_title) in enumerate(metrics):
        for col, window_length in enumerate(WINDOW_LENGTHS):
            ax = axes[row, col]
            agg = _agg(per_query, rep, window_length, metric)
            _bar_with_error(ax, agg, ylabel, f"{metric_title} — L={window_length}")
            if metric == "pruning_rate":
                ax.set_ylim(0, 1.05)

    fig.suptitle(
        f"Five-method comparison ({rep}) — matched appendix subset, median ± std over queries",
        fontweight="bold",
        fontsize=13,
    )
    path = FIG / f"fig_performance_grid_{rep}.png"
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def build_speedup_plot(per_query: pd.DataFrame) -> Path:
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.5), sharey=True, constrained_layout=True)
    for ax, rep in zip(axes, ["price_z", "ret_1d"]):
        width = 0.24
        x = np.arange(len(WINDOW_LENGTHS))
        for i, method in enumerate(METHOD_ORDER):
            speedups = []
            for window_length in WINDOW_LENGTHS:
                full_runtime = per_query[
                    (per_query["representation"] == rep)
                    & (per_query["window_length"] == window_length)
                    & (per_query["method"] == "full_dtw")
                ]["runtime_ms"].median()
                method_runtime = per_query[
                    (per_query["representation"] == rep)
                    & (per_query["window_length"] == window_length)
                    & (per_query["method"] == method)
                ]["runtime_ms"].median()
                speedups.append(full_runtime / method_runtime if method_runtime and not np.isnan(method_runtime) else np.nan)
            offset = (i - (len(METHOD_ORDER) - 1) / 2) * width
            ax.bar(
                x + offset,
                speedups,
                width,
                label=method,
                color=METHOD_COLORS[method],
                edgecolor="black",
                linewidth=0.4,
            )
        ax.axhline(1.0, color="black", linestyle="--", linewidth=0.7, alpha=0.7)
        ax.set_xticks(x)
        ax.set_xticklabels([f"L={length}" for length in WINDOW_LENGTHS])
        ax.set_ylabel("speedup over full_dtw (>1 = faster)")
        ax.set_title(f"Five-method speedup vs full_dtw — {rep}")
        ax.legend(fontsize=8, ncol=2)

    fig.suptitle("Five-method relative speedup on the matched appendix subset", fontweight="bold")
    path = FIG / "fig_speedup_vs_fulldtw.png"
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def main() -> None:
    per_query = _load_matched_per_query()
    paths = [
        build_performance_grid(per_query, "price_z"),
        build_performance_grid(per_query, "ret_1d"),
        build_speedup_plot(per_query),
    ]
    for path in paths:
        print(f"Wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
