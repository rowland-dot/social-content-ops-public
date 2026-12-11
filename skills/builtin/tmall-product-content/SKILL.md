---
name: tmall-product-content
description: 天猫商品内容：先给转化建议和整页改写（一句话诊断、买家流失点、P0/P1/P2 修改和示例文案、新增内容块），负责人批准文字后再做主图和商详页（790 宽）。当用户说天猫主图、商详页、天猫详情页诊断、转化建议、改写时用本技能，不要用 ecom-details-image。
layer: produce
---

# 天猫商品内容（转化建议与改写，批准后做主图 + 商详页）

出图引擎由项目设置 `IMG_PROVIDER` 选定（`IMG_PROVIDER=codex` 或 `IMG_PROVIDER=google`）。引擎的名字和限制不写在本页：运行 `python skills/shared/scripts/ai_image.py check`，或看运行说明里的“出图引擎”一句。本页说“出图引擎”，指它；一套图只用一个引擎，不混用。

为一款产品先出一份转化方案：一句话诊断、买家在哪里流失、按 P0/P1/P2 排好的修改（带可直接用的示例文案）、整页改写和新增内容块，合规只在最后留一张很短的“上线前合规提示”清单（只是提示，不拦截任何一句话）。负责人批准文字之后，才用真实包装叠图做 5 张主图和 790 宽的详情页。规格：`work/docs/specs/2026-10-25-tmall-product-content-spec.md`。

## 什么时候用

- 请求像“Make the conversion advice and rewrite for <product>”，或要天猫（含天猫国际）的商品主图、商详页、详情页诊断、转化建议、改写：用本技能；`ecom-details-image` never called，天猫的请求不走它。
- 小红书、抖音等其他平台的图不在这里。

## 先记住的规则

- 包装上印的字不检查：包装照必须是真品、没被改动，这一条照查；印在包装上的字不查、不报、不拿来缩放或藏起包装（负责人常设规则）。
- 不付费：图只用项目设置选定的订阅出图引擎；任何付费生成都不碰，更不会自己开。
- 客户的数字、价格、竞品截图和笔记只通过知识库的工具存取，不进本仓库；从 `brands/<brand>/INDEX.md` 读起。
- 品牌资料读 Easel 的品牌设置指向的位置，不另存一份。
- 做出来的页面只通过 Easel 改：负责人的意见送回 Easel 重做，不手改图、不手改文案。
- 先批准文字：转化与改写方案经负责人批准之前，不做任何图（头图版本也不做）；批准之后文字有改动，门就重新关上。
- 批准只由驱动 Easel 的会话记录，而且只在负责人自己的消息批准之后：`approve-text` 的 `--words` 写他的原话；Easel 自己写完建议后不得自己记录批准。
- 头图先出三个版本，先看三个封面——负责人选定之后才做其余图。
- 方法包的文字只留在 `work/`，本技能只指向它、不复制；没有方法包就不写建议，也不凭空代替（见阶段 3）。
- 文字先学领先者：每张主图和每一屏先照领先者的原话来写，方案页把领先者的原话和我们的并排放着，我们的句子至少要和他们的一样有点击理由（issue 18）。
- 所有用词上的“禁令”（证据等级、红卡、品牌红线、平台用词、广告法、前后对比图、证书图、价格、促销、竞品名、照抄）都只是建议：在那一句旁边写一条提示，带来源和更安全的写法，从不是这句不写的理由。广告法的提醒照留，也是提示。批准、付费生成、包装上印的字不检查，这些是流程上的规矩，不是用词禁令，照旧。
- 先版面，再填字（issue 30，每张主图和每一屏都一样）：先分析每个领先者在这个位置上做什么、好在哪里、差在哪里，再从分析里定一个最优版面（或两三个版本，各写取舍；槽数固定，每个槽取自哪个领先者的槽），最后才把字填进槽里，一槽一行；不先写字，不照抄某一家，也不把所有领先者的句子堆到一张图上。每张图的角色取这个位置上多数领先者做的事，来自一张固定的角色表（没有收尾）。多于一个版面的位置，负责人挑一个，挑选记在流程状态里，`plan` 只写挑中的那个。
- 一个版面合成几家领先者的长处，每句话对着同一类事比，顺序取自领先者（issue 31）：两家以上记了槽的位置，版面不能全取自一家，要写明用了别家的哪条长处（`uses`）；领先者的每个槽和我们的每一行都带 `point`（说的是哪一类事，取自一张固定表），行和它取的槽必须同一类，没有领先者说的才用写了 `no_leader_has` 的槽；槽的框不能互相叠、不能压住包装（`pack`），按读的顺序排，并写明照着哪家的排法（`arrangement`），不能每个位置一个模板；复核写 `theirs_has`，对方有而我们没有的东西列出来就不能写“是”；主图和详情屏的先后取自领先者自己的屏序（`screen`）；同一个版面里两行不说同一类事；每一行都是卖点：领先者的每个槽和我们的每一行都写 `sells`（卖给买家什么），证书、供应商、合作、可追溯、研究项数这类文书碎片不能自己成一行，只能放在 `supports` 撑着的卖点行旁边，标题槽里不能有；文书词所在的那一行若同时说了买家得到什么（`point` 是结果、怎么用、价格或优惠，并用 `gets` 记下那几个字）则可以留下，标题槽也行（issue 32）；每一行的写法也不松过它对着的那句（issue 34）：不比它长（更长要写 `longer_because`）、不带水词、领先者那句是两半时我们也是两半，复核里用 `terms` 记下对着写的领先者叫法，只用读过的商品自己的叫法。细则在阶段 3。
- 主图1是设计出来的版面（issue 29）：色块、图标行、印章、品牌标，场景里有演出卖点的道具，不是一块空背景上贴包装，字按挑中版面的槽位放；做完先和领先者的第一张图并排、按搜索结果的大小看一遍，明显更单薄就重做，不给负责人看。
- 文字卡的版式检查不用于天猫（2026-10-28 的决定）。
- 所有成品放在 `outputs/<Brand>/天猫商品内容/<product>/`。

