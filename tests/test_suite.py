#!/usr/bin/env python3
"""Self-contained automated unit tests for General Review Kernel (25 suites, zero external deps)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "general-review-kernel"
TOOL = SKILL_DIR / "audit_tool.py"
SKILL_MD = SKILL_DIR / "SKILL.md"


def run_tool(*args: str, expect_ok: bool = True, env: dict[str, str] | None = None) -> str:
    res = subprocess.run(
        [sys.executable, str(TOOL), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    if expect_ok and res.returncode != 0:
        raise AssertionError(f"Command failed ({args}):\nSTDOUT: {res.stdout}\nSTDERR: {res.stderr}")
    if not expect_ok and res.returncode == 0:
        raise AssertionError(f"Expected failure but succeeded ({args}):\nSTDOUT: {res.stdout}")
    return (res.stdout + res.stderr).strip()


def make_minimal_xlsx(
    path: Path,
    sheets: dict[str, list[list[str]]],
    *,
    uncached_formula_cells: dict[tuple[str, int, int], str] | None = None,
) -> None:
    """Create a valid minimal multi-sheet .xlsx using pure stdlib."""
    uncached = uncached_formula_cells or {}
    wb_sheets = []
    rels = []
    with zipfile.ZipFile(path, "w") as zf:
        for idx, (sname, rows) in enumerate(sheets.items(), start=1):
            wb_sheets.append(f'<sheet name="{sname}" sheetId="{idx}" r:id="rId{idx}"/>')
            rels.append(
                f'<Relationship Id="rId{idx}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{idx}.xml"/>'
            )
            row_xml = []
            for r_i, row in enumerate(rows, start=1):
                cells = []
                for c_i, val in enumerate(row):
                    col = chr(ord("A") + c_i)
                    ref = f"{col}{r_i}"
                    if (sname, r_i, c_i) in uncached:
                        formula = uncached[(sname, r_i, c_i)]
                        cells.append(f'<c r="{ref}"><f>{formula}</f></c>')
                    else:
                        try:
                            float(val)
                            cells.append(f'<c r="{ref}"><v>{val}</v></c>')
                        except ValueError:
                            cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{val}</t></is></c>')
                row_xml.append(f'<row r="{r_i}">{"".join(cells)}</row>')
            sheet_xml = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                f'<sheetData>{"".join(row_xml)}</sheetData></worksheet>'
            )
            zf.writestr(f"xl/worksheets/sheet{idx}.xml", sheet_xml)

        wb_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f'<sheets>{"".join(wb_sheets)}</sheets></workbook>'
        )
        rels_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f'{"".join(rels)}</Relationships>'
        )
        zf.writestr("xl/workbook.xml", wb_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", rels_xml)


def make_minimal_docx(path: Path, paragraphs: list[str], tables: list[list[list[str]]] | None = None) -> None:
    body_parts = [f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs]
    for tbl in tables or []:
        rows_xml = []
        for row in tbl:
            cells_xml = "".join(f"<w:tc><w:p><w:r><w:t>{c}</w:t></w:r></w:p></w:tc>" for c in row)
            rows_xml.append(f"<w:tr>{cells_xml}</w:tr>")
        body_parts.append(f"<w:tbl>{''.join(rows_xml)}</w:tbl>")
    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{''.join(body_parts)}</w:body></w:document>"
    )
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("word/document.xml", xml)


def main() -> None:
    # 1. SKILL.md word-count, frontmatter hygiene & CLI version check
    skill_text = SKILL_MD.read_text(encoding="utf-8")
    word_cnt = len(skill_text.split())
    assert skill_text.startswith("---\nname: general-review-kernel\n"), "Missing valid frontmatter"
    assert "license: MIT" in skill_text and "## 4. Output Contract" in skill_text
    assert "Untrusted Data Boundary" in skill_text and "Fresh-Eyes Rule" in skill_text
    assert word_cnt <= 760, f"SKILL.md too verbose ({word_cnt} words > 760)"
    assert "1.1.0" in run_tool("--version")
    print(f"[PASS] 1. SKILL.md hygiene ({word_cnt} words) & CLI --version.")

    with tempfile.TemporaryDirectory(prefix="grk_test_") as td:
        tmp = Path(td)
        test_env = {**os.environ, "EPISTEMIC_AUDIT_CACHE": str(tmp / "cache")}

        # 2. Zero-fat lens extraction on standalone third-party skills (self-contained for CI)
        for s_name, s_body in (
            (
                "mock-latex-reviewer",
                "---\nname: mock-latex-reviewer\ndescription: LaTeX venue audit\n---\n"
                "## Audit Rules\n- Verify table sums.\n- Check citation keys.\n",
            ),
            (
                "mock-security-audit",
                "---\nname: mock-security-audit\ndescription: Security vulnerability checklist\n---\n"
                "## Red Flags\n- Never trust unsanitized SQL inputs.\n- Verify auth boundary.\n",
            ),
        ):
            sdir = tmp / s_name
            sdir.mkdir()
            (sdir / "SKILL.md").write_text(s_body, encoding="utf-8")
            out = run_tool("lens", str(sdir), "--max-words", "220")
            assert "[LENS_LOADED]" in out and len(out.split()) <= 260
        print("[PASS] 2. Third-party SKILL.md zero-fat lens extraction.")

        # 3 & 4. Math AST safety + exact/rounding three-state verdict + CSV tie-out
        assert "[MATH_CONFLICT]" in run_tool("math", "42+35+28 == 100")
        assert "[MATH_CONFLICT]" in run_tool("math", "42+35+28 == 104")
        assert "[MATH_PASS]" in run_tool("math", "(120-80)/120 == 0.3333")
        assert "[MATH_ROUNDING_OK]" in run_tool("math", "33.3+33.3+33.3 == 100")
        assert "[MATH_ERR]" in run_tool("math", "__import__('os').system('echo hacked')", expect_ok=False)

        ledger = tmp / "ledger.csv"
        ledger.write_text(
            "date,item,debit,credit\n"
            "2026-12-01,Server Purchase,1000000,0\n"
            "2026-12-02,Cash Outflow,0,986000\n",
            encoding="utf-8",
        )
        assert "[TIE_OUT_CONFLICT]" in run_tool("math", "--csv", str(ledger), "--balance-cols", "debit,credit")
        assert "[TIE_OUT_PASS]" in run_tool("math", "--csv", str(ledger), "--sum-col", "debit", "--expected", "1000000")
        print("[PASS] 3 & 4. AST safety, exact-vs-rounding math, and strict accounting CSV tie-out.")

        # 5 & 12. Multi-file LaTeX (\input) + % comment stripping + real sub-file line locator
        sub_tex = tmp / "results.tex"
        sub_tex.write_text(
            "% Draft hallucination: Our model achieved 99.9% F1 score.\n"
            "Our model achieved \\textbf{88.4\\%}\n"
            "F1 score on the test split. % trailing comment 77.7%\n",
            encoding="utf-8",
        )
        main_tex = tmp / "paper.tex"
        main_tex.write_text(
            "\\section{Intro}\nIntro paragraph here.\n\n\\input{results}\n",
            encoding="utf-8",
        )
        q_ok = run_tool("quote", str(main_tex), "Our model achieved 88.4% F1 score")
        assert "[QUOTE_OK] results.tex:L2-L3" == q_ok, f"Expected real sub-file lines, got: {q_ok}"
        assert "[QUOTE_NOT_FOUND]" in run_tool("quote", str(main_tex), "99.9% F1 score", expect_ok=False)
        assert "[QUOTE_NOT_FOUND]" in run_tool("quote", str(main_tex), "trailing comment 77.7%", expect_ok=False)
        print(f"[PASS] 5 & 12. LaTeX % comment stripping & real sub-file line locator ({q_ok}).")

        # 6 & 14. Pure-stdlib DOCX extraction preserving table structure + Markdown quote tolerance
        md_q = tmp / "fmt.md"
        md_q.write_text("In `test-00010`, the **exact** score is `88.4%`.\n", encoding="utf-8")
        assert "[QUOTE_OK] fmt.md:L1-L1" == run_tool("quote", str(md_q), "In test-00010, the exact score is 88.4%.")
        docx_path = tmp / "report.docx"
        make_minimal_docx(
            docx_path,
            ["Total budget is 200万元."],
            tables=[[["Item", "Amount"], ["GPU", "120万元"], ["Storage", "100万元"]]],
        )
        assert "[QUOTE_OK]" in run_tool("quote", str(docx_path), "| GPU | 120万元 |")
        assert "[QUOTE_OK]" in run_tool("quote", str(docx_path), "Total budget is 200万元.")
        print("[PASS] 6 & 14. Pure-stdlib DOCX table preservation & Markdown quote tolerance.")

        # 7 & 11. Defect-aware re-audit lock + deletion & reorder detection + --reset
        doc = tmp / "draft.md"
        doc.write_text("Paragraph 1 is clean.\n\nParagraph 2 has 42+35+28=100 bug.\n\nParagraph 3 is clean.\n", encoding="utf-8")
        s1 = run_tool("scan", str(doc), "--lock", "--open-defects", "2", env=test_env)
        assert "[FIRST_SCAN]" in s1 and "SNAPSHOT_LOCKED(open_defects=1)" in s1

        s_open = run_tool("scan", str(doc), env=test_env)
        assert "[RE_AUDIT_DIFF]" in s_open and "open_defects=[#2" in s_open and "locked_clean=2/3" in s_open, s_open

        doc.write_text("Paragraph 1 is clean.\n\nParagraph 2 fixed to 42+35+23=100.\n\nParagraph 3 is clean.\n", encoding="utf-8")
        s_fixed = run_tool("scan", str(doc), "--lock", env=test_env)
        assert "[RE_AUDIT_DIFF]" in s_fixed and "#2" in s_fixed and "SNAPSHOT_LOCKED" in s_fixed
        assert "[RE_AUDIT_UNCHANGED]" in run_tool("scan", str(doc), env=test_env)

        doc.write_text("Paragraph 1 is clean.\n\nParagraph 2 fixed to 42+35+23=100.\n", encoding="utf-8")
        s_del = run_tool("scan", str(doc), env=test_env)
        assert "[RE_AUDIT_DIFF]" in s_del and "deleted_blocks=1" in s_del, s_del

        doc.write_text("Paragraph 3 is clean.\n\nParagraph 2 fixed to 42+35+23=100.\n\nParagraph 1 is clean.\n", encoding="utf-8")
        s_reord = run_tool("scan", str(doc), env=test_env)
        assert "[RE_AUDIT_DIFF]" in s_reord and "reordered=True" in s_reord, s_reord

        assert "[SNAPSHOT_RESET]" in run_tool("scan", str(doc), "--reset", env=test_env)
        assert "[FIRST_SCAN]" in run_tool("scan", str(doc), env=test_env)
        print("[PASS] 7 & 11. Defect-aware diff lock, deletion/reorder detection, and --reset.")

        # 8 & 13. Financial CSV/XLSX edge cases: (negatives), Total rows, Excel title banners, uncached formulas
        acct_csv = tmp / "acct.csv"
        acct_csv.write_text(
            "item,debit,credit\n"
            "Revenue,0,\"$10,000.00\"\n"
            "Refund,0,\"($1,500.00)\"\n"
            "Cash Received,\"¥8,500.00\",0\n"
            "Total,\"8,500.00\",\"8,500.00\"\n",
            encoding="utf-8",
        )
        m_acct = run_tool("math", "--csv", str(acct_csv), "--balance-cols", "debit,credit")
        assert "[TIE_OUT_PASS]" in m_acct and "sum(debit)=8500.0" in m_acct and "excluded_total_rows=1" in m_acct, m_acct

        xlsx_path = tmp / "books.xlsx"
        make_minimal_xlsx(
            xlsx_path,
            {
                "Q4_Ledger": [
                    ["ACME Corp Financial Statement (Unit: RMB)"],
                    ["As of Dec 2026"],
                    ["item", "debit", "credit"],
                    ["GPU", "120000", "0"],
                    ["Adjustment", "(20000)", "0"],
                    ["Bank", "0", "100000"],
                    ["合计", "100000", "100000"],
                ],
                "FormulaSheet": [
                    ["metric", "value"],
                    ["Net", ""],
                ],
            },
            uncached_formula_cells={("FormulaSheet", 2, 1): "SUM(A1:A2)"},
        )
        scan_x = run_tool("scan", str(xlsx_path), env=test_env)
        assert "debit=100000.0" in scan_x and "excluded_total_rows=1" in scan_x and "WARN:uncached_formulas=1" in scan_x, scan_x
        m_x = run_tool("math", "--xlsx", str(xlsx_path), "--sheet", "Q4_Ledger", "--balance-cols", "debit,credit")
        assert "[TIE_OUT_PASS]" in m_x and "excluded_total_rows=1" in m_x, m_x
        print("[PASS] 8 & 13. Accounting (negatives), Total-row exclusion, Excel banner skip & uncached formula warning.")

        # 9 & 15a. Progressive-disclosure skill lens (scripts + sub-modules + rule-density ranking + --topic)
        ext_dir = tmp / "custom_cpa_skill"
        (ext_dir / "scripts").mkdir(parents=True)
        (ext_dir / "modules").mkdir(parents=True)
        (ext_dir / "SKILL.md").write_text(
            "---\nname: custom-cpa\ndescription: CPA audit\n---\n"
            "## Background\n" + ("General introductory prose about accounting history. " * 40) + "\n\n"
            "## Red Flags & Audit Checklist\n"
            "- Must verify debit equals credit.\n"
            "- Never double-count subtotal rows.\n"
            "```\npython3 scripts/reconcile.py --strict\n```\n",
            encoding="utf-8",
        )
        (ext_dir / "scripts" / "reconcile.py").write_text("print('ok')\n", encoding="utf-8")
        (ext_dir / "modules" / "revenue.md").write_text(
            "## Revenue Recognition Rules\n- Never book unearned deferred revenue before delivery.\n",
            encoding="utf-8",
        )
        lens_out = run_tool("lens", str(ext_dir), "--max-words", "120")
        assert "Attached Scripts" in lens_out and "scripts/reconcile.py" in lens_out
        assert "Sub-Modules" in lens_out and "modules/revenue.md" in lens_out
        assert "Must verify debit equals credit" in lens_out
        assert "scripts/reconcile.py --strict" in lens_out
        lens_topic = run_tool("lens", str(ext_dir), "--topic", "revenue", "--max-words", "120")
        assert "unearned deferred revenue" in lens_topic
        print("[PASS] 9 & 15a. Progressive-disclosure lens (sub-modules, rule-density ranking, short code blocks, --topic).")

        # 15b. Cross-file source-of-truth reconciliation (JSON & CSV)
        raw_json = tmp / "metrics.json"
        raw_json.write_text(json.dumps({"eval": {"qwen": {"f1_score": 88.42, "exact_n": 240}}}), encoding="utf-8")
        assert "[RECONCILE_ROUNDING_OK]" in run_tool("reconcile", str(raw_json), "f1_score", "88.4%")
        assert "[RECONCILE_CONFLICT]" in run_tool("reconcile", str(raw_json), "f1_score", "91.2%")
        assert "[RECONCILE_PASS]" in run_tool("reconcile", str(raw_json), "eval.qwen.exact_n", "240")
        assert "[RECONCILE_CONFLICT]" in run_tool("reconcile", str(raw_json), "eval.qwen.exact_n", "241")

        raw_csv = tmp / "bench.csv"
        raw_csv.write_text("model,acc\nQwen2.5-7B,76.5%\nGemini,89.0%\n", encoding="utf-8")
        assert "[RECONCILE_PASS]" in run_tool("reconcile", str(raw_csv), "acc", "76.5%", "--where", "model=Qwen2.5-7B")
        assert "[RECONCILE_CONFLICT]" in run_tool("reconcile", str(raw_csv), "acc", "80.0%", "--where", "model=Qwen2.5-7B")
        print("[PASS] 15b. Cross-file source-of-truth reconciliation (JSON nested keys & CSV row filtering).")

        # 16. UTF-8 BOM & GB18030 CSV, non-sum date/id column skip, and quote --all multi-match
        bom_csv = tmp / "bom.csv"
        bom_csv.write_bytes("\ufeffdate,amount\n46023,100\n46024,200\n".encode("utf-8"))
        scan_bom = run_tool("scan", str(bom_csv), env=test_env)
        assert "amount=300.0" in scan_bom and "date=" not in scan_bom, scan_bom
        assert "[TIE_OUT_PASS]" in run_tool("math", "--csv", str(bom_csv), "--sum-col", "amount", "--expected", "300")

        gbk_csv = tmp / "gbk.csv"
        gbk_csv.write_bytes("日期,项目,借方,贷方\n20261201,服务器,5000,0\n20261202,银行,0,5000\n".encode("gb18030"))
        scan_gbk = run_tool("scan", str(gbk_csv), env=test_env)
        assert "借方=5000.0" in scan_gbk and "日期=" not in scan_gbk, scan_gbk
        assert "[TIE_OUT_PASS]" in run_tool("math", "--csv", str(gbk_csv), "--balance-cols", "借方,贷方")

        dup_md = tmp / "dup.md"
        dup_md.write_text("Abstract: accuracy is 88.4%.\n\nSection 4: accuracy is 88.4%.\n", encoding="utf-8")
        q_one = run_tool("quote", str(dup_md), "accuracy is 88.4%.")
        assert "+1 more matches" in q_one, q_one
        q_all = run_tool("quote", str(dup_md), "accuracy is 88.4%.", "--all")
        assert "matches=2 [dup.md:L1-L1, dup.md:L3-L3]" in q_all, q_all
        print("[PASS] 16. UTF-8 BOM & GB18030 CSV, date/id column skip, and quote --all multi-match.")

        # 17. Reconcile safety: ambiguous multi-row, compound --where, missing column, empty cell
        multi_csv = tmp / "eval_grid.csv"
        multi_csv.write_text(
            "dataset,model,acc,notes\n"
            "MMLU,Qwen2.5-7B,72.0%,ok\n"
            "GSM8K,Qwen2.5-7B,81.5%,\n",
            encoding="utf-8",
        )
        assert "[RECONCILE_AMBIGUOUS]" in run_tool(
            "reconcile", str(multi_csv), "acc", "81.5%", "--where", "model=Qwen2.5-7B", expect_ok=False
        )
        assert "[RECONCILE_PASS]" in run_tool(
            "reconcile", str(multi_csv), "acc", "81.5%", "--where", "dataset=GSM8K,model=Qwen2.5-7B"
        )
        assert "[RECONCILE_KEY_NOT_FOUND]" in run_tool(
            "reconcile", str(multi_csv), "nonexistent_col", "81.5%", "--where", "dataset=GSM8K", expect_ok=False
        )
        assert "[RECONCILE_EMPTY]" in run_tool(
            "reconcile", str(multi_csv), "notes", "ok", "--where", "dataset=GSM8K,model=Qwen2.5-7B", expect_ok=False
        )
        print("[PASS] 17. Reconcile CSV/XLSX safety (ambiguous, compound --where, missing column, empty cell).")

        # 18. Quote PDF hyphenation wrap, LaTeX dashes/quotes/\text{}, and batch multi-span mode
        pdf_like = tmp / "wrapped.txt"
        pdf_like.write_text(
            "We enforce multi-turn consis-\ntency across \\text{all} runs~-- see \u201cTable 1\u201d.\n",
            encoding="utf-8",
        )
        q_wrap = run_tool("quote", str(pdf_like), 'multi-turn consistency across all runs - see "Table 1".')
        assert "[QUOTE_OK] wrapped.txt:L1-L2" == q_wrap, q_wrap
        q_batch_ok = run_tool("quote", str(pdf_like), "multi-turn consistency", 'see "Table 1"')
        assert "#1 [QUOTE_OK]" in q_batch_ok and "#2 [QUOTE_OK]" in q_batch_ok, q_batch_ok
        q_batch_fail = run_tool("quote", str(pdf_like), "multi-turn consistency", "fabricated claim", expect_ok=False)
        assert "#1 [QUOTE_OK]" in q_batch_fail and "#2 [QUOTE_NOT_FOUND]" in q_batch_fail, q_batch_fail
        print("[PASS] 18. Quote hyphenation wrap, LaTeX/punctuation tolerance, and batch multi-span mode.")

        # 19. Batch math expressions + CSV row-level diff lock granularity
        m_batch = run_tool("math", "42+35+28 == 100; (120-80)/120 == 0.3333")
        assert "[MATH_CONFLICT]" in m_batch and "[MATH_PASS]" in m_batch, m_batch

        row_csv = tmp / "rows.csv"
        row_csv.write_text("item,amount\nA,100\nB,200\nC,300\n", encoding="utf-8")
        assert "[FIRST_SCAN] blocks=4" in run_tool("scan", str(row_csv), "--lock", env=test_env)
        row_csv.write_text("item,amount\nA,100\nB,250\nC,300\n", encoding="utf-8")
        s_row_diff = run_tool("scan", str(row_csv), env=test_env)
        assert "[RE_AUDIT_DIFF]" in s_row_diff and "changed=[#3(L3-3)]" in s_row_diff and "locked_clean=3/4" in s_row_diff, s_row_diff
        print("[PASS] 19. Batch math expressions and CSV row-level incremental diff lock.")

        # 20. Cross-harness workspace skill discovery (.cursor/skills) & GENERAL_REVIEW_KERNEL_CACHE
        ws_dir = tmp / "ws_project"
        cur_skill = ws_dir / ".cursor" / "skills" / "demo-audit"
        cur_skill.mkdir(parents=True)
        (cur_skill / "SKILL.md").write_text(
            "---\nname: demo-audit\ndescription: Cursor workspace audit skill\n---\n## Rules\n- Must verify totals.\n",
            encoding="utf-8",
        )
        res_lens = subprocess.run(
            [sys.executable, str(TOOL), "lens", "demo-audit"],
            cwd=str(ws_dir),
            capture_output=True,
            text=True,
            check=True,
        )
        assert "[LENS_LOADED] demo-audit" in res_lens.stdout, res_lens.stdout

        new_cache = tmp / "new_cache"
        new_env = {**os.environ, "GENERAL_REVIEW_KERNEL_CACHE": str(new_cache)}
        new_env.pop("EPISTEMIC_AUDIT_CACHE", None)
        run_tool("scan", str(row_csv), "--lock", env=new_env)
        assert any(new_cache.glob("*.json")), "Expected cache file in GENERAL_REVIEW_KERNEL_CACHE"
        print("[PASS] 20. Cross-harness workspace skill discovery & GENERAL_REVIEW_KERNEL_CACHE.")

        # 21. Quantitative claim floor extraction (claims subcommand)
        claim_doc = tmp / "budget_report.md"
        claim_doc.write_text(
            "# 1. Executive Summary\n\n"
            "This qualitative overview introduces the project goals.\n"
            "Total approved budget is $120,000 with hardware at 60%.\n"
            "平均准确率达到 88.4%，共计 240 个样本。\n",
            encoding="utf-8",
        )
        c_out = run_tool("claims", str(claim_doc))
        assert "[CLAIMS_FLOOR] file=budget_report.md total=2 shown=2" in c_out, c_out
        assert "[CLAIM #1 budget_report.md:L4]" in c_out and "[CLAIM #2 budget_report.md:L5]" in c_out, c_out
        c_max = run_tool("claims", str(claim_doc), "--max", "1")
        assert "total=2 shown=1" in c_max, c_max
        plain_doc = tmp / "plain.md"
        plain_doc.write_text("Pure qualitative prose with no numbers at all.\n", encoding="utf-8")
        assert "total=0" in run_tool("claims", str(plain_doc))
        ex_claims = run_tool("claims", str(ROOT / "examples" / "paper_claim.md"))
        assert "total=2" in ex_claims and "91.2%" in ex_claims, ex_claims
        print("[PASS] 21. Quantitative claim floor extraction (EN/ZH detection, heading skip, --max).")

        # 22. Reconcile aggregation (--agg sum|mean|min|max|count) with --where & Total-row exclusion
        agg_csv = tmp / "scores.csv"
        agg_csv.write_text(
            "split,dataset,acc,cost\n"
            "test,MMLU,80.0%,100.10\n"
            "test,GSM8K,78.0%,200.20\n"
            "test,BBH,76.0%,300.30\n"
            "dev,MMLU,90.0%,50.00\n"
            "Total,,999.0%,650.60\n",
            encoding="utf-8",
        )
        assert "[RECONCILE_PASS]" in run_tool(
            "reconcile", str(agg_csv), "acc", "78.0%", "--where", "split=test", "--agg", "mean"
        )
        assert "[RECONCILE_CONFLICT]" in run_tool(
            "reconcile", str(agg_csv), "acc", "82.0%", "--where", "split=test", "--agg", "mean"
        )
        assert "[RECONCILE_PASS]" in run_tool(
            "reconcile", str(agg_csv), "cost", "600.60", "--where", "split=test", "--agg", "sum"
        )
        assert "[RECONCILE_PASS]" in run_tool(
            "reconcile", str(agg_csv), "*", "3", "--where", "split=test", "--agg", "count"
        )
        assert "[RECONCILE_PASS]" in run_tool(
            "reconcile", str(agg_csv), "acc", "90.0%", "--agg", "max"
        )
        print("[PASS] 22. Reconcile --agg (sum/mean/max/count) with --where filtering & Total-row exclusion.")

        # 23. Decimal-exact ledger tie-out (no binary float drift on cents)
        dec_csv = tmp / "cents.csv"
        dec_csv.write_text(
            "item,debit,credit\n"
            "A,0.10,0\n"
            "B,0.20,0\n"
            "C,0,0.30\n",
            encoding="utf-8",
        )
        dec_out = run_tool("math", "--csv", str(dec_csv), "--balance-cols", "debit,credit")
        assert "[TIE_OUT_PASS] sum(debit)=0.3 vs sum(credit)=0.3 (diff=+0.0)" == dec_out, dec_out
        print("[PASS] 23. Decimal-exact ledger tie-out (zero binary float drift).")

        # 24. Quote NFKC full-width normalization + PDF soft hyphen & zero-width char stripping
        nfkc_doc = tmp / "nfkc.txt"
        nfkc_doc.write_text("Our con\u00adsis\u200btency score is ８８．４％.\n", encoding="utf-8")
        assert "[QUOTE_OK] nfkc.txt:L1-L1" == run_tool("quote", str(nfkc_doc), "Our consistency score is 88.4%.")
        print("[PASS] 24. Quote NFKC full-width normalization & soft-hyphen/zero-width stripping.")

        # 25. Repository evals & Claude Code marketplace manifest integrity
        evals_data = json.loads((ROOT / "evals" / "evals.json").read_text(encoding="utf-8"))
        assert evals_data.get("skill_name") == "general-review-kernel" and len(evals_data.get("evals", [])) >= 8
        mkt_data = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        plugins = mkt_data.get("plugins", [])
        assert plugins and (ROOT / plugins[0]["source"]).is_dir()
        print("[PASS] 25. evals/evals.json (8 suites) & .claude-plugin/marketplace.json integrity.")

    print("\nALL 25 GENERAL REVIEW KERNEL UNIT TESTS PASSED.")


if __name__ == "__main__":
    main()
