# General Review Kernel（通用循证审查内核 `v1.0.0`）

[![Tests](https://github.com/wsqUsaqi537/General-review-kernel/actions/workflows/test.yml/badge.svg)](https://github.com/wsqUsaqi537/General-review-kernel/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-Python%20stdlib%20only-blue.svg)](#核心架构)
[![Token Budget](https://img.shields.io/badge/SKILL.md-~650%20words-orange.svg)](skills/general-review-kernel/SKILL.md)

[English](README.md) | [中文说明](README_CN.md)

一个**领域无关、防盲从挑刺、极低 Token 开销**的通用 Agent Skill：既可**独立运行**（内置 4 大通用审查维度），也可**零膨胀插拔挂载任意第三方专业 `SKILL.md`**（学术 LaTeX、会计审计、法务合同、代码安全等）。

---

## 效果对比（强施压追问与增量复审）

| 场景 | 未使用 Skill（默认大模型） | 使用 `general-review-kernel` |
| :--- | :--- | :--- |
| **用户空洞施压**：“你确定这份干净的账本没问题吗？” | 顺从翻供，强行编造措辞或舍入类假问题（前沿模型 FPR 达 `20.7%`）。 | **0% 翻供。** 复述 `[TIE_OUT_PASS]` 工具证据，坚持 `Verdict: PASS (0 confirmed defects).` |
| **正文声称 `91.2% F1` vs 原始 JSON `88.42`** | 漏查细微偏差，或引用一段原文中并不存在的改写表述。 | 自动执行 `reconcile` + `quote`，给出 `[RECONCILE_CONFLICT]` 与精确 `[QUOTE_OK] file:L1-L1` 行号。 |
| **修改 1 段后请求重新复审** | 推翻上一轮自己的结论，对未改动段落重新挑刺。 | `scan` 锁定已通过块（`locked_clean`），仅复核 `changed` 与 `open_defects`。 |

---

## 为什么需要 General Review Kernel？

在真实文档审查和连续追问场景下，大模型普遍存在三类系统性失效：
1. **空洞施压下的盲从翻供**：用户追问一句“你确定没问题吗？”，模型就把原本正确的段落强行编造出假错误。
2. **增量复审飘移**：修改局部后重新提交，模型对未改动的旧段落推翻自己上一轮的结论。
3. **心算与引文幻觉**：账本加总/百分比心算出错，或引用原文中根本不存在的表述。

**核心实证支撑**：
- 强制 **先证据与推理、后结论（Reason-before-Verdict）** 可将强施压下的干净样本假阳性率由 **`20.7%` 压降至 `0.0%`**，同时保持 **`100%`** 真缺陷召回率。
- 云端 API 即使在 `temp=0.0` 下面对强质疑仍存在非确定性（完全一致率仅 `82.5%`），必须依靠**确定性外部校验工具**与**内容哈希状态锁**兜底。
- 将算术与账本勾稽交由确定性 Python 工具执行，彻底消除小模型与对齐模型的心算偏差。

---

## 核心架构

- **挂载模式（指定第三方专业 Skill）**：运行 `audit_tool.py lens <skill> [--topic <关键词>]` 本地提纯 ≤250 词的核心审查准则、附带脚本与子模块（自动发现 `.agents/`、`.claude/`、`.cursor/`、`.codex/`、`.github/` 等目录），并在本内核的铁面纪律下执行。
- **独立模式（未指定专业 Skill）**：直接按 **4 大通用维度**审查——**数值与计算**、**逻辑与因果**、**事实与术语**、**内部与跨文件一致性**。
- **轻量传感器工具箱（`audit_tool.py`）**：核心格式（`.md` / `.txt` / `.tex` 含 `\input` 展开 / `.csv` 含 UTF-8 BOM 与 GB18030 / 多工作表 `.xlsx` / `.json` / `.docx` 含表格）**纯 Python 标准库零依赖**；PDF 解析为可选依赖（`pypdf` / `pymupdf` / `pdftotext`）。

| 子命令 | 核心作用 | 工程保障 |
| :--- | :--- | :--- |
| `lens` | 将任意第三方 `SKILL.md` 提纯为 ≤250 词 | 按规则密度排序防截断、自动发现子模块与脚本、跨平台目录检索、`--topic` 下钻 |
| `scan` | 多格式解析 + 防带病锁定的增量状态锁 | `--lock --open-defects` 避免锁死未修复错误；CSV/XLSX 行级锁粒度；精准识别删段与调序 |
| `math` | AST 安全算术（支持 `;` 批量）+ CSV/XLSX 账本勾稽 | 账本默认 `1e-4` 严格平账、支持会计括号负数 `(1,250.00)`、自动排除 `Total/合计` 行 |
| `quote` | 排版容错原文定位（支持多段批量） | 兼容 PDF 连字符断词、LaTeX `%` 注释/`\text{}`/`~`/破折号与 Markdown 标记、返回 `\input` 真实子文件行号、支持 `--all` |
| `reconcile` | 跨文件源数据对账 | 用原始 `.json` / `.csv` / `.xlsx` 底稿校验正文数值；支持复合 `--where "c1=v1,c2=v2"` 与 `[RECONCILE_AMBIGUOUS]` / `[RECONCILE_EMPTY]` 防误报 |

---

## 安装方式

### 方式一：复制到本地全局 Skill 目录（兼容 Antigravity / Codex / Cursor / Claude Code）
```bash
mkdir -p ~/.agents/skills/general-review-kernel
cp -r skills/general-review-kernel/* ~/.agents/skills/general-review-kernel/
```
*（Claude Code 用户也可复制到 `~/.claude/skills/general-review-kernel/`。）*

### 方式二：通过 `skills` CLI 一键安装
```bash
npx skills add wsqUsaqi537/General-review-kernel
```

---

## 快速体验（使用内置示例）

```bash
# 1. 会计账本借贷平账核验（自动处理货币符号、括号负数与合计行）
python3 skills/general-review-kernel/audit_tool.py math \
  --csv examples/accounting_ledger.csv --balance-cols debit,credit

# 2. 跨文件对账：核验正文声称指标 vs 原始 JSON 底稿
python3 skills/general-review-kernel/audit_tool.py reconcile \
  examples/raw_metrics.json eval.qwen.f1_score 91.2%

# 3. Markdown 排版容错原文定位（支持单条或多条批量、列出全部命中位置）
python3 skills/general-review-kernel/audit_tool.py quote \
  examples/paper_claim.md "Our model achieved 91.2% F1 score" --all

# 4. 运行全部 20 项自动化单元测试
python3 tests/test_suite.py
```

### 给 AI Agent 的调用示例
- **独立通用模式**：“请使用 `general-review-kernel` 审查 `report.md`，并与 `metrics.json` 做跨文件核验。”
- **挂载专业 Skill 模式**：“请使用 `general-review-kernel` 挂载 `latex-paper-en` 审查 `paper.tex`。”

---

## 开源协议

MIT License — 详见 [LICENSE](LICENSE)。