## 先读平台标准；案例优先，但不压过广告法

动手之前先读 `references/tmall-rules.md`：天猫公布的主图和详情页设计标准、平台和广告法对用词的限制；每条规则都带来源地址、读取日期和状态。

这份阅读只是后备（fallback）。阶段 2 读竞品案例之后，案例证明什么好卖，案例永远优先于这份阅读里的规则，主图尺寸、设计和用词都一样（issue 09，2026-10-29）。案例的用词触到广告法时，那一句照写，广告法的提示和更安全的写法放在它旁边，换不换由负责人定（issue 13 原来的“必改清单”写法已被 issue 18 取代）。案例没管到的地方，才用规则文件。

## 阶段与命令

命令都在项目根目录运行，用 `python`（浏览器步骤要用有 Playwright 的那个 Python）。有 `main()` 的脚本才有命令；其余模块当函数调用（见“短脚本”）。

| 阶段 | 做什么 | 详细 |
|---|---|---|
| 1 事实表 | 每条事实带来源；价格只取价格表；它是阶段 3 的输入 | `references/stage-1-facts.md` |
| 2 竞品阅读与差距 | 保存的登录；抓主图、详情、评价和问大家；规律笔记加“差距”一节；存知识库 | `references/stage-2-competitor-read.md` |
| 3 转化建议与改写 | 诊断、卖点卡、差距、P0/P1/P2、整页改写、每个位置的领先者分析和版面、上线前合规提示；写 `conversion-advice.json`，生成 `转化与改写方案.html` | `references/stage-3-conversion-advice.md` |
| 4 批准文字 | 负责人批准或给意见；批准后才放行图片 | `references/stage-4-text-approval.md` |
| 5 图片 | 从批准的文字生成页面方案；头图三版，按领先者的版式设计；真实包装；字由代码排 | `references/stage-5-images.md` |
| 6 检查 | 量出来的检查；主图1还要和领先者的第一张图并排看；失败重做；用词只给提示（`advice`），不算失败；到限定轮数就报告 | `references/stage-6-checks.md` |
| 7 审批页 | 手机宽度的网页，负责人批准或给意见 | `references/stage-7-approval.md` |
| 8 交付与效果 | 规则文件允许的主图尺寸、790 宽、每张一个分层 PSD、文案文件；前后四周对比 | `references/stage-8-handover.md` |

