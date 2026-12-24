import argparse
import json
import sys
from pathlib import Path


PASS = "PASS"
FAIL = "FAIL"
NA = "N/A"


def load(path):
    with open(path) as f:
        return json.load(f)

def sim_result(doc):
    return doc["simulationResult"]

def check_outcome_agreement(doc):
    sr = sim_result(doc)

    diags = sr.get("replicationDiagnostics")
    status_list = sr.get("status")

    if not isinstance(diags, list) or not diags:
        return {
            "status": NA,
            "evidence": "replicationDiagnostics absent or empty",
            "note": None
        }

    if not isinstance(status_list, list) or len(diags) != len(status_list):
        return {
            "status": FAIL,
            "evidence": "Length mismatch with status",
            "note": None
        }

    bad = []
    checked = 0

    for i, (d, st) in enumerate(zip(diags, status_list)):
        if not isinstance(d, dict) or "crashEnabled" not in d:
            bad.append((i, "Missing crash diagnostics"))
            continue

        if not d["crashEnabled"]:
            continue

        if st not in ("success", "failure"):
            continue

        checked += 1

        disagreement = d.get("honestOutcomeDisagreementAtEnd")

        if disagreement != 0:
            bad.append((i, f"Outcome disagreement: {disagreement}"))

    return {
        "status": FAIL if bad else (PASS if checked > 0 else NA),
        "evidence": f"{checked} resolved crash-enabled rounds checked",
        "note": None if not bad else (
            f"{len(bad)} violation(s); "
            f"first: round {bad[0][0]}: {bad[0][1]}"
        )
    }
    
SINGLE_FILE_CHECKS = [
    ("C1. honest outcome agreement", check_outcome_agreement),
]

def run_single(path):
    doc = load(path)
    results = {}

    for name, fn in SINGLE_FILE_CHECKS:
        try:
            results[name] = fn(doc)
        except Exception as e:
            results[name] = {
                "status": FAIL,
                "evidence": None,
                "note": f"Checker error: {e}"
            }

    return results

def print_single_report(path, results):
    print(f"\n=== {path} ===")

    for name, r in results.items():
        line = f"  [{r['status']:7s}] {name}"

        if r.get("evidence"):
            line += f" -- {r['evidence']}"

        print(line)

        if r.get("note"):
            print(f"            {r['note']}")

def main():
    parser = argparse.ArgumentParser(
        description="Check crash-recovery invariants."
    )

    parser.add_argument("paths", nargs="+")
    args = parser.parse_args()

    files = []

    for path in args.paths:
        p = Path(path)

        if p.is_dir():
            files.extend(sorted(p.rglob("*.json")))
        elif p.is_file() and p.suffix.lower() == ".json":
            files.append(p)
        else:
            parser.error(f"Invalid path: {path}")

    files = list(dict.fromkeys(files))

    if not files:
        parser.error("No JSON files found.")

    any_fail = False

    for path in files:
        try:
            results = run_single(path)
            print_single_report(path, results)

            if any(r["status"] == FAIL for r in results.values()):
                any_fail = True

        except Exception as e:
            print(f"\n[FAIL] {path}: {e}")
            any_fail = True

    sys.exit(1 if any_fail else 0)


if __name__ == "__main__":
    main()