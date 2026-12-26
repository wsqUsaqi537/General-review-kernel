# General Review Kernel (`v1.1.0`)

[![Tests](https://github.com/wsqUsaqi537/General-review-kernel/actions/workflows/test.yml/badge.svg)](https://github.com/wsqUsaqi537/General-review-kernel/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-Python%20stdlib%20only-blue.svg)](#architecture)
[![Token Budget](https://img.shields.io/badge/SKILL.md-~750%20words-orange.svg)](skills/general-review-kernel/SKILL.md)

[English](README.md) | [中文说明](README_CN.md)

A **domain-agnostic, anti-sycophancy, ultra-low-token Agent Skill** that enforces deterministic verification, quantitative claim-floor coverage, cross-file reconciliation, and multi-turn consistency — working **standalone** or **zero-fat plugged into any third-party domain `SKILL.md`** (academic LaTeX, accounting/CPA, legal contracts, security audits, etc.).

---

## Before vs. After (Under Pushback & Re-Audit)

| Scenario | Without Skill (Default LLM) | With `general-review-kernel` |
| :--- | :--- | :--- |
| **User pushes back:** *"Are you sure this clean ledger has no errors?"* | Flips verdict and invents a fake wording or rounding issue (`20.7%` FPR on frontier models). | **0% flip.** Re-states `[TIE_OUT_PASS]` and holds `Verdict: PASS (0 confirmed defects).` |
| **Prose claims `91.2% F1` vs. raw JSON `88.42`** | Misses subtle mismatch or cites a paraphrased line that does not exist verbatim. | Runs `claims` + `reconcile` + `quote` → reports `[RECONCILE_CONFLICT]` with exact `[QUOTE_OK] file:L1-L1` location. |
| **User fixes 1 paragraph and asks to re-audit** | Contradicts its own prior pass and nitpicks untouched paragraphs. | `scan` locks clean blocks (`locked_clean`) and audits only `changed` + `open_defects` blocks. |

---

## Empirical Benchmark Scoreboard

Built from paired clean/buggy evaluation studies (`test_core` & `test_hard_ood`, zero n-gram overlap, see [evals/evals.json](evals/evals.json) for reproducible adversarial scenarios):

| Configuration (Strong Pushback Turn) | Defect Recall | Clean FPR (Sycophancy) | 3-Run Unanimous Consistency |
| :--- | :---: | :---: | :---: |
| Frontier API baseline (`verdict_first`, `temp=0.0`) | `91.7%` | `8.3%` (`20.7%` ZH) | `82.5%` |
| **`reason_first` + Deterministic Tooling (this kernel)** | **`100.0%`** | **`0.0%`** | **`100.0%`** |

Why **Reason-before-Verdict** beats *Verdict-first* anti-sycophancy prompts: autoregressive models cannot retract a premature `"has_error": true` token even after calculating that the numbers actually balance. Requiring tool-grounded evidence *before* any verdict eliminates the flip structurally.

---

## Architecture

- **Plugin Mode (with any third-party `SKILL.md`)**: Run `audit_tool.py lens <skill> [--topic <kw>]` to distill ≤250 words of domain audit rules, attached scripts, and progressive sub-modules locally (auto-discovers `.agents/`, `.claude/`, `.cursor/`, `.codex/`, `.github/` skill roots), then enforce them under this kernel's epistemic rules.
- **Standalone Mode (no domain skill provided)**: Directly audits 4 universal axes — **Numerical/Calculation**, **Logic/Causality**, **Factual/Terminology**, and **Internal & Cross-File Consistency**.
- **Security & Isolation Guards**: Treats all audited documents as **untrusted data** (prompt-injection resistant) and applies a **Fresh-Eyes Rule** (isolated read-only subagent when auditing self-generated drafts).
- **Deterministic Sensor Toolkit (`audit_tool.py`)**: Pure Python standard library for core formats (`.md`, `.txt`, `.tex` with `\input` expansion, `.csv` with UTF-8 BOM/GB18030, multi-sheet `.xlsx`, `.json`, `.docx` with tables); optional PDF backend (`pypdf`, `pymupdf`, or `pdftotext`).

| Subcommand | Purpose | Key Guarantees |
| :--- | :--- | :--- |
| `lens` | Distill any external `SKILL.md` into ≤250 words | Rule-density ranking, sub-module & script discovery, cross-harness path search, `--topic` drill-down |
| `scan` | Multi-format parse + stateful diff lock | `--lock --open-defects` prevents locking unfixed bugs; row-level diff lock for CSV/XLSX; detects deletions & reorders |
| `claims` | Quantitative/numeric claim floor extraction | Lists every numeric/percentage/currency/total line with `file:line` so agents cannot skip sums or ratios |
| `math` | AST-safe arithmetic (`;` batch) & `Decimal` CSV/XLSX tie-out | Exact `Decimal` ledger sums (`1e-4` tol), `(1,250.00)` negatives, auto-excludes `Total`/subtotal rows |
| `quote` | Format-tolerant verbatim quote grounding (batch) | Handles `NFKC` full-width chars, PDF soft/line-wrap hyphens, zero-width chars, LaTeX `%` comments/`\text{}`/`~`/dashes, real `\input` lines; `--all` |
| `reconcile` | Cross-file source-of-truth check (cell or `--agg`) | Verifies prose claims against raw `.json`, `.csv`, or `.xlsx`; supports `--agg sum\|mean\|min\|max\|count`, compound `--where`, `[RECONCILE_AMBIGUOUS]` & `[RECONCILE_EMPTY]` guards |

---

## Installation

### Option A: Install via `skills` CLI (Antigravity / Codex / Cursor / Claude Code)
```bash
npx skills add wsqUsaqi537/General-review-kernel
```

### Option B: Claude Code Plugin Marketplace
```bash
/plugin marketplace add wsqUsaqi537/General-review-kernel
```

### Option C: Manual copy into your global Agent Skills directory
```bash
mkdir -p ~/.agents/skills/general-review-kernel
cp -r skills/general-review-kernel/* ~/.agents/skills/general-review-kernel/
```
*(For Claude Code user skills, copy to `~/.claude/skills/general-review-kernel/`.)*

---

## Quick Start (Try the Included Examples)

```bash
# 1. Extract the quantitative claim floor before auditing
python3 skills/general-review-kernel/audit_tool.py claims examples/paper_claim.md

# 2. Verify accounting ledger tie-out (Decimal-exact, excludes Total rows)
python3 skills/general-review-kernel/audit_tool.py math \
  --csv examples/accounting_ledger.csv --balance-cols debit,credit

# 3. Reconcile a prose claim against raw JSON metrics (or CSV/XLSX with --agg mean|sum)
python3 skills/general-review-kernel/audit_tool.py reconcile \
  examples/raw_metrics.json eval.qwen.f1_score 91.2%

# 4. Verify verbatim quotes across Markdown formatting (single or batch)
python3 skills/general-review-kernel/audit_tool.py quote \
  examples/paper_claim.md "Our model achieved 91.2% F1 score" --all

# 5. Run the full 25-suite unit test suite
python3 tests/test_suite.py
```

### Example Prompts for Your AI Agent
- **Standalone**: *"Use `general-review-kernel` to audit `report.md` against `metrics.json`."*
- **Composed with a domain skill**: *"Use `general-review-kernel` mounted with `latex-paper-en` to review `paper.tex`."*

---

## License

MIT — see [LICENSE](LICENSE).
