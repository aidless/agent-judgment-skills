---
version: 0.0.0-local
name: kaggle-landed-row-identity-audit
description: 花票之前和之后都在用的落地行身份可接性量具——现读 `kaggle competitions submissions -c <slug> --csv`，用 csv 解析器读行（description 里有引号内逗号），先过表头与 status 列形状闸（读不到＝RECEIPT_UNREADABLE 第三态，不等于"没落地"），身份素材只取键名声明 md5/sha256/digest 的字段、≥12 位十六进制、纯数字（提交 ref）一律排除，把每一行判成四档（实测摘要可接／自述摘要可接须先复算／只对上臂名／一行都不接），并把这一档当作 B=PASS 的落地锚闸（只有价、只有预测带不许抬绿）；再审计待发命令的 -m 带没带可接身份，缺的生成幂等 rider（只补声明过且与现算相符的摘要，对不上写 MISMATCH），发之后用该线自己登记的 decision_rule 出判决。Trigger phrases include 落地那一行能不能接回、这张票买不买得到可读行、榜上没有一行对得上、strong=0、自述摘要和实测摘要要分开吗、-m 里到底该写什么、rider 要不要补、发完这一行怎么判、回执读不到。不用于判决今天能不能发与这发买到什么（kaggle-line-operations）、按下写键之前那 60 秒的七道闸（irreversible-platform-write-precheck）、把 CHANNEL_UNPROVEN 的线补成命令卡（kaggle-send-channel-card）、归因能不能记在某个变量头上（那条线自己的归因尺）、判据被改过之后要不要信（verify-criterion-change-before-trusting-it）。
---

# 落地行身份可接性审计

## Overview

榜单上的一行只有两样东西带着"这是哪份字节"的证词——平台自己记的 `fileName`，和发的时候你写进 `-m` 的那句话。
本技能把「这一行能不能接回注册字节」做成一台有第三态的量具，同时管两头：**发之前**用它决定这张票值不值得花，
**发之后**用它决定这个数能不能被引用。全程 0 发、0 额度消耗；判决形态是四档 + 两个非判决态，不是布尔。

## 边界（按这张表分工，别在本技能里重做）

| 诉求 | 用哪个 |
|---|---|
| 这条线今天能不能发、这发买到什么、墙值多少 | `kaggle-line-operations` |
| 按下 submit 之前那 60 秒（授权、额度、push 可逆性、载荷对模板复算） | `irreversible-platform-write-precheck` |
| 某条线被判 `CHANNEL_UNPROVEN`，要补出可执行命令卡 | `kaggle-send-channel-card` |
| 分数差能不能记在某个变量头上（配对与归因） | 那条线的归因尺 |
| **落地这一行的身份能不能接回、接回来了该怎么判** | 本技能 |

## 第 0 步 定底物与币种

身份素材只存在于两列——`fileName` 与 `description`。以下都**不是**身份：`ref`（纯数字个体号）、
文件名里猜的版本号、内核版本号、CRC 补齐位。币种是"某一行 ↔ 某一份注册字节"，不是"某一行 ↔ 某个分数"。

## 第 1 步 读数，先过形状闸

```
python3 scripts/landed_row_audit.py rows --slug <slug> --prereg <cand_..._preregistration_*.json>
python3 scripts/landed_row_audit.py rows --receipt-file <已落盘的回执.csv> --prereg <同一份预注册>
```

- **必须用 csv 解析器**。ARC 真事故：`description` 里有引号内逗号，按逗号裸切会让整行错位——
  实测少一行、`status` 读成残片、分数读成 `None`。而且这种错是**逐行的**：没内嵌逗号的那行照样切对，
  所以整表看起来"基本没问题"。
- 表头没有 `ref` ⇒ `NO_HEADER`；首行 `status` 不以 `SubmissionStatus.` 开头 ⇒
  `COLUMN_PROOF_FAILED_status_column_not_submission_status`，整表判读不到。**字段名会骗人，只有值形状能证列位。**
- `RECEIPT_UNREADABLE` 与 `NO_LANDED_ROWS_line_never_submitted` 是两回事：前者是尺坏（rc≠0、超时、表错位），
  后者才是"这条线从没发过"。把前者写成后者，等于用一次网络故障否证了一次发货。
