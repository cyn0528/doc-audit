# Document audit: examples\demo-library

Generated 2026-12-09 12:05:00 by doc-audit 1.0.0 — names, sizes and extensions only; no file was opened or modified.

## Summary

| Metric | Value |
| --- | --- |
| Files | 14 |
| Total size | 22.0 MB |
| Folders | 7 |
| Max depth | 5 |
| Formats | .docx 3, .pdf 2, .xlsx 2, .db 1, .doc 1, .ppt 1, .pptx 1, .tmp 1, .txt 1, .weird 1 |
| Findings | 13 (high 1, medium 5, low 7) |

## Findings

### [!] HIGH — Zero-byte files (1)

Rule `empty-file`. The file exists but holds nothing: usually a failed copy, a crash during save, or a placeholder someone forgot to fill in.

**Fix:** Recover from a backup, or delete and re-save from the source.

- `04_数据/客户清单.xlsx`

### [~] MEDIUM — Same name, several formats (2)

Rule `duplicate-stem`. Two versions of one document is the classic way a stale copy gets sent to a client.

**Fix:** Keep one format as the source of truth; archive the rest.

- `01_客户合同/2023/华东/客户A/合同/` — 框架协议.docx, 框架协议.pdf
- `02_产品资料/` — 产品手册.docx, 产品手册.pdf

### [~] MEDIUM — Legacy binary Office formats (2)

Rule `legacy-format`. .doc/.xls/.ppt cannot be read by modern pipelines, search engines or conversion tools without Office/WPS installed.

**Fix:** Open in Office and save as .docx/.xlsx/.pptx, or batch-convert.

- `01_客户合同/2022/客户B/报价单.doc`
- `03_培训/培训课件.ppt`

### [~] MEDIUM — Files above 20.0 MB (1)

Rule `oversized-file`. Huge files mean slow opens, failed syncs and expensive backups; they are usually scans or embedded media.

**Fix:** Split, compress, or move the media out of the document.

- `02_产品资料/产品手册.pdf (22.0 MB)`

### [.] LOW — Files 5+ folders deep (1)

Rule `deep-path`. Deep nesting hides documents: nobody browses seven folders down, and long paths break tools on Windows.

**Fix:** Flatten to three levels: client / year / document type.

- `01_客户合同/2023/华东/客户A/合同 (2 files)`

### [.] LOW — Names that resist search (2)

Rule `name-hygiene`. 'report final v2 副本' sorts arbitrarily and cannot be found by typing what the document actually is.

**Fix:** Rename to <what>-<who>-<YYYYMMDD>; keep versions in git or a single _archive folder.

- `03_培训/会议纪要  2024.docx` — irregular spacing
- `03_培训/培训课件-最终版-final-v3-副本.pptx` — version marker: 副本, final, 最终, v3

### [.] LOW — Temporary and system leftovers (3)

Rule `temp-leftover`. Lock files and thumbnails carry no content and confuse anyone browsing the folder.

**Fix:** Safe to delete; ~$ files vanish once Office closes cleanly.

- `04_数据/~$客户清单.xlsx`
- `04_数据/备份.tmp`
- `Thumbs.db`

### [.] LOW — Formats outside the document set (1)

Rule `unsupported-format`. These will be skipped by any indexing or conversion step, so they are invisible in search.

**Fix:** Convert to a supported format, or move them out of the library.

- `notes.weird`
