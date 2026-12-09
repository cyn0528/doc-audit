"""End-to-end tests for the CLI: exit codes, report files, formats."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from docaudit.cli import main  # noqa: E402


def _touch(root: Path, rel: str, size: int = 12) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)


class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name) / "library"
        self.root.mkdir()

    def _run(self, *argv: str) -> tuple[int, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue()

    def test_clean_library_exits_zero(self) -> None:
        _touch(self.root, "2023/客户A/合同-20230105.docx", 100)
        code, out = self._run(str(self.root))
        self.assertEqual(code, 0)
        self.assertIn("No findings", out)

    def test_fail_on_high_returns_one(self) -> None:
        _touch(self.root, "客户清单.xlsx", 0)
        code, _ = self._run(str(self.root), "--fail-on", "high")
        self.assertEqual(code, 1)

    def test_fail_on_never_ignores_high(self) -> None:
        _touch(self.root, "客户清单.xlsx", 0)
        code, _ = self._run(str(self.root))
        self.assertEqual(code, 0)

    def test_fail_on_medium_not_triggered_by_low(self) -> None:
        _touch(self.root, "notes.weird", 10)
        code, _ = self._run(str(self.root), "--fail-on", "medium")
        self.assertEqual(code, 0)

    def test_out_writes_markdown_and_json(self) -> None:
        _touch(self.root, "客户清单.xlsx", 0)
        _touch(self.root, "报价单.doc", 10)
        out_dir = Path(self._tmp.name) / "report"
        code, stdout = self._run(
            str(self.root), "--out", str(out_dir), "--format", "both"
        )
        self.assertEqual(code, 0)
        self.assertEqual(stdout, "")
        md = (out_dir / "doc-audit-report.md").read_text(encoding="utf-8")
        self.assertIn("# Document audit", md)
        payload = json.loads(
            (out_dir / "doc-audit-report.json").read_text(encoding="utf-8")
        )
        self.assertEqual(payload["summary"]["files"], 2)
        self.assertEqual(payload["summary"]["by_severity"]["high"], 1)

    def test_top_limits_listed_paths(self) -> None:
        for i in range(5):
            _touch(self.root, f"旧文档{i}.doc", 10)
        code, out = self._run(str(self.root), "--top", "2")
        self.assertEqual(code, 0)
        self.assertIn("and 3 more", out)

    def test_exclude_removes_noise(self) -> None:
        _touch(self.root, "a.weird", 10)
        code, out = self._run(str(self.root), "--exclude", "*.weird")
        self.assertEqual(code, 0)
        self.assertIn("No findings", out)

    def test_missing_path_exits_two(self) -> None:
        code, _ = self._run(str(self.root / "nope"))
        self.assertEqual(code, 2)

    def test_deep_without_pdfplumber_degrades(self) -> None:
        _touch(self.root, "手册.pdf", 10)
        code, out = self._run(str(self.root), "--deep")
        self.assertEqual(code, 0)
        self.assertIn("Deep PDF check", out)


if __name__ == "__main__":
    unittest.main()