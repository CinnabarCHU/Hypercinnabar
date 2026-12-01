"""Compare one installed candidate with the frozen Chapter 6 checks and complete arrays."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "harness/validation/guide-harness"))
from grade_installed import grade_tree

BASELINE = ROOT / "harness/validation/user-guide"
CASES = {
    "insolation": (20, 18, {"guide_peak_22.4"}),
    "etp": (23, 28, {"guide_peak_41", "guide_peak_22.4"}),
    "wayao": (47, 39, set()),
}


def accept(work, kit, output, expected_commit):
    result = grade_tree(work, BASELINE)
    case = result["case"]
    calls, checks, discrepancies = CASES[case]
    manifest = json.loads((kit / "LOCAL_TEST_MANIFEST.json").read_text())
    if manifest["source_commit"] != expected_commit:
        raise ValueError("Candidate was built from a different commit")
    result.update(source_commit=expected_commit, upstream=manifest["revisions"],
                  harness_version=manifest["version"], numeric_comparisons={})
    files = ["prepared-series.csv", "mtm.csv", "master-mtm.csv"]
    if case == "wayao":
        files.extend(["filtered.csv", "age-tiepoints.csv", "tuned.csv"])
    for name in files:
        reference = np.loadtxt(BASELINE / case / name, delimiter=",")
        actual = np.loadtxt(work / "graded" / name, delimiter=",")
        equal_shape = actual.shape == reference.shape
        result["numeric_comparisons"][name] = {
            "shape": list(actual.shape),
            "max_abs_error": float(np.max(np.abs(actual - reference))) if equal_shape else None,
            "within_tolerance": bool(equal_shape and np.allclose(actual, reference, rtol=1e-8, atol=1e-9)),
        }
    result["matches_3_1_1_baseline"] = bool(
        result["execution_ok"] and result["calls"] == calls
        and result["checks_total"] == checks and result["check_outcomes_match_bridge"]
        and set(result["failed_checks"]) == discrepancies
        and all(row["within_tolerance"] for row in result["numeric_comparisons"].values())
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(f"{case}: {result['calls']} tool calls, {result['checks_passed']}/{checks} checks; "
          f"documented discrepancies {sorted(discrepancies)}; "
          f"matches baseline = {result['matches_3_1_1_baseline']}")
    return result["matches_3_1_1_baseline"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("kit", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("commit")
    args = parser.parse_args()
    sys.exit(0 if accept(args.work, args.kit, args.output, args.commit) else 1)
