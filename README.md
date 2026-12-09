# doc-audit

![ci](https://github.com/cyn0528/doc-audit/actions/workflows/ci.yml/badge.svg)

A zero-dependency Python CLI that health-checks a folder of documents and hands you a
report you can act on — **without opening a single file**.

`doc-audit` looks at names, sizes and extensions only. It never converts, uploads,
modifies or reads the content of anything. Point it at 50 files or 50,000; it finishes
in seconds and runs entirely offline.

中文说明见 [README.zh-CN.md](README.zh-CN.md).

---

## The problem

Every organization has a shared folder that grew for ten years: `合同/2023/华东/客户A/附件/`,
three copies of the same price list in three formats, a `客户清单.xlsx` that is 0 bytes
because somebody's laptop died mid-save, and `.doc` files from 2009 that no tool can read
anymore.

Nobody can say how bad it is. To find out you either open files one by one (days), or you
guess, quote the cleanup by gut feeling, and discover the mess after you have already
promised a deadline.

What you need first is not a cleanup — it is a **measurement**: how many files, which
categories of damage, how much of it, in one page.

## What it does

Eight checks, each explainable in one sentence to a non-technical person:

| Rule | Catches | Severity |
| --- | --- | --- |
| `empty-file` | 0-byte files — a save that died | high |
| `legacy-format` | `.doc` / `.xls` / `.ppt` that modern tools cannot read | medium |
| `oversized-file` | files above 20 MB (slow sync, expensive backup) | medium |
| `duplicate-stem` | same name in several formats — the stale-copy trap | medium |
| `temp-leftover` | `~$*.docx`, `Thumbs.db`, `*.tmp` | low |
| `deep-path` | files nested 5+ folders deep | low |
| `name-hygiene` | `方案-最终版-final-v3-副本.docx` style names | low |
| `unsupported-format` | formats that any indexing step will silently skip | low |

Output is Markdown for humans and JSON for scripts. Exit code tells CI whether to fail.

## Quick start

Requires Python 3.9+. Nothing to install.

```bash
git clone https://github.com/cyn0528/doc-audit && cd doc-audit

# 1. build a deliberately messy demo folder (14 files, one of them 22 MB)
python examples/make_demo_library.py --force

# 2. audit it
python -m docaudit examples/demo-library --out examples/report --format both
```

```
doc-audit: 14 files, 22.0 MB, 13 findings (high 1 / medium 5 / low 7) -> examples/report (both)
```

Open `examples/report/doc-audit-report.md`. On your own folder it is the same command:

Want to read the output before running anything? **[docs/sample-report.md](docs/sample-report.md)**
is the full report from the demo folder, committed as-is.

```bash
python -m docaudit "D:/Shared/客户资料" --out report --format both
```

Optional install, if you prefer a command on your PATH:

```bash
pip install .
doc-audit . --fail-on high
```

## Real output

Verbatim excerpt from the demo run above:

```markdown
| Files | 14 |
| Total size | 22.0 MB |
| Folders | 7 |
| Max depth | 5 |
| Findings | 13 (high 1, medium 5, low 7) |

### [!] HIGH — Zero-byte files (1)

Rule `empty-file`. The file exists but holds nothing: usually a failed copy, a crash
during save, or a placeholder someone forgot to fill in.

**Fix:** Recover from a backup, or delete and re-save from the source.

- `04_数据/客户清单.xlsx`

### [~] MEDIUM — Same name, several formats (2)

Rule `duplicate-stem`. Two versions of one document is the classic way a stale copy
gets sent to a client.

**Fix:** Keep one format as the source of truth; archive the rest.

- `01_客户合同/2023/华东/客户A/合同/` — 框架协议.docx, 框架协议.pdf
- `02_产品资料/` — 产品手册.docx, 产品手册.pdf
```

Every finding carries three things: what was found, **why it matters**, and what to do.
A report that only lists problems gets ignored.

## Use it as a gate

`--fail-on` turns the audit into a pass/fail check, so a messy folder cannot be merged
into the archive quietly:

```bash
doc-audit ./incoming --fail-on medium --quiet   # exit 1 if anything medium+ is found
```

| Exit code | Meaning |
| --- | --- |
| `0` | clean, or below the threshold |
| `1` | a finding reached the `--fail-on` severity |
| `2` | bad path or usage error |

Other flags: `--top N` (paths listed per finding), `--exclude GLOB` (skip build noise,
repeatable), `--quiet`, `--version`.

## The optional PDF check

`--deep` probes each PDF page for a text layer and reports how many pages would need OCR.
It needs `pdfplumber`:

```bash
pip install "doc-audit[deep]"
doc-audit ./library --deep --out report
```

**If `pdfplumber` is missing, it says so** — it does not silently report "no scanned pages".
A false "everything is fine" is worse than an honest "not checked".

## Why it is built this way

- **Names only, never content.** Reading Office files means parsers, dependencies and
  crashes on a 2003 file. Filename and size already identify most of the damage, and
  staying out of the content makes the tool safe to run on someone else's data.
- **Rules are small functions.** One rule = one file-level fact = one sentence of advice.
  Adding a check means adding a 15-line function and one line in `RULES`.
- **Honest degradation.** Optional features report "unavailable", never a fabricated pass.
- **Zero dependencies** in the core path: `python -m docaudit` works on a locked-down
  machine with no pip access.

## Where this came from

**This approach is already in use in my own document workflow:** I run this same check on
my own document archive before reorganizing it — the report is what tells me where to
start and how much work it actually is, instead of guessing from the folder tree. This
repository is the cleaned-up, test-covered version of that script.

## If you want this for your own folder

I build these for a living — document libraries, batch file processing, and offline tools
that have to run where nothing can be installed. If you have a folder nobody wants to open,
send me a screenshot of the tree and I'll tell you straight whether `doc-audit` answers it or
you need something built for the case.

Chen Yannian · 2469968233@qq.com · WeChat `cz528216`

## Limits

- It does not deduplicate by content hash, and says so: `duplicate-stem` flags *possible*
  duplicates by name, not confirmed ones.
- It does not judge whether a document is any good, only whether the folder is maintainable.
- No OCR, no conversion, no server, no database. It is one command that writes two files.
- Windows, macOS and Linux are all tested in CI.

## Development

```bash
python -m unittest discover -s tests -v   # 21 tests
python examples/make_demo_library.py --force
python -m docaudit examples/demo-library
```

Layout: `docaudit/scan.py` (walk the tree) · `docaudit/rules.py` (the checks) ·
`docaudit/report.py` (Markdown + JSON) · `docaudit/cli.py` (arguments, exit codes).

MIT licensed.