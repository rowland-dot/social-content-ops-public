#!/usr/bin/env python3
"""codex_image.py — 经 Codex（ChatGPT 订阅）内置 image_gen 工具出图，不走任何按次计费的 API。

用法：在 .env 里写 IMG_PROVIDER=codex（不是 key，不计费），ai_image.py / ecom-details-image 的
generate_image.py / 公众号 baoyu_image_gen_core.ts 就会改走这里。标准库；只有调用方要精确像素尺寸
（fit_to_size）时才用 Pillow，用到才 import。

做法：`codex exec --json` 让 Codex 用它自带的 image_gen 工具画一张图；Codex 把图存到
$CODEX_HOME/generated_images/<thread_id>/ 下，thread_id 取自 --json 输出的第一个事件，
所以只会取到本次运行的图，不会误取共享目录里别的会话的图。

硬规矩：
  - 内置工具不可用就明确报错，绝不回退到 Codex 图像技能里需要 OPENAI_API_KEY 的付费 CLI 模式
    （提示词里明令禁止，并且子进程环境里清掉 OPENAI_API_KEY 等变量）。
  - 每张图在订阅里要几十秒到几分钟、几万 token 额度，所以一次最多 MAX_PER_RUN 张。
  - Codex 只产出 PNG，尺寸只能给比例提示、不保证像素精确（要 1080x1920 实测回来 941x1672）。
    调用方要精确像素就用 fit_to_size 缩放、裁边。
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MAX_PER_RUN = 4
# 改图最多带的商品图和风格参考：1 张商品图 + 至多 1 张主风格参考 + 1 张辅助风格参考
# （小红书参考视觉手册的上限，不因身份参考而变）。
MAX_STYLED_IMAGES = 3
# 身份参考（品牌自己的模特图，负责人 2026-10-28 的规则）是额外的一个名额，总数只多这一张。
MAX_IDENTITY_IMAGES = 1
MAX_IMAGES_WITH_IDENTITY = MAX_STYLED_IMAGES + MAX_IDENTITY_IMAGES
# 底图（已批准的卡，负责人 2026-10-28 的第 5 步规则）是再多的一个名额，总数只多这一张。
MAX_BASE_IMAGES = 1
MAX_IMAGES = MAX_IMAGES_WITH_IDENTITY + MAX_BASE_IMAGES
# 状态参考（issue 109：这个品牌自己商品的粉末、打开的包装、冲好的饮品的真实图）是单独的名额，不占上面的数。
MAX_STATE_IMAGES = 2
MAX_HAND_IMAGES = 2  # issue 201: the team's hand reference photos, at most 2 per call
# issue 307: Google 的出图工具一次最多收 3 张图（它自己的报错："image_paths accepts at most 3 images"），
# 多了就把风格参考图并排拼成一张；拼完还多就在启动它之前停下。
MAX_GOOGLE_IMAGES = 3
JOIN_GAP = 12  # 拼图时每两块之间的纯白空隙（像素）
KIND_NAMES = {"product": "商品图", "base": "底图", "start": "起点图", "state": "状态参考图",
              "hand": "手参考图", "identity": "身份参考图"}
TIMEOUT_SECONDS = 900
# fit_to_size 为凑精确尺寸最多裁掉任一边的这个比例；再多说明 Codex 给的比例不对，不是差一点。
MAX_CROP = 0.01
TOOL_MISSING = "CODEX_IMAGE_TOOL_MISSING"
GOOGLE_TOOL_MISSING = "GOOGLE_IMAGE_TOOL_MISSING"
# 子进程里不留这些变量：有了它们 Codex 才可能走按次计费的付费模式。
SCRUBBED_ENV = ("OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_API_BASE", "CODEX_API_KEY",
                "IMG_API_KEY", "IMG_BASE_URL")


class CodexImageError(RuntimeError):
    """Codex 路线失败。调用方把它当作终止错误，不得改走别的路线。"""


class PillowMissingError(CodexImageError):
    """要精确尺寸却没装 Pillow。调用方用自己的退出码报告安装提示。"""


# issue 309: every fact about an engine that a person or Easel reads lives in this one table; nothing else
# writes an engine's name, plan or limits. name = for people; via = the plan, as the progress line says it;
# route = the engine's route in a count error; tool = the engine in an edit-limit or size error;
# cost = what one picture costs the plan; seconds = time per picture; detail = the line `check` prints;
# per_drawing = how many pictures one drawing may carry.
ENGINES = {
    "codex": {
        "name": "Codex（ChatGPT 订阅）", "via": "Codex 订阅", "route": "Codex 订阅路线", "tool": "Codex",
        "cost": "每张要几分钟、几万 token 额度", "seconds": "1~3 分钟",
        "detail": "ChatGPT 订阅；不需要 IMG_API_KEY，不按次计费",
        "per_drawing": f"每次出图商品图加风格参考共最多 {MAX_STYLED_IMAGES} 张（带帖子自己的图时不限），"
                       f"另可加身份参考、底图（或起点图）各 {MAX_IDENTITY_IMAGES} 张，"
                       f"状态参考、手参考各最多 {MAX_STATE_IMAGES} 张",
    },
    "google": {
        "name": "Nano Banana 3（Google AI Pro 订阅）", "via": "Google AI Pro 订阅（Nano Banana 3）",
        "route": "Google AI Pro 订阅路线（Nano Banana 3）", "tool": "Nano Banana 3",
        "cost": "每张约 40 秒", "seconds": "40 秒",
        "detail": "Google AI Pro 订阅，Nano Banana 3；不需要 key，不按次计费",
        "per_drawing": f"每次出图最多带 {MAX_GOOGLE_IMAGES} 张图（多于这个数时风格参考图并排拼成一张；"
                       f"拼完还多就不出图）",
    },
    # issue 317: Google Flow on the owner's Ultra plan, driven through his own signed-in Chrome window.
    "flow": {
        "name": "Nano Banana 3（Google Flow，Ultra 订阅）", "via": "Google Flow（Ultra 订阅，Nano Banana 3）",
        "route": "Google Flow 订阅路线（Nano Banana 3）", "tool": "Nano Banana 3",
        "cost": "每张约 2 分钟（浏览器按真人节奏操作）", "seconds": "2 分钟",
        "detail": "Google Flow（Ultra 订阅），Nano Banana 3；不需要 key，不按次计费，图片 0 积分",
        "per_drawing": "每次出图带的图和顺序与 Codex 路线相同；Flow 当天的 Nano Banana 3 额度用完时，"
                       "只有那一张改由 Google AI Pro 订阅画，两边都用完就停",
    },
}
PROVIDERS = tuple(ENGINES)  # the subscription engines (issues 306, 317); IMG_PROVIDER picks one


def normalise(setting: str | None) -> str | None:
    """IMG_PROVIDER 的值：codex、google 或 flow；没设或别的值是 None。"""
    value = (setting or "").strip().lower()
    return value if value in PROVIDERS else None


def provider() -> str | None:
    return normalise(os.environ.get("IMG_PROVIDER"))


def engine(setting: str | None = ...) -> dict[str, str]:
    """设置选定的引擎的那一行事实；没设时按 codex（出图命令在没设时本来就先停下，这只是给调用方一个默认）。
    setting 不给就读环境变量，给了（包括 None）就用给的值。"""
    return ENGINES[(provider() if setting is ... else normalise(setting)) or "codex"]


def per_run_limit() -> str:
    return f"一次最多出 {MAX_PER_RUN} 张"


def instruction_sentence(setting: str | None) -> str:
    """每轮告诉 Easel 的那一句（easel/harnesses/workspace.py 用）：读的是这一轮的设置，不读环境变量。"""
    if normalise(setting) is None:
        return ("出图引擎：项目设置里没有 IMG_PROVIDER，所以这次不出图；请用户在项目设置里加上 "
                "IMG_PROVIDER=codex、IMG_PROVIDER=google 或 IMG_PROVIDER=flow，不要去找别的出图服务。")
    return (f"出图引擎：{engine(setting)['name']}；{per_run_limit()}；{engine(setting)['per_drawing']}。"
            "只用这一个引擎出图，同一套图不混用两个引擎；要确认运行 ai_image.py check。")


def enabled() -> bool:
    """项目设置选了一个订阅出图路线（codex、google 或 flow）。各路线共用同一套出图前的检查。"""
    return provider() is not None


# 没有出图设置时所有出图命令只说这一句就停下：不发请求、不存文件，也不指向任何别的出图服务。
CODEX_ONLY_MESSAGE = (
    "本项目的图片只通过订阅生成（Codex，Google AI Pro 或 Google Flow 的 Nano Banana 3），"
    "项目设置里没有 IMG_PROVIDER=codex、IMG_PROVIDER=google，也没有 IMG_PROVIDER=flow，所以这次没有出图。"
    "请在项目设置（.env）里加上其中一个后再试。"
    " Image generation here runs only through a subscription; "
    "the project settings need IMG_PROVIDER=codex, IMG_PROVIDER=google or IMG_PROVIDER=flow."
)


def progress_line(n: int) -> str:
    """出图开始前打到 stderr 的那一行；codex 路线的字一个都没变。"""
    facts = engine()
    return f"[{provider() or 'codex'}] 经 {facts['via']}出图，共 {n} 张（每张约 {facts['seconds']}）..."


def find_codex() -> str:
    path = shutil.which("codex")
    if not path:
        raise CodexImageError(
            "找不到 codex 命令。IMG_PROVIDER=codex 需要本机装好 Codex CLI 并已用 ChatGPT 账号登录"
            "（不会改用付费 API）。")
    return path


def codex_home() -> Path:
    return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")


def _drawing_note() -> str:
    """Google 路线的计数报错多带一句每次出图的张数上限；codex 路线的字一个都没变。"""
    return f"{engine()['per_drawing']}。" if provider() == "google" else ""


def require_count(n: int) -> None:
    if n < 1 or n > MAX_PER_RUN:
        raise CodexImageError(
            f"{engine()['route']}一次最多生成 {MAX_PER_RUN} 张（{engine()['cost']}），"
            f"收到 {n}。请分批。" + _drawing_note())


def single_identity(paths: list[str] | None) -> str | None:
    """命令行给的 --identity-image 至多一张；多了在启动 Codex 之前就拒绝，不悄悄取第一张。"""
    if not paths:
        return None
    if len(paths) > MAX_IDENTITY_IMAGES:
        raise CodexImageError(
            f"身份参考图最多 {MAX_IDENTITY_IMAGES} 张，收到 {len(paths)} 张。"
            f" {engine()['tool']} edit takes at most {MAX_IDENTITY_IMAGES} identity image.")
    return paths[0]


def single_base(paths: list[str] | None) -> str | None:
    """命令行给的 --base-image 至多一张；多了在启动 Codex 之前就拒绝，不悄悄取第一张。"""
    if not paths:
        return None
    if len(paths) > MAX_BASE_IMAGES:
        raise CodexImageError(
            f"底图最多 {MAX_BASE_IMAGES} 张，收到 {len(paths)} 张。"
            f" {engine()['tool']} edit takes at most {MAX_BASE_IMAGES} base image.")
    return paths[0]


def single_start(paths: list[str] | None) -> str | None:
    """命令行给的 --start-image（issue 301：这张卡的起点图）至多一张；多了在启动 Codex 之前就拒绝。"""
    if not paths:
        return None
    if len(paths) > MAX_BASE_IMAGES:
        raise CodexImageError(
            f"起点图最多 {MAX_BASE_IMAGES} 张，收到 {len(paths)} 张。"
            f" {engine()['tool']} edit takes at most {MAX_BASE_IMAGES} starting image.")
    return paths[0]


def pixel_size(size: str | None) -> tuple[int, int] | None:
    """'1080x1920' → (1080, 1920)；比例（'9:16'）/ 'auto' / 空 / 看不懂 → None。"""
    value = (size or "").strip().lower()
    if ":" in value or "x" not in value:
        return None
    try:
        width, height = (int(part) for part in value.split("x", 1))
    except ValueError:
        return None
    return (width, height) if width > 0 and height > 0 else None


def ratio_from_size(size: str | None) -> str | None:
    """'3:4' 原样返回；'1024x1536' 约分成 '2:3'；'auto' / 空 / 看不懂 → None。"""
    value = (size or "").strip().lower()
    if not value or value == "auto":
        return None
    if ":" in value:
        return value
    pixels = pixel_size(value)
    if pixels is None:
        return None
    g = math.gcd(*pixels)
    return f"{pixels[0] // g}:{pixels[1] // g}"


def _pillow():
    try:
        from PIL import Image
    except ImportError as exc:
        raise PillowMissingError(f"缺少依赖 Pillow：{exc}\n  pip install Pillow") from exc
    return Image


def require_pillow() -> None:
    """要精确尺寸的调用方在出图前先查：出完图（几分钟订阅额度）才发现没法缩放就白花了。"""
    _pillow()


def fit_to_size(data: bytes, width: int, height: int) -> bytes:
    """把一张 PNG 变成刚好 width x height：保持比例缩放到盖住目标，再从两边对称裁掉多出来的。

    已经是目标尺寸就原样返回。要裁掉的超过任一边的 MAX_CROP 就抛 CodexImageError——那是比例
    错了，硬裁会丢内容；此时什么都不返回。"""
    Image = _pillow()
    with Image.open(io.BytesIO(data)) as img:
        got_w, got_h = img.size
        if (got_w, got_h) == (width, height):
            return data
        scale = max(width / got_w, height / got_h)
        cover_w = max(width, round(got_w * scale))
        cover_h = max(height, round(got_h * scale))
        if (cover_w - width) / cover_w > MAX_CROP or (cover_h - height) / cover_h > MAX_CROP:
            raise CodexImageError(
                f"{engine()['tool']} 返回的图是 {got_w}x{got_h}，和要求的 {width}x{height} 比例差太多，"
                f"硬裁会丢内容，没有保存。请重新生成，或把 --size 改成比例（如 9:16）。")
        if img.mode not in ("RGB", "RGBA", "L", "LA"):
            img = img.convert("RGBA")
        left, top = (cover_w - width) // 2, (cover_h - height) // 2
        fitted = img.resize((cover_w, cover_h), Image.Resampling.LANCZOS).crop(
            (left, top, left + width, top + height))
        out = io.BytesIO()
        fitted.save(out, format="PNG")
        return out.getvalue()


def single_states(paths: list[str] | None) -> list[str]:
    """命令行给的 --state-image 至多 2 张；多了在启动 Codex 之前就拒绝，不悄悄丢掉。"""
    paths = list(paths or [])
    if len(paths) > MAX_STATE_IMAGES:
        raise CodexImageError(
            f"状态参考图最多 {MAX_STATE_IMAGES} 张，收到 {len(paths)} 张。"
            f" {engine()['tool']} edit takes at most {MAX_STATE_IMAGES} state images.")
    return paths


def single_hands(paths: list[str] | None) -> list[str]:
    """命令行给的 --hand-image 至多 2 张；多了在启动 Codex 之前就拒绝，不悄悄丢掉。"""
    paths = list(paths or [])
    if len(paths) > MAX_HAND_IMAGES:
        raise CodexImageError(
            f"手参考图最多 {MAX_HAND_IMAGES} 张，收到 {len(paths)} 张。"
            f" {engine()['tool']} edit takes at most {MAX_HAND_IMAGES} hand images.")
    return paths


IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp", ".gif")


def post_folder(output: str | os.PathLike[str]) -> Path | None:
    """出图目标所在的帖子文件夹：往上找第一个带 photo-scene/ 的文件夹；找不到就不是帖子的图。"""
    for parent in Path(output).resolve().parents:
        if (parent / "photo-scene").is_dir():
            return parent
    return None


RESEARCH_FOLDERS = ("research-sets", "image-sets")  # inside photo-scene/; add a new research folder here only


def _images(files) -> list[Path]:
    return sorted(p for p in files if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES)


def research_images(post: Path) -> list[Path]:
    """这篇帖子的研究图：存在 photo-scene/research-sets/ 或 image-sets/ 的（issue 235）。"""
    scene = post / "photo-scene"
    return _images(f for folder in RESEARCH_FOLDERS for f in (scene / folder).glob("*"))


def collected_images(post: Path) -> list[Path]:
    """这篇帖子收集的全部图：团队发来存在 photo-scene/assets/ref-* 的，加上研究图。"""
    return sorted({*_images((post / "photo-scene" / "assets").glob("ref-*")), *research_images(post)})


REALISTIC_TAIL = "A real phone photo, natural daylight. No text."
REALISTIC_NO_PRODUCT = "No product or packaging in the picture."
MAX_REALISTIC_CHARS = 600  # the tested requests were about 200; a longer one drifts back to the staged look
REALISTIC_RECORD = "realistic-drawings.txt"  # inside photo-scene/: the sha256 of each picture this route drew


def record_realistic(path: Path) -> None:
    """记下写实路线在这篇帖子里画出的图（按内容记，图改名、复制后仍认得）。"""
    post = post_folder(path)
    if post:
        with open(post / "photo-scene" / REALISTIC_RECORD, "a", encoding="utf-8") as f:
            f.write(hashlib.sha256(path.read_bytes()).hexdigest() + "\n")


def _drawn_realistic(post: Path | None, image: str) -> bool:
    record = post / "photo-scene" / REALISTIC_RECORD if post else None
    if not (record and record.is_file() and Path(image).is_file() and post in Path(image).resolve().parents):
        return False
    return hashlib.sha256(Path(image).read_bytes()).hexdigest() in record.read_text(encoding="utf-8").split()


def realistic_prompt(prompt: str, output: str, images: list[str], others: bool, base: bool,
                     identity: str | None = None, start: str | None = None) -> str:
    """issue 280：写实路线只收一张商品照和一段短请求；多带别的图、太长，都在启动 Codex 之前拒绝。
    改已批准的写实卡（base，issue 91）不补那句固定的话：卡上可能已经有字。
    identity 只收这条路线在这篇帖子里画出的图，让后面的卡是同一个人；改已批准的卡时不收。
    start（issue 301）是后面的卡的起点图：同样只收这条路线在这篇帖子里画出的图，不和 base 一起给；
    它可以和 identity 一起给，固定的那句照补。"""
    post = post_folder(output)
    if start and (base or not _drawn_realistic(post, start)):
        raise CodexImageError(
            "写实路线的 --start-image 只收这篇帖子里写实路线画出的原图（没有设过字、裁过或改过的），也不和 --base-image 一起给。"
            " The realistic route takes a starting image only if it drew that picture for this post.")
    if identity and (base or not _drawn_realistic(post, identity)):
        raise CodexImageError(
            "写实路线的 --identity-image 只收这篇帖子里写实路线画出的原图（没有设过字、裁过或改过的），也不和 --base-image 一起给。"
            " The realistic route takes an identity image only if it drew that picture for this post.")
    collected = {p.resolve() for p in collected_images(post)} if post else set()
    if others or len(images) > 1 or any(Path(i).resolve() in collected or "hand-references" in Path(i).parts for i in images):
        raise CodexImageError(
            "写实路线（--route realistic）最多只带一张商品照，没有商品的卡不带（改已批准的卡再带 --base-image，同一个房间再带 --start-image，同一个人再带 --identity-image），"
            "不带研究图、团队图、风格、状态或手的图。 The realistic route takes the product photo only.")
    if len(prompt) > MAX_REALISTIC_CHARS:
        raise CodexImageError(
            f"写实路线的请求最多 {MAX_REALISTIC_CHARS} 个字符，收到 {len(prompt)}。只留场景和必须对的事实。"
            f" The realistic route takes at most {MAX_REALISTIC_CHARS} characters.")
    if base:
        return prompt
    fixed = f"{prompt} {REALISTIC_TAIL}" if images else f"{prompt} {REALISTIC_NO_PRODUCT} {REALISTIC_TAIL}"
    return f"{fixed} {_house_standard()}"


def _house_standard() -> str:
    """issue 314：写实路线只给照片场景帖用，所以从那个技能的资料包里原样带上执行说明模板里去AI感那一行（恢复到 12-08 之前每张请求都带的水平）；找不到就不出图。"""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1].parent / "builtin" / "xhs-reference-visual" / "scripts"))
    import house_standard
    try:
        return house_standard.block()
    except house_standard.StandardMissing as exc:
        raise CodexImageError(str(exc)) from None


def require_post_images(output: str) -> None:
    """issue 236：输出在帖子文件夹里的出图请求，帖子文件夹里一张研究图都找不到就在启动 Codex 之前拒绝
    （团队图不算），报错点名查过的文件夹。输出不在帖子文件夹里的请求不查。写实路线（issue 280）也要有研究图，
    但不带进请求。issue 302：带哪几张收集的图由这张卡的计划定，漏带不拒绝（issue 225 的“每张都带”取消）。"""
    post = post_folder(output)
    if post is not None and not research_images(post):
        looked = "、".join(f"photo-scene/{f}/" for f in RESEARCH_FOLDERS)
        raise CodexImageError(
            f"这篇帖子的文件夹里没有找到研究图，查过：{looked}。先把研究图存进去再出图。"
            f" No research image found in this post folder; looked in: {looked}.")


def parse_post_images(values: list[str] | None) -> list[tuple[str, str]]:
    """--post-image 的值是 路径::这张图的一句指导（取什么、不取什么）；没有指导就在启动 Codex 之前拒绝。"""
    out = []
    for value in values or []:
        path, _, line = value.partition("::")
        if not path.strip() or not line.strip():
            raise CodexImageError(
                f"--post-image 每张图都要有自己的一句指导（路径::指导），收到：{path or value}。"
                f" Every post image needs its own guidance line: {path or value}.")
        out.append((path.strip(), line.strip()))
    return out


def rank_post_images(refs: list[tuple[str, str]], lead: str | None) -> list[dict]:
    """排序：团队为这篇帖子发的图最先（按文件名），其次这张卡的计划最倚重的研究图，其余研究图作支撑。"""
    def is_team(path: str) -> bool:
        return Path(path).parent.name == "assets" and Path(path).name.startswith("ref-")
    lead_path = Path(lead).resolve() if lead else None
    team = sorted((r for r in refs if is_team(r[0])), key=lambda r: Path(r[0]).name)
    research = sorted((r for r in refs if not is_team(r[0])), key=lambda r: Path(r[0]).name)
    if lead_path:
        research.sort(key=lambda r: Path(r[0]).resolve() != lead_path)  # stable: lead first
    ranked = []
    for i, (path, line) in enumerate(team, 1):
        words = Path(path + ".team-words.txt")
        said = words.read_text(encoding="utf-8").strip() if words.is_file() else ""
        ranked.append({"path": path, "line": line, "team_words": said, "kind": "team",
                       "label": f"team reference {i} of {len(team)}"})
    for i, (path, line) in enumerate(research):
        main = bool(lead_path) and i == 0 and Path(path).resolve() == lead_path
        ranked.append({"path": path, "line": line, "team_words": "", "kind": "research",
                       "label": "the main research reference" if main else "a supporting research reference"})
    return ranked


def _post_detail(ref: dict) -> str:
    rank = ("top priority among the references, ahead of the research images; the team sent it for this post"
            if ref["kind"] == "team" else
            "after the team's images" if ref["label"].startswith("the main") else "last, as support")
    text = f"{ref['label']}. Rank: {rank}. What to take and not take: {ref['line']}"
    if ref["team_words"]:
        text += f" The team's words about it: {ref['team_words']}"
    return text


def _post_role(n: int, ref: dict) -> str:
    return f"Image {n} is {_post_detail(ref)}"


def _joined_role(n: int, posts: list[dict], extras: int, look: str) -> str:
    """issue 307（只有 Google 路线）：几张风格参考图拼成一张时的那一句，逐块写明，每块的指导和原来各自的一句一样。"""
    pieces = [_post_detail(ref) for ref in posts]
    if posts:
        pieces += ["a style reference, ranked after the post's own images"] * extras
    else:  # no post pictures: the helper allows exactly two style pictures here, or nothing is joined
        pieces +=["the main style reference", "the supporting style reference"]
    parts = " ".join(f"Part {i} is {p}{'' if p[-1] in '.!?。' else '.'}" for i, p in enumerate(pieces, 1))
    return (f"Image {n} is one picture holding {len(pieces)} style pictures side by side, left to right. "
            f"{parts} Each one is only a look to borrow; for each, {look}")


def _roles(image_count: int, identity: bool = False, base: bool = False,
           style_only: bool = False, states: int = 0, hands: int = 0,
           posts: list[dict] | None = None, start: bool = False, joined: int = 0) -> str:
    """joined（issue 307，只有 Google 路线）不为 0 时，帖子的图和别的风格参考一共 joined 张拼成了一张，
    image_count 里只算这一张，它占第一张风格参考的位置，下面的编号接着它往后。
    多于一张图（或只有身份参考一张）时逐张说明角色：第 1 张是商品（必须原样保留），
    base 为真时第 2 张是底图（已批准的卡：它的画面原样保留，只改提示词点名的地方，不当风格参考），
    其后的只借风格，identity 为真时最后一张是品牌自己的模特（保持是同一个人，姿势、角度、服装按提示词重画）；
    身份参考是唯一一张图时没有商品，提示词写明不画商品和包装。编号按实际附上的顺序。"""
    look = ("take only its look (light, scene, composition, lettering style), "
            "none of its products, people, hands or words.")
    if identity and image_count == 1:
        return " ".join([
            "Attached image:",
            "Image 1 is the identity reference: keep this person recognisably the same (face and "
            "identity) and redraw them in the pose, angle and clothing the prompt describes; "
            "this person appears only where the prompt places them, and nowhere else in the picture.",
            "No product or pack is drawn unless the prompt describes one."])
    posts = posts or []  # issue 225：这篇帖子收集的图，已排好序，紧跟在商品图和底图后面
    styles = 0 if joined else (image_count - (0 if style_only else 1) - (1 if identity else 0)
                               - (1 if base else 0) - states - hands - len(posts))
    lines = ["Attached images, in the order given:"]
    if not style_only:  # style_only（issue 108）：没有商品图，卡里不画商品和包装
        lines.append("Image 1 is the product: keep its shape, colours and printed label exactly.")
    if base and start:  # issue 301：起点图只带来地方和东西，机位和主体按提示词重画
        lines.append("Image 2 is the starting picture: keep its place (corner, benchtop, background) and the "
                     "objects in it exactly as drawn, and draw the camera position and subject that the "
                     "prompt gives.")
    elif base:
        lines.append("Image 2 is the base image: keep this image's drawing as it is (hand, background, "
                     "props, composition, colour) and change only what the prompt names.")
    first_post = (1 if style_only else 2) + (1 if base else 0)
    if joined:
        lines.append(_joined_role(first_post, posts, joined - len(posts), look))
        first_style = first_post + 1
    else:
        lines.extend(_post_role(first_post + i, ref) for i, ref in enumerate(posts))
        first_style = first_post + len(posts)
    if posts:  # 带着帖子自己的图时，别的风格参考排在它们后面，不再分主次
        lines.extend(f"Image {first_style + n} is a style reference, ranked after the post's own "
                     f"images: {look}" for n in range(styles))
    elif styles == 1:
        lines.append(f"Image {first_style} is a style reference: {look}")
    elif styles >= 2:
        lines.append(f"Image {first_style} is the main style reference: {look}")
        lines.append(f"Image {first_style + 1} is the supporting style reference: {look}")
    for n in range(states):  # issue 109：只借这个商品真实的状态，不借它的场景、道具、人物、手、字
        lines.append(f"Image {first_style + styles + n} is a state reference: it shows the real state of "
                     "this brand's own product (colour, texture, clarity, the inside of the pack). "
                     "Copy that look only; do not borrow its scene, props, people, hands or words.")
    for n in range(hands):  # issue 201：只借手和指甲的样子，不借姿势、握法、场景、光、道具、背景、人
        lines.append(f"Image {first_style + styles + states + n} is a hand reference: it shows how the hands "
                     "and nails should look (skin tone and smoothness, how slim the hands and fingers are, "
                     "nail shape, colour and decoration). Take only that look; do not take its pose, grip, "
                     "scene, light, props, background or person.")
    if identity:
        lines.append(f"Image {image_count} is the identity reference: keep this person recognisably "
                     "the same (face and identity) and redraw them in the pose, angle and clothing "
                     "the prompt describes; this person appears only where the prompt places them, "
                     "and nowhere else in the picture.")
    if style_only:
        lines.append("No product or pack is drawn unless the prompt describes one.")
    return " ".join(lines)


def build_prompt(prompt: str, *, edit: bool, ratio: str | None, image_count: int = 1,
                 identity: bool = False, base: bool = False, style_only: bool = False,
                 states: int = 0, hands: int = 0, posts: list[dict] | None = None,
                 start: bool = False, engine: str = "codex", joined: int = 0) -> str:
    """image_count 是附上的全部图（含底图和身份参考）；identity 为真表示最后一张是身份参考，
    base 为真表示第 2 张是底图；start 为真（同时 base 为真）表示它是起点图，不是已批准的卡。
    engine="google"（issue 306）只换开头和结尾两句里画图工具的名字；中间的角色句和比例句和 Codex 的一模一样，
    只有 joined（issue 307，几张风格参考图拼成了一张）不为 0 时，那几张风格参考图换成一句。
    engine="flow"（issue 317）开头一句换成对 Flow 助手说的话，中间的角色句和比例句不变，没有结尾的工具规则。"""
    alone = edit and identity and image_count == 1 and not style_only
    several = edit and (image_count > 1 or style_only)
    action = ("make one new image from the attached images" if several
              else "make one new image from the attached image" if alone
              else "edit the attached image" if edit else "generate exactly one image")
    google, flow = engine == "google", engine == "flow"
    lines = [f"With Nano Banana 3, {action}: {prompt.strip()}" if flow else
             f"Use your built-in {'generate_image' if google else 'image_gen'} tool to {action}: {prompt.strip()}"]
    if several or alone:
        lines.append(_roles(image_count, identity, base, style_only, states, hands, posts, start, joined))
    if ratio:
        lines.append(f"Aspect ratio: {ratio}.")
    if flow:
        return "\n".join(lines)
    if google:
        lines.append(
            "Rules: use only the built-in generate_image tool, exactly once. Do not retry, do not call any "
            "image API, do not use or ask for an API key, do not run shell commands, do not write scripts, "
            "do not edit files. "
            f"If the built-in generate_image tool is not available, reply exactly {GOOGLE_TOOL_MISSING} and stop. "
            "When the image has been created, reply with only the absolute path of the image file.")
        return "\n".join(lines)
    lines.append(
        "Rules: use only the built-in image_gen tool. Do not call the OpenAI API, do not use or "
        "ask for an API key, do not run image_gen.py or any CLI fallback, do not write scripts. "
        f"If the built-in image_gen tool is not available, reply exactly {TOOL_MISSING} and stop. "
        "When the image has been created, reply DONE.")
    return "\n".join(lines)


def _parse_stream(stdout: str) -> tuple[str | None, str]:
    """从 --json 事件流取 (thread_id, 最后一条 agent 消息)。看不懂的行直接跳过。"""
    thread_id, last_message = None, ""
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        if event.get("type") == "thread.started" and thread_id is None:
            thread_id = event.get("thread_id")
        item = event.get("item")
        if isinstance(item, dict) and item.get("type") == "agent_message":
            last_message = str(item.get("text", ""))
    return thread_id, last_message


def join_side_by_side(paths: list[str], output: Path) -> None:
    """issue 307：把几张图并排拼成一张 PNG：缩放到同一个高度（取最矮的那张，不放大），一张都不裁，
    中间留 JOIN_GAP 像素的纯白空隙。手机照片按 EXIF 方向转正；透明的地方垫白。"""
    Image = _pillow()
    from PIL import ImageOps
    pieces = []
    for path in paths:
        with Image.open(path) as img:
            pieces.append(ImageOps.exif_transpose(img).convert("RGBA"))
    height = min(p.height for p in pieces)
    pieces = [p.resize((max(1, round(p.width * height / p.height)), height), Image.Resampling.LANCZOS)
              for p in pieces]
    canvas = Image.new("RGB", (sum(p.width for p in pieces) + JOIN_GAP * (len(pieces) - 1), height), "white")
    left = 0
    for p in pieces:
        canvas.paste(p, (left, 0), p)
        left += p.width + JOIN_GAP
    canvas.save(output, format="PNG")


def _google_limit_error(attached: list[str], kinds: list[str], after: int) -> CodexImageError:
    kept = "；".join(f"{KIND_NAMES[k]} {p}" for p, k in zip(attached, kinds) if k != "style")
    return CodexImageError(
        f"Google 路线（Nano Banana 3）一次出图最多 {MAX_GOOGLE_IMAGES} 张图。这次即使把风格参考图拼成一张，"
        f"也要 {after} 张，所以没有开始出图，也没有用额度。必须单独给的图：{kept}。请让这张卡少带几张。"
        f" The Google route takes at most {MAX_GOOGLE_IMAGES} pictures per drawing; even with the style "
        f"pictures joined into one this drawing needs {after}. Nothing was drawn and no allowance was used. "
        f"Pictures that must stay separate: {kept}.")


def _generate_png_google(prompt: str, attached: list[str], kinds: list[str], ratio: str | None,
                         timeout: int, **prompt_args) -> bytes:
    """Google 路线（issue 306）：agy 给的是 JPEG；原样换成同尺寸的 PNG，不重画、不裁。失败抛 CodexImageError。
    issue 307：它的出图工具最多收 3 张图。多于 3 张时，风格参考图（kinds 里的 "style"）并排拼成一张，
    占第一张风格参考的位置；拼完还多于 3 张就在启动它之前停下。拼出的图放在 agy 自己的工作文件夹里，出完图删掉。"""
    import google_image  # 只有走 Google 路线才用到；留在函数里，Codex 路线的启动一点不变

    for image in attached:
        if not Path(image).is_file():
            raise CodexImageError(f"输入图片不存在：{image}")
    Image = _pillow()  # 出图前先查：agy 给的是 JPEG，出完图才发现没法转 PNG 就白花了额度
    style = [i for i, kind in enumerate(kinds) if kind == "style"]
    after = len(attached) - len(style) + bool(style)
    if after > MAX_GOOGLE_IMAGES:
        raise _google_limit_error(attached, kinds, after)
    scratch, joined = None, 0
    try:
        if len(attached) > MAX_GOOGLE_IMAGES:  # 到这里 after 不多于 3，所以一定有至少两张风格参考图可拼
            scratch = Path(tempfile.mkdtemp(prefix="joined-", dir=google_image.workdir()))
            try:
                join_side_by_side([attached[i] for i in style], scratch / "style-pictures.png")
            except OSError as exc:
                raise CodexImageError(f"风格参考图拼不起来：{exc}") from exc
            attached = [*attached[:style[0]], str(scratch / "style-pictures.png"), *attached[style[-1] + 1:]]
            joined = len(style)
        raw = google_image.draw(build_prompt(prompt, edit=bool(attached), ratio=ratio, image_count=len(attached),
                                             engine="google", joined=joined, **prompt_args),
                                attached, ratio=ratio, timeout=timeout)
    except google_image.GoogleImageError as exc:
        raise CodexImageError(str(exc)) from exc
    finally:
        if scratch:
            shutil.rmtree(scratch, ignore_errors=True)
    return _as_png(raw, Image)


def _as_png(raw: bytes, Image) -> bytes:
    """A picture of any format as PNG bytes of the same size; a PNG goes back as it came."""
    with Image.open(io.BytesIO(raw)) as img:
        if img.format == "PNG":
            return raw
        if img.mode not in ("RGB", "RGBA", "L", "LA"):
            img = img.convert("RGB")
        out = io.BytesIO()
        img.save(out, format="PNG")
        return out.getvalue()


PREVIEW_EDGE = 512  # Flow's grid tile is a 512-pixel preview; the full picture is native 1K or larger (issue 317)


def _generate_png_flow(prompt: str, attached: list[str], kinds: list[str], ratio: str | None,
                       timeout: int, **prompt_args) -> bytes:
    """Flow 路线（issue 317）：同一套检查、同一段提示词里的角色句、同一批图同一个顺序，只是画图交给 Flow（Nano Banana 3）。
    Flow 当天的额度用完时，只有这一张改走 Google 路线并在 stderr 说明；Google 也用完就停，绝不改走 Codex。
    Flow 的其它停止（验证码、登录、异常页面）直接停，不换引擎。失败抛 CodexImageError。"""
    import flow_image  # 只有走 Flow 路线才用到；留在函数里，别的路线的启动一点不变

    for image in attached:
        if not Path(image).is_file():
            raise CodexImageError(f"输入图片不存在：{image}")
    Image = _pillow()  # 出图前先查：Flow 给的不一定是 PNG，出完图才发现没法转就白花了时间
    request = build_prompt(prompt, edit=bool(attached), ratio=ratio, image_count=len(attached),
                           engine="flow", **prompt_args)
    try:
        picture = flow_image.draw(request, attached, timeout=timeout)
    except flow_image.FlowDailyLimit as limit:
        print(f"[flow] Flow 当天的 Nano Banana 3 图片额度用完了（重置时间：{limit.reset}），"
              f"只有这一张改由 Google AI Pro 订阅（Nano Banana 3）画。"
              f" Flow's daily image limit is used up (it resets: {limit.reset}); this one picture goes to the "
              f"Google AI Pro plan.", file=sys.stderr)
        try:
            return _generate_png_google(prompt, attached, kinds, ratio, timeout, **prompt_args)
        except CodexImageError as exc:
            raise CodexImageError(
                f"Flow 当天的图片额度用完了（重置时间：{limit.reset}），改走 Google AI Pro 订阅时没画成：{exc}"
                f" Flow's daily image limit is used up (it resets: {limit.reset}) and the Google route "
                f"could not draw it either. Nothing else is tried.") from exc
    except flow_image.FlowError as exc:
        raise CodexImageError(str(exc)) from exc
    png = _as_png(picture.data, Image)
    with Image.open(io.BytesIO(png)) as img:
        width, height = img.size
    if max(width, height) <= PREVIEW_EDGE:
        raise CodexImageError(
            f"Flow 给的图只有 {width}x{height}，是预览不是原图，没有保存。"
            f" Flow gave a {width}x{height} preview, not the full-size picture; nothing was saved.")
    balance = ("" if picture.balance_before is None or picture.balance_after is None
               else f"；积分 {picture.balance_before:,} → {picture.balance_after:,}")
    print(f"[flow] Google Flow（{picture.model}）画出了这一张{balance}。", file=sys.stderr)
    return png


def generate_png(prompt: str, *, images: list[str] | None = None, ratio: str | None = None,
                 timeout: int = TIMEOUT_SECONDS, identity: str | None = None,
                 base: str | None = None, style_only: bool = False,
                 states: list[str] | None = None, hands: list[str] | None = None,
                 posts: list[dict] | None = None, start: str | None = None) -> bytes:
    """让 Codex 画一张图（给了 images 就是改图），返回 PNG 字节。失败抛 CodexImageError。

    images 多于一张时：第 1 张是商品（原样保留），其余是风格参考，提示词里逐张写明。
    base 是已批准的卡（底图）：只由调用方明确指定，紧跟在商品图后面，提示词里写明它的画面原样保留、
    只改提示词点名的地方；它必须和商品图一起给。
    identity 是品牌自己的模特图：排在最后，只由调用方明确指定，提示词里写明是要保持的那个人；
    不给 images 只给 identity 时它是唯一一张图，不当商品，提示词写明不画商品和包装。
    posts 是这篇帖子收集的图（issue 225，rank_post_images 排好序的）：紧跟在商品图和底图后面，提示词里每张
    写明名次和自己的一句指导；带着它们时风格参考和商品图的 3 张上限不再适用，只给 posts 时没有商品图。
    start（issue 301）是后面的卡的起点图：占底图的那一个名额（和 base 二选一），同样紧跟商品图，
    提示词写明只保留它的地方和东西，机位和主体按提示词画。"""
    posts = posts or []
    if base and start:
        raise CodexImageError(
            "底图（--base-image）和起点图（--start-image）只能给一张，不能一起给。"
            f" {engine()['tool']} edit takes one starting or base image, not both.")
    is_start, base = bool(start), base or start
    if posts and not images:
        style_only = True
    if style_only and (base or (not images and not posts)):
        raise CodexImageError(
            "只给风格参考图时（--style-image）要至少一张风格参考图，也不能带底图。"
            " Style-only images need at least one style image and no base image.")
    if style_only and not posts and len(images) > MAX_STYLED_IMAGES - 1:
        raise CodexImageError(
            f"风格参考图最多 {MAX_STYLED_IMAGES - 1} 张，收到 {len(images)} 张。"
            f" {engine()['tool']} edit takes at most {MAX_STYLED_IMAGES - 1} style images without a product image.")
    states = single_states(states)
    if states and (style_only or not images):
        raise CodexImageError(
            "状态参考图（--state-image）要和商品图一起给，商品图是第 1 张。"
            " A state image needs a product image as image 1.")
    hands = single_hands(hands)
    if hands and (style_only or not images):
        raise CodexImageError(
            "手参考图（--hand-image）要和商品图一起给，商品图是第 1 张。"
            " A hand image needs a product image as image 1.")
    if base and not images:
        raise CodexImageError(
            "底图（--base-image）或起点图（--start-image）要和商品图一起给，商品图是第 1 张。"
            "A base or starting image needs a product image as image 1.")
    if images and not posts and len(images) > MAX_STYLED_IMAGES:
        raise CodexImageError(
            f"改图最多带 {MAX_STYLED_IMAGES} 张商品图和风格参考（1 张商品图 + 至多 2 张风格参考），"
            f"再加 1 张身份参考图共最多 {MAX_IMAGES_WITH_IDENTITY} 张，再加 1 张底图共最多 {MAX_IMAGES} 张，"
            f"收到 {len(images) + bool(identity) + bool(base)} 张。"
            f" {engine()['tool']} edit takes at most {MAX_STYLED_IMAGES} product and style images, "
            f"at most {MAX_IMAGES_WITH_IDENTITY} with an identity image, "
            f"at most {MAX_IMAGES} with a base image as well.")
    # 底图紧跟商品图（审批卡的命令保持原来的文件顺序），风格参考在后，身份参考排最后。
    imgs = images or []
    lead, rest = ([], imgs) if style_only else (imgs[:1], imgs[1:])
    attached = [*lead, *([base] if base else []), *(r["path"] for r in posts), *rest,
                *states, *hands, *([identity] if identity else [])]
    if provider() in ("google", "flow"):  # issues 306, 317: same checks above, same pictures in the same order; only the drawing differs
        kinds = [*["product"] * len(lead), *(["start" if is_start else "base"] if base else []),
                 *["style"] * (len(posts) + len(rest)), *["state"] * len(states), *["hand"] * len(hands),
                 *(["identity"] if identity else [])]
        route = _generate_png_flow if provider() == "flow" else _generate_png_google
        return route(prompt, attached, kinds, ratio, timeout, identity=bool(identity),
                     base=bool(base), style_only=style_only, states=len(states),
                     hands=len(hands), posts=posts, start=is_start)
    exe = find_codex()
    cmd = [exe, "exec", "--json", "--skip-git-repo-check", "-s", "read-only", "--ephemeral"]
    for image in attached:
        if not Path(image).is_file():
            raise CodexImageError(f"输入图片不存在：{image}")
        cmd += ["-i", image]
    env = {k: v for k, v in os.environ.items() if k not in SCRUBBED_ENV}
    # -i 会吃掉后面所有参数，所以提示词走 stdin，不放在命令行里。
    try:
        done = subprocess.run(cmd, input=build_prompt(prompt, edit=bool(attached), ratio=ratio,
                                                      image_count=len(attached),
                                                      identity=bool(identity), base=bool(base),
                                                      style_only=style_only, states=len(states),
                                                      hands=len(hands), posts=posts, start=is_start),
                              env=env, capture_output=True, text=True, encoding="utf-8",
                              timeout=timeout)
    except subprocess.TimeoutExpired:
        raise CodexImageError(f"Codex 出图超过 {timeout} 秒没有结束，已放弃。") from None
    except OSError as exc:
        raise CodexImageError(f"无法启动 codex：{exc}") from exc
    if done.returncode != 0:
        detail = (done.stderr or done.stdout).strip()[-600:]
        raise CodexImageError(f"Codex 退出码 {done.returncode}：{detail}")
    thread_id, last_message = _parse_stream(done.stdout)
    folder = codex_home() / "generated_images" / (thread_id or "")
    found = sorted(folder.glob("*.png"), key=lambda p: p.stat().st_mtime) if thread_id else []
    if not found:
        if TOOL_MISSING in last_message:
            raise CodexImageError(
                "Codex 的内置 image_gen 工具不可用。不会回退到需要 API key 的付费模式；"
                "请升级或重新登录 Codex 后再试。")
        raise CodexImageError(f"Codex 没有产出图片。它的最后一句话：{last_message or '（无）'}")
    data = found[-1].read_bytes()
    for leftover in found:  # 这是本次运行自己的目录，取走后清掉，免得堆积
        leftover.unlink(missing_ok=True)
    try:
        folder.rmdir()
    except OSError:
        pass
    return data


def check() -> tuple[bool, str]:
    if provider() == "google":
        import google_image
        return google_image.check()
    if provider() == "flow":
        import flow_image
        return flow_image.check()
    try:
        return True, f"codex = {find_codex()}"
    except CodexImageError as exc:
        return False, str(exc)


def main(argv: list[str] | None = None) -> int:
    """命令行：给 TypeScript 的公众号出图脚本用。提示词走 stdin，PNG 字节写到 stdout。"""
    parser = argparse.ArgumentParser(description="经 Codex 订阅出一张 PNG（提示词从 stdin 读）")
    parser.add_argument("--ratio")
    parser.add_argument("--image", action="append", default=[])
    parser.add_argument("--identity-image", action="append", default=[],
                        help="品牌自己的模特图（身份参考，至多 1 张），不是多一张 --image")
    parser.add_argument("--base-image", action="append", default=[],
                        help="已批准的卡（底图，至多 1 张，要和 --image 的商品图一起给）：画面原样保留，"
                             "只改提示词点名的地方；不是风格参考，也不是多一张 --image")
    parser.add_argument("--state-image", action="append", default=[],
                        help="这个品牌自己商品的状态真实图（至多 2 张，要和 --image 的商品图一起给）：只借状态的样子")
    parser.add_argument("--hand-image", action="append", default=[],
                        help="团队的手参考图（至多 2 张，要和 --image 的商品图一起给）：只借手和指甲的样子")
    args = parser.parse_args(argv)
    try:
        sys.stdout.buffer.write(generate_png(sys.stdin.read(), images=args.image,
                                             ratio=ratio_from_size(args.ratio),
                                             identity=single_identity(args.identity_image),
                                             base=single_base(args.base_image),
                                             states=single_states(args.state_image),
                                             hands=single_hands(args.hand_image)))
    except CodexImageError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
