#!/usr/bin/env python3
"""
Generate run configurations for the crash-recovery
selfish-mining experiments.

Pairing scheme
--------------
Each sampled base configuration is evaluated under
one baseline condition without crashes and 20
crash-recovery conditions.

The crash-recovery conditions are the Cartesian
product of five unavailable-node fractions and
four crash durations.

System and attacker parameters remain unchanged
across all conditions of the same base configuration.

Output
------
BA_run_configurations_selfish.csv
"""

from __future__ import annotations

import csv
from pathlib import Path

ATTACK_STRATEGY = "selfish"

UNAVAILABLE_NODE_FRACTIONS = [
    0.10, 0.20, 0.30, 0.40, 0.50
]

CRASH_DURATIONS = [
    0.5, 1.0, 2.0, 3.0
]

SYSTEM_COLUMNS = [
    "validator_count",
    "node_degree",
    "bandwidth",
    "block_creation_interval",
    "max_block_size",
]

ATTACKER_COLUMNS = [
    "attacker_hash_power",
    "tie_breaking_parameter",
]


def main() -> int:
    script_dir = Path(__file__).resolve().parent
    
    # Read all base configurations
    with (script_dir / "BA_base_configurations.csv").open(
        newline="", encoding="utf-8"
    ) as f:
        base_rows = list(csv.DictReader(f))
        
    crash_conditions = [(0.0, 0.0)]
    
    # Create crash conditions: UNAVAILABLE_NODE_FRACTIONS * CRASH_DURATIONS
    for fraction in UNAVAILABLE_NODE_FRACTIONS:
        for duration in CRASH_DURATIONS:
            crash_conditions.append((fraction, duration))

    fieldnames = (
        ["config_id", "base_config_id", "system_config_id"]
        + SYSTEM_COLUMNS
        + ["attacker_config_id", "attack_strategy"]
        + ATTACKER_COLUMNS
        + [
            "crash_enabled",
            "unavailable_node_fraction",
            "crash_duration_intervals",
        ]
    )

    total = len(base_rows) * len(crash_conditions)

    out_path = script_dir / "BA_run_configurations_selfish.csv"

    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        config_id = 0
        
        # Create for each base configurations every crash variant
        for base_row in base_rows:
            for fraction, duration in crash_conditions:

                config_id += 1

                row = {
                    "config_id": config_id,
                    "base_config_id": base_row["base_config_id"],
                    "system_config_id": config_id,
                }

                row.update({c: base_row[c] for c in SYSTEM_COLUMNS})

                row["attacker_config_id"] = base_row["attacker_config_id"]
                row["attack_strategy"] = ATTACK_STRATEGY

                row.update({c: base_row[c] for c in ATTACKER_COLUMNS})

                row["crash_enabled"] = str(fraction > 0).lower()
                row["unavailable_node_fraction"] = fraction
                row["crash_duration_intervals"] = duration

                writer.writerow(row)
    
    assert len(crash_conditions) == 21
    assert config_id == total

    print("=" * 60)
    print("RUN CONFIGURATIONS GENERATED")
    print("=" * 60)

    print(f"  Attack strategy          : {ATTACK_STRATEGY}")
    print(f"  Base configurations      : {len(base_rows)}")
    print(f"  Conditions per base      : {len(crash_conditions)}")
    print(f"  Baseline configurations  : {len(base_rows)}")
    print(f"  Crash configurations     : {total - len(base_rows)}")
    print(f"  Total configurations     : {total}")

    print()
    print(f"Output file: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