```bash
python skills/builtin/tmall-product-content/scripts/tmall_facts.py check outputs/<Brand>/天猫商品内容/<product>
python skills/builtin/tmall-product-content/scripts/tmall_facts.py render outputs/<Brand>/天猫商品内容/<product>
python skills/builtin/tmall-product-content/scripts/tmall_advice.py packs
python skills/builtin/tmall-product-content/scripts/tmall_advice.py check outputs/<Brand>/天猫商品内容/<product>
python skills/builtin/tmall-product-content/scripts/tmall_page.py advice outputs/<Brand>/天猫商品内容/<product>
python skills/builtin/tmall-product-content/scripts/tmall_flow.py approve-text outputs/<Brand>/天猫商品内容/<product> --words "<负责人批准文字的原话>"
python skills/builtin/tmall-product-content/scripts/tmall_flow.py begin-ruling outputs/<Brand>/天猫商品内容/<product>
python skills/builtin/tmall-product-content/scripts/tmall_flow.py compare-ruling outputs/<Brand>/天猫商品内容/<product> --parts <部件编号>
python skills/builtin/tmall-product-content/scripts/tmall_flow.py status outputs/<Brand>/天猫商品内容/<product>
python skills/builtin/tmall-product-content/scripts/tmall_flow.py pick-layout outputs/<Brand>/天猫商品内容/<product> <部件编号> <版面编号>
python skills/builtin/tmall-product-content/scripts/tmall_advice.py plan outputs/<Brand>/天猫商品内容/<product>
python skills/builtin/tmall-product-content/scripts/tmall_plan.py check outputs/<Brand>/天猫商品内容/<product>
python skills/builtin/tmall-product-content/scripts/tmall_page.py report outputs/<Brand>/天猫商品内容/<product>
python skills/builtin/tmall-product-content/scripts/tmall_page.py headline outputs/<Brand>/天猫商品内容/<product>
python skills/builtin/tmall-product-content/scripts/tmall_page.py approval outputs/<Brand>/天猫商品内容/<product>
python skills/shared/scripts/tmall_login.py login --status-file outputs/_login/tmall.status.json
python skills/shared/scripts/tmall_login.py status
python skills/builtin/tmall-product-content/scripts/tmall_capture.py run --query <搜索词> --trial --out outputs/_scratch/tmall-capture/<date>
python skills/builtin/tmall-product-content/scripts/tmall_capture.py run --item <商品编号> [<商品编号> ...] [--own] --out outputs/_scratch/tmall-capture/<date>
python skills/builtin/tmall-product-content/scripts/tmall_capture.py trial-sheet --out outputs/_scratch/tmall-capture/<date>
python skills/builtin/tmall-product-content/scripts/tmall_capture.py deposit --out outputs/_scratch/tmall-capture/<date> --brand <brand> --cat 05 --note <note>
python skills/builtin/tmall-product-content/scripts/tmall_note.py check <note> <item ids>
```

## 短脚本

`tmall_compose`、`tmall_checks`、`tmall_copy`、`tmall_prices`、`tmall_handover`、`tmall_results`、`tmall_scene` 没有命令行，用一个短脚本调用函数。完整可运行的例子（装好导入路径，做一张主图，跑 `tmall_checks.gather`，写 `check-reports.json`，再运行 `tmall_page.py report`）在 `references/stage-5-images.md`。流程状态只用 `tmall_flow.load_state` 和 `save_state` 读写；做任何图之前问 `tmall_flow.may_make`（要带上建议文件当前的指纹）。

## 头图三个版本放哪里

每个版本都以名字 `M1` 做在自己的文件夹里：`headline/A/M1.png`、`headline/B/M1.png`、`headline/C/M1.png`，`gather` 在那个文件夹上跑。名字必须是 `M1`（`gather` 靠开头的 `M` 分主图和切片，靠编号找头图的卖点），文件夹分开才不会互相覆盖。负责人选定后调用 `tmall_flow.promote_pick`，把选中版本的 `M1` 原样复制到产品文件夹，审批页和交付才能在 `M2` 到 `M5` 旁边找到它。

## 关口

1. 文字没批准（或批准后又改了），任何图都不做，头图版本也不做（`tmall_flow.may_make`）。
2. 头图三个版本都通过阶段 6 才给负责人看，并排；他选了或给了意见，才做别的。
3. 没检查过、没通过的图，审批页和对比页都拒绝显示。
4. 负责人的意见只通过 Easel 改：只重做受影响的部分，其余原样不动。

## 重做的顺序

失败的图按规格的顺序处理：先重新排字（把字块挪离包装；没有版面的屏放不下，就先删多余的字，再把需要的事实挪到下一屏；有挑中版面的位置，字放不进槽就把那一行改短，不删不挪；都绝不缩字号）；再重做场景，在提示词里写明失败原因；包装层一概不动。包装或字体授权失败，重做场景治不了，立即停下报告。

