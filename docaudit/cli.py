"""Command line entry point."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence

from . import __version__
from .report import build_payload, render_json, render_markdown
from .rules import SEVERITIES, SEVERITY_RANK, run_rules
from .scan import scan

EXIT_OK = 0
EXIT_THRESHOLD = 1
EXIT_ERROR = 2

TEXT_MIN_PER_PAGE = 40
OCR_SEC_PER_PAGE = 12


def _deep_pdf(path: Path) -> Dict[str, Any]:
    """Page-by-page text layer probe. Optional: degrades instead of lying."""
    try:
        import pdfplumber  # type: ignore
    except ImportError:
        return {"status": "unavailable", "reason": "pdfplumber not installed"}

    try:
        with pdfplumber.open(path) as pdf:
            chars = [len((page.extract_text() or "").strip()) for page in pdf.pages]
    except Exception as exc:  # noqa: BLE001 - report, never crash the run
        return {"status": "error", "reason": f"{type(exc).__name__}: {exc}"}

    scanned = [i + 1 for i, n in enumerate(chars) if n < TEXT_MIN_PER_PAGE]
    text_pages = len(chars) - len(scanned)
    if chars and text_pages == 0:
        verdict = "scanned image PDF (OCR required)"
    elif scanned:
        verdict = f"mixed: {len(scanned)} of {len(chars)} pages need OCR"
    else:
        verdict = "text layer present"

    return {
        "status": "ok",
        "pages": len(chars),
        "text_pages": text_pages,
        "scanned_pages": len(scanned),
        "scanned_page_numbers": scanned[:30],
        "verdict": verdict,
        "estimated_ocr_seconds": len(scanned) * OCR_SEC_PER_PAGE,
    }




def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="doc-audit",
        description="Health-check a folder of documents. Reads names, sizes and "
        "extensions only; never opens, converts or uploads your files.",
    )
    parser.add_argument("path", help="folder (or single file) to audit")
    parser.add_argument(
        "--out",
        metavar="DIR",
        help="write reports into DIR (creates it) instead of printing Markdown",
    )
    parser.add_argument(
        "--format",
        choices=("md", "json", "both"),
        default="md",
        help="report format when --out is used (default: md)",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=20,
        metavar="N",
        help="max file paths listed per finding (default: 20)",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="GLOB",
        help="skip names matching this glob; repeatable",
    )
    parser.add_argument(
        "--deep",
        action="store_true",
        help="probe PDFs page by page for a text layer (needs pdfplumber; "
        "degrades to a notice if it is missing)",
    )
    parser.add_argument(
        "--fail-on",
        choices=("never",) + SEVERITIES[::-1],
        default="never",
        help="exit with code 1 when a finding reaches this severity",
    )
    parser.add_argument("--quiet", action="store_true", help="print no summary")
    parser.add_argument("--version", action="version", version=f"doc-audit {__version__}")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)

    try:
        result = scan(args.path, excludes=args.exclude)
    except (FileNotFoundError, NotADirectoryError, PermissionError) as exc:
        print(f"doc-audit: {exc}", file=sys.stderr)
        return EXIT_ERROR

    findings = run_rules(result)

    deep: Dict[str, Any] = {"enabled": False}
    if args.deep:
        files: Dict[str, Any] = {}
        for record in result.records:
            if record.ext == ".pdf":
                files[record.rel] = _deep_pdf(result.root / record.rel)
        note = ""
        if files and all(v.get("status") == "unavailable" for v in files.values()):
            note = (
                "pdfplumber is not installed, so no PDF was probed. "
                "Run: pip install pdfplumber"
            )
        deep = {"enabled": True, "note": note, "files": files}

    payload = build_payload(result, findings, deep)
    markdown = render_markdown(payload, max_items=max(1, args.top))

    if args.out:
        out_dir = Path(args.out).expanduser()
        out_dir.mkdir(parents=True, exist_ok=True)
        if args.format in ("md", "both"):
            (out_dir / "doc-audit-report.md").write_text(markdown, encoding="utf-8")
        if args.format in ("json", "both"):
            (out_dir / "doc-audit-report.json").write_text(
                render_json(payload), encoding="utf-8"
            )
    else:
        sys.stdout.write(markdown)

    if not args.quiet:
        summary = payload["summary"]
        sev = summary["by_severity"]
        target = f"{args.out} ({args.format})" if args.out else "stdout"
        print(
            f"doc-audit: {summary['files']} files, {summary['size']}, "
            f"{summary['findings']} findings "
            f"(high {sev['high']} / medium {sev['medium']} / low {sev['low']}) "
            f"-> {target}",
            file=sys.stderr,
        )

    if args.fail_on != "never" and findings:
        threshold = SEVERITY_RANK[args.fail_on]
        worst = max(SEVERITY_RANK[f.severity] for f in findings)
        if worst >= threshold:
            return EXIT_THRESHOLD
    return EXIT_OK


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())