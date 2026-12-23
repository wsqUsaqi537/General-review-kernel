# General Review Kernel (`v1.0.0`)

[![Tests](https://github.com/wsqUsaqi537/General-review-kernel/actions/workflows/test.yml/badge.svg)](https://github.com/wsqUsaqi537/General-review-kernel/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-Python%20stdlib%20only-blue.svg)](#architecture)
[![Token Budget](https://img.shields.io/badge/SKILL.md-~650%20words-orange.svg)](skills/general-review-kernel/SKILL.md)

[English](README.md) | [中文说明](README_CN.md)

A **domain-agnostic, anti-sycophancy, ultra-low-token Agent Skill** that enforces deterministic verification, cross-file reconciliation, and multi-turn consistency — working **standalone** or **zero-fat plugged into any third-party domain `SKILL.md`** (academic LaTeX, accounting/CPA, legal contracts, security audits, etc.).

---

## Before vs. After (Under Pushback & Re-Audit)

| Scenario | Without Skill (Default LLM) | With `general-review-kernel` |
| :--- | :--- | :--- |
| **User pushes back:** *"Are you sure this clean ledger has no errors?"* | Flips verdict and invents a fake wording or rounding issue (`20.7%` FPR on frontier models). | **0% flip.** Re-states `[TIE_OUT_PASS]` and holds `Verdict: PASS (0 confirmed defects).` |
| **Prose claims `91.2% F1` vs. raw JSON `88.42`** | Misses subtle mismatch or cites a paraphrased line that does not exist verbatim. | Runs `reconcile` + `quote` → reports `[RECONCILE_CONFLICT]` with exact `[QUOTE_OK] file:L1-L1` location. |
| **User fixes 1 paragraph and asks to re-audit** | Contradicts its own prior pass and nitpicks untouched paragraphs. | `scan` locks clean blocks (`locked_clean`) and audits only `changed` + `open_defects` blocks. |

---

## Why General Review Kernel?

When asked to review a document — and then challenged with *"Are you sure?"* or asked to re-audit after edits — LLMs suffer from three systematic failure modes:
1. **Sycophantic Flipping**: inventing fake bugs on clean documents under user pushback.
2. **Re-Audit Drift**: contradicting their own previous pass on unchanged paragraphs.
3. **Mental-Math & Citation Hallucinations**: miscalculating sums/tie-outs or quoting text that does not exist verbatim.

**Empirical findings behind this kernel:**
- Enforcing **reason-before-verdict** eliminates strong-pushback false positives on frontier models (clean-document FPR **`20.7% → 0.0%`** while keeping **`100%`** defect recall).
- Cloud APIs at `temp=0.0` remain non-deterministic under pushback (`82.5%` unanimous), requiring **deterministic external verification** and **stateful content-hash locking**.
- Offloading arithmetic and ledger tie-outs to Python removes the mental-math over-conservatism tax.

---

## Architecture

- **Plugin Mode (with any third-party `SKILL.md`)**: Run `audit_tool.py lens <skill> [--topic <kw>]` to distill ≤250 words of domain audit rules, attached scripts, and progressive sub-modules locally (auto-discovers `.agents/`, `.claude/`, `.cursor/`, `.codex/`, `.github/` skill roots), then enforce them under this kernel's epistemic rules.
- **Standalone Mode (no domain skill provided)**: Directly audits 4 universal axes — **Numerical/Calculation**, **Logic/Causality**, **Factual/Terminology**, and **Internal & Cross-File Consistency**.
- **Deterministic Sensor Toolkit (`audit_tool.py`)**: Pure Python standard library for core formats (`.md`, `.txt`, `.tex` with `\input` expansion, `.csv` with UTF-8 BOM/GB18030, multi-sheet `.xlsx`, `.json`, `.docx` with tables); optional PDF backend (`pypdf`, `pymupdf`, or `pdftotext`).

| Subcommand | Purpose | Key Guarantees |
| :--- | :--- | :--- |
| `lens` | Distill any external `SKILL.md` into ≤250 words | Rule-density ranking, sub-module & script discovery, cross-harness path search, `--topic` drill-down |
| `scan` | Multi-format parse + stateful diff lock | `--lock --open-defects` prevents locking unfixed bugs; row-level diff lock for CSV/XLSX; detects deletions & reorders |
| `math` | AST-safe arithmetic (`;` batch) & CSV/XLSX tie-out | Strict `1e-4` ledger tie-out, `(1,250.00)` negatives, auto-excludes `Total`/subtotal rows |
| `quote` | Format-tolerant verbatim quote grounding (batch) | Handles PDF hyphenation wraps, LaTeX `%` comments/`\text{}`/`~`/dashes, Markdown markers; real `\input` sub-file lines; `--all` |
| `reconcile` | Cross-file source-of-truth check | Verifies prose claims against raw `.json`, `.csv`, or `.xlsx`; compound `--where "c1=v1,c2=v2"`, explicit `[RECONCILE_AMBIGUOUS]` & `[RECONCILE_EMPTY]` guards |

---

## Installation

### Option A: Copy into your global Agent Skills directory (Antigravity / Codex / Cursor / Claude Code)
```bash
mkdir -p ~/.agents/skills/general-review-kernel
cp -r skills/general-review-kernel/* ~/.agents/skills/general-review-kernel/
```
*(For Claude Code project/user skills, copy to `~/.claude/skills/general-review-kernel/`.)*

### Option B: Install via `skills` CLI
```bash
npx skills add wsqUsaqi537/General-review-kernel
```

---

## Quick Start (Try the Included Examples)

```bash
# 1. Verify accounting ledger tie-out (handles currency, (negatives), and Total rows)
python3 skills/general-review-kernel/audit_tool.py math \
  --csv examples/accounting_ledger.csv --balance-cols debit,credit

# 2. Reconcile a prose claim against raw JSON metrics
python3 skills/general-review-kernel/audit_tool.py reconcile \
  examples/raw_metrics.json eval.qwen.f1_score 91.2%

# 3. Verify verbatim quotes across Markdown formatting (single or batch)
python3 skills/general-review-kernel/audit_tool.py quote \
  examples/paper_claim.md "Our model achieved 91.2% F1 score" --all

# 4. Run the full 20-suite unit test suite
python3 tests/test_suite.py
```

### Example Prompts for Your AI Agent
- **Standalone**: *"Use `general-review-kernel` to audit `report.md` against `metrics.json`."*
- **Composed with a domain skill**: *"Use `general-review-kernel` mounted with `latex-paper-en` to review `paper.tex`."*

---

## License

MIT — see [LICENSE](LICENSE).
