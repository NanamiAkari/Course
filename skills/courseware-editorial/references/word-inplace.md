# Word 就地修订协议（按需加载）

> 凡作者已在 Word（`.docx`）中手工修改或批注过的讲义，**该 `.docx` 即为事实源**，严禁用 Markdown 重新生成后整体覆盖。

## 必走 4 步（可直接调用 `course-handout/scripts/revision.py`）

1. **检查占用**：运行 `python skills/course-handout/scripts/revision.py lock <file.docx>`，确认目标 `.docx` 同目录无 `~$` / `.~` 锁文件且文件可写；若正被 Word/WPS 占用，**立刻暂停并请作者关闭**，绝不另存“副本 (2)”。
2. **改前备份**：运行 `python skills/course-handout/scripts/revision.py backup <file.docx> --to <备份目录>`（或按 `<原名>_<动作>前_备份_<YYYYMMDD_HHmmss>.docx` 复制原件至工作区 / `tmp/` 备份目录）。
3. **XML 就地替换**：
   - 仅替换目标段落与目标表格行，**其余段落、作者手改内容、图片、页眉页脚与排版样式原样保留**；
   - 新插入的段落与表格行直接克隆同文档已有正文/加粗/表题/表格行的 `pPr`、`rPr`、`tcPr`，并清除已处理位置的标黄（`w:highlight`）；
   - 临时脚本一律放在 `tmp\`，不遗留在交付目录。
4. **改后校验与再备份**：
   - 运行 `python skills/course-handout/scripts/revision.py diff <改前备份.docx> <目标.docx>` 并重新加载 `.docx` 核查：目标段落内容准确、已处理区域标黄清零、表格行列完整、未动区域完好无损；
   - 另存一份改后备份（`revision.py backup` 或 `<原名>_<动作>后_备份_<YYYYMMDD_HHmmss>.docx`）；
   - 回复时明确列出：改了哪些位置、改前后备份路径、保留未动的部分及待确认项。