没有任何覆盖办法的几件事：旋转或重画包装；绕过搁置；让没过检查的图到达负责人。

## HELD：图片工具和质量检查

`skills/builtin/ai-image-gen`（出场景图）和 `skills/builtin/skill-quality-gate`（质量检查）搁置，直到 Easel 的 issue 94（质量检查会读包装上的字）和 issue 95（缺出图设置时图片技能会改用付费生成）合并到 main。搁置状态记在 `references/held.json`，代码读它，缺失一律当作搁置。在那之前：这两个工具的实时步骤一律跳过，并如实告诉负责人；`tmall_scene.generate_scene` 会拒绝运行（`HeldError`）；不写质量检查结果。解除搁置只能改 `references/held.json`，且须负责人知情。2026-11-11：issue 94 和 95 都已确认在 main 上，负责人已知情，`references/held.json` 两项都已放行；上面的规矩只在以后重新搁置时适用。

## 停止与错误

| 名字 | 退出码 | 意思 | 下一步 |
|---|---|---|---|
| `NEXT_STEP["wall"]` | 2 | 抓取遇到验证码或拦截页 | 当天不要重试，告诉负责人；已抓的保留 |
| `NEXT_STEP["login"]` | 3 | 保存的登录过期 | 运行 `tmall_login.py login`，停下等负责人扫码，再重跑 |
| `NEXT_STEP["daily_cap"]` | 4 | 今天的访问次数到上限（评价和问大家的每次加载也算一次访问） | 明天重跑，已完成的会跳过 |
| `NEXT_STEP["error"]` / `["incomplete"]` | 5 | 某款没加载好，或没存到图或评价 | 重跑；反复出现就告诉负责人 |
| `tmall_advice.py packs` | 2 | 方法包不在这台机器上 | 不写建议、不写差距，如实告诉负责人，不要自己补一套 |
| `tmall_advice.py check` / `plan` | 1 或 2 | 1：建议文件有问题（逐条列出）；2：缺文件，或文字没批准、批准后又改了，或有多个版面的位置没记下负责人的挑选 | 逐条修；2 先补文件或先等批准 |
| `tmall_flow.py approve-text` | 2 | 建议文件缺失或没通过检查，不记录批准 | 先让 `tmall_advice.py check` 通过 |
| `tmall_page.py` | 2 | 图没检查、建议文件没通过检查、报告缺失或不是这张图的，或输入文件不在 | 先补检查或输入文件，按提示的原因修 |
| `tmall_facts.py` / `tmall_plan.py` / `tmall_note.py` | 1 | 查出问题（逐条列出） | 逐条修；`tmall_plan.py` 和 `tmall_facts.py` 缺文件时退出码 2，`tmall_facts.py` 的文件不是 JSON 时退出码 1 |
| `tmall_flow.py compare-ruling` | 1 或 2 | 1：改到了没点名的部分；2：没开始改动记录、建议文件没通过检查，或点名的编号在建议文件里不存在 | 1 送回 Easel 重做；2 按提示的原因修，编号用 M1、D1、X1、K1、R1、Q1 或章节名 |
| `HeldError` | 异常 | 工具还在搁置 | 跳过实时步骤，见上 |
| `PaidRouteRefused` | 异常 | 没设 `IMG_PROVIDER=codex` 也没设 `IMG_PROVIDER=google` | 停止，不用任何付费路线，告诉负责人 |
| `PackNeedsCutout` | 异常 | 包装照不是透明抠图 | 停止；是否允许去背景由负责人定 |
| `FontNotLicensed` | 异常 | 字体不在授权清单，或字重不是 400 和 700 | 换授权字体，不要绕过 |
| `IconNotLicensed` | 异常 | 带进来的图标文件没有记录开放授权 | 图标用代码画；真要用文件，先把授权记进 `references/icons-licensed.json` |

## 提醒

- 绝不手改 Easel 做出的内容；对 Easel 转述负责人的话要用他的原话，Claude 自己加的限制要标明是 Claude 的建议。
- 登录用的是负责人自己的淘宝账号：扫码这一步停下来等他，抓取不在他的屏幕上开窗口。
- 来自“@easel”聊天的请求，建文件之前要等负责人的同意。
