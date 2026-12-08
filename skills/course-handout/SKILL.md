---
name: course-handout
description: 课程讲义的排版构建、格式导出与版面验收工具：将规范 Markdown 构造成统一版式的 MD / DOCX / PDF，管理字体嵌入与校验脚本。仅负责排版、构建与导出；内容策划、文风控制与修订审校交由 courseware-editorial。
---

# Course Handout（排版与构建）

本 skill 只负责**讲义排版、Markdown → DOCX / PDF 导出、字体管理与结构/版面校验**；内容起草、文风路由与修订审校请使用 `courseware-editorial`。

## 1. Markdown 输入约定（供构建与校验脚本解析）

- **Frontmatter**：`title`（必填，进页脚）、`course` / `chapter`（进页眉）、可选 `subtitle` / `audience` / `duration`。默认字体 `黑体`（标题/表头）+ `宋体`（正文），如需改用随包 Noto 字体，设 `heading_font: Noto Sans CJK SC` 与 `body_font: Noto Serif CJK SC`（字号、字重与行距由脚本锁定）。
- **标题编号**：讲次用 `第N讲 …`（与 frontmatter `title` 相同的 H1 自动去重）；章内小节用 `n.1、…`、`n.1.1、…`。
- **表格标题**：每张表上方必须紧跟独立表题行，以 `表` + 编号开头（如 `表2-1、常用算力单位与数量级`），不加粗、不带句号，否则校验报错。
- **图片图注**：独立行写 Markdown 图片，相对路径需可解析；`alt` 文本自动渲染为图片下方居中图注；竖图或局部细节图可在路径后追加 `{width=55%}` 控制版心占比。
- **引用与条件块**：正文与来源列表禁用数字角标（`[1]`、`[2,3]`、`[^1]`），来源用普通无序列表；仅保留在 Markdown、不印入 DOCX/PDF 的区块用 `<!-- md-only -->` … `<!-- /md-only -->` 包裹；仅在必要换页处使用 `<!-- pagebreak -->`。
- **行首标签**：段落或列表开头的全角方括号标签（如 `【例题 1】`）会自动加粗；不要在 Markdown 里手写 HTML 或 Word 样式。

## 2. 构建、字体、校验与 Word 修订命令

```text
python scripts/build_handout.py lesson.md --out-dir output/lesson --formats md,docx,pdf
python scripts/validate_handout.py <file.md | file.docx | file.pdf>
python scripts/revision.py lock   <file.docx>
python scripts/revision.py backup <file.docx> [--to DIR]
python scripts/revision.py diff   <baseline.docx> <edited.docx>
```

- **PDF 导出规则**：默认由刚生成的 DOCX 经 LibreOffice Kit 或 `soffice` 导出，保证 DOCX 与 PDF 分页和字体完全一致；无 Office 转换器时自动回退 ReportLab。环境变量开关：`HANDOUT_LO_NODE` + `HANDOUT_LO_CLI`、`HANDOUT_SOFFICE`、`HANDOUT_PDF_FROM=markdown`、`HANDOUT_EMBED_CJK_FONT=0`。
- **字体安装**（仅在显式指定 Noto CJK 且需本地导出 PDF 时运行一次）：
  ```text
  python scripts/install_fonts.py --check
  python scripts/install_fonts.py
  ```

## 3. 版面验收红线

- Markdown、DOCX、PDF 均须通过 `validate_handout.py`（无 TODO、无断链/丢图、无缺表题、无残留数字角标）。
- DOCX 与 PDF 共用同一版面：导出日志无意外字体替换，渲染抽检无截断文字、错位表格、乱码字形或多余空白页；中间渲染图放临时目录，不留在交付目录。
- 严禁手工修改 PDF；版面问题回源头修复后重导。若作者已在 Word 中手改内容，请先按 `courseware-editorial` 的 Word 就地修订协议处理，勿直接覆盖。

> 仅在修改排版脚本或核对精确字号/页边距/表格配色时，再按需读取 [references/style-contract.md](references/style-contract.md)。
