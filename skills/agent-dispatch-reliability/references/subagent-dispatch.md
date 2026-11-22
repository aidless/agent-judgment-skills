---
runbook-of: agent-dispatch-reliability
former-skill-name: qoder-subagent-dispatch-reliability
note: 本文件是 agent-dispatch-reliability 的 runbook，不是可激活技能；本 frontmatter 只保留历史指针与工具声明，name 字段已移除。
description: 除审稿外的一切子代理／独立会话派发（Agent 工具、create_chat_session）的可靠性阶梯——先判该不该派、探针区分通道死与任务形状被截断、停手后的三档去处、跨族性质的正确说法。分界，审稿与终审派发走 isolated-reviewer-dispatch（它另持有 prompt 三句、追催话术原文和投递读数表），资格判定与发现分类走 independent-review-triage。Trigger phrases include 派发返回空、subagent 没有交付、再发一次试试、这个活该不该派、通道是不是死了、换 transport。
allowed-tools: Read Bash Agent mcp__builtin__create_chat_session mcp__builtin__wait_chat_sessions mcp__builtin__read_chat_session
metadata:
  version: "0.2"
  evidence-root: /home/liuzewen/Projects/agi-paper-pipeline
---

# Subagent / session dispatch reliability

## Overview

只管三件事——**该不该派、派出去有没有真的发生、没发生时怎么停**。

一句口诀：**先探针、只催一次、第三次不做、判决不代写。** 投递读数、追催话术原文、派发 prompt 的三句要求**不在本技能里**，见 §2/§3 的指针——它们已有唯一持有者，抄一份到这里就会两处各自漂移。

## 分界——三技能撞同一个"空返回"触发词，先看这张表

| 场景 | 用哪个 |
|---|---|
| 派的是审稿／终审／判决，要写 brief、预留判决槽、收卷校验 | `isolated-reviewer-dispatch` |
| 判谁有资格审、发现怎么归类、三态语义 | `independent-review-triage` |
| 其余派发（调研、取数、审计、改码），或"这活到底要不要派""通道是不是死了""还要不要再发一发" | **本技能** |

同一次派发两条链都要走时——本技能只占**派发前**（§0/§1）和**派发失败后**（§4）这两段；prompt 三句、追催话术、投递读数表以 `isolated-reviewer-dispatch` 的 §3/§4 为准，本技能不复述。

目标仓库若已有槽位/闸的实现，**用仓库的实现**，不在别处重造一份真相。

## 0 先判该不该派（最省的一次重试是根本不派）

- **单文件活、几行改动、一次读取 ⇒ 不要派**，直接在主上下文做。派发的收益是**上下文隔离**，代价是交付率。
- 只有**判决类角色**（审稿、终审、裁定某个候选能不能上）需要隔离。修订、改写、跑脚本这类 **executor 工作自己做完是合规的**，不构成 self-review（`PORT_NOTES.md:101-103`、`:423`）。
- 派之前先答一句——**"我要的是它的独立性，还是它的劳力？"** 只要劳力就别派。

## 0.5 长任务不切子 agent ＝ 长目标做不好的直接机制（09-27 实测）

**症状（09-27 复测，本会话可复核）**：整份 transcript 1578 行、**298 次 tool_use，其中 Agent 派发 3 次**（盘上证据＝`<session>/<sid>/subagents/agent-*.jsonl` 有 3 个文件）。**上一版这里写的"1192 条消息、230 次 tool_use、派发 0 次"整条作废**：它数的是一个盘上不存在的路径，而且把 `isSidechain` 当成了派发标记——**该字段在真实 transcript 里恒为 0，一条都没有**，照它数必然得出"从没派过"的假零。派发数只认两处：`Agent` 的 tool_use 块，与 `subagents/agent-*.jsonl` 的实体文件。真正的症状不是"从不派发"，而是**派发 3 次之后仍是 202 次 Bash 的单线程主体，最长连续只读段 47 次**——查得太久、下手太少。

**判据**——出现下面任一条就**必须**停下来切，不许"等做完再派"：

| 读数 | 阈值 |
|---|---|
| 本任务已用工具调用数 | > 40 |
| 连续 Bash 调用（没有一次读盘上的计划/进度载体） | > 15 |
| 同一问题域已查了 | > 3 个不同根目录仍无结论 |
| 会话上下文已触发"部分加载"警告 | 任意一次 |

**切法**——两种，择一：

- **有 2 个以上互不依赖的域** ⇒ 走 `superpowers:dispatching-parallel-agents`（一域一 agent，同时发）。
- **只有一个长序列（多步/多轮审计/多文件体检）** ⇒ 走 `superpowers:writing-plans` 先落一份可续跑的计划文件，再按计划推进；每完成一档就把进度写回文件，**这个文件是跨会话的续跑点**。

