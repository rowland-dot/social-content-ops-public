# 阶段 5：图片（头图三个版本，负责人先选）

来源：规格 `work/docs/specs/2026-10-25-tmall-product-content-spec.md` 的 “Stages 5 to 8 — Images, checks, approval page, handover” 里的图片部分，以及负责人 2026-10-28 的两次选择。本页不加规格里没有的规则。

## 规格怎么说

- 场景图：用项目设置选定的订阅出图引擎出，图里没有字、没有包装。计划里给包装留出位置。模型可以看包装照片来规划空位和光线，但它画出来的包装不留。
- 包装：用品牌资料里的真实包装照，作为单独一层叠上去，只缩放、只挪位置，绝不重画、改色、变形（负责人）。
- 字和排版：用代码在场景和包装之上排好。输出：主图是规则文件允许的一个尺寸（`tmall_rules.allowed_main_sizes`：平台的两个正方形和案例用的两个 3:4 尺寸；批准的建议文件的 `build.main_size` 定，写进方案的 `main_size`），详情切片 790 宽。
- 头图先做，三个版本，方向不同（角度、取景、先讲什么），各自参照阶段 2 里不同的领先商品。三个版本都过阶段 6 之后并排给负责人看。他选定之后才做其余主图和详情屏，并沿用头图的光线、配色和字体。负责人的评语会先改样式锁，再做别的。

## 头图是设计出来的版面（issue 29）

领先者的第一张图是设计过的图：色块、一排带图标的好处点、印章、品牌标，商品放在一个用道具演出卖点的场景里。头图不是在一块空背景上贴包装、再叠几行字。做法：

- **版面照挑中的版面**（issue 30）：主图1用批准的建议文件里挑中的版面（`plan.json` 里主图1的 `layout`，一份槽表，每个槽有角色、占整张图的比例位置 `box`、字数预算，和它取自哪一家领先者的哪个槽 `takes`）；每段文字写它填的槽（`slot`），`compose(..., layout=…)` 把它放进那个槽的位置，按主图尺寸或 790 宽的切片换算；带 `slot` 的色块、印章画在那个槽的位置里；带图标的好处点排成一行图标行，对勾图标和字都在自己的槽里。头图三个版本保持挑中的版面和批准的字，只在方向上不同（场景、角度、照片先讲什么）；每个版本的 `listing_id` 写它借用场景布置的那一家领先者，三个版本各借不同的一家。
- **每个版面元素是自己的一层**：`tmall_compose.compose` 的参数 `elements`（`elements=[...]`）收色块（`field`，放在包装下面）、图标（`icon`，画在代码里：对勾、圆点）、印章（`seal`，圆形或飘带，里面的字是 `label`）和品牌标（`mark`）。每一层有自己的名字和 ASCII 的 `id`，写进清单（manifest）和分层的 PSD，顺序是场景、色块、落地阴影、包装、图标和印章和品牌标、文字。
- **颜色只取样式锁的调色板**：色块、图标、印章的颜色和线色都从 `style_lock["palette"]` 里选；不在调色板里，阶段 6 的样式锁检查不过（`tmall_checks.element_style_problems`）。
- **印章和图标里的字用授权字体排出来**，不画进场景（`label` 走和别的文字一样的排版，字体授权、字号、对比度、卖点追溯都照查）。图标一律用代码画；带进来的图标文件要有开放授权，记在 `references/icons-licensed.json`（和字体授权清单一样），没有记录就是 `IconNotLicensed`。品牌标用品牌画像里自己的标（`file`），只缩放、只挪位置，不重画、不改色，清单里记下它的来源指纹。
- **包装只缩放、只挪位置**；包装检查、文字压包装检查和调色板检查都把新的层算进去：图标、印章或品牌标压到包装上，分层检查不过（色块在包装下面，不算）。
- **场景的提示词写明道具**：用 `tmall_scene.scene_prompt(场景, 道具列表)` 写：道具是演出卖点的东西（例如要讲“每天一勺”，就画一勺粉落进杯子），不写道具就拒绝；场景里仍然没有字、没有包装，给包装留位置。
- 预留位（没有定价的促销条、没有定活动的活动标）是版面里带 `reserved` 的槽，画成一块不带字的色块，占住位置和大小；价格要等定下来才写。
- 每段文字都在自己的槽里：阶段 6 的 `text_slots` 检查，没有槽的文字、超出槽的文字都不过；行放不进槽就改短那一行，不缩字号，也不用 `tmall_copy.fit_screen` 的三层删挪（有版面的屏传 `slots=`，它只报哪一行太长）。详情切片按同样的办法做：每一屏用它挑中的版面和 790 宽。
- 商品占画面 60% 的下限不变（见阶段 6）。

