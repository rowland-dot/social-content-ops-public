---
name: flow-video
description: "用 Google Flow 做品牌和产品视频：每镜从已批准的静图出发，先出 360p 草稿，批准后免费放大，积分用负责人 Ultra 订阅里的。当用户说 品牌视频、产品视频、产品宣传片、用 Flow 做视频、产品短视频、让产品图动起来 时使用。区别：ai-video-gen 和 libtv-cli 是付费路线，本技能只用 Flow。"
layer: produce
---

# Flow 品牌与产品视频

> 一镜一段：每镜先有一张批准的静图，再由 Flow 把它动起来。接在 [auto-short-video](../auto-short-video/SKILL.md) 里「生成画面」要出片段的那一处；配音、字幕、BGM 和合成照旧走 auto-short-video 的后几步。
> 对所有品牌一样，不为某一个品牌写规则。回答用团队的语言；审批和发布的规则和其它 Easel 内容相同。

## 前提

- 先跑 `python skills/shared/scripts/ai_video.py check --provider flow`：要有 Windows 的 Python 3.11 和只给 Flow 用的 Chrome 窗口，不用 key。Flow 要登录时，告诉负责人去登录，不替他登。
- 片段一律无声，每次只出一个版本；声音由后面的配音和 BGM 做。
- 一镜 5 到 8 秒，超过 10 秒一律拒绝。价格只用 `skills/shared/scripts/flow_video.py` 里那一张价目表，不自己估。

## 顺序（一步没过，不做下一步）

1. **选题**：负责人批准选题。
2. **脚本和分镜表**：写完整口播稿，plan 里的分镜表按 [video-script](../video-script/SKILL.md)「Flow 视频的分镜表」十四列的写法写。每镜一条动作提示词：一个运镜（慢推、部分环绕、转台、横移、微距滑动、升降，六选一）；原样粘贴同一段产品描述；开头和结尾各一句没有屏幕文字和字幕；整镜不切、产品朝向保持不变。不写翻转、翻滚、手拿产品、透明部件倒液体、抛接；人物只用文字描述，不用真人照片；字幕、标签和法务文案在剪辑里加，不进 Flow。然后生成审批页，负责人批准整份脚本和分镜表：
   ```bash
   python skills/shared/scripts/storyboard_page.py build --plan outputs/主题名/plan.md --script-only
   ```
3. **分镜图**：每镜一张 Nano Banana 3 静图（0 积分），用 [ai-image-gen](../ai-image-gen/SKILL.md) 按已确认画幅出，每个角度各用自己的一张。出齐后重新生成审批页（同一条命令去掉 `--script-only`，同时写出 `storyboard.json`），负责人批准每一镜的图。
4. **分镜检查**：`storyboard.json` 必须通过检查，没过就按提示改 plan 再生成，不绕过：
   ```bash
   python skills/shared/scripts/storyboard_check.py outputs/主题名/storyboard.json --product-description "<每镜原样粘贴的那一段产品描述>"
   ```
5. **积分提问**：运行下面这条命令，它先把分镜检查、分镜图和长度都过一遍，再打印要问负责人的内容：镜数、每镜草稿积分、总数和现有余额。
   ```bash
   python skills/shared/scripts/flow_draft_pass.py question outputs/主题名/storyboard.json --product-description "<同上>"
   ```
   把它打印的内容原样放进提问工具（question tool）里，只问草稿遍这一个 yes。没有 yes 不进下一步；回答是不或没回答，就停下，一个积分也不花。
6. **草稿遍**：负责人说 yes 之后，才跑下面这条（`--yes-draft` 是他的 yes，由这里传入，脚本不提问）：
   ```bash
   python skills/shared/scripts/flow_draft_pass.py run outputs/主题名/storyboard.json --product-description "<同上>" \
     --out-dir outputs/主题名/flow --ratio 9:16 --yes-draft
   ```
   它一次一镜、按镜的顺序，用 `flow` 路线出 360p 草稿（Veo 3.1 Lite 的镜头是 720p），每镜存成 `shot-<镜号>.mp4`，并逐镜和合计报告余额（前、后）和用掉的积分。把这份报告原样给负责人。
