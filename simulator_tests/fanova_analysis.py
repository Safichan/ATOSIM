from optuna.importance._fanova._fanova import _Fanova

import numpy as np

from itertools import combinations

import matplotlib.pyplot as plt
import pandas as pd

from random_forest import (
    evaluate_random_forest,
    calculate_r2_ceiling
)

from data_loading import load_data, calculate_delta_asr
from constants import RANDOM_SEED, PLOTS_DIR, FEATURES, CACHE_FILE

def evaluate_fanova(df, restricted=False):
    X = df[FEATURES].to_numpy(dtype=float)
    y = df["delta_asr"].to_numpy(dtype=float)
    
    if restricted:
        X[:, 5] = df["unavailable_node_fraction"].map({
            0.1: 0,
            0.2: 1
        }).to_numpy()
    else:
        X[:, 5] = df["unavailable_node_fraction"].map({
            0.1: 0,
            0.2: 1,
            0.3: 2,
            0.4: 3,
            0.5: 4
        }).to_numpy()

    X[:, 6] = df["crash_duration_intervals"].map({
        0.5: 0,
        1.0: 1,
        2.0: 2,
        3.0: 3
    }).to_numpy()

    search_spaces = np.array([
        [2, 8],
        [5.0, 125.0],
        [60_000, 1_200_000],
        [0.10, 0.30],
        [0.0, 1.0],
        [-0.5, 1.5] if restricted else [-0.5, 4.5],
        [-0.5, 3.5]
    ], dtype=float)

    column_to_encoded_columns = [
        np.array([i])
        for i in range(len(FEATURES))
    ]

    fanova = _Fanova(
        n_trees=200,
        max_depth=5,
        min_samples_split=2,
        min_samples_leaf=40,
        seed=RANDOM_SEED
    )

    fanova.fit(
        X,
        y,
        search_spaces,
        column_to_encoded_columns
    )

    print("\nfANOVA main effects:")

    for i, feature in enumerate(FEATURES):
        importance, std = fanova.get_importance(i)

        print(
            f"{feature}: "
            f"{importance * 100:.2f}%"
        )
        
    return fanova
        
def calculate_pairwise_interactions(fanova):
    interactions = []

    for i, j in combinations(range(len(FEATURES)), 2):
        fractions = []

        for tree in fanova._trees:
            if tree.variance <= 0:
                continue

            # Individual marginal variances
            variance_i = tree.get_marginal_variance(
                np.array([i])
            )

            variance_j = tree.get_marginal_variance(
                np.array([j])
            )

            # Joint marginal variance
            variance_ij = tree.get_marginal_variance(
                np.array([i, j])
            )

            # Pure interaction variance
            interaction_variance = max(
                0.0,
                variance_ij - variance_i - variance_j
            )

            fractions.append(
                interaction_variance / tree.variance
            )

        importance = np.mean(fractions)

        interactions.append((
            FEATURES[i],
            FEATURES[j],
            importance
        ))

    interactions.sort(
        key=lambda x: x[2],
        reverse=True
    )

    print("\nfANOVA pairwise interaction effects:")

    for feature_i, feature_j, importance in interactions:
        print(
            f"{feature_i} x {feature_j}: "
            f"{importance * 100:.2f}%"
        )
        

def subset_base_configurations(df, n_base_configs):
    base_ids = df["base_config_id"].unique()

    rng = np.random.default_rng(RANDOM_SEED)

    selected_ids = rng.choice(
        base_ids,
        size=n_base_configs,
        replace=False
    )

    return df[
        df["base_config_id"].isin(selected_ids)
    ].copy()
    
def plot_main_effects(fanova):
    labels = {
        "node_degree": "Node degree",
        "bandwidth": "Bandwidth",
        "block_creation_interval": "Block creation interval",
        "attacker_hash_power": "Attacker hash power",
        "tie_breaking_parameter": "Tie-breaking parameter",
        "unavailable_node_fraction": "Unavailable node fraction",
        "crash_duration_intervals": "Crash duration"
    }

    main_effects = []

    for i, feature in enumerate(FEATURES):
        importance, _ = fanova.get_importance(i)

        main_effects.append((
            labels[feature],
            importance * 100
        ))

    main_effects.sort(
        key=lambda x: x[1],
        reverse=True
    )

    parameters = [item[0] for item in main_effects]
    values = [item[1] for item in main_effects]

    fig, ax = plt.subplots(figsize=(8, 4))

    bars = ax.barh(parameters, values)

    ax.invert_yaxis()
    ax.set_xlabel("Variance contribution (%)")
    ax.set_xlim(0, 50)

    ax.bar_label(bars, fmt="%.2f%%", padding=4)

    ax.set_axisbelow(True)
    ax.grid(axis="x", linestyle="--", alpha=0.3)

    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout()

    plt.savefig(
        PLOTS_DIR / "fanova_main_effects.pdf",
        bbox_inches="tight"
    )
        

def main():
    df = load_data(CACHE_FILE)
    df = calculate_delta_asr(df)
    
    print("\n--- fANOVA: Full Set Base Configurations ---")
    print("Crash Observations:", len(df))
    print("Base configurations:", df["base_config_id"].nunique())
    
    fanova = evaluate_fanova(df)
    calculate_pairwise_interactions(fanova)
    
    # For stability analysis take a subset of the full set and conduct analysis again
    df_subset = subset_base_configurations(df, 150)
    
    print("\n--- fANOVA: Subset Base Configurations ---")
    print("Crash Observations:", len(df_subset))
    print("Base configurations:", df_subset["base_config_id"].nunique())

    fanova_subset = evaluate_fanova(df_subset)
    calculate_pairwise_interactions(fanova_subset)
    
    df_restricted = load_data("cached_results_res.pkl")
    df_restricted = calculate_delta_asr(df_restricted)
    
    print("\n--- fANOVA: Restricted Crashes Base Configurations ---")
    print("Crash Observations:", len(df_restricted))
    print("Base configurations:", df_restricted["base_config_id"].nunique())
    
    fanova_restricted = evaluate_fanova(df_restricted, restricted=True)
    calculate_pairwise_interactions(fanova_restricted)

if __name__ == "__main__":
    main()
    
