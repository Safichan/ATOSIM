import numpy as np
import pandas as pd
from scipy.stats import qmc
from pathlib import Path


# -----------------------------
# 1. Experimental setup
# -----------------------------

N_BASE_SAMPLES = 400
N_CANDIDATE_SEEDS = 1000
VALIDATOR_COUNT = 101
MAX_BLOCK_SIZE = 1_000_000


# -----------------------------
# 2. Parameter ranges (separated into three groups)
# -----------------------------

base_param_ranges = {
    "node_degree":             (2, 8),
    "block_creation_interval": (60_000, 1_200_000),
    "bandwidth":               (5.0, 125.0),
    "attacker_hash_power":     (0.10, 0.30),
    "tie_breaking_parameter":  (0.0, 1.0),
}

base_param_names = list(base_param_ranges.keys())

base_integer_params = [
    "node_degree",
    "block_creation_interval",
]


# -----------------------------
# 3. Build function
# -----------------------------

def build_base_df(seed: int) -> pd.DataFrame:
    """LHS over the five variable base configuration parameters."""
    dim = len(base_param_names)
    
    # Sampling with LHS
    sampler = qmc.LatinHypercube(d=dim, seed=seed)
    lhs_unit = sampler.random(n=N_BASE_SAMPLES)
    
    lhs_scaled = np.zeros_like(lhs_unit)
    
    # Scale to actual parameter ranges
    for i, param in enumerate(base_param_names):
        low, high = base_param_ranges[param]
        lhs_scaled[:, i] = low + lhs_unit[:, i] * (high - low)
    
    # Convert into a table
    df = pd.DataFrame(lhs_scaled, columns=base_param_names)

    for p in base_integer_params:
        df[p] = df[p].round().astype(int)

    df["validator_count"] = VALIDATOR_COUNT
    df["max_block_size"] = MAX_BLOCK_SIZE

    return df


# -----------------------------
# 4. Score functions
# -----------------------------

def score_base_df(df: pd.DataFrame) -> float:
    """Centered discrepancy of the base design (lower = better coverage)."""
    arr = df[base_param_names].to_numpy(dtype=float, copy=True)

    for i, c in enumerate(base_param_names):
        low, high = base_param_ranges[c]

        arr[:, i] = np.clip(
            (arr[:, i] - low) / (high - low),
            0.0, 1.0
        )

    return qmc.discrepancy(arr, method="CD")


# -----------------------------
# 5. Seed selection
# -----------------------------

best_base_seed = -1
best_base_df = None
best_base_score = float("inf")

for s in range(N_CANDIDATE_SEEDS):
    df_candidate = build_base_df(s)

    # Reject designs containing duplicate configurations
    if df_candidate.duplicated(subset=base_param_names).any():
        continue

    score = score_base_df(df_candidate)

    if score < best_base_score:
        best_base_seed = s
        best_base_df = df_candidate
        best_base_score = score

assert best_base_df is not None, "No valid LHS design found."

base_df = best_base_df
BASE_SEED = best_base_seed


# -----------------------------
# 6. Assign IDs
# -----------------------------

# TODO Change this

base_df.insert(
    0, "base_config_id", range(1, len(base_df) + 1)
)

base_df.insert(
    1, "system_config_id", range(1, len(base_df) + 1)
)

base_df.insert(
    2, "attacker_config_id", range(1, len(base_df) + 1)
)

base_df = base_df[[
    "base_config_id",
    "system_config_id",
    "attacker_config_id",
    "validator_count",
    "node_degree",
    "bandwidth",
    "block_creation_interval",
    "max_block_size",
    "attacker_hash_power",
    "tie_breaking_parameter",
]]

# -----------------------------
# 7. Final checks
# -----------------------------

# Number of configurations
assert len(base_df) == N_BASE_SAMPLES

# Fixed system parameters
assert (base_df["validator_count"] == VALIDATOR_COUNT).all()
assert (base_df["max_block_size"] == MAX_BLOCK_SIZE).all()

# Sampled parameter ranges
for param, (low, high) in base_param_ranges.items():
    assert base_df[param].between(low, high).all(), \
        f"Parameter {param} outside defined range."

# Integer parameters
for param in base_integer_params:
    assert pd.api.types.is_integer_dtype(base_df[param])

# System constraints
assert (base_df["node_degree"] <= base_df["validator_count"] - 1).all()

# No duplicate base configurations
assert not base_df.duplicated(subset=base_param_names).any()

# Unique configuration IDs
assert base_df["base_config_id"].is_unique
assert base_df["system_config_id"].is_unique
assert base_df["attacker_config_id"].is_unique

# -----------------------------
# 10. Save outputs
# -----------------------------

base_df.to_csv("BA_base_configurations.csv", index=False)

# -----------------------------
# 11. Summary
# -----------------------------

print("=" * 60)
print("BASE CONFIGURATIONS GENERATED")
print("=" * 60)

print(f"  Selected seed       : {BASE_SEED}")
print(f"  Centered discrepancy: {best_base_score:.6f}")
print(f"  Candidate seeds     : {N_CANDIDATE_SEEDS}")
print(f"  LHS dimensions      : {len(base_param_names)}")
print(f"  Base configurations : {len(base_df)}")

print()
print("Fixed parameters:")
print(f"  Validator count     : {VALIDATOR_COUNT}")
print(f"  Maximum block size  : {MAX_BLOCK_SIZE} bytes")

print()
print("Sampled parameter ranges:")

for param, (low, high) in base_param_ranges.items():
    print(f"  {param}: [{low}, {high}]")

print()
print("Output file:")
print(f"  BA_base_configurations.csv ({len(base_df)} rows)")

print()
print("Sample - base_configurations.csv:")
print(base_df.head(5).to_string(index=False))
print(Path("BA_base_configurations.csv").resolve())