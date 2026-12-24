import json
from pathlib import Path

import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import GroupKFold, cross_val_score


ROOT_DIR = Path(__file__).resolve().parent

RUN_CONFIG_CSV = ROOT_DIR / "configs" / "main_run_configs.csv"
RESULTS_DIR = ROOT_DIR / "crash_runs" / "main_results"

RANDOM_SEED = 42

FEATURES = [
    "node_degree",
    "bandwidth",
    "block_creation_interval",
    "attacker_hash_power",
    "tie_breaking_parameter",
    "unavailable_node_fraction",
    "crash_duration_intervals"
]


def load_results(directory):
    results = {}

    for file_path in sorted(directory.glob("result_run_*.json")):
        with file_path.open("r", encoding="utf-8") as file:
            data = json.load(file)

        config_id = int(data["config_id"])
        statuses = data["simulationResult"]["status"]

        if config_id in results:
            raise ValueError(f"Duplicate config ID: {config_id}")

        results[config_id] = np.mean([
            status == "success"
            for status in statuses
        ])

    return results


def create_dataframe(results):
    df = pd.read_csv(RUN_CONFIG_CSV)

    df["asr"] = df["config_id"].map(results)

    if df["asr"].isna().any():
        raise ValueError("Missing simulation results")

    return df


def calculate_delta_asr(df):
    baselines = df[
        df["unavailable_node_fraction"] == 0
    ].set_index("base_config_id")["asr"]

    df = df[
        df["unavailable_node_fraction"] > 0
    ].copy()

    df["baseline_asr"] = df["base_config_id"].map(baselines)
    df["delta_asr"] = df["asr"] - df["baseline_asr"]

    return df


def evaluate_random_forest(df):
    model = RandomForestRegressor(
        n_estimators=200,
        max_depth=5,
        min_samples_leaf=40,
        random_state=RANDOM_SEED,
        n_jobs=-1
    )

    scores = cross_val_score(
        model,
        df[FEATURES],
        df["delta_asr"],
        groups=df["base_config_id"],
        cv=GroupKFold(n_splits=5),
        scoring="r2"
    )

    print("Test R² per fold:", scores)
    print("Mean Test R²:", scores.mean())


def main():
    print("Start loading results...")

    results = load_results(RESULTS_DIR)

    df = create_dataframe(results)
    df = calculate_delta_asr(df)

    print("Observations:", len(df))
    print("Base configurations:", df["base_config_id"].nunique())

    evaluate_random_forest(df)


if __name__ == "__main__":
    main()