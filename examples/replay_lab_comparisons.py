"""Create three candidate runs from a Network Cutover Lab report directory."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys


COMPARATOR = Path(__file__).resolve().parents[1] / "comparator.py"
RECOVERY = Path("parallel-validation/recovery-options.json")
HANDOFF = Path("rollback-to-closeout/handoff.json")


def change_report(path, edit):
    report = json.loads(path.read_text(encoding="utf-8"))
    edit(report)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def formatting(directory):
    for path in directory.rglob("*.json"):
        report = json.loads(path.read_text(encoding="utf-8"))
        path.write_text(json.dumps(report, sort_keys=True, separators=(",", ":")), encoding="utf-8")


def rollback_slack(directory):
    def update(report):
        parallel = next(option for option in report["options"] if option["id"] == "parallel-validation")
        parallel.update(rollback_slack_seconds=-60, projected_finish="2026-12-20T04:46:00+00:00",
                        status="shortfall")
    change_report(directory / RECOVERY, update)


def missing_item(directory):
    def update(report):
        items = report["open_items"]
        report["open_items"] = [item for item in items if item["check"] != "Site B routing neighbor"]
        if len(report["open_items"]) == len(items):
            raise ValueError("expected a Site B routing neighbor handoff item")
    change_report(directory / HANDOFF, update)


def replay(baseline, output):
    output.mkdir()
    scenarios = [("formatting", formatting, 0), ("rollback-slack", rollback_slack, 1),
                 ("missing-handoff-item", missing_item, 1)]
    for name, edit, expected in scenarios:
        candidate = output / name
        shutil.copytree(baseline, candidate)
        edit(candidate)
        for fmt, suffix in [("markdown", "md"), ("json", "json")]:
            result = subprocess.run(
                [sys.executable, str(COMPARATOR), "--baseline", str(baseline),
                 "--candidate", str(candidate), "--format", fmt], capture_output=True, check=False,
            )
            if result.returncode != expected:
                raise ValueError(f"{name}: expected exit {expected}, got {result.returncode}: {result.stderr.decode()}")
            (output / f"{name}.{suffix}").write_bytes(result.stdout)
        print(f"{name}: exit {expected} in both formats")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="new directory outside the baseline")
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(args.baseline.resolve()):
        parser.error("output must be outside the baseline reports")
    replay(args.baseline, args.output)
