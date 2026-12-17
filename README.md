# Network Cutover Regression Comparator

[![Tests](https://github.com/iamsamrz/network-cutover-regression-comparator/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/iamsamrz/network-cutover-regression-comparator/actions/workflows/tests.yml)
[![Latest release](https://img.shields.io/github/v/release/iamsamrz/network-cutover-regression-comparator)](https://github.com/iamsamrz/network-cutover-regression-comparator/releases/latest)
[![MIT license](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue)](#quick-start)
[![Coverage](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fiamsamrz%2Fnetwork-cutover-regression-comparator%2Fcoverage-badge%2Fcoverage-badge.json)](https://github.com/iamsamrz/network-cutover-regression-comparator/actions/workflows/tests.yml)

Compare a known-good [Network Cutover Lab](https://github.com/iamsamrz/network-cutover-lab) run with a candidate run. The offline CLI matches JSON reports by relative path and exports a Markdown review or JSON differences.

## Quick start

Use Python 3.9 or later from the repository root. The input directories are extracted Lab report bundles.

```sh
python3 comparator.py --baseline baseline-reports --candidate candidate-reports > review.md
python3 comparator.py --baseline baseline-reports --candidate candidate-reports --format json > differences.json
```

| Change | Expected result |
| --- | --- |
| JSON spacing and object key order change | **PASS**, exit 0 |
| Parallel validation slips from zero slack to minus 60 seconds | **FAIL**, exit 1, with the old and new slack values |
| Site B’s unresolved routing-neighbor check disappears from the handoff | **FAIL**, exit 1, with the removed item |

Only JSON files are compared. Array order is significant, including the order of timeline events. Changes to report values such as pin provenance and evidence hashes appear in the diff. Value differences use JSON Pointer paths and include the relevant before or after value. Invalid inputs exit 2 with an error on stderr.

## Replay the Lab demo

Generate a baseline with [Network Cutover Lab v1.0.0](https://github.com/iamsamrz/network-cutover-lab/releases/tag/v1.0.0) or extract its Actions report artifact. From this repository:

```sh
python3 examples/replay_lab_comparisons.py --baseline baseline-reports --output lab-comparisons
```

The replay creates three candidate folders and writes a Markdown and JSON review for each. CI rebuilds the pinned Lab baseline and uploads the six reviews as **lab-regression-reviews**.

See the [changelog](CHANGELOG.md) and [contribution guide](CONTRIBUTING.md).
