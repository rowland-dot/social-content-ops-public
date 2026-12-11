# 阶段 4：负责人批准文字

来源：规格的“阶段 4：负责人批准文字”一节。本页只说规则，不抄原话。

## 流程

负责人读转化与改写方案页，批准文字，或给一条意见。批准记在流程状态里。批准之前，阶段 5 的任何一步（头图版本也算）都不开始。

## 批准

负责人在自己的消息里批准文字（在 Claude Code 或聊天里），之后驱动 Easel 的会话才记录：

`python skills/builtin/tmall-product-content/scripts/tmall_flow.py approve-text outputs/<Brand>/天猫商品内容/<product> --words "<负责人批准文字的原话>"`

流程状态记下他的原话、日期和被批准的建议文件的指纹；`tmall_flow.py status` 打印 `text_approved: true` 和日期。建议文件缺失或没通过检查时，命令退出码 2，什么也不记。

页面最后“请负责人定的问题”里的每个问题：负责人批准文字而没有回答它，就按推荐答案；他回答了，就按他的回答，那是一条意见，按下面“意见”的步骤走。请负责人批准时，把这几个问题和推荐答案原样写在请他批准的那条消息里。

## 意见

负责人的意见点出主图或屏（“主图2”“详情第4屏”）或某条修改时：

1. 先 `tmall_flow.py begin-ruling <产品文件夹>`：把现有建议文件原样留成 `conversion-advice.prev.json`。
2. 把意见用他的原话送给 Easel，Easel 只改点到的部件，再让 `tmall_advice.py check` 重新通过。
3. 再 `tmall_flow.py compare-ruling <产品文件夹> --parts <部件编号>`：按部件编号（M1 到 M5、D1 起、每条修改、每张卡）比较两个文件；点名之外的部件有变化就退出码 1，页面不重新打开，差别交回 Easel。
4. 没有变化在点名之外，才重新生成并打开页面。在 `compare-ruling` 接受这次改动之前，`tmall_page.py advice` 和 `approve-text` 都拒绝（退出码 2）：负责人没看过的文字不重新打开、也不记批准。

意见没有点出任何部件（比如整页的语气）时，可以改任何部件：比较时不带 `--parts`，它列出改了哪些部件编号，写进 `ruling-changes.json`，重新打开的页面最上面显示这张名单。

部件编号还包括合规提示（R1 起）、问题（Q1 起），以及没有编号的整节，用节名点名：diagnosis、gaps、build、calls 等；意见没点到的节有了变化，同样算在点名之外。

意见从不动批准记录；建议文件的指纹变了，门就关上，要重新批准。

## 多个版面时的挑选（issue 30）

一个位置给了两三个版面时，每个版面带自己填好的行；请负责人批准文字的那条消息把每个版面的槽位图和字写全，请他挑一个，他挑选和批准那个版面的字是同一步。他的挑选由驱动 Easel 的会话记下：`python skills/builtin/tmall-product-content/scripts/tmall_flow.py pick-layout outputs/<Brand>/天猫商品内容/<product> <部件编号> <版面编号>`，每个位置记一次，改主意就再记一次；版面编号不是这个位置的版面，命令退出码 2。`tmall_advice.py plan` 遇到有多个版面又没记下挑选的位置，退出码 2，什么也不写；写出的 `plan.json` 里每个位置只带挑中的版面和填它的行。

## 规则变严之后的旧建议文件（issue 31）

阶段 3 的检查加了几项（几家领先者的长处、同一类事、框和包装、复核里的认输、领先者自己的顺序）之后，一份在这之前写好、也批准过的建议文件会过不了新检查：这时文字要回到 Easel 重写，再走一遍批准。不得自己记录批准，也不绕过上面的门；重写和重新批准都从阶段 3 开始。

## 门

`tmall_flow.may_make(state, image_id, 建议文件指纹)` 在没有批准、或建议文件当前的指纹和批准时的不同（批准后文字又改了）时返回 False；`tmall_flow.py status` 同时打印 `text_approved: false`。批准有效时，原有的头图规则不变：先 M1，其余等负责人选完。批准后 `tmall_advice.py plan` 才会写出页面方案（见阶段 5）。
