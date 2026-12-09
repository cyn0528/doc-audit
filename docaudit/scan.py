"""Turn a directory tree into a flat, immutable list of file records."""

from __future__ import annotations

import fnmatch
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Sequence, Tuple

# Formats we consider "documents worth keeping in a library".
SUPPORTED_EXTS = (
    ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".pdf",
    ".txt", ".md", ".csv", ".rtf",
    ".odt", ".ods", ".odp",
    ".pages", ".numbers", ".key",
)

DEFAULT_EXCLUDES = (
    "__pycache__", ".git", ".svn", "node_modules", ".idea", ".vscode",
    "$RECYCLE.BIN", "System Volume Information",
)


@dataclass(frozen=True)
class FileRecord:
    """One file, described without reading its content."""

    rel: str
    size: int
    ext: str
    depth: int

    @property
    def name(self) -> str:
        return self.rel.rsplit("/", 1)[-1]

    @property
    def stem(self) -> str:
        name = self.name
        if self.ext and name.lower().endswith(self.ext):
            return name[: -len(self.ext)]
        return name

    @property
    def parent(self) -> str:
        return self.rel.rsplit("/", 1)[0] if "/" in self.rel else ""


@dataclass(frozen=True)
class ScanResult:
    root: Path
    records: Tuple[FileRecord, ...]
    skipped: Tuple[str, ...]  # paths we could not read (permission, race, ...)

    @property
    def total_files(self) -> int:
        return len(self.records)

    @property
    def total_bytes(self) -> int:
        return sum(r.size for r in self.records)

    @property
    def directories(self) -> int:
        return len({r.parent for r in self.records})


def _is_excluded(name: str, patterns: Sequence[str]) -> bool:
    lowered = name.lower()
    for pattern in patterns:
        if fnmatch.fnmatch(lowered, pattern.lower()):
            return True
    return False


def scan(
    root: str | os.PathLike[str],
    excludes: Iterable[str] = (),
    follow_symlinks: bool = False,
) -> ScanResult:
    """Walk ``root`` and collect every file, without opening any of them.

    Unreadable directories and files are collected in ``ScanResult.skipped``
    instead of raising: a half-broken network share is a normal Tuesday.
    """
    base = Path(root).expanduser()
    if not base.exists():
        raise FileNotFoundError(f"path does not exist: {base}")

    patterns = tuple(DEFAULT_EXCLUDES) + tuple(excludes)
    records: List[FileRecord] = []
    skipped: List[str] = []

    if base.is_file():
        stat = base.stat()
        records.append(
            FileRecord(
                rel=base.name,
                size=stat.st_size,
                ext=base.suffix.lower(),
                depth=0,
            )
        )
        return ScanResult(base.parent, tuple(records), ())

    def _walk(directory: Path) -> None:
        try:
            entries = list(os.scandir(directory))
        except OSError:
            skipped.append(str(directory))
            return
        for entry in entries:
            if _is_excluded(entry.name, patterns):
                continue
            try:
                if entry.is_dir(follow_symlinks=follow_symlinks):
                    _walk(Path(entry.path))
                    continue
                if not entry.is_file(follow_symlinks=follow_symlinks):
                    continue
                stat = entry.stat(follow_symlinks=follow_symlinks)
            except OSError:
                skipped.append(entry.path)
                continue
            rel = Path(entry.path).relative_to(base).as_posix()
            records.append(
                FileRecord(
                    rel=rel,
                    size=stat.st_size,
                    ext=Path(entry.name).suffix.lower(),
                    depth=rel.count("/"),
                )
            )

    _walk(base)
    records.sort(key=lambda r: r.rel.lower())
    return ScanResult(base, tuple(records), tuple(skipped))