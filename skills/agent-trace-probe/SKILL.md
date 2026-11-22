---
version: 0.0.0-local
name: agent-trace-probe
description: Use when someone claims a coding-agent or harness change will save tokens, cost, turns, or time and you must decide whether it is worth doing here; when asked to audit token/cost waste in past agent sessions; when evaluating an efficiency claim from a paper or tool, or a claim about an external model's price or a batch-API discount, in this environment. 触发词：省 token、省成本、值不值得做、可行性、GO/NO-GO、会话轨迹体检、成本优化主张、token 浪费、自检封锁、batch 折扣。
---

# Agent Trace Probe

## 核心原则

**任何「能省 X」的主张，先在已有轨迹上量它的前提成不成立，再决定做不做。**
判据在跑之前声明，跑完不许改。量不出来的东西写成「未测量」，不许用估算价冒充账单。

**闸必须拦得住东西。** 只打印警告、rc 恒 0、失败之后照旧把收益数字打出来的自检，等于没有自检。改完任何一道闸，都要跑一次「它能不能红」和「红了之后是否真的什么都不输出」。

## 什么时候用 / 不用

用：评估「某机制能省 token/成本」是否适用于本环境；给历史会话做成本体检；论文/工具的落地前验证；评估「换个更便宜的模型或 batch 通道能省多少」。

不用：一次性的小改动；没有轨迹数据可解析时（那就只能做理论估算，别假装是实测）。

## 流程

1. **先验前提，别先读方案。** 跑尺寸/频次分布：这个环境里到底有没有该机制要的原料？主张指向外部模型时，前提还包括「这个 provider 在本机存不存在」（见下节）。
2. **声明判据。** 写下来再跑：超过多少算通过、低于多少就 NO-GO。改判据 = 重跑。
3. **过自检关。** `--selfcheck` 现在是硬闸：可比子集上一致才放行，不一致直接 `rc=2` 并且**不产出任何 token/credits/成本/轮次数字、不写 JSON**。
4. **出报告。** 用 `references/report-template.md`，必须含「未测量清单」，并照实写出自检判定与漂移文件数。

## 自检三态（读两遍的闸必然抓到自己正在写的轨迹）

本工具量的是**自己所在会话**的轨迹，而自检要读两遍（原始计数一遍 + 解析器一遍，全量语料各约 40–70 s）。这期间别的会话还在往同一棵树里追加，所以「两边数不一样」默认是**漂移**而不是缺陷。

| 判定 | rc | 含义 | 该怎么办 |
|---|---|---|---|
| `PARSER_OK` | 0 | 可比子集上三项全一致（漂移照常放行，单独报文件数） | 继续用后面的数字 |
| `PARSER_BUG` | 2 | 可比子集上不一致 = 解析器真错 | 封锁；按输出的复现路径修 `load_trajectories` |
| `NOT_JUDGABLE` | 3 | 无一文件可比（全在漂移，或三轮未收敛） | 别猜解析器坏了 —— 先 `cp -r` 一份冻结快照再跑 |

关键：**指纹要打在两遍读的两端**，只打在「第一遍之前和之后」会漏掉解析那 40 s 里的写入，在真实语料上造出 `tool_use +3` 的假缺陷（踩过，详见 `references/traps.md` 第 10 条）。想按文件归因时别用 `sessionId` 分组 —— 主会话与 `subagents/agent-*.jsonl` 共用同一个 id，会造出 +6991 这种假归因。

## 必查口径（都真实踩过，详见 `references/traps.md`）

| 陷阱 | 症状 | 修正 |
|---|---|---|
| 一次响应拆成多行 | 轮次/请求数虚高约 2.3 倍 | 按响应 id 去重，不按行数 |
| 自动压缩边界 | 重放被高估数倍，结论反向 | 按压缩标记切段，重放只算段内 |
| token 流量 ≠ 钱 | "省 3% token"被当成"省 3% 成本" | 分开报；有 usage/credits 就用真值，cache 写入价拿不到就标未测量 |
| 数据范围不同 | 同一机制从「差得远」变「临界」 | 写明含不含 subagent 轨迹，各跑一次对照 |
| 自检把漂移读成缺陷 | 有会话在跑就永远 `PARSER_BUG` | 只比可比子集；未收敛判 `NOT_JUDGABLE` |
| 两把尺口径不同却卡等号 | 响应计数恒差 +1～+3，闸永久红 | 卡区间：全局唯一 ≤ 段内相加 ≤ assistant 行数 |

