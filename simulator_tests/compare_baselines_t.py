import csv
from pathlib import Path
import statistics

import numpy as np
from scipy import stats
import matplotlib.pyplot as plt
import json


ROOT_DIR = Path(__file__).resolve().parent

BASELINE_CSV = ROOT_DIR / "configs" / "baseline.csv"

ORIGINAL_DIR = ROOT_DIR / "original_runs" / "results"
EXTENDED_DIR = ROOT_DIR / "crash_baseline_runs" / "results_baseline"

EXPECTED_REPLICATIONS = 200

CONFIDENCE_LEVEL = 0.95
ALPHA = 0.05 # / 10.0 Holm Bonferroni correction

OUTPUT_DIR = ROOT_DIR / "baseline_analysis_welch"
SUMMARY_CSV = OUTPUT_DIR / "baseline_comparison.csv"

def load_expected_config_ids():
    with BASELINE_CSV.open("r", encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        return [int(row["config_id"]) for row in reader]
    
def load_results(directory):
    results = {}

    for file_path in sorted(directory.glob("result_run_*.json")):
        with file_path.open("r", encoding="utf-8") as file:
            data = json.load(file)

        config_id = int(data["config_id"])

        if config_id in results:
            raise ValueError(f"Duplicate config ID: {config_id}")

        results[config_id] = data

    return results

def get_attack_success_values(data):
    statuses = data["simulationResult"]["status"]

    return np.array([
        1 if status == "success" else 0
        for status in statuses
    ])


def get_reorganization_depth_values(data):
    depths = data["simulationResult"]["chainReorganizationDepths"]

    if len(depths) != EXPECTED_REPLICATIONS:
        raise ValueError("Unexpected number of reorganization depths")

    return np.asarray(depths, dtype=float)


def get_unresolved_values(data):
    statuses = data["simulationResult"]["status"]

    return np.array([
        1 if status == "unresolved" else 0
        for status in statuses
    ])
    
def calculate_descriptive_statistics(values):
    return {
        "count": len(values),
        "mean": np.mean(values),
        "std": np.std(values, ddof=1),
        "variance": np.var(values, ddof=1)
    }
            
def welch_t_test(original, extended):
    original = np.asarray(original, dtype=float)
    extended = np.asarray(extended, dtype=float)

    difference = np.mean(extended) - np.mean(original)

    original_variance = np.var(original, ddof=1)
    extended_variance = np.var(extended, ddof=1)

    result = stats.ttest_ind(
        extended,
        original,
        equal_var=False,
        alternative="two-sided"
    )

    ci = result.confidence_interval(
        confidence_level=CONFIDENCE_LEVEL
    )

    return {
        "difference": difference,
        "t_statistic": result.statistic,
        "degrees_of_freedom": result.df,
        "p_value": result.pvalue,
        "ci_lower": ci.low,
        "ci_upper": ci.high,
        "significant": result.pvalue < ALPHA
    }
    
def collect_comparison_results(
    original_results, extended_results, expected_ids
):
    rows = []

    metrics = {
        "asr": get_attack_success_values,
        "depth": get_reorganization_depth_values,
        "unresolved": get_unresolved_values
    }

    for config_id in expected_ids:
        for metric_name, get_values in metrics.items():
            original = get_values(original_results[config_id])
            extended = get_values(extended_results[config_id])

            original_stats = calculate_descriptive_statistics(original)
            extended_stats = calculate_descriptive_statistics(extended)

            result = welch_t_test(original, extended)

            rows.append({
                "config_id": config_id,
                "metric": metric_name,

                "original_count": original_stats["count"],
                "extended_count": extended_stats["count"],

                "original_mean": original_stats["mean"],
                "extended_mean": extended_stats["mean"],

                "original_std": original_stats["std"],
                "extended_std": extended_stats["std"],

                "original_variance": original_stats["variance"],
                "extended_variance": extended_stats["variance"],

                "difference": result["difference"],
                "t_statistic": result["t_statistic"],
                "degrees_of_freedom": result["degrees_of_freedom"],
                "p_value": result["p_value"],

                "ci_lower": result["ci_lower"],
                "ci_upper": result["ci_upper"],

                "significant": result["significant"]
            })

    return rows

def export_comparison_csv(rows):
    if not rows:
        raise ValueError("No comparison results to export")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with SUMMARY_CSV.open(
        "w", encoding="utf-8", newline=""
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=list(rows[0].keys())
        )

        writer.writeheader()
        writer.writerows(rows)

    print(f"\nComparison results exported to: {SUMMARY_CSV}")
    print(f"Exported rows: {len(rows)}")
    
def plot_mean_comparison(
    rows, metric, title, ylabel, filename, scale=1
):
    selected = [
        row for row in rows
        if row["metric"] == metric
    ]

    config_ids = [
        str(row["config_id"]) for row in selected
    ]

    original = [
        row["original_mean"] * scale for row in selected
    ]

    extended = [
        row["extended_mean"] * scale for row in selected
    ]

    x = np.arange(len(config_ids))
    width = 0.35

    fig, ax = plt.subplots(figsize=(12, 6))

    ax.bar(
        x - width / 2,
        original,
        width,
        label="Original"
    )

    ax.bar(
        x + width / 2,
        extended,
        width,
        label="Extended"
    )

    ax.set_xlabel("Configuration ID")
    ax.set_ylabel(ylabel)
    ax.set_title(title)

    ax.set_xticks(x)
    ax.set_xticklabels(config_ids)
    ax.set_ylim(bottom=0)

    ax.legend()
    ax.grid(axis="y", alpha=0.25)
    ax.set_axisbelow(True)

    fig.tight_layout()

    fig.savefig(
        OUTPUT_DIR / filename,
        dpi=300,
        bbox_inches="tight"
    )

    plt.close(fig)
    
def plot_confidence_intervals(
    rows, metric, title, xlabel, filename, scale=1
):
    selected = [
        row for row in rows
        if row["metric"] == metric
    ]

    config_ids = [
        str(row["config_id"]) for row in selected
    ]

    y = np.arange(len(config_ids))

    fig, ax = plt.subplots(figsize=(10, 6))

    for i, row in enumerate(selected):
        difference = row["difference"] * scale
        lower = row["ci_lower"] * scale
        upper = row["ci_upper"] * scale

        # Handle undefined confidence intervals
        if not np.isfinite(lower) or not np.isfinite(upper):
            ax.plot(
                difference,
                y[i],
                marker="x",
                color="gray"
            )
            continue

        color = (
            "tab:orange"
            if row["significant"]
            else "tab:blue"
        )

        ax.errorbar(
            difference,
            y[i],
            xerr=[
                [max(0, difference - lower)],
                [max(0, upper - difference)]
            ],
            fmt="o",
            color=color,
            capsize=4
        )

    ax.axvline(
        x=0,
        color="black",
        linestyle="--",
        linewidth=1
    )

    ax.set_yticks(y)
    ax.set_yticklabels(config_ids)
    ax.invert_yaxis()

    ax.set_xlabel(xlabel)
    ax.set_ylabel("Configuration ID")
    ax.set_title(title)

    ax.grid(axis="x", alpha=0.25)
    ax.set_axisbelow(True)

    ax.plot(
        [], [], "o",
        color="tab:blue",
        label="Not significant"
    )

    ax.plot(
        [], [], "o",
        color="tab:orange",
        label="Significant"
    )

    ax.plot(
        [], [], "x",
        color="gray",
        label="Undefined test"
    )

    ax.legend(loc="best")

    fig.tight_layout()

    fig.savefig(
        OUTPUT_DIR / filename,
        dpi=300,
        bbox_inches="tight"
    )

    plt.close(fig)
    
def plot_p_values(rows):
    metrics = {
        "asr": "Attack Success Rate",
        "depth": "Chain Reorganization Depth",
        "unresolved": "Unresolved Rate"
    }

    markers = {
        "asr": "o",
        "depth": "s",
        "unresolved": "^"
    }

    config_ids = list(dict.fromkeys(
        row["config_id"] for row in rows
    ))

    x = np.arange(len(config_ids))

    fig, ax = plt.subplots(figsize=(12, 6))

    for metric, label in metrics.items():
        p_values = {
            row["config_id"]: row["p_value"]
            for row in rows
            if row["metric"] == metric
        }

        values = [
            p_values.get(config_id, np.nan)
            for config_id in config_ids
        ]

        ax.scatter(
            x,
            values,
            marker=markers[metric],
            s=55,
            label=label
        )

    ax.axhline(
        y=ALPHA,
        color="red",
        linestyle="--",
        label="Significance threshold (0.05)"
    )

    ax.set_xticks(x)
    ax.set_xticklabels(config_ids)

    ax.set_xlabel("Configuration ID")
    ax.set_ylabel("p-value")
    ax.set_title("Welch's t-Test – p-Values")

    ax.set_ylim(0, 1.05)

    ax.grid(axis="y", alpha=0.25)
    ax.set_axisbelow(True)
    ax.legend()

    fig.tight_layout()

    fig.savefig(
        OUTPUT_DIR / "welch_p_values.png",
        dpi=300,
        bbox_inches="tight"
    )

    plt.close(fig)
    
def plot_all_results(rows):
    metrics = [
        (
            "asr",
            "Attack Success Rate",
            "Attack Success Rate (%)",
            "ASR Difference (Percentage Points)",
            100
        ),
        (
            "depth",
            "Chain Reorganization Depth",
            "Mean Reorganization Depth (Blocks)",
            "Mean Depth Difference (Blocks)",
            1
        ),
        (
            "unresolved",
            "Unresolved Rate",
            "Unresolved Rate (%)",
            "Unresolved Rate Difference (Percentage Points)",
            100
        )
    ]

    for metric, title, ylabel, xlabel, scale in metrics:
        plot_mean_comparison(
            rows=rows,
            metric=metric,
            title=f"Baseline Comparison – {title}",
            ylabel=ylabel,
            filename=f"{metric}_comparison.png",
            scale=scale
        )

        plot_confidence_intervals(
            rows=rows,
            metric=metric,
            title=f"{title} – Welch's 95% Confidence Intervals",
            xlabel=xlabel,
            filename=f"{metric}_confidence_intervals.png",
            scale=scale
        )

    plot_p_values(rows)

def main():
    expected_ids = load_expected_config_ids()

    print("Expected config IDs:", expected_ids)
    print("Expected configurations:", len(expected_ids))

    original_results = load_results(ORIGINAL_DIR)
    extended_results = load_results(EXTENDED_DIR)

    print("\nOriginal configurations:", len(original_results))
    print("Original config IDs:", sorted(original_results))

    print("\nExtended configurations:", len(extended_results))
    print("Extended config IDs:", sorted(extended_results))
    
    print("\n--- Welch's t-Test: Test Run ---")
    for i in range(len(original_results)):
        print(f"\n--- Welch's t-Test: Test Run {expected_ids[i]} ---")
        original = get_attack_success_values(
            original_results[1]
        )
    
        extended = get_attack_success_values(
            extended_results[1]
        )
    
        result = welch_t_test(original, extended)
    
        for key, value in result.items():
            print(f"{key}: {value}")
            
        print("\n--- Export Comparison Results ---")

    comparison_rows = collect_comparison_results(
        original_results,
        extended_results,
        expected_ids
    )

    export_comparison_csv(comparison_rows)
    
    print("\n--- Generate Plots ---")

    plot_all_results(comparison_rows)

    print(f"All plots saved to: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()