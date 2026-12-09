# doc-audit

一个零依赖的 Python 命令行工具：给一堆文档目录做「体检」，几分钟出一份可直接照着干的报告，
**全程不打开任何文件**。

只看文件名、大小、后缀，不转换、不上传、不修改、不读内容。50 个文件还是 5 万个都一样跑，
纯本地，没网也能用。

English: [README.md](README.md)

---

## 它解决的问题

每个单位都有一个长了十年的共享盘：`合同/2023/华东/客户A/附件/` 套了六层，同一份报价单存了
Word、PDF、扫描件三个版本，`客户清单.xlsx` 是 0 字节（当年保存时笔记本断电），还有一堆 2009 年
的 `.doc` 现在的工具已经打不开。

问题是——**没人知道它到底有多烂**。想知道只能一个个点开（按天算），或者拍脑袋报价，干到一半
才发现坑。

这时候需要的不是马上整理，而是先**量出来**：多少文件、哪几类毛病、各多少，一页纸说清。

## 查什么

一共八条规则，每条都能用一句人话讲清楚：

| 规则 | 抓什么 | 级别 |
| --- | --- | --- |
| `empty-file` | 0 字节文件（保存中断的残骸） | 高 |
| `legacy-format` | `.doc` / `.xls` / `.ppt` 老二进制格式 | 中 |
| `oversized-file` | 单个超 20 MB（同步慢、备份贵） | 中 |
| `duplicate-stem` | 同名不同格式（最容易把旧版发给客户） | 中 |
| `temp-leftover` | `~$*.docx`、`Thumbs.db`、`*.tmp` | 低 |
| `deep-path` | 嵌套 5 层以上的文件 | 低 |
| `name-hygiene` | `方案-最终版-final-v3-副本.docx` 这类名字 | 低 |
| `unsupported-format` | 后续任何索引/转换都会默默跳过的格式 | 低 |

输出两份：给人看的 Markdown，给脚本用的 JSON。退出码可以卡 CI。

## 三步跑起来

只需要 Python 3.9+，不用装任何包。

```bash
git clone https://github.com/cyn0528/doc-audit && cd doc-audit

# 1. 生成一个故意做乱的演示目录（14 个文件，其中一个 22 MB）
python examples/make_demo_library.py --force

# 2. 体检
python -m docaudit examples/demo-library --out examples/report --format both
```

```
doc-audit: 14 files, 22.0 MB, 13 findings (high 1 / medium 5 / low 7) -> examples/report (both)
```

打开 `examples/report/doc-audit-report.md`。换成自己的目录就是换路径：

```bash
python -m docaudit "D:/共享/客户资料" --out report --format both
```

## 报告长什么样

演示目录的真实输出（节选）：

完整报告不用跑也能看：**[docs/sample-report.md](docs/sample-report.md)**，就是演示目录跑出来的原文，原样提交在仓库里。

```markdown
| 文件数 | 14 |
| 总体积 | 22.0 MB |
| 问题总数 | 13（高 1，中 5，低 7） |

### [!] 高 — 0 字节文件（1）

规则 `empty-file`。文件在，但里面什么都没有：通常是复制失败、保存时崩溃，
或者一个忘了填的占位文件。

**怎么处理：** 从备份恢复，或删掉重存。

- `04_数据/客户清单.xlsx`
```

每条结论都带三样东西：查到什么、**为什么算问题**、该怎么处理。只罗列问题的报告没人看。

## 当门禁用

`--fail-on` 把体检变成通过/不通过，防止乱文件夹被悄悄并进归档：

```bash
doc-audit ./incoming --fail-on medium --quiet   # 有中级别以上问题就以 1 退出
```

| 退出码 | 含义 |
| --- | --- |
| `0` | 干净，或没到阈值 |
| `1` | 有结论达到了 `--fail-on` 的级别 |
| `2` | 路径或参数错误 |

其他参数：`--top N`（每条结论最多列几个路径）、`--exclude GLOB`（可重复）、`--quiet`、`--version`。

## 关于 PDF 扫描页

`--deep` 会逐页探测 PDF 有没有文字层，并告诉你多少页需要 OCR。这需要 `pdfplumber`：

```bash
pip install "doc-audit[deep]"
doc-audit ./library --deep --out report
```

**没装就会明说没装**，不会默认报「没有扫描页」。一句假的「一切正常」比一句「这项没查」危险得多。

## 为什么这么设计

- **只看名字，不碰内容。** 读 Office 正文意味着解析器、依赖，和一个 2003 年的文件撞上就崩。
  文件名和大小已经能认出大部分问题，而完全不碰内容，才敢在别人的资料上跑。
- **一条规则就是一个小函数。** 加检查 = 加 15 行 + 在 `RULES` 里加一行。
- **能做的说能做，不能做的说不能。** 可选功能缺依赖时报「不可用」，不编造通过。
- **核心路径零依赖。** 没 pip 权限的机器上 `python -m docaudit` 直接能跑。

## 这个思路用在哪

**已用于我自己的文档整理流程**：每次动手整理前先跑一遍体检，用那张表决定从哪开始、
大约多大工作量，而不是对着目录树估。这个仓库是那套脚本整理、补测试之后的版本。

## 想用在你自己那个文件夹上

这类活我是专业做的——文档库整理、批量文件处理、以及装在什么都不能装的机器上的离线工具。
手上有个谁都不想点开的目录，把目录树截个图发我，我直接告诉你这个脚本够不够用、还是得单独做。

陈延年 · 2469968233@qq.com · 微信 `cz528216`

## 边界

- 不做内容哈希去重：`duplicate-stem` 只标「疑似重复」，按名字判，不假装是确认过。
- 不评价文档写得好不好，只评价这个文件夹还可不可维护。
- 没有 OCR、不做转换、不起服务、不存数据库。就是一条命令，出两个文件。
- Windows / macOS / Linux 都在 CI 里跑。

## 开发

```bash
python -m unittest discover -s tests -v   # 21 个测试
```

目录：`docaudit/scan.py`（遍历）· `docaudit/rules.py`（规则）· `docaudit/report.py`（渲染）·
`docaudit/cli.py`（参数与退出码）。

MIT 协议。