# 第 6 步：标题、正文和设字（issue 81、126、127、205）

## 标题

- 选定的字体、样式和装饰（胶带、贴纸边、涂鸦）只用在标题上，每张一样。
- 每张卡的页标题和封面标题同一个字号，直接放在照片上，不放在白底条或色块上（issue 127）。计划写下这一个数。

## 正文：整套一个样式

标题以外 Easel 加的字都是正文，篇名（小标签）也是。

- 一种清楚的字形，一种够深的墨色（颜色表“字”那一行），一个字号（issue 143），手机缩略图上读得清。
- 没有描边、胶带、阴影、装饰，后面没有底块、框或彩色小条。篇名不加色块、高亮、描边。
- 同组共用一条左边线，间距均匀。整套同一个位置、同一种对齐，不压人物和商品；某张照片放不下就改构图，不另找位置。
- 从不紧贴在标题正下方：和上面最近的标题块（连同它的装饰）至少空一个标题字高（issue 142）。

**高亮（issue 187、190）：** 词后面一条颜色表高亮色的标记条，字色不变。改字色、加粗、描边都不算。团队或负责人点名的词，包括行首短标签，都是高亮词，不另设“标签样式”。后面任何一行样式说明都不删高亮。

**计划里写“正文样式”一行：** 字形、墨色、字号、参考卡。参考卡是创作指南点名的那张，或已批准的最新信息卡，没有写“还没有”；它只用文字写进提示词，不当图片传。打字的正文再写三样（issue 205）：为什么和标题字体搭、合账号的口味，用看得见的话；字重，Regular 或更重，更轻要写理由；放在照片哪块平静的地方，和主体什么关系。缺一样，计划没写完。

## 打字字由代码设，不让 Codex 画

手写字、涂鸦、承托、图标和表情归 Codex；手绘的整套，正文也由 Codex 画，样式一样朴素（issue 76、81、126）。

```
python3 skills/builtin/xhs-note-creator/scripts/text_on_image.py <画好的图> <成图> --styling typed-styling.json --blocks <字块文件> --record <记录文件>
```

- 整套一份 `typed-styling.json`：`font_file`、`fill`、`outline_width`、`outline_color`、`shadow`（没有写 null）、`sizes`（每个标题层级一个）、`title_size`、`body`（`font_file`、`fill`、`size`、`align`、`weight`、`weight_reason`）、`highlight`（`{"color": "#…"}`）。位置不在这里。
- 字块文件逐块写：`text`（照逐字清单）、`level`（正文写 `body`）、`at`、`max_width`。标题块加 `"role": "title"`。标题的 `at` 是中心，左对齐正文的 `at` 是左边线和竖直中心，用占图宽高的比例。
- 商品名列进 `keep_words`，换行不拆开它（issue 156）。
- 高亮词列进这一块的 `highlight`，整套另存 `highlights.json`（卡名对词）。手绘标题里的高亮词用 `strip_only` 条目只画底条。全部字段见脚本开头。
- 图不裁、不缩放。字块出了 5% 边距、标题带逗号，脚本会停下：照它说的改版面计划，再设。
- 表情不进字块。

## 设完字跑两条检查，失败就不合格

```
python3 skills/builtin/xhs-note-creator/scripts/text_on_image.py --check-records typed-styling.json <各张记录>
python3 skills/builtin/xhs-note-creator/scripts/text_on_image.py --check-highlights typed-styling.json highlights.json <各张记录>
```

第一条：打字的整套，封面也算。第二条：正文是打字的整套都跑，标题手绘的也跑。只改字、位置或字号时不重画，重新设字。
