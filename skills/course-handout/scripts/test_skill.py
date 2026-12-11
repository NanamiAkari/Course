#!/usr/bin/env python3
"""Small regression test for the portable handout builder."""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable
SCRIPTS = ROOT / "scripts"

LESSON = """---
title: 测试讲义
subtitle: 最小可验证样例
---
# 测试讲义

## 学习目标

学完后能够解释并比较两个指标，标题“与”字号一致。

## 随堂练习

- 写出一个判断条件，并记住 **`sudo netplan try`** 命令。

表1-1、两个指标的对比

| 指标 | 含义 |
| --- | --- |
| A | 示例 `lsof \| grep deleted` |

```python
print(sys.argv[1])
```

![示意图片](sample.png){width=50%}

## 来源

课程资料。

<!-- md-only -->

## 仅供查证（不印入 Word/PDF）

资料库编号 L99。
"""



def build(source: Path, out: Path, formats: str, extra_env: dict[str, str] | None = None) -> None:
    env = dict(os.environ, **(extra_env or {}))
    subprocess.run([PYTHON, str(SCRIPTS / "build_handout.py"), str(source),
                    "--out-dir", str(out), "--formats", formats], check=True, env=env)


def make_sample_png(path: Path) -> None:
    from PIL import Image
    Image.new("RGB", (120, 60), color=(230, 236, 242)).save(path)


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="course-handout-test-") as raw:
        work = Path(raw)
        make_sample_png(work / "sample.png")
        source = work / "lesson.md"
        source.write_text(LESSON, encoding="utf-8")

        out = work / "out"
        build(source, out, "md,docx,pdf")

        # Also exercise the ReportLab fallback path when reportlab is installed.
        if importlib.util.find_spec("reportlab") is not None:
            out_rl = work / "out_rl"
            build(source, out_rl, "pdf", extra_env={"HANDOUT_PDF_FROM": "markdown"})
            if (out_rl / "lesson.pdf").read_bytes()[:5] != b"%PDF-":
                raise AssertionError("ReportLab PDF fallback failed")

        for name in ("lesson.md", "lesson.docx", "lesson.pdf"):
            path = out / name
            if not path.exists() or path.stat().st_size == 0:
                raise AssertionError(f"missing output: {path}")
            subprocess.run([PYTHON, str(SCRIPTS / "validate_handout.py"), str(path)], check=True)

        if (out / "lesson.pdf").read_bytes()[:5] != b"%PDF-":
            raise AssertionError("PDF is missing its signature")

        # The frontmatter title and the H1 carry the same text: it must print once.
        from docx import Document
        doc = Document(str(out / "lesson.docx"))
        titles = [p.text.strip() for p in doc.paragraphs if p.style.name == "Title"]
        if titles != ["测试讲义"]:
            raise AssertionError(f"expected exactly one title paragraph, got {titles}")
        repeats = [p.text.strip() for p in doc.paragraphs
                   if p.style.name.startswith("Heading") and p.text.strip() == "测试讲义"]
        if repeats:
            raise AssertionError("the lesson title is duplicated as a heading")
        if not doc.tables or len(doc.tables[0].rows) < 2:
            raise AssertionError("the markdown table was not rendered")
        if doc.tables[0].rows[1].cells[1].text.strip() != "示例 lsof | grep deleted":
            raise AssertionError(f"escaped pipe in table cell broke: {doc.tables[0].rows[1].cells[1].text!r}")
        if not any(p.style.name == "Heading 2" and p.text.strip() == "学习目标" for p in doc.paragraphs):
            raise AssertionError("heading level 2 is missing")

        # md-only blocks stay in the Markdown and disappear from DOCX/PDF.
        if any("仅供查证" in p.text or "资料库编号 L99" in p.text for p in doc.paragraphs):
            raise AssertionError("md-only block leaked into the DOCX")
        if "仅供查证" not in (out / "lesson.md").read_text(encoding="utf-8"):
            raise AssertionError("md-only block was dropped from the Markdown copy")
        if importlib.util.find_spec("pypdf") is not None:
            pdf_text = "".join(p.extract_text() or "" for p in __import__("pypdf").PdfReader(str(out / "lesson.pdf")).pages)
            if "仅供查证" in pdf_text:
                raise AssertionError("md-only block leaked into the PDF")
        elif importlib.util.find_spec("fitz") is not None:
            pdf_text = "".join(page.get_text() for page in __import__("fitz").open(str(out / "lesson.pdf")))
            if "仅供查证" in pdf_text:
                raise AssertionError("md-only block leaked into the PDF")

        # Default typefaces follow the Chinese academic convention.
        if doc.styles["Normal"].font.name != "宋体":
            raise AssertionError(f"body font is {doc.styles['Normal'].font.name!r}, expected 宋体")
        if doc.styles["Heading 2"].font.name != "黑体":
            raise AssertionError(f"heading font is {doc.styles['Heading 2'].font.name!r}, expected 黑体")
        if (doc.styles["Heading 2"].font.size.pt != 15
                or doc.styles["Heading 3"].font.size.pt != 13
                or doc.styles["Normal"].font.size.pt != 11.5):
            raise AssertionError("sizes changed; expected H2=15, H3=13, Normal=11.5")

        # Code block subscript must survive citation stripping, use Consolas, and strip nested backticks in bold.
        if not any("sys.argv[1]" in p.text for p in doc.paragraphs):
            raise AssertionError("code block content was missing or stripped")
        if any("`sudo netplan try`" in p.text for p in doc.paragraphs):
            raise AssertionError("backticks nested inside bold leaked into DOCX")
        if doc.styles["Handout Code"].font.name != "Consolas":
            raise AssertionError(f"code font is {doc.styles['Handout Code'].font.name!r}, expected Consolas")

        # Non-declarative question-style headings must be rejected by validate_handout.py.
        bad_md = work / "bad_heading.md"
        bad_md.write_text(LESSON.replace("## 随堂练习", "## 跨网段怎么办？\n\n## 随堂练习"), encoding="utf-8")
        bad_res = subprocess.run([PYTHON, str(SCRIPTS / "validate_handout.py"), str(bad_md)],
                                 capture_output=True, text=True)
        if bad_res.returncode == 0 or "non-declarative heading" not in bad_res.stdout:
            raise AssertionError(f"validate_handout.py missed bad heading: {bad_res.stdout}")

        # revision.py lock (including ~$ sidecar), backup, and diff smoke test.
        docx_path = out / "lesson.docx"
        subprocess.run([PYTHON, str(SCRIPTS / "revision.py"), "lock", str(docx_path)], check=True)
        lock_sidecar = docx_path.parent / f"~${docx_path.name}"
        lock_sidecar.write_bytes(b"lock")
        locked = subprocess.run([PYTHON, str(SCRIPTS / "revision.py"), "lock", str(docx_path)],
                                capture_output=True, text=True)
        lock_sidecar.unlink()
        if locked.returncode != 1 or "LOCKED" not in locked.stdout:
            raise AssertionError(f"revision.py lock missed ~$ sidecar: {locked.stdout}")
        backup_dir = work / "backups"
        subprocess.run([PYTHON, str(SCRIPTS / "revision.py"), "backup", str(docx_path),
                        "--to", str(backup_dir)], check=True)
        backups = list(backup_dir.glob("*.docx"))
        if len(backups) != 1:
            raise AssertionError(f"expected 1 backup file, got {backups}")
        subprocess.run([PYTHON, str(SCRIPTS / "revision.py"), "diff", str(backups[0]), str(docx_path)],
                       check=True)

    print("course-handout tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
