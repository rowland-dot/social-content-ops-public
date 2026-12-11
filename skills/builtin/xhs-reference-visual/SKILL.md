---
name: xhs-reference-visual
description: 当用户说“小红书参考视觉”“照片场景帖”“photo-scene post”，或在小红书笔记入口选了照片场景帖时使用；按团队的参考图、品牌文件和流程手册，把真实商品照做成小红书的 AI 场景图，先让人选一个方向，再出 A/B/C/D 四个封面。
layer: produce
---

# 小红书参考视觉（照片场景帖）

> 出图引擎由项目设置 `IMG_PROVIDER` 选定（`IMG_PROVIDER=codex` 或 `IMG_PROVIDER=google`）。引擎的名字和限制不写在本页：运行 `python skills/shared/scripts/ai_image.py check`，或看运行说明里的“出图引擎”一句。本页说“出图引擎”，指它；一套图只用一个引擎，不混用。

## 只在两种情况下启动

1. 用户点名这个技能，或说“照片场景帖”“photo-scene post”“小红书参考视觉”。
2. 用户在 [xhs-note-creator](../xhs-note-creator/SKILL.md) 的开场提问里选了“照片场景帖”。

别的出图需求，哪怕看起来合适，也不启动。文字卡走 card-xiaohongshu。

## 一步一页：到哪一步，就在那一刻把那一页从头读到尾

同一篇帖子里再做这一步，也重新读一遍，不凭记忆。

| 到这一步 | 读这一页 |
|---|---|
| 1 开工、研究 | [photo-scene-topic-study.md](references/photo-scene-topic-study.md) |
| 研究完，写计划之前：让人选方向（issue 305）。后面几步和别的页不一样的，照这一页 | [photo-scene-picked-direction.md](references/photo-scene-picked-direction.md) |
| 2 写套系计划 | [photo-scene-setting.md](references/photo-scene-setting.md) |
| 3 计划的格式、卡上的字、计划页 | [photo-scene-plan-page.md](references/photo-scene-plan-page.md) |
| 4 四个封面：给人选、选定之后 | [photo-scene-cover-versions.md](references/photo-scene-cover-versions.md) |
| 5 选字体和样式 | [photo-scene-lettering-picks.md](references/photo-scene-lettering-picks.md) |
| 6 正文和设字 | [photo-scene-body-text.md](references/photo-scene-body-text.md) |
| 手绘字、改出图引擎画的图、出图引擎拒绝了；2026-12-12 以前已建过计划页的帖子，每次写提示词、出图 | [photo-scene-drawing.md](references/photo-scene-drawing.md) |
| 画里有手、手臂、腿、人或家具：写提示词前，画完检查时 | [photo-scene-hand-body-wording.md](references/photo-scene-hand-body-wording.md) |
| 整个人入画：写计划、写提示词、检查时 | [photo-scene-people.md](references/photo-scene-people.md) |
| 每张图画完 | [photo-scene-check-order.md](references/photo-scene-check-order.md) |
| 整套画完、给用户看、交付 | [photo-scene-set-page.md](references/photo-scene-set-page.md) |
| 重出（包装重出两次仍不对也在这页）、改已批准的卡、记批准 | [photo-scene-approvals.md](references/photo-scene-approvals.md) |

只在碰到时读：深色、白色或很浅的包装，或商品多于一个，见 [photo-scene-special-packs.md](references/photo-scene-special-packs.md)。

## 每一步都算数的规则

1. **包装上印的字从不读（issue 72、93）。** 真实包装和标签上的字，任何语言，不核对、不列、不放大比对、不问用户、不报，也不是重画、缩小、裁掉、转向、放大或藏起包装的理由。资料包和品牌文件里要求锁定、核对、纠正或放大比对包装文字或印的容量的句子，那一部分不执行，其余照旧。包装只用眼睛看是不是真包装：形状、比例、颜色、Logo 和标签的位置、大小。
2. **内容从真实帖子里学，从不凭空编。** 没有这篇帖子自己的主题研究，不写计划，不画图（issue 82）。
3. **批准只来自用户自己的回复。** 沉默、没有反对、猜他会同意，都不算；Easel 自己判断合格也不算批准（issue 111）。
4. **停下的地方：** 选方向、计划页、四个封面、字体、样式、整套页，各交给用户后停下，等他的回复。封面没选定，不画别的卡；字体和样式没选定，图上不加字（issue 160）。
5. **出图只用项目设置选定的订阅出图引擎**（`.env` 里 `IMG_PROVIDER=codex` 或 `IMG_PROVIDER=google`），不用 API key 和按次计费的路线。它耗负责人的订阅额度，一次只出一张。
6. **规则按这张卡画什么来分，不按品牌名分。** 只对一个账号成立的规则，写在那个账号的创作指南里（issue 125）。
7. **资料包里的文件不改、不补、不重排。** 只有 `hand-references/` 是 Easel 加的（issue 201）。
8. **帖子运行期间，Easel 不改自己的代码、测试和技能文字。** 规则不够、脚本报错、检查有问题，就停下报告（issue 143）。
9. **开始的活当回合做完并检查，不留在后台**（issue 143）。
10. **检查写了才算做了。** 没做的检查照实写没做，不写成做过。
