"""Compare two directories of network cutover JSON reports."""

import argparse
from html import escape
import json
import math
from pathlib import Path
import sys


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def finite_number(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError(f"non-finite JSON number: {text}")
    return value


def load_reports(root):
    if not root.is_dir():
        raise ValueError(f"report directory does not exist: {root}")
    reports = {}
    for file in sorted(root.rglob("*.json")):
        relative = file.relative_to(root).as_posix()
        try:
            reports[relative] = json.loads(
                file.read_text(encoding="utf-8"), object_pairs_hook=unique_keys,
                parse_float=finite_number, parse_constant=finite_number,
            )
        except (ValueError, OSError, RecursionError) as exc:
            raise ValueError(f"{relative}: {exc}") from exc
    if not reports:
        raise ValueError(f"no JSON reports in {root}")
    return reports


def pointer(path, token):
    return path + "/" + str(token).replace("~", "~0").replace("/", "~1")


def value_changes(before, after, path=""):
    if isinstance(before, dict) and isinstance(after, dict):
        for key in sorted(before.keys() | after.keys()):
            location = pointer(path, key)
            if key not in after:
                yield {"kind": "removed_value", "path": location, "before": before[key]}
            elif key not in before:
                yield {"kind": "added_value", "path": location, "after": after[key]}
            else:
                yield from value_changes(before[key], after[key], location)
    elif isinstance(before, list) and isinstance(after, list):
        for index in range(max(len(before), len(after))):
            location = pointer(path, index)
            if index >= len(after):
                yield {"kind": "removed_value", "path": location, "before": before[index]}
            elif index >= len(before):
                yield {"kind": "added_value", "path": location, "after": after[index]}
            else:
                yield from value_changes(before[index], after[index], location)
    elif before != after or isinstance(before, bool) != isinstance(after, bool):
        yield {"kind": "changed_value", "path": path, "before": before, "after": after}


def compare(baseline, candidate):
    before, after = load_reports(baseline), load_reports(candidate)
    differences = []
    for file in sorted(before.keys() | after.keys()):
        if file not in after:
            differences.append({"file": file, "kind": "removed_report"})
        elif file not in before:
            differences.append({"file": file, "kind": "added_report"})
        else:
            differences.extend({"file": file, **change}
                               for change in value_changes(before[file], after[file]))
    return {
        "status": "fail" if differences else "pass",
        "baseline_reports": len(before),
        "candidate_reports": len(after),
        "differences": differences,
    }


def markdown_text(text):
    return "".join("\\" + char if char in "\\`*_{}[]~|" else char
                   for char in escape(" ".join(text.split()), quote=False))


def markdown(report):
    lines = [
        "# Cutover regression comparison", "", f"**{report['status'].upper()}**", "",
        f"- Baseline JSON reports: {report['baseline_reports']}",
        f"- Candidate JSON reports: {report['candidate_reports']}",
        f"- Differences: {len(report['differences'])}",
    ]
    if report["differences"]:
        lines.extend(["", "## Differences", ""])
    for item in report["differences"]:
        file = markdown_text(item["file"])
        kind = item["kind"].replace("_", " ")
        location = markdown_text(item.get("path") or "(root)")
        lines.append(f"- **{file}** · {kind} at {location}")
        for field in ("before", "after"):
            if field in item:
                value = markdown_text(json.dumps(item[field], sort_keys=True))
                lines.append(f"  - {field.capitalize()}: {value}")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--format", choices=("json", "markdown"), default="markdown")
    args = parser.parse_args(argv)
    try:
        report = compare(args.baseline, args.candidate)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"Invalid comparison input: {exc}", file=sys.stderr)
        return 2
    print(markdown(report) if args.format == "markdown" else json.dumps(report, indent=2))
    return int(report["status"] == "fail")


if __name__ == "__main__":
    sys.exit(main())
