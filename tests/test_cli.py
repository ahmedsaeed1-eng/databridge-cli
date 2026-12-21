import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class CLITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.csv = self.folder / "input.csv"
        self.csv.write_text("a,b\n1,hello\n2,world\n", encoding="utf-8")

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "databridge", *map(str, args)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    def test_stdin_csv_including_utf8_bom(self):
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "databridge",
                "validate",
                "-",
                "--input-format",
                "csv",
            ],
            input=b"\xef\xbb\xbfa,b\r\n1,2\r\n",
            capture_output=True,
            cwd=ROOT,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["columns"], ["a", "b"])

    def test_stdin_requires_format(self):
        result = self.run_cli("validate", "-")
        self.assertEqual(result.returncode, 1)
        self.assertIn("--input-format", json.loads(result.stderr)["error"])

    def test_validate_and_select(self):
        result = self.run_cli("validate", self.csv)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            json.loads(result.stdout), {"valid": True, "rows": 2, "columns": ["a", "b"]}
        )
        result = self.run_cli(
            "select", self.csv, "--column", "b", "--column", "a", "--to", "json"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(list(json.loads(result.stdout)[0]), ["b", "a"])

    def test_dry_run_and_no_overwrite(self):
        target = self.folder / "out.json"
        result = self.run_cli(
            "convert", self.csv, "--to", "json", "-o", target, "--dry-run"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["writes"], 0)
        self.assertFalse(target.exists())
        result = self.run_cli("convert", self.csv, "--to", "json", "-o", target)
        self.assertEqual(result.returncode, 0, result.stderr)
        saved = target.read_bytes()
        self.assertEqual(json.loads(saved)[0]["a"], "1")
        result = self.run_cli("convert", self.csv, "--to", "json", "-o", target)
        self.assertEqual(result.returncode, 1)
        self.assertIn("already exists", json.loads(result.stderr)["error"])
        self.assertEqual(target.read_bytes(), saved)

    def test_validation_error_is_structured(self):
        self.csv.write_text("a,b\nx\n", encoding="utf-8")
        result = self.run_cli("validate", self.csv)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("width", json.loads(result.stderr)["error"])

    def test_utf8_output(self):
        self.csv.write_text("name\nمريم\n", encoding="utf-8")
        result = self.run_cli("convert", self.csv, "--to", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), [{"name": "مريم"}])

    def test_markdown_and_summary(self):
        result = self.run_cli("markdown", self.csv)
        self.assertEqual(result.returncode, 0)
        self.assertIn("| 2 | world |", result.stdout)
        result = self.run_cli("summary", self.csv)
        self.assertEqual(json.loads(result.stdout)["fields"][0]["types"], {"string": 2})


if __name__ == "__main__":
    unittest.main()
