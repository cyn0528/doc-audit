"""The rule set: every finding comes from one small, named check.

Each rule is deliberately something you can explain in one sentence to a
non-technical person, because that is who reads the report.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Dict, List, Sequence, Tuple

from .scan import SUPPORTED_EXTS, FileRecord, ScanResult

SEVERITIES: Tuple[str, ...] = ("low", "medium", "high")
SEVERITY_RANK: Dict[str, int] = {name: i for i, name in enumerate(SEVERITIES)}

LEGACY_EXTS = (".doc", ".xls", ".ppt")
BIG_FILE_BYTES = 20 * 1024 * 1024
MAX_DEPTH = 5
MAX_NAME_LEN = 80

_LEFTOVER_NAMES = {"thumbs.db", ".ds_store", "desktop.ini"}
_LEFTOVER_EXTS = (".tmp", ".temp", ".bak", ".crdownload", ".part")

_VERSION_MARKERS = (
    "副本", "拷贝", "copy", "final", "最终", "最新", "修改版", "修订版",
    "(1)", "（1）", "v2", "v3", "_new", "-new",
)
_WHITESPACE_RE = re.compile(r"^\s|\s$|\s{2,}")


@dataclass(frozen=True)
class Finding:
    """One rule firing on one or more files."""

    rule: str
    severity: str
    title: str
    why: str
    fix: str
    items: Tuple[str, ...]

    @property
    def count(self) -> int:
        return len(self.items)


def human_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


def _rule_legacy_format(scan: ScanResult) -> List[Finding]:
    hits = [r.rel for r in scan.records if r.ext in LEGACY_EXTS]
    if not hits:
        return []
    return [
        Finding(
            rule="legacy-format",
            severity="medium",
            title="Legacy binary Office formats",
            why=".doc/.xls/.ppt cannot be read by modern pipelines, search "
            "engines or conversion tools without Office/WPS installed.",
            fix="Open in Office and save as .docx/.xlsx/.pptx, or batch-convert.",
            items=tuple(hits),
        )
    ]


def _rule_empty_file(scan: ScanResult) -> List[Finding]:
    hits = [r.rel for r in scan.records if r.size == 0]
    if not hits:
        return []
    return [
        Finding(
            rule="empty-file",
            severity="high",
            title="Zero-byte files",
            why="The file exists but holds nothing: usually a failed copy, a "
            "crash during save, or a placeholder someone forgot to fill in.",
            fix="Recover from a backup, or delete and re-save from the source.",
            items=tuple(hits),
        )
    ]


def _rule_oversized(scan: ScanResult) -> List[Finding]:
    hits = [r for r in scan.records if r.size > BIG_FILE_BYTES]
    if not hits:
        return []
    items = tuple(f"{r.rel} ({human_size(r.size)})" for r in hits)
    return [
        Finding(
            rule="oversized-file",
            severity="medium",
            title=f"Files above {human_size(BIG_FILE_BYTES)}",
            why="Huge files mean slow opens, failed syncs and expensive "
            "backups; they are usually scans or embedded media.",
            fix="Split, compress, or move the media out of the document.",
            items=items,
        )
    ]


def _rule_duplicate_stem(scan: ScanResult) -> List[Finding]:
    groups: Dict[Tuple[str, str], List[FileRecord]] = {}
    for record in scan.records:
        key = (record.parent, record.stem.casefold())
        groups.setdefault(key, []).append(record)

    items = []
    for (parent, _stem), records in sorted(groups.items()):
        if len({r.ext for r in records}) < 2:
            continue
        names = ", ".join(sorted(r.name for r in records))
        items.append(f"{parent or '.'}/ — {names}")
    if not items:
        return []
    return [
        Finding(
            rule="duplicate-stem",
            severity="medium",
            title="Same name, several formats",
            why="Two versions of one document is the classic way a stale copy "
            "gets sent to a client.",
            fix="Keep one format as the source of truth; archive the rest.",
            items=tuple(items),
        )
    ]


def _is_leftover(record: FileRecord) -> bool:
    return (
        record.name.lower() in _LEFTOVER_NAMES
        or record.name.startswith("~$")
        or record.ext in _LEFTOVER_EXTS
    )


def _rule_temp_leftovers(scan: ScanResult) -> List[Finding]:
    hits = [r.rel for r in scan.records if _is_leftover(r)]
    if not hits:
        return []
    return [
        Finding(
            rule="temp-leftover",
            severity="low",
            title="Temporary and system leftovers",
            why="Lock files and thumbnails carry no content and confuse "
            "anyone browsing the folder.",
            fix="Safe to delete; ~$ files vanish once Office closes cleanly.",
            items=tuple(hits),
        )
    ]


def _rule_deep_path(scan: ScanResult) -> List[Finding]:
    buckets: Dict[str, int] = {}
    for record in scan.records:
        if record.depth >= MAX_DEPTH:
            buckets[record.parent] = buckets.get(record.parent, 0) + 1
    if not buckets:
        return []
    items = tuple(
        f"{path} ({count} files)" for path, count in sorted(buckets.items())
    )
    return [
        Finding(
            rule="deep-path",
            severity="low",
            title=f"Files {MAX_DEPTH}+ folders deep",
            why="Deep nesting hides documents: nobody browses seven folders "
            "down, and long paths break tools on Windows.",
            fix="Flatten to three levels: client / year / document type.",
            items=items,
        )
    ]


def _rule_name_hygiene(scan: ScanResult) -> List[Finding]:
    items = []
    for record in scan.records:
        reasons = []
        if _WHITESPACE_RE.search(record.name):
            reasons.append("irregular spacing")
        lowered = record.stem.lower()
        markers = [m for m in _VERSION_MARKERS if m in lowered]
        if markers:
            reasons.append("version marker: " + ", ".join(markers))
        if len(record.name) > MAX_NAME_LEN:
            reasons.append(f"name longer than {MAX_NAME_LEN} chars")
        if reasons:
            items.append(f"{record.rel} — {'; '.join(reasons)}")
    if not items:
        return []
    return [
        Finding(
            rule="name-hygiene",
            severity="low",
            title="Names that resist search",
            why="'report final v2 副本' sorts arbitrarily and cannot be found "
            "by typing what the document actually is.",
            fix="Rename to <what>-<who>-<YYYYMMDD>; keep versions in git or a "
            "single _archive folder.",
            items=tuple(items),
        )
    ]


def _rule_unsupported_format(scan: ScanResult) -> List[Finding]:
    # leftovers already have their own rule; reporting them twice is noise
    hits = [
        r.rel
        for r in scan.records
        if r.ext not in SUPPORTED_EXTS and not _is_leftover(r)
    ]
    if not hits:
        return []
    return [
        Finding(
            rule="unsupported-format",
            severity="low",
            title="Formats outside the document set",
            why="These will be skipped by any indexing or conversion step, so "
            "they are invisible in search.",
            fix="Convert to a supported format, or move them out of the library.",
            items=tuple(hits),
        )
    ]


RuleFn = Callable[[ScanResult], List[Finding]]

RULES: Sequence[Tuple[str, RuleFn]] = (
    ("legacy-format", _rule_legacy_format),
    ("empty-file", _rule_empty_file),
    ("oversized-file", _rule_oversized),
    ("duplicate-stem", _rule_duplicate_stem),
    ("temp-leftover", _rule_temp_leftovers),
    ("deep-path", _rule_deep_path),
    ("name-hygiene", _rule_name_hygiene),
    ("unsupported-format", _rule_unsupported_format),
)


def run_rules(scan: ScanResult) -> List[Finding]:
    """Run every rule; return findings sorted by severity, then rule name."""
    findings: List[Finding] = []
    for _name, fn in RULES:
        findings.extend(fn(scan))
    findings.sort(key=lambda f: (-SEVERITY_RANK[f.severity], f.rule))
    return findings


def worst_severity(findings: Sequence[Finding]) -> str | None:
    if not findings:
        return None
    return max((f.severity for f in findings), key=lambda s: SEVERITY_RANK[s])