7. **草稿检查**：每段草稿给负责人看之前，逐镜跑一遍，按每秒 8 帧把整段拆成图，放进这段视频自己的文件夹，并排成一页对照图，旁边是真实产品照片和这一镜批准的分镜图：
   ```bash
   python skills/shared/scripts/flow_frame_check.py outputs/主题名/flow/shot-<镜号>.mp4 \
     --product-photo <真实产品照片> --still outputs/主题名/storyboard/<这一镜的分镜图>
   ```
   看对照图：片里的包装是不是仍是真实、没被改动的那一个，有没有漂移、翻转或被重画。只比较包装的外观；不读、不引述、不提示包装上印的文字，也不因此缩小或遮挡包装。没过的，加 `--failed --reason "<哪里变了、从哪一帧起>"` 再跑一遍，它写出 `shot-<镜号>-failed.md`（原因、每一帧、对照图），原样给负责人；不花积分、不开 Flow。这一镜不自动重做，由负责人决定：批准这段、放弃这一镜，或对重做的 yes（重做要花积分）。
8. **放大和合成**：放大遍有它自己的 yes（草稿的 yes 不算），4K 和原生 720p 重做按镜头各要一个 yes，命令见 `ai_video.py upscale`；成片交给 auto-short-video 的合成器，每个平台跑一遍；它把存好的片段（每镜用放大后最好的那一份，没放大的用草稿）配上配音、BGM 和字幕，成片存进这个视频的文件夹：
   ```bash
   python skills/builtin/auto-short-video/scripts/assemble.py flow-finish \
     --storyboard outputs/主题名/storyboard.json --clips-dir outputs/主题名/flow \
     --platform <平台名，只用来给成片起名> --aspect <9:16、3:4 或 4:5> --sub-size <字幕字号，像素> \
     --narration outputs/主题名/assets/voice.mp3 --bgm outputs/主题名/assets/bgm.mp3
   ```
   合成器不读画像：由 Easel 读这个品牌的 `platforms.md` 和 `preferences.md`，找出这个平台要的画幅（文字里写的「竖版 9:16」之类）和字幕规则里的字号，当成 `--aspect`、`--sub-size` 传进去。画像没写的：抖音、视频号、TikTok、Reels、Shorts 不传 `--aspect`，用片段自己的尺寸（9:16）；小红书和 Instagram 信息流用 3:4（4:5 只在画像要求时用）；字号不传就用默认。Easel 在报告里写明每个平台用了哪个值，是画像写的还是按这条默认选的。3:4、4:5 从 9:16 片段里裁。产品不在画面正中时，看对照图量出它在这一镜里的中心位置，加 `--focus <镜号>=X,Y`（宽、高的 0-1 比例），不然按正中裁。不给 `--subtitle` 时字幕用分镜里每镜的口播。

## 规则

- 没有负责人对草稿遍的 yes、分镜检查没过、任何一镜的批准静图不在，命令都在打开 Flow 之前拒绝；不要想办法绕过。
- 草稿遍遇到第一个失败（Flow 拒绝、积分不够、验证码、出来的不是原始 MP4）就停：把 Flow 自己的话和重置日期告诉负责人，不重试，不重新提交这一镜，也不接着做后面的镜。积分用完时，视频到此停止，不会改用 Seedance、LibTV 或任何付费路线。
- 不用 Seedance、LibTV 或任何别的路线代替 Flow，也不因为 Flow 慢或失败而换。要换路线，由负责人明确说。
- 画幅（9:16 或 16:9）先向负责人确认；各平台的尺寸、字幕样式从品牌 Profile 的 `platforms.md` 和 `preferences.md` 读，不写死。Flow 只做 9:16 和 16:9，3:4、4:5 的信息流版本在合成时从 9:16 裁。
- 一次运行最多 15 段，动作之间的停顿由 Flow 助手自己守，不要绕开。
- 每次出片前后都报余额；不要在报告里写没读到的数字。

## Profile 感知

- 有 Profile：从 `style.md` 取调性和视觉风格，`platforms.md` 取平台和尺寸建议，`preferences.md` 取红线和字幕规格。
- 无 Profile：先确认画幅，再用通用口播风格。
