import pandas as pd

from constants import RUN_CONFIG_CSV, RESULTS_DIR

from pathlib import Path

def load_data(file):
    if Path(file).exists():
        print("Loading cached results...")
    
        df = pd.read_pickle(file)

    else:
        print("Loading simulation results...")
    
        results = load_results(RESULTS_DIR)
        df = create_dataframe(results, RUN_CONFIG_CSV)
    
        df.to_pickle(file)
    
        print("Results cached.")
        
    return df

def load_results(directory):
    results = {}

    for file_path in directory.glob("result_run_*.json"):
        with file_path.open("r", encoding="utf-8") as file:
            data = json.load(file)

        config_id = int(data["config_id"])
        statuses = data["simulationResult"]["status"]

        if config_id in results:
            raise ValueError(f"Duplicate config ID: {config_id}")

        success_count = statuses.count("success")
        failure_count = statuses.count("failure")
        unresolved_count = statuses.count("unresolved")
        
        resolved_count = success_count + failure_count
        
        results[config_id] = {
            "asr": success_count / resolved_count,
            "success_count": success_count,
            "unresolved_count": unresolved_count,
            "unresolved_rate": unresolved_count / len(statuses)
        }

    return results


def create_dataframe(results, run_config_csv):
    df = pd.read_csv(run_config_csv)

    results_df = pd.DataFrame.from_dict(
        results,
        orient="index"
    )

    results_df.index.name = "config_id"
    
    df = df.merge(
        results_df,
        on="config_id",
        how="left",
        validate="one_to_one"
    )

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

def main():
    load_data("cached_results.pkl")

if __name__ == "__main__":
    main()