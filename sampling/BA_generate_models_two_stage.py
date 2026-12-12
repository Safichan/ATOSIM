#!/usr/bin/env python3
"""
Generate ATOSIM models for crash-recovery
selfish-mining experiments.

System models
-------------
Generate one baseline system model per base configuration.
Reuse its model structure for all 20 crash-recovery
conditions by modifying the CrashSpecification.

Attack models
-------------
Generate one selfish-mining attack model per base
configuration and reuse it across all corresponding
crash-recovery conditions.

Input
-----
BA_run_configurations_selfish.csv

Folder layout
-------------
generated_models_crash_recovery/
    system_models/
        sys-1/
        ...
    attack_models/
        selfish/
            atk-1/
            ...

Usage
-----
python BA_generate_models_two_stage.py
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import shutil
import sys
import uuid
from pathlib import Path


ATTACK_STRATEGY = "selfish"

CRASH_START_AFTER_BLOCK_INTERVALS = 5

BASE_FILES = (
    "Net.blockchainsystem",
    "Net.p2pnetwork",
    "Net.nodeallocation",
    "Net.bscmrepository",
    "Net.blockchainsystemcomponentrepository",
    "Net.geographicalregions",
    "Net.linkallocation",
    "Net.transactions",
    "Net.attackmodel",
    "representations.aird",
)


# ─────────────────────────────────────────────
# Shared helpers
# ─────────────────────────────────────────────

def _replace_attr(text: str, attr: str, new_value: str) -> tuple[str, int]:
    pattern = re.compile(rf'(\b{re.escape(attr)}=")[^"]*(")')
    new_text, n = pattern.subn(lambda m: f'{m.group(1)}{new_value}{m.group(2)}', text)
    return new_text, n


def _require(text: str, attr: str, n: int, path: Path, expected_min: int = 1) -> None:
    if n < expected_min:
        raise RuntimeError(
            f"{path}: expected to replace attribute {attr!r} at least "
            f"{expected_min} time(s), but replaced {n}."
        )


def _new_id() -> str:
    return "_" + uuid.uuid4().hex


# ─────────────────────────────────────────────
# Stage 1 patches  (system parameters)
# ─────────────────────────────────────────────

def patch_blockchainsystem(path: Path, block_creation_interval: str, max_block_size: str) -> None:
    text = path.read_text(encoding="utf-8")
    text, n1 = _replace_attr(text, "MeanBlockTime", f"{float(block_creation_interval)}")
    _require(text, "MeanBlockTime", n1, path)
    text, n2 = _replace_attr(text, "MaxBlockSize", str(int(round(float(max_block_size)))))
    _require(text, "MaxBlockSize", n2, path)
    path.write_text(text, encoding="utf-8")
    

def patch_crash_specification(
    path: Path,
    crash_enabled: str,
    unavailable_node_fraction: str,
    crash_duration_intervals: str,
) -> None:

    text = path.read_text(encoding="utf-8")

    crash_block = (
        f'<CrashSpecification '
        f'crashEnabled="{crash_enabled}" '
        f'crashDuration="{crash_duration_intervals}" '
        f'unavailableNodeFraction="{unavailable_node_fraction}" '
        f'crashStartAfterBlockIntervals="{CRASH_START_AFTER_BLOCK_INTERVALS}"/>'
    )

    pattern = re.compile(r"<CrashSpecification\b[^>]*/>")

    text, n = pattern.subn(lambda m: crash_block, text)

    if n == 0:
        closing_tag = "</blockchainsystem:BlockchainSystem>"

        if closing_tag not in text:
            raise RuntimeError(
                f"{path}: closing BlockchainSystem tag not found."
            )

        if "<CrashSpecification" in text:
            raise RuntimeError(
                f"{path}: unexpected CrashSpecification format."
            )

        text = text.replace(
            closing_tag,
            f"  {crash_block}\n{closing_tag}",
            1,
        )

    elif n != 1:
        raise RuntimeError(
            f"{path}: multiple CrashSpecifications found."
        )

    path.write_text(text, encoding="utf-8")


_NODE_ALLOC_BLOCK  = re.compile(r"<NodeAllocations\b[^>]*>.*?</NodeAllocations>", re.DOTALL)
_NODE_TEMPLATE_BLOCK = re.compile(r"<NodeTemplates\b[^>]*>.*?</NodeTemplates>", re.DOTALL)


def _clone_node_allocation(block: str) -> tuple[str, str]:
    defined_ids = set(re.findall(r'\bid="([^"]+)"', block))
    mapping = {old: _new_id() for old in defined_ids}

    def repl(m: "re.Match[str]") -> str:
        value = m.group(1)
        return f'"{mapping[value]}"' if value in mapping else m.group(0)

    new_block = re.sub(r'"([^"]+)"', repl, block)
    outer = re.search(r'<NodeAllocations\b[^>]*\bid="([^"]+)"', new_block)
    if outer is None:
        raise RuntimeError("Cloned NodeAllocations block lost its outer id.")
    return outer.group(1), new_block


def patch_topology(target: Path, node_degree: str, validator_count: str) -> str:
    """Patch topology, carving out one dedicated 1-node NodeSystem for the attacker.

    Returns the (freshly cloned) <NodeSystem> id of that dedicated node. It is
    placed *first* among the <NodeTemplates> entries written to Net.p2pnetwork:
    BlockchainSystemModelLoader.repairDanglingAttackerLinks (Java) falls back to
    the first node system of the paired topology whenever an attack model's
    linkedNodeSystem href doesn't resolve -- which is the case for every system
    model except the one literal reference model an attack model was generated
    against, since node-allocation ids are fresh UUIDs per system model. Placing
    the dedicated node first makes that fallback land on it too.
    """
    nodealloc_path = target / "Net.nodeallocation"
    p2p_path       = target / "Net.p2pnetwork"

    nodealloc_text = nodealloc_path.read_text(encoding="utf-8")
    p2p_text       = p2p_path.read_text(encoding="utf-8")

    archetypes = _NODE_ALLOC_BLOCK.findall(nodealloc_text)
    if not archetypes:
        raise RuntimeError(f"{nodealloc_path}: no <NodeAllocations> blocks found.")

    total = int(validator_count)
    if total < 2:
        raise ValueError(
            f"validator_count must be >= 2 (1 dedicated attacker node + "
            f">=1 honest node), got {validator_count!r}"
        )
    honest_total = total - 1
    n_full, remainder = divmod(honest_total, 4)
    counts = [1] + [4] * n_full + ([remainder] if remainder else [])

    new_outer_ids: list[str] = []
    new_blocks: list[str]    = []
    for i, _ in enumerate(counts):
        archetype = archetypes[i % len(archetypes)]
        outer_id, cloned = _clone_node_allocation(archetype)
        new_outer_ids.append(outer_id)
        new_blocks.append(cloned)

    attacker_ns_ids = _NODE_SYSTEM_ID.findall(new_blocks[0])
    if len(attacker_ns_ids) != 1:
        raise RuntimeError(
            f"{nodealloc_path}: expected exactly 1 <NodeSystem> in the dedicated "
            f"attacker NodeAllocations block, found {len(attacker_ns_ids)}."
        )
    attacker_ns_id = attacker_ns_ids[0]

    nodealloc_parts  = _NODE_ALLOC_BLOCK.split(nodealloc_text)
    new_nodealloc    = nodealloc_parts[0] + "\n  ".join(new_blocks) + nodealloc_parts[-1]
    nodealloc_path.write_text(new_nodealloc, encoding="utf-8")

    def make_template(outer_id: str, count: int) -> str:
        return (
            f'<NodeTemplates id="{_new_id()}" NumberOfNodeOccurences="{count}">\n'
            f'        <Allocation href="Net.nodeallocation#{outer_id}"/>\n'
            f"      </NodeTemplates>"
        )

    template_block = "\n      ".join(
        make_template(oid, c) for oid, c in zip(new_outer_ids, counts)
    )

    p2p_parts = _NODE_TEMPLATE_BLOCK.split(p2p_text)
    if len(p2p_parts) < 2:
        raise RuntimeError(f"{p2p_path}: no <NodeTemplates> blocks found.")
    new_p2p = p2p_parts[0] + template_block + p2p_parts[-1]
    new_p2p, n = _replace_attr(new_p2p, "Connectivity", str(int(node_degree)))
    _require(new_p2p, "Connectivity", n, p2p_path)
    p2p_path.write_text(new_p2p, encoding="utf-8")

    return attacker_ns_id


def patch_linkallocation(path: Path, bandwidth_mbps: str) -> None:
    """Patch Throughput (bps) from a bandwidth value given in Mbit/s, and force
    Latency to 0 on every link -- propagation is derived purely from
    transmission time (message size / bandwidth), not an independent base
    latency (P2PLink's formula keeps a `latency +` term, but the model always
    supplies 0 for it now).

    Net.linkallocation's Throughput field is bps; P2PLink divides it by 8000
    to get bytes/ms, so the conversion here must match: Mbit/s * 1_000_000.
    """
    bps = int(round(float(bandwidth_mbps) * 1_000_000))
    text = path.read_text(encoding="utf-8")
    text, n_tp = _replace_attr(text, "Throughput", str(bps))
    _require(text, "Throughput", n_tp, path, expected_min=1)
    text, n_lat = _replace_attr(text, "Latency", "0")
    _require(text, "Latency", n_lat, path, expected_min=1)
    path.write_text(text, encoding="utf-8")


def patch_transactions(path: Path, mean_transaction_creation_interval: float) -> None:
    text = path.read_text(encoding="utf-8")
    text, n = _replace_attr(
        text, "MeanTransactionCreationInterval",
        f"{float(mean_transaction_creation_interval)}"
    )
    _require(text, "MeanTransactionCreationInterval", n, path)
    path.write_text(text, encoding="utf-8")


# ─────────────────────────────────────────────
# Stage 2 patches  (attacker-capability parameters)
# ─────────────────────────────────────────────

_ATTACKERS_BLOCK = re.compile(r"<attackers\b.*?</attackers>", re.DOTALL)
_NODE_SYSTEM_ID  = re.compile(r'<NodeSystem\b[^>]*\bid="([^"]+)"')
_ATTACK_TAG      = re.compile(r"<attack\b.*?>", re.DOTALL)
_MONITORED_NODES = re.compile(r'\s+monitoredNodes="[^"]*"')

# The base template models a SelfishMiningAttack. lead_stubborn/trail_stubborn
# need their own xsi:type, which doesn't have a monitoredNodes feature.
ATTACK_XSI_TYPE = {
    "selfish": "attackmodel:SelfishMiningAttack",
    "lead_stubborn": "attackmodel:LeadStubbornAttack",
    "trail_stubborn": "attackmodel:TrailStubbornAttack",
}


def _set_attack_strategy_type(text: str, strategy: str) -> tuple[str, int]:
    new_type = ATTACK_XSI_TYPE[strategy]
    text, n = re.subn(
        r'xsi:type="attackmodel:SelfishMiningAttack"', f'xsi:type="{new_type}"', text, count=1
    )
    if strategy != "selfish":
        text = _MONITORED_NODES.sub("", text, count=1)
    return text, n


def _set_attack_gamma(text: str, gamma_value: str) -> tuple[str, int]:
    match = _ATTACK_TAG.search(text)
    if match is None:
        return text, 0
    tag = match.group(0)
    if "gamma=" in tag:
        new_tag = re.sub(r'gamma="[^"]*"', f'gamma="{gamma_value}"', tag)
    elif tag.endswith("/>"):
        new_tag = f'{tag[:-2]} gamma="{gamma_value}"/>'
    else:
        new_tag = f'{tag[:-1]} gamma="{gamma_value}">'
    return text[:match.start()] + new_tag + text[match.end():], 1


def patch_attackmodel(
    path: Path,
    attacker_hash_power: str,
    attacker_ns_id: str,
    gamma: str,
) -> None:
    """Patch Net.attackmodel with attacker-capability parameters (Stage 2).

    attacker_ns_id is the dedicated 1-node NodeSystem id carved out by
    patch_topology for whichever system model this attack model is being
    generated against (see patch_topology's docstring) -- there is no
    selection to make here, the attacker's NodeSystem is fixed by construction.
    """
    text = path.read_text(encoding="utf-8")

    if _ATTACKERS_BLOCK.search(text) is None:
        raise RuntimeError(f"{path}: no <attackers> block found.")

    attacker_id = _new_id()
    power_share = f"{float(attacker_hash_power)}"

    attacker_block = (
        f'<attackers id="{attacker_id}" powerShare="{power_share}">\n'
        f'    <linkedNodeSystem href="Net.nodeallocation#{attacker_ns_id}"/>\n'
        f"  </attackers>"
    )

    parts = _ATTACKERS_BLOCK.split(text)
    text  = parts[0] + attacker_block + parts[-1]

    if "monitoredNodes=" in text:
        text, n = _replace_attr(text, "monitoredNodes", attacker_id)
        _require(text, "monitoredNodes", n, path)

    text, n = _set_attack_gamma(text, f"{float(gamma)}")
    _require(text, "gamma", n, path)

    path.write_text(text, encoding="utf-8")


# ─────────────────────────────────────────────
# Two-stage generation
# ─────────────────────────────────────────────

def generate_system_model(
    base_dir: Path,
    sys_dir: Path,
    row: dict,
) -> str:
    """Stage 1: copy base files (excluding Net.attackmodel) and apply system-parameter patches.

    sys_dir is created (or reused if it already exists — idempotent).
    Net.attackmodel is intentionally excluded — it lives in attack_models/ only.

    Returns the dedicated attacker NodeSystem id from patch_topology.
    """
    sys_dir.mkdir(parents=True, exist_ok=True)

    for name in BASE_FILES:
        if name == "Net.attackmodel":
            continue                      # attack model is generated separately
        src = base_dir / name
        if not src.exists():
            continue
        shutil.copy2(src, sys_dir / name)

    patch_blockchainsystem(
        sys_dir / "Net.blockchainsystem",
        row["block_creation_interval"],
        row["max_block_size"],
    )
    
    attacker_ns_id = patch_topology(sys_dir, row["node_degree"], row["validator_count"])
    patch_linkallocation(sys_dir / "Net.linkallocation", row["bandwidth"])
    
    patch_crash_specification(
        sys_dir / "Net.blockchainsystem",
        row["crash_enabled"],
        row["unavailable_node_fraction"],
        row["crash_duration_intervals"],
    )
    
    return attacker_ns_id


def generate_system_model_variant(
    baseline_dir: Path,
    sys_dir: Path,
    row: dict,
) -> None:
    """Generate a crash-recovery variant of a baseline system model.

    Reuse the baseline model structure and modify only
    the CrashSpecification.
    """
    sys_dir.mkdir(parents=True, exist_ok=True)

    for name in BASE_FILES:
        if name == "Net.attackmodel":
            continue
        src = baseline_dir / name
        if not src.exists():
            continue
        shutil.copy2(src, sys_dir / name)

    patch_crash_specification(
        sys_dir / "Net.blockchainsystem",
        row["crash_enabled"],
        row["unavailable_node_fraction"],
        row["crash_duration_intervals"],
    )


def generate_pair_model(
    base_dir: Path,
    atk_dir: Path,
    row: dict,
    attacker_ns_id: str,
) -> None:
    """Stage 2: copy Net.attackmodel from base and patch with attacker-capability params.

    Only Net.attackmodel is written into atk_dir — system files live in system_models/
    and are not duplicated here.

    atk_dir is always recreated from scratch to ensure reproducibility.
    """
    if atk_dir.exists():
        shutil.rmtree(atk_dir)
    atk_dir.mkdir(parents=True)

    src = base_dir / "Net.attackmodel"
    if not src.exists():
        return                            # no attack model in base template — skip

    dst = atk_dir / "Net.attackmodel"
    shutil.copy2(src, dst)

    strategy = row.get("attack_strategy", "selfish")
    text, n = _set_attack_strategy_type(dst.read_text(encoding="utf-8"), strategy)
    _require(text, "xsi:type", n, dst)
    dst.write_text(text, encoding="utf-8")

    if row.get("attacker_hash_power"):
        patch_attackmodel(
            dst,
            row["attacker_hash_power"],
            attacker_ns_id,
            row.get("tie_breaking_parameter", "0.0"),
        )


def validate_run_configurations(
    run_configurations: list[dict],
    config_groups: dict[str, list[dict]]
) -> None:
    '''
        config: A single run configuration
        
        configs: 21 run configuration per base configuration
        
        run_configuration: All 210 run configurations
    '''
    
    expected_crash_conditions = {(0.0, 0.0)}
    for fraction in [0.10, 0.20, 0.30, 0.40, 0.50]:
        for duration in [0.5, 1.0, 2.0, 3.0]:
            expected_crash_conditions.add((fraction, duration))
    
    # Check for duplicate IDs
    for column in ["config_id", "system_config_id"]:
        ids = [config[column] for config in run_configurations]

        if len(ids) != len(set(ids)):
            raise RuntimeError(f"Duplicate values in {column}.")


    used_attacker_ids = set()
    for base_config_id, configs in config_groups.items():
        
        # Check if each config group has all variations crash conditions
        if len(configs) != len(expected_crash_conditions):
            raise RuntimeError(
                f"Base {base_config_id}: unexpected number of crash conditions {len(configs)}."
            )

        baseline_configs = [
            config for config in configs
            if config["crash_enabled"] == "false"
        ]
        
         # Check for multiple baselines
        if len(baseline_configs) != 1:
            raise RuntimeError(
                f"Base {base_config_id}: expected exactly one baseline."
            )

        baseline_config = baseline_configs[0]
        
        # Check if attack strategy is selfish mining
        if baseline_config["attack_strategy"] != ATTACK_STRATEGY:
            raise RuntimeError(
                f"Base {base_config_id}: unexpected attack strategy."
            )

        actual_conditions = set()
        
        constant_columns = [
            "validator_count",
            "node_degree",
            "bandwidth",
            "block_creation_interval",
            "max_block_size",
            "attacker_config_id",
            "attack_strategy",
            "attacker_hash_power",
            "tie_breaking_parameter",
        ]

        for config in configs:
            # Check consistency of constant parameters
            for column in constant_columns:
                if config[column] != baseline_config[column]:
                    raise RuntimeError(
                        f"Base {base_config_id}: inconsistent {column}."
                    )

            fraction = float(config["unavailable_node_fraction"])
            duration = float(config["crash_duration_intervals"])
            actual_conditions.add((fraction, duration))

            # Check consistency of crash_enabled
            expected_enabled = "true" if fraction > 0 else "false"

            if config["crash_enabled"] != expected_enabled:
                raise RuntimeError(
                    f"Config {config['config_id']}: "
                    "inconsistent crash_enabled."
                )

        if actual_conditions != expected_crash_conditions:
            raise RuntimeError(
                f"Base {base_config_id}: incorrect crash conditions."
            )

        attacker_id = baseline_config["attacker_config_id"]
        # Check for duplicate attackers 
        if attacker_id in used_attacker_ids:
            raise RuntimeError(
                f"Duplicate attacker_config_id: {attacker_id}."
            )

        used_attacker_ids.add(attacker_id)

# ─────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────

def main() -> int:
    script_dir = Path(__file__).resolve().parent

    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--run-csv",
        type=Path,
        default=script_dir / "BA_run_configurations_selfish.csv",
        help="Path to the crash-recovery run configurations CSV.",
    )
    parser.add_argument(
        "--base",
        type=Path,
        default=script_dir / "threesim-net-2sc",
        help="Path to the base model template directory.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=script_dir / "generated_models_crash_recovery",
        help="Root output directory.",
    )
    parser.add_argument(
        "--mean-trx-interval",
        type=float,
        default=None,
        help="If set, overwrites MeanTransactionCreationInterval (ms) in Net.transactions.",
    )
    args = parser.parse_args()

    if not args.run_csv.is_file():
        print(f"CSV not found: {args.run_csv}", file=sys.stderr)
        return 1
    if not args.base.is_dir():
        print(f"Base template directory not found: {args.base}", file=sys.stderr)
        return 1

    sys_models_dir = args.out / "system_models"
    atk_models_dir = args.out / "attack_models"
    strategy_dir = atk_models_dir / ATTACK_STRATEGY
    
    sys_models_dir.mkdir(parents=True, exist_ok=True)
    atk_models_dir.mkdir(parents=True, exist_ok=True)
    strategy_dir.mkdir(parents=True, exist_ok=True)

    required_columns = {
        "config_id",
        "base_config_id",
        "system_config_id",
        "validator_count",
        "node_degree",
        "bandwidth",
        "block_creation_interval",
        "max_block_size",
        "attacker_config_id",
        "attack_strategy",
        "attacker_hash_power",
        "tie_breaking_parameter",
        "crash_enabled",
        "unavailable_node_fraction",
        "crash_duration_intervals",
    }
    
    with args.run_csv.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = required_columns - set(reader.fieldnames or [])
        if missing:
            print(
                f"Run CSV missing columns: {sorted(missing)}",
                file=sys.stderr,
            )
            return 1
        run_configurations = list(reader)

    if not run_configurations:
        print("Run configurations CSV is empty.", file=sys.stderr)
        return 1
    
    # Group run configurations by base configuration (base_config_id)
    # First argument is the base_config_id and second argument is the actual run configuration
    config_groups: dict[str, list[dict]] = {}
    
    for config in run_configurations:
        base_config_id = config["base_config_id"].strip()

        if base_config_id not in config_groups:
            config_groups[base_config_id] = []

        config_groups[base_config_id].append(config)
        
    print(f"Base configurations: {len(config_groups)}")
    print(f"Run configurations:  {len(run_configurations)}")
    print(f"Attack strategy:     {ATTACK_STRATEGY}")
    print()
        
    validate_run_configurations(
        run_configurations,
        config_groups
    )
    
    # Track the number of system configurations created
    sys_count = 0
    # Track the number of attacker configurations created
    atk_count = 0

    # Generate models for each base configuration
    for base_config_id, configs in config_groups.items():

        print(f"Generating base config {base_config_id}...")

        baseline_config = next(
            config for config in configs
            if config["crash_enabled"] == "false"
        )

        baseline_sys_id = baseline_config["system_config_id"]

        baseline_dir = (
            sys_models_dir / f"sys-{baseline_sys_id}"
        )

        # Generate baseline system model
        attacker_ns_id = generate_system_model(
            args.base,
            baseline_dir,
            baseline_config,
        )

        if args.mean_trx_interval is not None:
            patch_transactions(
                baseline_dir / "Net.transactions",
                args.mean_trx_interval,
            )

        sys_count += 1

        # Generate crash-recovery variants
        for config in configs:

            if config["crash_enabled"] == "false":
                continue

            sys_id = config["system_config_id"]
            sys_dir = sys_models_dir / f"sys-{sys_id}"

            generate_system_model_variant(
                baseline_dir,
                sys_dir,
                config,
            )

            sys_count += 1

        # Generate corresponding attack model
        attacker_id = baseline_config["attacker_config_id"]

        atk_dir = strategy_dir / f"atk-{attacker_id}"

        generate_pair_model(
            args.base,
            atk_dir,
            baseline_config,
            attacker_ns_id,
        )

        if not (atk_dir / "Net.attackmodel").is_file():
            raise RuntimeError(
                f"Attack model missing: {atk_dir}"
            )

        atk_count += 1

    # Verify model counts
    if sys_count != len(run_configurations):
        raise RuntimeError(
            "Unexpected number of generated system models."
        )

    if atk_count != len(config_groups):
        raise RuntimeError(
            "Unexpected number of generated attack models."
        )

    print()
    print("=" * 60)
    print("MODEL GENERATION COMPLETED")
    print("=" * 60)

    print(f"Base configurations: {len(config_groups)}")
    print(f"System models:       {sys_count}")
    print(f"Attack models:       {atk_count}")
    print(f"Output directory:    {args.out}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
