"""Generate a deliberately messy demo folder, so the README examples are real.

Usage:
    python examples/make_demo_library.py [--out examples/demo-library] [--force]

The tree is small text stubs plus one 22 MB file, so it is cheap to rebuild
and should never be committed (see .gitignore).
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

DEMO_ROOT = Path(__file__).resolve().parent / "demo-library"

# (relative path, size in bytes or None for a realistic tiny stub)
FILES = [
    # a clean, well-named file that must NOT be reported
    ("05_归档/交付说明.txt", None),
    # legacy binary formats
    ("01_客户合同/2022/客户B/报价单.doc", None),
    ("03_培训/培训课件.ppt", None),
    # same stem in two formats: the classic stale-copy trap
    ("01_客户合同/2023/华东/客户A/合同/框架协议.docx", None),
    ("01_客户合同/2023/华东/客户A/合同/框架协议.pdf", None),
    ("02_产品资料/产品手册.docx", None),
    ("02_产品资料/产品手册.pdf", 22 * 1024 * 1024),
    # empty file: a save that died
    ("04_数据/客户清单.xlsx", 0),
    # leftovers
    ("04_数据/~$客户清单.xlsx", None),
    ("04_数据/备份.tmp", None),
    ("Thumbs.db", None),
    # names that resist search
    ("03_培训/会议纪要  2024.docx", None),
    ("03_培训/培训课件-最终版-final-v3-副本.pptx", None),
    # format outside the document set
    ("notes.weird", None),
]

STUB = b"demo stub: doc-audit reads names, sizes and extensions only.\n"


def build(out: Path, force: bool = False) -> Path:
    if out.exists():
        if not force:
            raise SystemExit(f"{out} already exists; pass --force to rebuild")
        shutil.rmtree(out)

    for rel, size in FILES:
        path = out / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if size is None:
            path.write_bytes(STUB)
        elif size == 0:
            path.write_bytes(b"")
        else:
            # sparse-ish: header + zero padding, enough to trip the size rule
            path.write_bytes(b"%PDF-1.4\n" + b"\0" * (size - 9))
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(DEMO_ROOT), help="where to build the demo")
    parser.add_argument("--force", action="store_true", help="delete and rebuild")
    args = parser.parse_args()

    out = build(Path(args.out), force=args.force)
    print(f"demo library ready: {out}")
    print("next: python -m docaudit examples/demo-library --out examples/report")


if __name__ == "__main__":
    main()