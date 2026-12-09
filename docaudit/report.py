"""Render the audit result as Markdown (for humans) and JSON (for machines)."""

from __future__ import annotations

import datetime as _dt
import json
from collections import Counter
from typing import Any, Dict, List, Sequence

from . import __version__
from .rules import SEVERITIES, Finding, human_size, worst_severity
from .scan import ScanResult

SEVERITY_LABEL = {"high": "HIGH", "medium": "MEDIUM", "low": "LOW"}
SEVERITY_MARK = {"high": "[!]", "medium": "[~]", "low": "[.]"}


def build_payload(
    scan: ScanResult,
    findings: Sequence[Finding],
    deep: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    formats = Counter(r.ext or "(none)" for r in scan.records)
    by_severity = {name: 0 for name in SEVERITIES}
    for finding in findings:
        by_severity[finding.severity] += finding.count

    return {
        "tool": {"name": "doc-audit", "version": __version__},
        "root": str(scan.root),
        "generated_at": _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "summary": {
            "files": scan.total_files,
            "bytes": scan.total_bytes,
            "size": human_size(scan.total_bytes),
            "directories": scan.directories,
            "max_depth": max((r.depth for r in scan.records), default=0),
            "formats": dict(sorted(formats.items(), key=lambda kv: (-kv[1], kv[0]))),
            "findings": sum(f.count for f in findings),
            "rules_fired": len(findings),
            "by_severity": by_severity,
            "worst_severity": worst_severity(findings),
        },
        "findings": [
            {
                "rule": f.rule,
                "severity": f.severity,
                "title": f.title,
                "why": f.why,
                "fix": f.fix,
                "count": f.count,
                "items": list(f.items),
            }
            for f in findings
        ],
        "deep": deep or {"enabled": False},
        "skipped": list(scan.skipped),
    }


def render_json(payload: Dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _format_item(item: str) -> str:
    """Wrap the path part in code, keep the explanation readable."""
    if " — " in item:
        path, _, rest = item.partition(" — ")
        return f"`{path}` — {rest}"
    return f"`{item}`"


def render_markdown(payload: Dict[str, Any], max_items: int = 20) -> str:
    summary = payload["summary"]
    lines: List[str] = []
    add = lines.append

    add(f"# Document audit: {payload['root']}")
    add("")
    add(
        f"Generated {payload['generated_at']} by "
        f"doc-audit {payload['tool']['version']} — names, sizes and extensions "
        "only; no file was opened or modified."
    )
    add("")

    add("## Summary")
    add("")
    add("| Metric | Value |")
    add("| --- | --- |")
    add(f"| Files | {summary['files']} |")
    add(f"| Total size | {summary['size']} |")
    add(f"| Folders | {summary['directories']} |")
    add(f"| Max depth | {summary['max_depth']} |")
    formats = ", ".join(f"{k} {v}" for k, v in summary["formats"].items()) or "—"
    add(f"| Formats | {formats} |")
    sev = summary["by_severity"]
    add(
        f"| Findings | {summary['findings']} "
        f"(high {sev['high']}, medium {sev['medium']}, low {sev['low']}) |"
    )
    add("")

    if not payload["findings"]:
        add("No findings. The folder passes every check in the current rule set.")
        add("")
    else:
        add("## Findings")
        add("")
        for finding in payload["findings"]:
            mark = SEVERITY_MARK[finding["severity"]]
            label = SEVERITY_LABEL[finding["severity"]]
            add(f"### {mark} {label} — {finding['title']} ({finding['count']})")
            add("")
            add(f"Rule `{finding['rule']}`. {finding['why']}")
            add("")
            add(f"**Fix:** {finding['fix']}")
            add("")
            items = finding["items"]
            for item in items[:max_items]:
                add(f"- {_format_item(item)}")
            if len(items) > max_items:
                add(f"- … and {len(items) - max_items} more (see the JSON report)")
            add("")

    deep = payload.get("deep") or {}
    if deep.get("enabled"):
        add("## Deep PDF check")
        add("")
        if deep.get("note"):
            add(f"> {deep['note']}")
            add("")
        for rel, info in (deep.get("files") or {}).items():
            add(f"- `{rel}`: {info}")
        add("")

    if payload["skipped"]:
        add("## Unreadable paths")
        add("")
        add(f"{len(payload['skipped'])} path(s) could not be read and were skipped:")
        add("")
        for path in payload["skipped"][:10]:
            add(f"- `{path}`")
        if len(payload["skipped"]) > 10:
            add(f"- … and {len(payload['skipped']) - 10} more")
        add("")

    return "\n".join(lines).rstrip() + "\n"