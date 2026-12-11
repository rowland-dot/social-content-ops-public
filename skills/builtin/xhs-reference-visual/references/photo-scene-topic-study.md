# 第 1 步：开工和主题研究

## 开工，按顺序

1. **资料包：** `python3 skills/builtin/xhs-reference-visual/scripts/package.py find`。打印“资料包目录：…”就用它，不问用户。退出码 3：用问题工具把它打印的 A、B 原样问用户，再跑 `find --choice default` 或 `find --choice own`；退出码 4：等用户放好文件，从头开始。用户想看默认资料包，跑 `package.py show-default`，把文件拿给他看。
2. **创作指南（issue 125）：** `python3 skills/shared/scripts/creation_guide.py check --brand <品牌>`，把它给出的指南整份读完。退出码 2 是没有指南：停下，告诉负责人，提议从 `profiles/_template/creation-guide.md` 建；他同意之前不研究、不写、不画。指南所在的文件夹就是画像目录。
3. 按顺序从头读到尾：`<资料包目录>/skill/SKILL.md`（它的相对链接以资料包目录为根）；`file/DESIGN-MEMORY.md`；画像目录里的 `photo-scene/file/<品牌>.md` 和 `photo-scene/case/CASES.md`（选主参考、辅参考，打开原图看，图在 `photo-scene/case/references/<品牌>/`）；`playbook/PLAYBOOK.md`；`standards/ecommerce-natural-v1/STANDARD.md` 和同一文件夹的 `CASES.md`。每张图的执行说明按 `playbook/EXECUTION-BRIEF.md`。
4. 画像目录里没有 `photo-scene/`：说一句“这个品牌没有团队参考图”，继续，不去别的品牌那里找。

默认资料包里位置不同的几份：`standards/STANDARD.md`、`standards/REFERENCE-BREAKDOWN.md`（代替 `CASES.md`）、`methods/PORTRAIT-WORKFLOW.md`、`methods/PRODUCT-REPLACEMENT.md`、`methods/PORTRAIT-PROMPT-RULES.md`。

团队提过的 `reference-product-scene` 技能和《Codex工作框架_图像生成设计流程.md》没有收到：不假装读过，不补写。

**资料包里这几句不执行，以这里为准：**
- 先出一张小样、同风格微变体，或出三个封面、三个策略方向：改为四个封面（issue 88）；选方向的帖子先让人选方向。
- 每张卡背景明显不同，或每张换一种台面：改为整套一个地方，规则见 [photo-scene-setting.md](photo-scene-setting.md) 的“地方”（issue 79、293、301）。
- 在上一版上做针对性修正：没批准的卡干净重出（issue 78）。
- 人像提示词技能里的默认值，和默认包 `methods/PORTRAIT-PROMPT-RULES.md` 里的影棚柔光箱、浅景深、微笑姿态：不采用（issue 110）。
- 每张提示词都带去 AI 感那句（标准第六节、执行说明里的“去AI感”）：选方向的帖子和写实路线由命令自己原样带上执行说明模板里那一行，Easel 不另写（issue 314）。
- 每张图的执行说明（`EXECUTION-BRIEF.md`）：“与其他图片的背景区别”一项不写，整套一个地方；选方向的帖子整份不用。
- 选主参考、辅参考：选方向的帖子不选，方向只由人选；案例只用来看。
- 资料包里写到的 `case/` 文件夹包里没有：案例只看画像目录的 `photo-scene/case/`，那里没有就照“开工”第 4 步。
- “清透白底”和暖白背景：白色包装不用（issue 206）。

## 这篇帖子自己的研究（issue 82、84）

```bash
python3 skills/builtin/skill-xhs-note-reader/scripts/study_topic.py --brand <品牌文件夹名> --keyword "<这篇帖子的主题>" [-n 5]
```

- 它搜一次，按点赞加收藏的合计排名，存下最高几篇图文的整套图。不用别的办法下载，不绕过守卫。
- 每套还读一次评论，在图集文件夹里存 `post.json`：标题、正文原文、日期、赞藏转评、点赞最多的五条评论，方向页拿它显示。之前存的研究，同一条命令加 `--post-details` 补上：每套读一次，不搜、不下载图。
- 图集在 `outputs/<品牌>/品牌资料/对标笔记库/image-sets/`，这次研究在旁边的 `research/<日期>-<主题>/`；平台的原样回答和访问码只能留在它的 `raw/` 里。
- 看着每一套存下的图写 `summary.md`：每套一行（构图、字怎么放、颜色、包装什么时候出现和退场、第几张讲什么），再写几套的共同点。每套用 `index.md` 里的文件夹名点名，一字不改。只写看到的。
- 写完再跑同一条命令。退出码 0 才算做完；1 有图缺了或读不了；3 被守卫拦停；4 小结没写完。退出码 3：照实告诉负责人，不重试、不等。
- 别的主题下存的图集，或只有团队的参考图，都不算这篇的研究；没有研究就告诉用户，停下。团队参考图只作补充。
- 每套研究的总览图放进帖子的 `photo-scene/research-sets/` 或 `photo-scene/image-sets/`（issue 235）。
- 团队为这篇帖子发来的图，一到就存进 `photo-scene/assets/`，文件名以 `ref-` 开头（`ref-<发图人>-<时间>-…`）；团队就这张图说的原话存成旁边的 `<图片文件名>.team-words.txt`（issue 225）。
