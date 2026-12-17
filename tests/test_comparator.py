import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from comparator import compare, load_reports, main

ROOT = Path(__file__).resolve().parents[1]


class ComparatorTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.baseline = Path(directory.name) / "baseline"
        self.candidate = Path(directory.name) / "candidate"

    def write(self, root, name, text):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def args(self):
        return ["--baseline", str(self.baseline), "--candidate", str(self.candidate)]

    def test_formatting_and_key_order_do_not_change_results(self):
        self.write(self.baseline, "nested/report.json", '{"z":1,"a":[{"b":true,"a":null}]}')
        self.write(self.candidate, "nested/report.json", '{\n"a":[{"a":null,"b":true}],"z":1.0\n}')
        self.write(self.candidate, "README.md", "ignored")
        result = subprocess.run([sys.executable, str(ROOT / "comparator.py"), *self.args()],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("**PASS**", result.stdout)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main([*self.args(), "--format", "json"]), 0)
        self.assertEqual(json.loads(out.getvalue())["differences"], [])

    def test_changed_slack_and_removed_handoff_in_both_formats(self):
        self.write(self.baseline, "recovery-options.json", '{"options":[{"rollback_slack_seconds":0}]}')
        self.write(self.candidate, "recovery-options.json", '{"options":[{"rollback_slack_seconds":-60}]}')
        self.write(self.baseline, "handoff.json", '{"open_items":[{"check":"Site B routing neighbor"}]}')
        self.write(self.candidate, "handoff.json", '{"open_items":[]}')
        for fmt in ("json", "markdown"):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main([*self.args(), "--format", fmt]), 1)
            if fmt == "json":
                differences = json.loads(out.getvalue())["differences"]
                removed, changed = differences
                self.assertEqual(removed["before"]["check"], "Site B routing neighbor")
                self.assertEqual(removed["kind"], "removed_value")
                self.assertEqual(changed["path"], "/options/0/rollback_slack_seconds")
                self.assertEqual((changed["before"], changed["after"]), (0, -60))
            else:
                self.assertIn("**FAIL**", out.getvalue())
                self.assertIn("Site B routing neighbor", out.getvalue())
                self.assertIn("After: -60", out.getvalue())

    def test_added_removed_and_type_changed_values(self):
        self.write(self.baseline, "removed.json", '{}')
        self.write(self.candidate, "added.json", '{}')
        self.write(self.baseline, "values.json", '{"~key/": true, "removed": null,"list":[]}')
        self.write(self.candidate, "values.json", '{"~key/": 1, "added": null,"list":[1]}')
        self.write(self.baseline, "root.json", '["one","two"]')
        self.write(self.candidate, "root.json", '["two","one"]')
        output = compare(self.baseline, self.candidate)
        self.assertEqual({item["kind"] for item in output["differences"]}, {
            "added_report", "removed_report", "added_value", "removed_value", "changed_value"
        })
        path = next(item for item in output["differences"] if item.get("path") == "/~0key~1")
        self.assertIs(path["before"], True)
        self.assertEqual(path["after"], 1)
        self.assertEqual(len([item for item in output["differences"] if item["file"] == "root.json"]), 2)

    def test_invalid_inputs_emit_no_results(self):
        with self.assertRaisesRegex(ValueError, "does not exist"):
            load_reports(self.baseline)
        self.baseline.mkdir()
        with self.assertRaisesRegex(ValueError, "no JSON reports"):
            load_reports(self.baseline)
        self.write(self.baseline, "report.json", "{}")
        for text, message in [
            ('{"x":1,"x":2}', "duplicate JSON key"),
            ('{"x":NaN}', "non-finite JSON number"),
            ('{"x":1e9999}', "non-finite JSON number"),
            ('{', "Expecting"),
        ]:
            with self.subTest(text=text):
                self.write(self.candidate, "report.json", text)
                with contextlib.redirect_stderr(io.StringIO()) as error, contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(main(self.args()), 2)
                self.assertEqual(out.getvalue(), "")
                self.assertIn(message, error.getvalue())
