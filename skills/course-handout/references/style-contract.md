# Handout Style Contract（排版参数速查）

> 由 `scripts/build_handout.py` 自动写入 DOCX / PDF，源 Markdown 不写样式。默认字体：`黑体`（标题/表头/页眉页脚）+ `宋体`（正文/单元格/图注），可通过 frontmatter `heading_font` / `body_font` 切换为 `Noto Sans CJK SC` / `Noto Serif CJK SC`。

## 字号与固定行距

| 元素 | 字体族 | 字号 | 固定行距 | 段前 / 段后 | 颜色 |
| --- | --- | --- | --- | --- | --- |
| Title (`title`) | heading Bold | 24 pt | 31.2 pt | 0 / 6 pt | `#000000` |
| Subtitle | heading | 11 pt | 14.3 pt | 0 / 6 pt | `#000000` |
| Heading 1 (`#`) | heading Bold | 17 pt | 22.1 pt | 10 / 6 pt | `#000000` |
| Heading 2 (`##`，如 `2.3、`) | heading Bold | 15 pt | 20 pt | 14 / 6 pt | `#000000` |
| Heading 3 (`###`，如 `2.3.1、`) | heading Bold | 13 pt | 17.5 pt | 10 / 5 pt | `#000000` |
| 正文 / 列表项 | body | 11.5 pt | 18.5 pt | 0 / 6 pt | `#000000` |
| 表题（表上方居中） | heading Bold | 10.5 pt | 15.5 pt | 12 / 4 pt | `#000000` |
| 图注（图下方居中） | body | 9.5 pt | 12.35 pt | 3 / 12 pt | `#000000` |
| 表头 / 表格正文 | heading Bold / body | 10.5 pt | 15.5 pt | 0 / 0 | `#000000` |
| 代码块 | `Consolas` + body | 9.5 pt | 12.5 pt | 6 / 6 pt（块首尾） | `#000000`（浅灰底 `#F4F6F8`） |
| 页眉 / 页脚 | heading | 8.5 pt | 11 pt | 0 / 0 | `#000000` |

## 页面与表格规格

- **页面**：Letter（8.5 × 11 in），左右边距 0.85 in、上下边距 0.65 in；页眉距边 0.25 in（左对齐：`课程名  /  章名`），页脚距边 0.28 in（右对齐：`讲次标题 · 页码`）。
- **表格**：满栏宽；表头浅蓝灰底色 `#E9EFF3` + 粗体；正文白底；全网格细框 `#D9D9D9`；单元格垂直居中，内边距上下 4.25 pt、左右 5.25 pt；行不跨页断开，表头跨页重复；首列为短标识符时居中，其余左对齐。
- **图表留白**：图表上下各保留 12 pt 留白；仅用加粗强调，正文与标题不着色（唯一点缀色 `#23485E` 仅用于链接与参考线），确保黑白打印清晰。
