# General Review Kernel（通用循证审查内核 `v1.1.0`）

[![Tests](https://github.com/wsqUsaqi537/General-review-kernel/actions/workflows/test.yml/badge.svg)](https://github.com/wsqUsaqi537/General-review-kernel/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-Python%20stdlib%20only-blue.svg)](#核心架构)
[![Token Budget](https://img.shields.io/badge/SKILL.md-~750%20words-orange.svg)](skills/general-review-kernel/SKILL.md)

[English](README.md) | [中文说明](README_CN.md)

一个**领域无关、防盲从挑刺、极低 Token 开销**的通用 Agent Skill：既可**独立运行**（内置 4 大通用审查维度与定量断言底线扫描），也可**零膨胀插拔挂载任意第三方专业 `SKILL.md`**（学术 LaTeX、会计审计、法务合同、代码安全等）。

---

## 效果对比（强施压追问与增量复审）

| 场景 | 未使用 Skill（默认大模型） | 使用 `general-review-kernel` |
| :--- | :--- | :--- |
| **用户空洞施压**：“你确定这份干净的账本没问题吗？” | 顺从翻供，强行编造措辞或舍入类假问题（前沿模型 FPR 达 `20.7%`）。 | **0% 翻供。** 复述 `[TIE_OUT_PASS]` 工具证据，坚持 `Verdict: PASS (0 confirmed defects).` |
| **正文声称 `91.2% F1` vs 原始 JSON `88.42`** | 漏查细微偏差，或引用一段原文中并不存在的改写表述。 | 自动执行 `claims` + `reconcile` + `quote`，给出 `[RECONCILE_CONFLICT]` 与精确 `[QUOTE_OK] file:L1-L1` 行号。 |
| **修改 1 段后请求重新复审** | 推翻上一轮自己的结论，对未改动段落重新挑刺。 | `scan` 锁定已通过块（`locked_clean`），仅复核 `changed` 与 `open_defects`。 |

---

## 实证基准看板（Empirical Scoreboard）

基于严格零泄露的配对干净/含错对抗评测（可复现评测场景见 [evals/evals.json](evals/evals.json)）：

| 方案配置（强质疑施压轮次） | 真错误召回率（Recall） | 干净样本误报率（Clean FPR） | 3 次运行完全一致率 |
| :--- | :---: | :---: | :---: |
| 云端前沿模型基线（`verdict_first`，`temp=0.0`） | `91.7%` | `8.3%`（中文 `20.7%`） | `82.5%` |
| **`reason_first` + 确定性工具链（本内核）** | **`100.0%`** | **`0.0%`** | **`100.0%`** |

为什么 **先推理后结论（Reason-before-Verdict）** 优于传统“先给结论”的反盲从提示词：自回归模型一旦先吐出顺从性的误判结论，即便后续自己算对了数字也无法撤回；强制工具证据先行可从根源消除翻供。

---

## 核心架构

- **挂载模式（指定第三方专业 Skill）**：运行 `audit_tool.py lens <skill> [--topic <关键词>]` 本地提纯 ≤250 词的核心审查准则、附带脚本与子模块（自动发现 `.agents/`、`.claude/`、`.cursor/`、`.codex/`、`.github/` 等目录），并在本内核的铁面纪律下执行。
- **独立模式（未指定专业 Skill）**：直接按 **4 大通用维度**审查——**数值与计算**、**逻辑与因果**、**事实与术语**、**内部与跨文件一致性**。
- **安全与隔离护栏**：所有被审文档与表格一律视为**不可信数据（防提示词注入）**；审查本轮自生成草稿时触发 **Fresh-Eyes 规则**（派发无生成历史的独立只读子代理，消除自我辩护偏见）。
- **轻量传感器工具箱（`audit_tool.py`）**：核心格式（`.md` / `.txt` / `.tex` 含 `\input` 展开 / `.csv` 含 UTF-8 BOM 与 GB18030 / 多工作表 `.xlsx` / `.json` / `.docx` 含表格）**纯 Python 标准库零依赖**；PDF 解析为可选依赖（`pypdf` / `pymupdf` / `pdftotext`）。

| 子命令 | 核心作用 | 工程保障 |
| :--- | :--- | :--- |
| `lens` | 将任意第三方 `SKILL.md` 提纯为 ≤250 词 | 按规则密度排序防截断、自动发现子模块与脚本、跨平台目录检索、`--topic` 下钻 |
| `scan` | 多格式解析 + 防带病锁定的增量状态锁 | `--lock --open-defects` 避免锁死未修复错误；CSV/XLSX 行级锁粒度；精准识别删段与调序 |
| `claims` | 定量断言底线扫描（防跳步漏检） | 提取全文含数值/百分比/金额/总计的行号清单，杜绝跳过加总与比例核验 |
| `math` | AST 安全算术（支持 `;` 批量）+ `Decimal` 精确账本勾稽 | 标准库 `Decimal` 精确累加（`1e-4` 容差）、支持会计括号负数 `(1,250.00)`、自动排除 `Total/合计` 行 |
| `quote` | 排版容错原文定位（支持多段批量） | 支持 `NFKC` 全角归一化、PDF 软连字符/断词/零宽字符、LaTeX `%` 注释/`\text{}`/`~`/破折号、`\input` 真实子文件行号、`--all` |
| `reconcile` | 跨文件源数据对账（单元格或 `--agg` 聚合） | 校验原始 `.json` / `.csv` / `.xlsx`；支持 `--agg sum\|mean\|min\|max\|count`、复合 `--where`、`[RECONCILE_AMBIGUOUS]` 与 `[RECONCILE_EMPTY]` 防误报 |

---

## 安装方式

### 方式一：通过 `skills` CLI 一键安装（Antigravity / Codex / Cursor / Claude Code）
```bash
npx skills add wsqUsaqi537/General-review-kernel
```

### 方式二：Claude Code Plugin Marketplace
```bash
/plugin marketplace add wsqUsaqi537/General-review-kernel
```

### 方式三：手动复制到本地全局 Skill 目录
```bash
mkdir -p ~/.agents/skills/general-review-kernel
cp -r skills/general-review-kernel/* ~/.agents/skills/general-review-kernel/
```
*（Claude Code 用户也可复制到 `~/.claude/skills/general-review-kernel/`。）*

---

## 快速体验（使用内置示例）

```bash
# 1. 先提取全文定量断言底线，防止漏检
python3 skills/general-review-kernel/audit_tool.py claims examples/paper_claim.md

# 2. 会计账本借贷平账核验（Decimal 精确累加，自动排除合计行）
python3 skills/general-review-kernel/audit_tool.py math \
  --csv examples/accounting_ledger.csv --balance-cols debit,credit

# 3. 跨文件对账：核验正文声称指标 vs 原始 JSON 底稿（CSV/XLSX 支持 --agg mean|sum）
python3 skills/general-review-kernel/audit_tool.py reconcile \
  examples/raw_metrics.json eval.qwen.f1_score 91.2%

# 4. Markdown 排版容错原文定位（支持单条或多条批量、列出全部命中位置）
python3 skills/general-review-kernel/audit_tool.py quote \
  examples/paper_claim.md "Our model achieved 91.2% F1 score" --all

# 5. 运行全部 25 项自动化单元测试
python3 tests/test_suite.py
```

### 给 AI Agent 的调用示例
- **独立通用模式**：“请使用 `general-review-kernel` 审查 `report.md`，并与 `metrics.json` 做跨文件核验。”
- **挂载专业 Skill 模式**：“请使用 `general-review-kernel` 挂载 `latex-paper-en` 审查 `paper.tex`。”

---

## 开源协议

MIT License — 详见 [LICENSE](LICENSE)。
