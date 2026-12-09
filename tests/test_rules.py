"""Unit tests for the rule set. Run: python -m unittest discover -s tests"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from docaudit.rules import run_rules, worst_severity  # noqa: E402
from docaudit.scan import scan  # noqa: E402


def _touch(root: Path, rel: str, size: int = 12) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)


class ScanTests(unittest.TestCase):
    def test_records_relative_paths_and_depth(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _touch(root, "a/b/c/report.docx")
            result = scan(root)
            self.assertEqual(result.total_files, 1)
            record = result.records[0]
            self.assertEqual(record.rel, "a/b/c/report.docx")
            self.assertEqual(record.depth, 3)
            self.assertEqual(record.ext, ".docx")

    def test_excludes_are_case_insensitive_globs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _touch(root, "keep.docx")
            _touch(root, "DROP.LOG")
            result = scan(root, excludes=["*.log"])
            self.assertEqual([r.rel for r in result.records], ["keep.docx"])

    def test_missing_path_raises(self) -> None:
        with self.assertRaises(FileNotFoundError):
            scan("definitely/not/here")


class RuleTests(unittest.TestCase):
    def _audit(self, files) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel, size in files:
                _touch(root, rel, size)
            return {f.rule: f for f in run_rules(scan(root))}

    def test_clean_library_has_no_findings(self) -> None:
        findings = self._audit([("2023/客户A/合同-20230105.docx", 100)])
        self.assertEqual(findings, {})

    def test_empty_file_is_high_severity(self) -> None:
        findings = self._audit([("客户清单.xlsx", 0)])
        self.assertIn("empty-file", findings)
        self.assertEqual(findings["empty-file"].severity, "high")

    def test_legacy_format_detected(self) -> None:
        findings = self._audit([("报价单.doc", 10)])
        self.assertEqual(findings["legacy-format"].count, 1)

    def test_duplicate_stem_across_formats(self) -> None:
        findings = self._audit([("合同.docx", 10), ("合同.pdf", 10)])
        self.assertIn("duplicate-stem", findings)
        # the same stem twice in one format is a different problem: not flagged
        findings = self._audit([("合同.docx", 10), ("合同.DOCX", 10)])
        self.assertNotIn("duplicate-stem", findings)

    def test_temp_leftovers(self) -> None:
        findings = self._audit([("~$报告.docx", 10), ("Thumbs.db", 10)])
        self.assertEqual(findings["temp-leftover"].count, 2)

    def test_deep_path(self) -> None:
        findings = self._audit([("a/b/c/d/e/f.pdf", 10)])
        self.assertIn("deep-path", findings)

    def test_name_hygiene_markers(self) -> None:
        findings = self._audit([("方案-最终版-final-v3-副本.docx", 10)])
        self.assertIn("name-hygiene", findings)

    def test_unsupported_format(self) -> None:
        findings = self._audit([("notes.weird", 10)])
        self.assertIn("unsupported-format", findings)

    def test_worst_severity(self) -> None:
        self.assertIsNone(worst_severity([]))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _touch(root, "空.xlsx", 0)
            _touch(root, "旧格式.doc", 10)
            findings = run_rules(scan(root))
            self.assertEqual(worst_severity(findings), "high")


if __name__ == "__main__":
    unittest.main()