- 唯一联网路径是显式 `--slug`；日常核证优先读已落盘的回执文件。

## 第 2 步 抽身份素材（三条收紧 + 第四档）

```
python3 scripts/landed_row_audit.py precheck --cmd '<整条待发命令>' --prereg <预注册> [--payload <字节>] [--arm <臂名>] [--rider]
```

1. **只取键名声明身份的字段**（`md5*`／`sha256*`／`digest*`／`identity*`／`token*`）。对整份 JSON 抓正则
   造出过 4/8 线的假阳性——提交 ref、CRC 位、内核版本号都是合法十六进制串。
2. **纯数字一律排除**（`56356853` 是合法十六进制，但它是个体号）。
3. **短于 12 位丢弃**（CASMI 那条 `script_md5 fba9626596` 只有 10 位，多行多线之间会撞）。
4. **第四档 自述摘要**——命中的摘要由 `self_asserted_*`／`declared_*` 这类字段声明时，它只证明"载体这么写"，
   不证明"发出去的字节就是它"。单独一档，**永不与实测摘要混用**（KAGG 那行就是这么被逼出来的）。

比对要**双向前缀兼容**——预注册常写 32 位全 md5，`-m` 只带 16 位前缀（真件：
`c7dc2d9f7b7a9024` ↔ `c7dc2d9f7b7a9024c63ef195ce3b85b6`）。地板是 8 位：登记侧只剩 7 位重合不算命中。
每个命中都要印出**是哪个字段声明的**——`payload md5` 能证明"被打分的是这份字节"，`notebook_md5` 只证明"是这一版内核"。

## 第 3 步 四态判决（+ 两个非判决态）

| 状态 | 含义 | 这个数能不能被引用 |
|---|---|---|
| `JOINABLE_by_measured_digest` | 行里带实测摘要，且与声明前缀相符 | 能，落地锚成立 |
| `JOINABLE_by_self_asserted_digest_recompute_before_quoting` | 命中的是**自述**摘要 | 先复算，复算前禁止引用 |
| `JOINABLE_by_arm_name_only` | 只对上臂名 | 弱——不许当配对引用 |
| `ROW_CARRIES_NO_REGISTERED_IDENTITY` | 有行、有素材，一行都不接 | 这张票买不到可读行 |
| `NOT_CLASSIFIABLE_identity_material_too_thin` | 素材本身太薄（无摘要且臂名记号 <2） | 不是判决，先补登记 |
| `RECEIPT_UNREADABLE` / `NO_LANDED_ROWS` | 尺坏 / 从没发过 | 分开写，别互相顶替 |

没有出处的 `JOINABLE` 不算判决——`evidence` 必须带命中的那个素材和它的声明字段，否则这条判决接不回任何字节。

## 第 4 步 落地锚闸（B=PASS 的门槛）

条款 B 的主语必须是**榜上已经存在的一行**。两个方向的错都真犯过：

- 假 FAIL：把 `predicted_delta_high < 0` 折成"已否证"，而那条臂**从未落地**——预测带不是榜面行。
- 假 PASS（更贵）：`OWN_GATE_PLUS_LANDED_ANCHOR_PRICE` 这类 PASS 态里的 "landed" 指的是**锚**（对照那一行），
  不是候选。只有价、没有候选行，也能被折成 B=PASS。判据：`injection_price_only_row_cannot_turn_B_green`
  必须红（合成行带分数、无任何身份素材 ⇒ `NO_LANDED_ROW_CARRIES_ANY_REGISTERED_ARM`）。

方向未知的线**不许冠 best**——真事故：一律 `max(scores)` 把 AIE 最差那发 0.231 报成最好（真值 0.153，
分数＝误差），落地 0.20 就被读成"改进"，代价是一句错 GO。方向缺省时只印两端极值。

## 第 5 步 发之前审计 `-m`，缺的生成 rider

