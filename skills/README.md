# skills

DSH（DeepSeek Harness）技能包，与仓库里的课程讲义（「前40讲」「后10讲（海光专项）」）配套。

| 技能 | 用途 |
| --- | --- |
| [`courseware-editorial`](courseware-editorial/SKILL.md) | 课程资料写作与审校（内容主技能）：资料调研与结构协商、分模块多文风起草/充实、截图/标黄问题归因诊断、外部经典教材对标多方案、Word 就地修订协议 |
| [`course-handout`](course-handout/SKILL.md) | 讲义排版与构建（排版工具技能）：规范 Markdown → DOCX / PDF 构建导出、字体嵌入与结构/版面校验 |
| [`haiguang-course-handout`](haiguang-course-handout/SKILL.md) | 海光专项课程讲义技能（后 10 讲）：先对齐再动笔、固定骨架、原图与重排表并存、聚焦核心实操、修订不覆盖 Word 手改 |

## 安装与自动发现

- **Antigravity 用户（推荐，零配置）**：仓库根目录已配置 [`.agents/skills.json`](../.agents/skills.json) 与 [`AGENTS.md`](../AGENTS.md)，`git clone` 后打开仓库即可自动发现并加载本目录下全部技能，无需手动复制。
- **DSH 用户**：

```bash
git clone https://github.com/NanamiAkari/Course.git
cp -R Course/skills/courseware-editorial ~/.dsh/skills/
cp -R Course/skills/course-handout ~/.dsh/skills/
cp -R Course/skills/haiguang-course-handout ~/.dsh/skills/
```

日常开发推荐组合：`courseware-editorial`（管内容、流程与修订）+ `course-handout`（管排版、导出与验收）；海光专项使用 `haiguang-course-handout`。

## 字体（可选）

`haiguang-course-handout/assets/` 里的 Noto CJK 字体未入库（约 55 MB），只有显式指定字体族时才会用到。需要时按 `assets/OFL.txt` 的许可自行放入：

- `NotoSansCJKsc-Regular.otf`
- `NotoSansCJKsc-Bold.otf`
- `NotoSerifCJKsc-Regular.otf`

默认的黑体 / 宋体由系统提供，不放字体也能正常出 DOCX。
