---
runbook-of: agent-dispatch-reliability
former-skill-name: isolated-reviewer-dispatch
note: 本文件是 agent-dispatch-reliability 的 runbook，不是可激活技能；本 frontmatter 只保留历史指针与工具声明，name 字段已移除。
description: 把一个独立审稿人安全地送出去并收回来的派发配方——预留绑定 dispatch handle 的判决槽、brief 只授权一份可读文件集并附"编排者已核事实"块、要求审稿人在同一回合先落盘再完善、空交付只追催一次、每条 path:line 必须相对 run 根。当需要派发审稿子会话或子代理、终审因"文件不可核"反复阻塞、verdict 空返回、判决无法归属、或怀疑陈旧判决冒充新判决时使用；also for reviewer dispatch, verdict slot, brief 授权集, NOT_ASSESSED, stale verdict, isolated reviewer。不用于判定审稿资格或对发现做分类（那是 independent-review-triage）。
allowed-tools: Read Write Edit Bash Agent
metadata:
  version: "0.1"
  evidence-root: /home/liuzewen/Projects/agi-paper-pipeline
---

# Isolated reviewer dispatch

## Overview

审稿链上最贵的失败不是"论文有问题"，而是**派出去的审稿没有发生**、或**发生了却不可归属**。本技能只管机械层：预留槽、写 brief、派发、催、验、登记。一句口诀：**槽要绑、brief 要窄、当轮要落盘、引用要相对根。**

## 边界（先读，别重叠）

- **谁有资格判、判决形状、planted-defect 校验、发现的四类归类** → 用 `independent-review-triage`。本技能不重复那些判据。
- 本技能回答的只有一件事：**怎样让一次外部评审真的发生、并且能被认领**。
- 如果目标仓库已经有实现（下述），**用仓库的实现，不在别处重造一份真相**。

## 0 先找现成实现

在写任何脚本之前先 `ls` 一遍仓库：

```
tools/verdict_slot.py        # new/check，已绑 dispatch，见其 docstring
gates/reviewer_identity.py   # 三态判决闸，rc 0/1/3
tools/make_review_brief.py   # 从闸反向生成 brief，两半不会漂移
templates/FINAL_REVIEW_BRIEF_TEMPLATE.md
```

有则调用；无则按本技能流程手工做，并把 `assets/FINAL_REVIEW_BRIEF.md` 拷进该项目当模板。**别顺手写一个新的槽位工具**——两份槽位实现会各自放宽，正是本技能要防的形状。

一处已知上游毛刺（2026-09-27 实测，**未改他人仓库**）：`agi-paper-pipeline/templates/FINAL_REVIEW_BRIEF_TEMPLATE.md` 的节标题仍作 `Orchestrator-verified facts`，而该仓的判决闸把正文前 400 字符里出现这个词当作自审信号。用那份模板时，要么在派发 prompt 里补一句“判决正文不得出现该词”，要么给该仓提一个改名（要他点头）。

## 1 预留槽位，并把 handle 绑进槽

派发**之前**预留，把返回的路径逐字传给审稿人，不许它自己编：

```
python3 tools/verdict_slot.py new <run_root> <phase> --dispatch <handle>
```

- **`--dispatch` 不可省，也不许留成 `unnamed`。** 槽位若只验时序（mtime 晚于分配），上一轮遗留的判决照样过 check。真实事故：重发的终审**什么都没写**，槽里留着上一轮的 `BLOCKED`，check 判 PASS。（`evidence: PORT_NOTES.md:238-243`）
- 绑定生效的条件是**判决正文里出现这个 handle**——所以 brief 里要写明把 handle 抄进 `Reviewer=` 或正文某行。
- 槽路径存的是相对路径，调用方常传绝对路径；比对必须走 resolve，否则合法判决会被拒。（`verdict_slot.py:90-94`）

## 2 写 brief：三项硬要求

模板见 `assets/FINAL_REVIEW_BRIEF.md`。三项缺一必炸：

1. **唯一可读文件集**（"and ONLY these"，逐行带一句为什么可读）。不授权就会发生：终审因为计划里引用了 `refs.bib`、`review_report.md`、以及"这些文件缺失"这类**它本来允许依赖的事实**，**连续阻塞 4 次**（`evidence: PORT_NOTES.md:244-251`）。同时必须告诉它：**清单外的引用是 scope 观察，不是缺陷**——否则它把边界外的每个引用都报成 bug。
2. **编排者已核事实块**：`事实 | 怎么核的（命令） | 时刻`。给结论不给方法 ⇒ 审稿人重推一遍并和你对不上；给它方法它就去查**用法是否一致、有没有被说过头**，这才是终审该干的活。
3. **只写真文件名**。点名一个不存在的路径，审稿人不会来问你，它会**凭空报一条"缺文件"**：真实判决里出现过 `references.bib does not exist`，而该 run 的 bib 一直叫 `refs.bib`（`evidence: PORT_NOTES.md:211-213`）。

再带两条判决形状约定：`## Findings` 下**每条 bullet 都是缺陷**，checked-and-sound 的东西写进一行 `Checked:`（否则资格打分器把它计成假阳性）；banner 行的三个合法值**逐字列出**，别只写"PASS 或 FAIL"——有审稿人用了 `verdict=FAIL`，被判 `NOT_ASSESSED`（`evidence: PORT_NOTES.md:252-254`）。

## 3 派发：prompt 只带路径 + 当轮交卷

只给路径，不给作者的推理、笔记或自我总结（隔离的是**上下文**，不是模型家族）。