| 状态 | 下一步 |
|---|---|
| `WILL_LAND_joinable_by_digest_in_this_command` | 这一行发出去就读得回，票可以花 |
| `WILL_LAND_digest_in_message_matches_nothing_declared_or_on_disk` | 摘要形状在但对不上任何声明 ⇒ 先修登记 |
| `WILL_LAND_weak_arm_name_only_do_not_quote_as_paired` | 只能买到弱读数，事先说清 |
| `WILL_LAND_NOT_JOINABLE_ticket_buys_untraceable_row` | 这张票买不到可读行 ⇒ 别花 |
| `CANNOT_JUDGE_NO_-m_flag_in_command` 等 | **我的尺读不到**，不是"世界没写"，先去读整条命令 |

rider 三条纪律（`--rider` 生成的那一条）：

- **幂等**——先剥掉旧的 `| RIDER …` 再按当前声明/现算重生成。真事故：ARC 安装器重跑一次就叠出三段
  一模一样的 RIDER，而那条命令今天只有 1 张票。带 RIDER 的命令再喂进来必须得到同一条消息。
- **只补声明过且与现算相符的摘要**——优先用声明那把尺（`md5` 或 `sha256_16`），因为落地锚按声明摘要去接。
- **对不上就明写**——现算与声明都不符 ⇒ `MISMATCH`；字节取不回（内核通道／路径不在盘上）⇒
  `UNRECOMPUTABLE(kernel_or_absent)`。绝不留空，也绝不硬造一个新数字冒充身份。

## 第 6 步 发之后，用该线自己登记的 `decision_rule` 出判决

```
python3 scripts/landed_row_audit.py adjudicate --rule rows_diff_over_n --new 0.77990 --base 0.77751 --n-rows 418
```

临场重新论证"这行该怎么判"正是失误来源。四种形状各自带一条"会翻绿"和一条"**必须不许翻绿**"的注入：

| 规则形状 | 判决线 | 必须不许翻绿的那一格 |
|---|---|---|
| `rows_diff_over_n`（Titanic，分＝整数行/n） | 一步就是 1 行 | 不足 1 行 ⇒ `B_TIE`，别叫噪声；`None` 分 ⇒ `NO_SCORE_YET`，**不许拿行龄当时延** |
| `step_quantised`（Gemma，离散步长） | 超过半个步长才裁方向 | σ 没量过 ⇒ 一律打 `weak_no_sigma` |
| `same_day_floor`（KAGG） | 同一个 UTC 日且 \|Δ\| 超当日同字节底 | 跨日 ⇒ `NOT_A_TEST`，不许声称 B；底内 ⇒ `BOARD_HAS_NOT_VOTED` |
| `bar`（TFB／ARC 对照线） | 与登记的对照分比一条线 | 恰好等于 ⇒ `AT_bar_level_only`，只是水平不是改进 |

## 收尾必报

一行写清对平台的**净影响**——`N 发 / 额度消耗 M / 榜面是否变动`，0 就明说 0。
逐线报数用四档计数：`strong=?_self_asserted=?_weak=?_none=?`（09-27 闸口的真数是 strong=0、8 线全
`NO_LANDED_ROW_CARRIES_ANY_REGISTERED_ARM` 或弱档，把它报成"能判"就是一句错 GO）。

## Resources

- `scripts/landed_row_audit.py` —— 纯 stdlib、自包含。`--selftest` 打在合成行上（不读盘、不读网），
  `--prove-red` 对每道闸做一次"拆掉它就会出现假绿"的变异。**验收判据是回执里 `red` 为空且
  `dead_gates` 为空**，不是退出码。本会话现测 51 条自检全绿、10/10 道闸承重。
- 本机同期还活着四台同源仪器（`b_landed_anchor_watch_0927.py`、`send_identity_rider_audit_0927.py`、
  `post_send_reader_0927.py`、`fire_time_preflight_0927.py`，本会话实跑自检 16/14/18/21 条全绿）。
  它们由并发会话维护，**引用前重跑一次 `self_test()`**，别默认没变。
- 三条别省的核对：新加一档状态要验"每行都落进某个桶"；`except` 把读失败吞成 `None` 时完整性闸仍要判缺；
  同一判据若有两份实现要互检，破坏例只准坏一份。