**不许拿"我上下文还能装下"当豁免理由**——那正是判据失效时的自我合理化。豁免只有一个合法形式：写下"为什么这个任务不可切"的具体理由（单文件、依赖前一步输出、改不可回滚），不是"感觉不需要"。

**自检**：跑 `python3 ~/.qoder-cn/tools/session_closeout.py`（A/B/C 三道，缺一即不合格，自带 NOT_ASSESSED 第三态）。**不要手数派发**——`isSidechain` 恒 0，数它等于数一个恒零；闸读的是 `Agent` tool_use 块与 `subagents/` 目录。自检脚本在 `~/.qoder-cn/tools/selftest_session_closeout.py`，6 个夹具每个都必须能证红，**F5 那格专防"什么都报红"的恒红**。

## 1 探针先行——区分"通道死"与"任务形状被截断"

正式派发前先发一发 trivial 探针，prompt 只需回一个固定串（例如 `PROBE_OK`），不读任何文件。

| 探针 | 正式任务 | 结论 | 下一步 |
|---|---|---|---|
| 空 | — | 通道死 | 换 transport 或走人工档，**别改措辞** |
| `PROBE_OK` | 空 | 任务**形状**被截断 | 直接进 §4，**不进**"改措辞重试"分支 |
| `PROBE_OK` | 有产物 | 正常 | 结束 |

为什么归因到形状而不是措辞——实测 3 次空返回里有一发是**故意收窄过**的（原文 `one deliberately tightened`），同样空（`PORT_NOTES.md:95-99`）。已记录样本里**收窄措辞没有救回过一次**。探针绿而正式任务空 ⇒ 再收窄也是同一形状，别浪费第二发。

## 2 派发时的三条要求（指针，不复述）

三条要求由 `isolated-reviewer-dispatch` §3 持有——当轮必须交出产物、先写骨架再分析再覆盖、prompt 只带路径。**该处同时是收益读数的持有者**，所以本技能只补它没有的那一条：

> 探针绿而正式任务空时（§1），**不要改动这三句的措辞**——要换的是任务形状（拆成单文件、或主上下文自己做），不是措辞。

## 3 只追催一次（指针 + 停手判据）

- 回执不是完成——`create_chat_session` 的 `sessionId`、`Agent` 的 `Agent execution completed` 都只说明发起或结束；**产物只认落盘的文件**。
- 固定话术原文与全部投递读数（空返回、首 turn 停顿、追催救回率、连试三轮）见 `isolated-reviewer-dispatch` §3/§4。**改数只改那一处。**
- **第三次尝试在已记录样本里没有回本过（截至 2026-09-26 的读数，不是定律）。** 想"再发一次"时，先看那处读数有没有新增；没有就别发。
- 催完仍空 ⇒ 进 §4。

## 4 停手后的三档去处（本技能持有排序）

1. **如实登记"没发生"**——判决槽留空、状态记未交付／`NOT_ASSESSED`（三态语义归 `independent-review-triage`，本技能不重定义）。空槽是"这次测量没发生"的正确记录，不是待清理的脏数据（`PORT_NOTES.md:182-184`）。
2. **换 transport**——`Agent` ⇄ 独立会话。这只换**一次失败抽样**；两条通道都在同一 harness 内、**同族**，所以**都不构成跨族证据**——要跨族只能走第 3 档。换过去仍走 §2、§3，不是新一轮重试。
3. **人工／外部档**——把 brief 生成成一个可直接粘贴的文件，**把被审文档连行号一起内联**——窗口外的模型不会自己数行，而判决里每条引用都要回指到具体行（`PORT_NOTES.md:115-124`）。收回后注明 transport 与档位。

## 5 判决类产物永不代写

催完仍空 ⇒ **不许自己替它写那份判决**。自己写＝自证，正是这套派发机制存在要防的假绿（`PORT_NOTES.md:108-113`）。允许做的只有把该阶段留在未验收态，走 §4。

## 诚实边界（引用本技能时带上）

- "通道死 / 形状被截断"这个二分只有**一次**探针读数支撑，是一次可用诊断，不是已固化的判别式。
- 本技能的处置阶梯建立在**个位数观察**上（投递读数及其分母由 `isolated-reviewer-dispatch` §3/§4 那一处持有，本技能不重述），来自 2026-09-25/26 单一仓库，**N 很小**，不外推到别的 harness 版本；换版本先重跑 §1。
- §2/§3 指向的读数**归另一个技能持有**——用之前先去核那处有没有更新，别拿本技能的转述当现值。

## Resources

- 一手证据——`/home/liuzewen/Projects/agi-paper-pipeline/PORT_NOTES.md`（行号见上文）、同目录 `shared-references/qoder-reviewer-channel.md`。**引用前先 `sed -n` 复核它们还在**，行号会随仓库移动。
- 指针目标——`isolated-reviewer-dispatch`、`independent-review-triage`。这两个技能会被并发会话改写，**所以按节名指，不按行号指**。