## 命令和函数

- 页面方案不手写：负责人批准文字（阶段 4）之后运行 `python skills/builtin/tmall-product-content/scripts/tmall_advice.py plan outputs/<Brand>/天猫商品内容/<product>`，它从批准的建议文件写出 `plan.json`（尺寸和样式锁、五张主图和各屏、用到的卖点卡当作 claims、按卡片位置写的卖点对应表；每行文案只带它的字和放置、追溯它的东西（编号、字、突出的词、卡、类型、层级、版面、槽），关于这一行的备注（issue 33：它说的是什么、卖给买家什么、买家得到什么、领先者的字、复核、提示、来源）留在建议文件里，不进方案，每个槽只带位置、字数预算、预留和取自哪个领先者槽；每个位置只带挑中的版面 `layout` 和填它的行；主图1的 `leaders` 也在里面）。有多个版面的位置，负责人的挑选没记下来就不写（见阶段 4）。没有批准、或建议文件批准后又变了，它退出码 2、什么也不写。再运行 `tmall_plan.py check`。
- 做任何图之前（头图版本也是）先问 `tmall_flow.may_make(state, 图的编号, 建议文件的指纹)`，指纹是 `tmall_common.sha256` 对 `conversion-advice.json` 算的。
- 每屏的字数预算和价格追溯：没有版面的屏，`tmall_copy.fit_screen` 按三层（标题、买家做决定需要的、多余的）排一屏，放不下先删多余的，再把需要的挪到下一屏，字号绝不缩到最小可读字号以下；有挑中版面的屏传 `slots=`（槽 id 对字数预算），不删不挪，只报超出预算的行，改短它；`tmall_copy.closing_problem` 查收尾屏不留一半空白；`tmall_prices.per_day_line` 和 `per_serve` 算价格并带依据；`tmall_copy.trace` 把每段字追到卖点或算出的价格：方案里没有的卖点编号照实列成问题，用词上的发现（禁用说法、价格、套装、没有卖点的字）是提示，返回 `(问题, 提示)`。
- 除了 `tmall_flow.py` 的命令以外，本阶段的模块都当函数调用：下面的短脚本是完整可运行的例子，把版本放进 `headline/A`、`headline/B`、`headline/C` 三个文件夹。

- 每个版本都以名字 `M1` 做在自己的文件夹里：`headline/A/M1.png`、`headline/B/M1.png`、`headline/C/M1.png`。名字必须是 `M1`：`gather` 靠开头的 `M` 分主图和详情切片，靠计划里的编号找头图的卖点。叫 `A` 会被当成 790 宽的切片，尺寸不对；叫 `M1A` 找不到任何卖点，那项检查等于什么也没查。三个文件夹各放各的，三个版本才不会互相覆盖文件。
- `headline-versions.json` 里每个版本的 `image` 写成 `headline/<A|B|C>/M1.png`，`report` 是这个版本自己的 `gather` 结果。
- 每个版本做完先做并排图：`tmall_checks.leader_images` 找到领先者第一张图的抓取文件，`tmall_checks.side_by_side_sheet` 把版本和它们按搜索结果的大小排在一张图里，存在这个版本的文件夹里；看过之后把 `leaders_side_by_side_looked` 的结果带进 `gather(looked=...)`（阶段 6）。明显比领先者单薄的版本重做，不给负责人看。
- 负责人选定后，调用 `tmall_flow.promote_pick(product_dir, state)`：把选中版本的 `M1` 文件原样复制到产品文件夹里，这样审批页和交付都能在 `M2` 到 `M5` 旁边找到 `M1`。选中版本自己的报告就是审批页要的 `M1` 报告，因为字节没变。
- 头图三个版本的 `direction` 取自批准的建议文件里 M1 的三个方向（方案 `plan.json` 的 `main_images[0]["directions"]`），三个都要用上，每个版本一个：登记版本时传 `tmall_flow.register_versions(state, versions, directions=...)`，对不上就被拒绝。
- 流程状态只用 `tmall_flow.load_state` 和 `save_state` 读写，不自己写 JSON。
- `gather(...)` 的 `claims=plan["claims"]` 让认领追溯读方案里的卡片，事实和禁用说法仍取自事实表。
- `compose(...)` 和 `gather(...)` 都要带样式锁版本：`style_lock_version` 传给 `compose`，同一个数当作 `version` 放进给 `gather` 的样式锁。负责人的评语会让版本号加一，之前做的图因此检查不过（行为 9）。
- 场景图：`tmall_scene.generate_scene` 在 `references/held.json` 说放行之前会拒绝（HELD）。放行前不要生成场景；只用已有的图或负责人给的图。

