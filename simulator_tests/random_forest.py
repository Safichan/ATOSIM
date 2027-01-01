import json
import numpy as np

from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import GroupKFold, cross_val_score, cross_val_predict
from sklearn.metrics import r2_score

from data_loading import load_data, calculate_delta_asr

from constants import RANDOM_SEED, NUMBER_OF_REPLICATIONS, FEATURES, CACHE_FILE

def evaluate_random_forest(df):
    X = df[FEATURES]
    y = df["delta_asr"]
    groups = df["base_config_id"]
    group_kfold = GroupKFold(n_splits=5)
    
    model = RandomForestRegressor(
        n_estimators=200,
        max_depth=5,
        min_samples_leaf=40,
        random_state=RANDOM_SEED,
        n_jobs=-1
    )

    scores = cross_val_score(
        model,
        X,
        y,
        groups=groups,
        cv=group_kfold,
        scoring="r2"
    )

    print("Test R² per fold:", scores)
    print("Mean Test R²:", scores.mean())
    
    y_pred = cross_val_predict(
        model,
        X,
        y,
        cv=group_kfold,
        groups=groups
    )
    
    pooled_r2 = r2_score(y, y_pred)

    print("Pooled R²:", pooled_r2)
    print("SD Test R²:", np.std(scores))

def calculate_r2_ceiling(df):
    crash_variance = (
        df["asr"] * (1 - df["asr"]) / NUMBER_OF_REPLICATIONS
    )

    baseline_variance = (
        df["baseline_asr"] * (1 - df["baseline_asr"]) / NUMBER_OF_REPLICATIONS
    )

    mean_mc_variance = (
        crash_variance + baseline_variance
    ).mean()

    total_variance = df["delta_asr"].var(ddof=0)

    r2_ceiling = 1 - mean_mc_variance / total_variance

    print("Mean Monte Carlo variance:", mean_mc_variance)
    print("Total delta ASR variance:", total_variance)
    print("Estimated R² ceiling:", r2_ceiling)


def main():
    df = load_data(CACHE_FILE)
    df = calculate_delta_asr(df)
    
    evaluate_random_forest(df)
    calculate_r2_ceiling(df)


if __name__ == "__main__":
    main()