from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent

RUN_CONFIG_CSV = ROOT_DIR / "configs" / "run_configs_200_v2.csv"
RESULTS_DIR = ROOT_DIR / "crash_runs" / "results_200_v2"

CACHE_FILE = "cached_results.pkl"

RANDOM_SEED = 42
NUMBER_OF_REPLICATIONS = 400

FEATURES = [
    "node_degree",
    "bandwidth",
    "block_creation_interval",
    "attacker_hash_power",
    "tie_breaking_parameter",
    "unavailable_node_fraction",
    "crash_duration_intervals"
]

PLOTS_DIR = Path(__file__).resolve().parent / "plots"
PLOTS_DIR.mkdir(parents=True, exist_ok=True)