prompt 里必须有一句：**先打开输出文件写骨架（`verdict=NOT_ASSESSED` + `## Findings`），再去做分析，然后覆盖它。** 理由不是"更整洁"，而是**缺文件 = 尺坏**（判不出发生过没有），**有骨架文件 = 可判 `NOT_ASSESSED`**（明确知道没测成）；前者会让整条链永远停在开放态。

实测的投递可靠性（`evidence: PORT_NOTES.md:172-184`）：5 个首 turn 里 **4 个读完文件却不交卷**；`Agent` 通道另有 3 次空返回。**诚实边界：那批读数是“加此句之前”的。** 2026-09-27 拿本模板跑了两次 `Agent` 派发（同一合成靶子），**2/2 当轮交卷且都先写了骶架**——n=2、无对照组，所以把它当“便宜的保险、两次没花”而不是已证收益。

## 4 等待与**只催一次**

- `create_chat_session` 返回的 `sessionId` 是**创建回执，不是完成**；跟进用 `wait_chat_sessions`，取结果用 `read_chat_session`。
- `read_chat_session` 是**有界快照**：`turnLimit` 上限 20，`hasMoreBefore: true` 时更老的历史取不回来。别把取不到写成"没发生过"（本技能起草时就撞上一次）。
- 空交付只追催 **一次**，话术固定："你已经读过文件，别再读别的，现在作答。" 实测 4 次停顿它只救回 1 次；第 4 轮试了三种写法全无产出。**第三次尝试没有回本过。**
- 催完仍空 ⇒ 判 `NOT_ASSESSED`、换 transport 或换人工档，**不要自己替它写判决**。

## 5 收卷校验：五问

对收回的判决文件依次问，任一不过 ⇒ `NOT_ASSESSED`（rc 3），它说的是**测量失败**，不是稿子弱：

1. `verdict_slot check <path>` 是否 rc 0（无 sidecar / 正文不含 handle / mtime 早于分配 → 全拒）。
2. **每条 `path:line` 相对 run 根能 `stat` 到吗？** 审稿人写 `main.tex:22`，而 run 根下稿件在 `source/main.tex` ⇒ 目标不存在、超 EOF、引用逃逸根三类由闸拒掉。一份实质正确的判决会因为一个坏路径被退回重发（`evidence: gates/reviewer_identity.py:161-175`，`PORT_NOTES.md:213-220`）。**对策写在 brief 里**：给出该 run 的相对路径形状，例 `source/main.tex:NN`。
3. 判决非空吗？空文件配零缺陷控制集会让 recall 恒为 1.0（**"什么都没找到"和"根本没看"不可区分**），必须 `NOT_ASSESSED`。
4. 它有没有复述作者摘要？复述＝没读盘，判决作废。
5. **判决前 400 字符里出现了 `orchestrator` 这个词吗？** 归属检查可能是**子串扫描而不是真凭据**：`gates/reviewer_identity.py:91` 见到这个词就判自审 ⇒ rc 3，哪怕文件确由子代理所写。实测（2026-09-27，同一份判决只改一个短语）rc 由 3 变 1。所以 **brief 里那个节的标题不该让审稿人复述那个词**——`assets/FINAL_REVIEW_BRIEF.md` 因此把它叫 `Pre-dispatch verified facts`，并在判决模板里明确禁用该词。两边各跑过一次同一靶子：**无禁令 1/1 触发拒绝，有禁令 1/1 不触发**（n=1，当方向用，定律别当）。

## 6 登记

两条通道都可以把判决落进槽：**子代理自己写槽**（本技能 2026-09-27 端到端实测走的这条），戒者是**会话 transport 由编排者逐字抄进槽**。拄录只改“谁落笔”不改内容，因此不管哪条：**判决正文必须带 handle**，否则 check 无法认领。

判决文本要逐字入槽，并注明 transport（`qoder-subagent` / 会话 id / 人工粘回）。空槽留着当"这个会话没交付"的记录——那正是它的证据价值。家族归属取 transport 的通话记录，不取模型自述（自述不可信：三家样本报了三个名字，见 `independent-review-triage` Stage 3）。

## 失败模式速查

| 症状 | 为什么会绿着骗过你 | 对策 |
|---|---|---|
| 陈旧 `BLOCKED` 被当新判决用 | check 只验时序，上一轮文件 mtime 也"够新" | `--dispatch` 绑定 + 正文必须含 handle |
| 终审反复阻塞在"文件不可核" | brief 没授权它允许依赖的事实 | 唯一可读文件集 + 已核事实块 |
| 审稿人报出根本不存在的缺失文件 | brief 点了个错文件名 | 只写真名；缺哪个先自己 `ls` |
| 实质正确的判决被闸退回 | 引用不相对 run 根 | brief 里给相对路径形状，收卷先问第 2 题 |
| 会话"在读文件"却永不交卷 | 等待被当成进度 | 当轮落盘 + 只催一次 + 之后判 `NOT_ASSESSED` |
| 实质正确的判决被判"自审" | 归属闸扫的是**词不是据**（前 400 字符里的 `orchestrator`） | brief 节标题不用那个词；收卷先问第 5 题 |

## Resources

- `assets/FINAL_REVIEW_BRIEF.md` — 可移植终审 brief 模板（占位符 `<run_root> <phase> <handle>`），项目里没有 `templates/` 时拷过去用。
- 一手证据（**全在项目根 `$P=/home/liuzewen/Projects/agi-paper-pipeline` 下，本包内一份都没有，别在本包 `references/` 里找**）：`$P/PORT_NOTES.md`（行号见上文）、`$P/shared-references/qoder-reviewer-channel.md`、`$P/tools/verdict_slot.py`、`$P/gates/reviewer_identity.py`。引用前先复核它们还在——判决会随仓库移动。