## 完整例子

在项目根目录运行：`python <这个脚本> outputs/<Brand>/天猫商品内容/<product>`。例子做的是设计出来的头图：按挑中的版面的槽排——顶部色带里的标题、左边色块上的一排好处点（对勾图标加字）、一枚印章、品牌标、底部预留的促销位，包装站在右边；每段字、每个印章和色块都在它的槽里。

```python
import sys, json
from decimal import Decimal
from pathlib import Path
SKILL = Path("skills/builtin/tmall-product-content")
sys.path.insert(0, str(SKILL / "scripts"))
import tmall_checks, tmall_compose, tmall_flow, tmall_note, tmall_plan, tmall_rules
import tmall_common as common

PRODUCT = Path(sys.argv[1])
PACK_DIR = Path("profiles/<brand>/packs")      # 填：事实表“图片清单”里包装照所在的文件夹
NOTE = Path("pattern-note.md")                  # 填：从知识库取出来的竞品规律笔记（不进仓库）
KB_DIRS = [Path("<知识库里这个品牌的文件夹>"), PRODUCT]   # 填：领先者第一张图的抓取文件到这些文件夹里找
CATALOG = {}                                    # 填：知识库目录里 编号或文件名 -> 路径（tmall_advice.load_evidence(...)["paths"]）
LOGO = PACK_DIR.parent / "logo.png"             # 填：品牌画像里品牌自己的标（透明底）；没有这个文件就用品牌名当文字标
BRAND_NAME = "品牌名"                            # 填

state = tmall_flow.load_state(PRODUCT)
sheet = common.read_json(PRODUCT / "fact-sheet.json"); plan = common.read_json(PRODUCT / "plan.json")
rules = tmall_rules.load()
advice = PRODUCT / "conversion-advice.json"     # stage 4 gate: no image, the headline included, before the text is approved and still as approved
if not advice.is_file() or not tmall_flow.may_make(state, "M1", common.sha256(advice)):
    sys.exit("the text is not approved, or the advice file changed after its approval: no image is made (stage 4)")
M1 = plan["main_images"][0]                     # 头图：批准的建议文件里的三个方向、领先者、挑中的版面都在这里
DIRS = M1["directions"]                         # the three directions the approved advice names for main image 1, one per version
LAYOUT = M1["layout"]                           # 挑中的版面：一份槽表，每个槽有角色、占整张图的比例位置 box、字数预算，和它取自哪一家领先者的槽
FOLLOWS = {s["id"]: s["takes"]["item_id"] for s in LAYOUT["slots"] if s.get("takes")}   # 每个槽取自哪一家领先者（建议文件里写明的）
LEADERS = [e["item_id"] for e in M1.get("leaders", []) if e.get("item_id")]                # 三个版本各借不同的一家的场景布置
W, H = plan["main_size"]                        # 阶段 3 定的主图尺寸，必须是 tmall_rules.allowed_main_sizes 里的一个（平台的两个正方形或案例用的两个 3:4 尺寸）；槽的位置按它的比例换算
lock = {**plan["style_lock"], "version": state["style_lock_version"]}
LIGHT, DARK, FONT = lock["palette"][0], lock["palette"][-1], lock["font"]         # 色块、图标、印章的颜色只取样式锁的调色板
LINES = {ln["slot"]: ln for ln in M1["copy"] if ln.get("text")}                   # 已批准的字：每一行填一个槽；预留位的槽没有行
LOGO = LOGO if LOGO.is_file() else None

def text(id, ln, slot, px, color, inset=0):
    return {"id": id, "text": ln["text"], "tier": ln.get("tier", "needed"), "slot": slot["id"], "px": px, "color": color, "font": FONT, "weight": 700,
            "claims": [ln["card"]] if ln.get("card") else [], "inset": inset}   # x、y、w 由槽定；字号按槽高取，放不进就改短这一行，不缩字号

px_of = lambda s: [round(s["box"][0] * W), round(s["box"][1] * H), round(s["box"][2] * W), round(s["box"][3] * H)]
TEXTS, ELEMENTS = [], []
heads = [s for s in LAYOUT["slots"] if s["role"] in ("headline", "highlight")]
points = [s for s in LAYOUT["slots"] if s["role"] == "benefit"]
if heads:                                       # 色块：标题所在的色带，放在包装下面
    ELEMENTS.append({"id": "top_band", "kind": "field", "box": [0, 0, W, max(px_of(s)[1] + px_of(s)[3] for s in heads) + H // 60], "color": DARK})
if points:                                      # 色块：好处点的底
    ys = [px_of(s) for s in points]
    ELEMENTS.append({"id": "side_panel", "kind": "field", "shape": "round", "box": [min(b[0] for b in ys) - W // 40, min(b[1] for b in ys) - H // 80,
                                                                                    max(b[0] + b[2] for b in ys) - min(b[0] for b in ys) + W // 20,
                                                                                    max(b[1] + b[3] for b in ys) - min(b[1] for b in ys) + H // 40], "color": LIGHT})
for n, s in enumerate(LAYOUT["slots"]):
    ln, (x, y, w, h) = LINES.get(s["id"]), px_of(s)
    if s["role"] == "promo":                    # 促销位：价格要等定下来才写；没有行的（预留位）画成不带字的色块，占住位置和大小
        ELEMENTS.append({"id": f"promo{n}", "kind": "field", "slot": s["id"], "color": DARK, "box": [0, 0, 1, 1]})
        if ln: TEXTS.append(text(f"line{n}", ln, s, max(24, h // 2), LIGHT))
    elif s["role"] == "badge" and ln:           # 印章：圆形，里面的字是 label，画在槽的位置里
        ELEMENTS.append({"id": f"seal{n}", "kind": "seal", "shape": "circle", "slot": s["id"], "color": DARK, "line": LIGHT, "box": [0, 0, 1, 1],
                         "label": {"text": ln["text"], "px": max(24, w // 4), "color": LIGHT, "font": FONT, "claims": [ln["card"]] if ln.get("card") else []}})
    elif s["role"] == "benefit" and ln:         # 带图标的好处点：对勾图标在槽的左边，字在图标右边，都在槽里
        ELEMENTS.append({"id": f"tick{n}", "kind": "icon", "shape": "tick", "box": [x, y, h, h], "color": DARK, "line": LIGHT})
        TEXTS.append(text(f"line{n}", ln, s, max(24, h * 2 // 3), DARK, inset=h + W // 80))
    elif ln and s["role"] != "product_name":       # 产品名槽由下面的品牌标占用，字不再排两遍
        TEXTS.append(text(f"line{n}", ln, s, max(24, h * 2 // 3), LIGHT if s["role"] in ("headline", "highlight") else DARK))
NAME = next((s for s in LAYOUT["slots"] if s["role"] == "product_name"), None)     # 品牌标进产品名槽；版面没有这个槽，就不画文字标，只用品牌自己的标文件
if NAME or LOGO:
    ELEMENTS.append({"id": "brand", "kind": "mark", "box": [W * 3 // 4, H // 30, W // 5, H // 12], **({"slot": NAME["id"]} if NAME else {}),      # 品牌标：品牌自己的标，只缩放、只挪位置
                     **({"file": LOGO} if LOGO else {"color": LIGHT, "label": {"text": (LINES.get(NAME["id"]) or {}).get("text", BRAND_NAME), "px": W // 25, "color": DARK, "font": FONT,
                                                                                "claims": [LINES[NAME["id"]]["card"]] if LINES.get(NAME["id"], {}).get("card") else []}})})
photo = next(i["file"] for i in sheet["inventory"] if i["use"] != "reference only")
prices = {Decimal(f["text"]): f["source"] for f in sheet["facts"] if f["kind"] == "price" and f["status"] == "settled"}
versions = {}
for key in "ABC":
    out = PRODUCT / "headline" / key
    # 场景：先用 tmall_scene.scene_prompt("<场景>", ["<演出卖点的道具>", ...]) 写提示词，再生成（阶段 5 开头的规则）；这里直接用已有的 scenes/M1-<版本>.png
    m = tmall_compose.compose(out, "M1", scene=PRODUCT / "scenes" / f"M1-{key}.png", size=(W, H), texts=TEXTS, elements=ELEMENTS, layout=LAYOUT,
                              pack={"file": PACK_DIR / photo, "height": H * 3 // 5, "cx": W * 5 // 8, "bottom": H * 9 // 10},
                              style_lock_version=state["style_lock_version"])
    found, missing = tmall_checks.leader_images(M1.get("leaders", []), KB_DIRS, CATALOG)
    if not found:
        sys.exit(f"没有找到领先者的第一张图（缺 {missing}）：补上抓取文件再做并排图")
    side = tmall_checks.side_by_side_sheet(out / "M1.png", found, out / "leaders-side-by-side.png", thumb_px=tmall_rules.value(rules, "thumbnail.px"))
    print(f"版本 {key}：并排图 {side['path']}，缺图的商品 {missing}，每个槽取自 {FOLLOWS}")
    # 看过并排图之后，由看的人给结果，再带着它重新 gather（没有证据文件就算没做完；明显更单薄就写 fail，会触发重做）：
    # looked = {"leaders_side_by_side_looked": {"check": "leaders_side_by_side_looked", "verdict": "pass", "method": "looked", "evidence": "leaders-side-by-side.png", "note": "…"}}
    report = tmall_checks.gather(out, manifest=m, rules=rules, sheet=sheet, selling_points=plan["selling_point_map"], claims=plan["claims"],
                                 plan_problems=tmall_plan.validate(plan, sheet, rules), plan_notes=tmall_plan.notes(plan, sheet, rules), allowed_prices=prices, bundle_rows=[],
                                 competitor_strings=tmall_note.competitor_strings(NOTE.read_text(encoding="utf-8")), style_lock=lock)    # looked=looked
    versions[key] = {"image": f"headline/{key}/M1.png", "headline": next(iter(LINES.values()))["text"], "direction": DIRS["ABC".index(key)],
                     "listing_id": LEADERS[("ABC".index(key)) % len(LEADERS)] if LEADERS else f"listing-{key}", "report": report, "checks_passed": report["passed"]}
(PRODUCT / "check-reports.json").write_text(json.dumps(
    {"reports": {f"M1-{k}": v["report"] for k, v in versions.items()}, "not_confirmed": tmall_rules.not_confirmed(rules)},
    ensure_ascii=False, indent=1), encoding="utf-8")
if all(v["checks_passed"] for v in versions.values()):
    tmall_flow.register_versions(state, versions, directions=DIRS)
    (PRODUCT / "headline-versions.json").write_text(json.dumps(versions, ensure_ascii=False, indent=1), encoding="utf-8")
tmall_flow.save_state(PRODUCT, state)
# 检查没过或还缺结果（要用眼看的四项、被搁置的质量检查）：运行 tmall_page.py report 生成 check-report.html，用文字告诉负责人哪项没过、哪项没跑
# python skills/builtin/tmall-product-content/scripts/tmall_page.py report <product_dir>
# 负责人选定之后：tmall_flow.pick(state, "B"); tmall_flow.promote_pick(PRODUCT, state); tmall_flow.save_state(PRODUCT, state)
```

## 做完之后

1. `python skills/builtin/tmall-product-content/scripts/tmall_page.py report outputs/<Brand>/天猫商品内容/<product>` 写出 `check-report.html`，打开给负责人看每张图哪项没过、哪项没跑。
2. 三个版本都通过后：`tmall_page.py headline` 写出并排对比页；没通过的版本这个页面不显示。
3. 其余主图和详情屏要等负责人选完才做（`tmall_flow.may_make`）。
