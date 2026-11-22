---
version: 0.0.0-local
name: multi-transport-unreachability-check
description: 判定「公网数据拿不到」之前必须实测至少两条独立通道——单条通道失败只证明那条通道失败，不证明数据不存在。适用场景是往偏差表、blocker 清单、readiness 板、交付文档或任何结论里写「拿不到 / unreachable / blocked / needs credential / 无法访问 / 换出口」的那一刻，以及首次遇到 403、ChallengeRequiredError、captcha、人机验证、fetch failed、连接超时、DNS 解析不了、限流、取不到数据时。做法是先枚举并实测至少两条独立通道（裸 HTTP / WebFetch / 内置浏览器 / 镜像站），每条落下 transport、url、http、content-type、信封键、解析条数、verdict、时刻，并按载荷形状而非状态码判成功。
---

# 判定「拿不到」之前的通道闸

## Overview

一条通道失败是关于**那条通道**的陈述。把它写成关于**这个世界**的陈述，就是本 Skill
要拦的错误——这类错误的代价是它会被抄进偏差表、交付文档和 blocker 清单，然后被下游
当成事实引用。本 Skill 只管**凭什么说「拿不到」**；怎么把数据拿回来是
`browser-fetch-past-bot-challenges` 的事（见第 6 节分界表）。

## 1. 闸：枚举 → 实测 → 才准写字

要写「拿不到」之前，按顺序做完三步：

1. **枚举通道。** 通道清单要现读，不要凭记忆默写。常见几条：裸 HTTP（curl / python /
   语言 SDK）、WebFetch、内置浏览器、node-repl、仓库或这台机已配好的镜像站与代理。
   枚举了没实测的通道不算数。
2. **每条通道单独实测一次。** 同一个 URL 可以换不同通道各打一次。
3. **过闸条件**：≥2 条**已实测**的独立通道，其中至少一条拿到了目标记录。

只测了一条 ⇒ 不许写「拿不到」，只许写「这条通道没拿到」。

**「独立」要显式判定，不是默认成立。** node-repl 与本机 python 很可能共用同一个出口，
把它们算成两条会凑够闸而一条新的路都没试过。判定不了就在记录里标
`same_egress_as: <哪一条>`，让它显白，而不是让它冒充独立证据。

## 2. 记录形状：每条通道落这些字段

| 字段 | 含义 |
|---|---|
| `transport` | `bare_http` / `webfetch` / `browser` / `node_repl` / `mirror` |
| `url` | 实际打的那个 URL，端点级完整 |
| `http` | 状态码（拿不到就写 null 并给 transport_error） |
| `content_type` | 响应头实测值 |
| `envelope_key_present` | 你要的那个顶层键在不在 |
| `n_parsed` | 真解析出来的条数 |
| `verdict` | 该通道的结论 |
| `measured_utc` | 测量时刻 |

矩阵要**逐端点**跑，不是逐主机。同一个 API 主机上，一个路径 200 真 JSON、隔壁路径 403
是常态；只测主机名会同时冤枉它和替它开脱。

`probed: true` **本身不是证据**——证据是上面这八个字段。一个只写
`probed: true` + 一句散文的 blocker 行，等于没量。散文结论要由矩阵现算，产物里
标明「当下形状由 <矩阵路径> 现量，别引用这句散文」。

## 3. 结论句的文法

只有「这 N 条通道、这些 URL、这些时刻、这些状态码」才配叫 `unreachable`。`blocker_kind`
只取这四档，每档都要写明它**证明了什么、没证明什么**：

| `blocker_kind` | 证明了 | 没证明 |
|---|---|---|
| `bot_challenge` | 这条 HTTP 通道被挑战页挡住 | 别的通道也过不去 |
| `needs_credential` | 缺凭据 | 数据源本身有没有这批数据 |
| `network_blocked` | 这条网络路径 DNS/路由不通 | 换个出口是否通 |
| `unverified` | **没过闸**，什么也没证明 | —— |

**「换出口」不在四档里。** 它是一个待试的假设，不是判决。写「换出口不一定有用」而实际
只测了一条通道，等于用一条测量的结果否掉一个没试过的方案——这个方向同样越权，
只是错在另一边。

判定档位里没有「已确认不可达」这一档。真的试过多条独立通道、每条都各自有据可查地失败，
写下的仍然是那几条通道各自的失败，不是数据的属性。

## 4. 通道成功 ≠ 数据可用

两条实测过的坑：

- **跨源 fetch 被 CORS 挡**——不要在页内 fetch，直接 `navigate` 到那个 URL。成功过，
  失败过也要各自记。
- **大文件被浏览器拒**——换专用端点（dataset viewer / datasets-server 这类），
  或换镜像站（本机实测 hf-mirror 能 curl 下一个几百 MB 的文件，而 huggingface.co
  本机直连是 curl 超时）。

判据是**信封键在不在、目标记录在不在**，不是状态码。`200` + `application/json` +
顶层根本没有 `notes` 键 ⇒ 是失败不是空；缺键一律记成 transport 失败。
只有「格式对、键在、数组为空」才是真的零条。

通道通了而记录仍缺，要记成**缺数据**，不能折回通路结论——那是两个不同的问题。

## 5. 两条取证姿势（本轮实测，可直接抄）

**判成功看载荷形状，不看状态码。** 一次实测：两个 API 主机都回 `200`、
`state=ok`，而 `body_head` 是 `<title>Verifying your browser | OpenReview</title>`。
只看 `http == 200` 的探针会给它判 `api_open`；同一个探针下一次跑就改判
`api_challenge_page_200` 并逐端点展开。**同一把尺给出两个答案，就是尺不够的信号。**

**挑战与限流是两回事，判据看额度头。** 实测 403 带着
`ratelimit-policy: 180;w=60` 与 `ratelimit-remaining: 162`——额度几乎没动就仍被拒，
那是挑战不是限流。纯 sleep 对挑战无效（t+0s 与 t+12s 都被拒），过一次 challenge 页
立刻恢复。恢复姿势细节归 `browser-fetch-past-bot-challenges`。

## 6. 与 `browser-fetch-past-bot-challenges` 的分界

两个 Skill 会同时被同一批词触发（403、人机验证、取不到数据）。分工不许漂：

| | 本 Skill | `browser-fetch-past-bot-challenges` |
|---|---|---|
| 管的时刻 | 动手取数**之前** | 卡住**之后** |
| 问题 | 凭什么说「拿不到」 | 怎么把它拿回来 |
| 产出 | 通道矩阵 + `blocker_kind` 档 | 恢复阶梯、challenge URL、分页、四档计数、落盘分块 |
| 判据 | ≥2 条独立通道已实测 | 载荷形状 + 记录类型在不在 |

它已经写着那句「bot check 是关于出口的陈述，不是关于数据的陈述」；本 Skill 是它的
**前置闸**，不是替代品。要恢复去找它，要下判决先过这里。

## 遗留

本 Skill 不带脚本是刻意的：内置浏览器那条通道脚本驱动不了，node-repl 与本机 python
可能共用同一出口，一台半盲的仪器跑出来的「都试过了」比没跑更危险。要落盘的是
**记录形状**（第 2 节那八个字段），不是一台替你去打的探针。