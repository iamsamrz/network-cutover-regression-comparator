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
