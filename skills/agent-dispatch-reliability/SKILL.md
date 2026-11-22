---
version: 0.4
name: agent-dispatch-reliability
description: 子代理与独立会话派发的可靠性阶梯，以及独立审稿的资格判定与判决归档——三件撞同一个"空返回/终审判不下"触发词的事，唯一入口。管三问：这个活该不该派；派出去有没有真的发生（没发生时怎么停、探针怎么区分通道死与任务形状被截断）；以及收回来之后谁有资格判、判决归到哪个槽、发现归到哪一类。Trigger phrases include 派发返回空、subagent 没有交付、再发一次试试、这个活该不该派、独立会话收不到产物、通道是不是死了、换 transport、派审稿子会话、审稿 brief 怎么写、判决槽、verdict slot、NOT_ASSESSED、陈旧判决冒充新判决、独立审稿、评审资格、复核结论、证据缺口、措辞、**长任务、任务做太久、要做很多步、上百次调用、上下文太长、怎么切子 agent、该不该切、没在派发但活很长**。不用于写论文正文本身（paper-writing-agent）、不用于 2 个以上独立任务的并行切片（superpowers:dispatching-parallel-agents）。
allowed-tools: Read Write Edit Bash Agent mcp__builtin__create_chat_session mcp__builtin__wait_chat_sessions mcp__builtin__read_chat_session
metadata:
  version: "0.4"
  merged-from: qoder-subagent-dispatch-reliability, isolated-reviewer-dispatch, independent-review-triage
  evidence-root: /home/liuzewen/Projects/agi-paper-pipeline
  closeout-gate: /home/liuzewen/.qoder-cn/tools/session_closeout.py
---

# 派发可靠性与审稿判决（路由入口）

三份 runbook 撞同一个触发词，本文件做路由。**先按表定位，再读那一份**，不要凭本文件的摘要执行。

## 路由表

| 你的问题落在哪 | 读这一份 |
|---|---|
| 该不该派这个活？派出去算不算真的发生了？没发生时怎么停手？**长任务该不该切成子 agent？** | `references/subagent-dispatch.md`（切片一节见 §0.5） |
| 审稿 brief 怎么写、槽位怎么预留绑定 handle、收卷怎么校验五问、派发 prompt 三句硬要求 | `references/isolated-reviewer-dispatch.md` |
| 谁有资格下这个判决、判决三态怎么定、每条发现归到 required-fix／evidence-gap／wording／retract | `references/independent-review-triage.md` |

三份都做的事只有一件：**不让一份没经过复核的判决被当成已交付的东西引用。**

## 收尾闸——任何"我做完了"之前跑一次

```bash
python3 ~/.qoder-cn/tools/session_closeout.py --sid <会话id片段> \
    --claim "<本轮回复原文>" --files <声称改过的文件...> --mtimes <当场读数,逗号分隔>
```

三道缺一即不合格，判决 `PASS/WARN/FAIL/NOT_ASSESSED`（第三态可达：找不到会话报 `NOT_ASSESSED` 而不是 PASS）：

- **A 派发**——工具调用 > 40 且 Agent 派发 0 次 ⇒ 判红；连续只读 > 15 次 ⇒ 判黄。
  派发数只认 `Agent` tool_use 块与 `subagents/agent-*.jsonl`，**`isSidechain` 恒为 0，不许用它数**。
- **B 数字**——回复里每个 ≥2 的数都要能回指当场读数，回指不上就是无源引用。
- **C 落盘**——声称改过的文件必须真在盘上且非空（0 字节产物是缺陷，不是通过）。

自检在 `~/.qoder-cn/tools/selftest_session_closeout.py`，6 个夹具每个都必须能证红；
**F5 是过度放行方向**，防的是"什么都报红"的恒红闸。
**夹具全过不等于闸有判别力**——闸改完要重跑并确认 F5 仍是 earned PASS。

## 分界——先看这张表，别凭直觉

| 环节 | 归谁 |
|---|---|
| 机械层：派没派成、通道死没死、催不催 | `subagent-dispatch.md` |
| 审稿通道的 brief/槽/收卷 | `isolated-reviewer-dispatch.md` |
| 判决资格、判决三态、发现分类 | `independent-review-triage.md` |
| 2 个以上独立任务怎么切片并行 | `superpowers:dispatching-parallel-agents`（不重做） |

**投递读数表、追催话术原文、派发 prompt 的三句要求**只在 `isolated-reviewer-dispatch.md` 里有一份，抄第二份就会两处各自漂移——需要时去那里取，不要在这里重建。

一句口诀（`subagent-dispatch.md` 持有）：**先探针、只催一次、第三次不做、判决不代写。**

## 三份共用的四条硬纪律

1. **判决类产物永不代写。** 编排者可以核事实、可以列已核清单，但判决的落笔必须在被派方那一侧。
2. **判决槽必须先预留、并把 dispatch handle 绑进去**，再派发。槽不存在就派发，收回来的东西无法归属。
3. **空交付只追催一次**，第二次仍空就停手并如实记 NOT_ASSESSED——不许第三次派发去"总能拿点什么"。
4. **每条 `path:line` 必须相对 run 根**，写绝对路径的发现会在仓库移动后集体失效，看起来很有据其实不可复核。

## 判决三态（`independent-review-triage.md` 持有，第三态是承重的）

`PASS` / `FAIL` / **`NOT_ASSESSED`**。第三态不是失败，是"没资格下判决"。把"没资格"读成"通过"是这个技能家族最贵的错误。空交付、陈旧判决、通道被截断而形状对不上——这三种都落 `NOT_ASSESSED`，不落 `PASS`。

## 自检——每条判据在什么真实情况下会红

本技能的判据几乎全是**否定式**的（"不许 X"），最危险的不是闸没写，是闸从来没被证明会响。首次在一条线上用之前，先在这三件事上各造一次红：

| 判据 | 什么情况下真的会红 | 红了长什么样 |
|---|---|---|
| 空交付只追催一次 | 被派方确实在跑、只是慢 | 第二次仍空 → 停手记 `NOT_ASSESSED`，而不是第三次派发 |
| 探针区分"通道死"与"任务形状被截断" | 通道活着但回的不是那个形状 | 探针读到通道通、形状对不上 ⇒ 落 `NOT_ASSESSED` |
| 槽位先预留并绑 handle | 先派发后建槽 | 收卷无槽可归 ⇒ 整份发现无处落，必须判不可用 |
| 相对 `path:line` | 发现里写了绝对路径 | 仓库一移，全批发现同时不可复核 |

**能红的最小验证**（不占额度）：造一个**必然空交付**的探针任务，跑它，第二次仍空后确认你停手而不是继续派；再故意让一次派发不先建槽，确认收卷被正确判为不可用。**这两条没跑红之前，不要相信任何一份"我复核过了"。**

## 外部依赖

`references/isolated-reviewer-dispatch.md` 引用 `agi-paper-pipeline` 工程内的 `PORT_NOTES.md`、`shared-references/qoder-reviewer-channel.md`、`tools/verdict_slot.py`、`gates/reviewer_identity.py`——**都不在本包内**，且该工程根会移动。

- 动手前 `stat /home/liuzewen/Projects/agi-paper-pipeline` 一次。
- 目标工程若已有槽位/闸的实现，**用它的实现**，不在别处重造一份真相。
- 路径失效就问用户当前根目录，不要凭记忆敲。

## Resources

- `references/subagent-dispatch.md`
- `references/isolated-reviewer-dispatch.md` + `references/FINAL_REVIEW_BRIEF.md`（brief 模板与示例）
- `references/independent-review-triage.md`