另外两条同样会翻盘：估算器选择（中文语料用 `chars/4` 会低估约 20%）；订阅制下按 API 等价价算出来的钱可能根本不存在。

## 外部模型 / batch 通道的成本主张

这类主张的**前提不在轨迹里**，轨迹量不出「这个模型在本机能不能用」。按顺序过，任何一步没过就停在「未测量」，不许往下算钱：

1. **身份** —— `python3 scripts/provider_probe.py --match <模型名>`，读本机 `settings.json` 的 `providers`，在 provider 名 / baseUrl / model id 三个字段里找子串。三态各有说法：命中（rc=0）才算有承载物；`NOT_FOUND`（rc=2）就直说「本机没有这个 provider」；`NO_CONFIG`（rc=3）是配置读不出来，**不许升格成「没有这个模型」**。真实案例与「文档口径 / 账户可用 / 本机可调」三层怎么分写，见 `references/traps.md` 第 12 条。
2. **无计费探针** —— 先发一次不可能产生费用的最小请求（列表/健康检查类端点，或 1 token 的探测），确认这个通道在本账户真的可用。文档存在 ≠ 账户可用。
3. **价格** —— 单价只接受两种来源：当日抓取的官方价目页（注明抓取时间和出处），或账户里的真实账单。二者都没有 → 只能给「假设价 + 敏感性表」，并在结论里写明这是假设。
4. **折扣能不能落在你身上** —— batch 类折扣通常绑着账户状态、限流、格式约束（如必须 JSONL 上传、结果窗口有时限）。文档写了约束不等于实测满足，未验证的约束一律进「未测量清单」并标影响方向。

口径纪律：「文档参数」和「本机实测」永远分栏写，不许合并成一个结论数字。

## 工具

```bash
cd scripts
python3 replay_probe.py --selfcheck; echo rc=$?   # 先看判定与 rc，rc≠0 就别再看后面的数字
python3 replay_probe.py --usage-check            # 轨迹里有 usage/credits 就用真值
python3 replay_probe.py --sweep                    # 阈值 × 保留全文次数 的敏感性
python3 replay_probe.py --paths '日志/*.jsonl' --threshold 10240 --json out.json
python3 adjacent_action_probe.py -v                # 变更→命令的相邻动作占比与可省轮次
python3 provider_probe.py --match <模型名>; echo rc=$?   # 外部模型主张的第一道门（0 命中 / 2 未命中 / 3 配置读不出）
python3 ../tests/test_probes.py                    # 改过脚本就跑，44 项断言（含封锁闸与密钥打码的正反例）
```

全量语料上 `--selfcheck` 约 1–2 分钟（可能要重解析一轮才收敛）。没跑 `--selfcheck` 就直接 `--json` 会在 stderr 提示「数字未经把关」——那只是提醒，不是放行。

默认数据源是 Qoder 会话轨迹，**递归**匹配 `~/.qoder-cn/projects/**/*.jsonl`（含 `subagents/agent-*.jsonl`）。范围会改变结论，报告里必须写清含不含 subagent，并各跑一次对照。换 harness 时主要改 `load_trajectories` 一个函数，改完先跑 `--selfcheck`，再跑 `../tests/test_probes.py`。

## 别只验一个假设

问你「A 能省多少」时，顺手看**最大项在哪**。实测里最大的浪费常常不是被问的那个机制：附件/reminder 每轮重注入、thinking 重放、缓存未命中，量级都可能更大。找到最大项再回答，哪怕答案不是他要的那个。

## 红旗（出现即停）

- 还没跑分布就先算收益 → 回到第 1 步
- 只有一个数字，说不清它的口径（按行还是按响应？含不含段外？）→ 口径没定
- 判据是在看到结果之后才定的 → 重跑
- 把「token 比例」直接写成「成本比例」→ 分开报
- 自检报了不一致，就直接去改解析器 → 先按 mtime 分桶：冻结文件差 0、活跃文件差非 0，那是漂移，改闸不是改码
- 把「闸打印了警告」当成「闸拦住了」→ 必须验 rc，并验失败路径下收益数字是不是真的 0 行
- 自动推荐/上一轮报告里给的差值数字与现场复现不一致 → 当假设回一手源重算，别照抄它的因果结论
- 把「我没搜到」写成「这条主张无法核实」→ 搜索根必须含会话自己的轨迹文件（`~/.qoder-cn/projects/<项目>/<会话id>.jsonl`），只 grep 工作目录不算搜过
- 把「官方文档写了」写成「本机可以用」或「价格就是这样」→ 三件事分栏，文档口径要注抓取日期
- 结论里没有「未测量」清单 → 补上
