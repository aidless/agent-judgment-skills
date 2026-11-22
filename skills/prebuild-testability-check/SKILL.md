---
version: 0.0.0-local
name: prebuild-testability-check
description: 零机时前置可判定性检查——在花掉一发额度、一格机时、建一支联合臂或给未 resolved 的候选升档之前，先用盘上载体算清楚"这一发到底判不判得开"。三件事：①两腿必须同币种同尺才能相加（ABS bank 与 REL me−rival、revenue 侧与 paired bank 分家 ⇒ 不同即 CURRENCY_MISMATCH，且在任何算术之前返回）；②所需交互项 = 目标 − 两腿之和，只跟本机真量到的交互项比（无载体就报 None，不许凭空常数），SE 带 ρ=−1/0/+1 三端全印、判决取悲观端；③n=(z×sd/目标)² 与面板 MDE 都算，再把 MDE 按阶梯档底（禁插值、平均价不许冒充当边际价）换成"占缺口百分之几"＝决策单位下的可探测底线；升档线必须从参照载体自己的 CI 宽度现推，线大小的效应落在现有 CI 之外即 RULED_OUT_AT_EXISTING_N，并当场写下"撤回那句机时 GO"。缺件一律 INSTRUMENT_GAP＋rc=3；判据配 --selftest（对表载体值）与 --prove-red（符号/分母/币种/凭空常数/缺件五类）。Trigger phrases include 判不判得开、这发值不值得跑、两腿相加、合成一臂、加样本能不能过线、升档线、MDE、要多少格、这个剂量看不看得见、要机时前先算。不适用于盘上有没有（census-before-recommending-a-build）、这一格给哪条线（cross-line-resource-tradeoff）、今天发不发（kaggle-line-operations）、通用仪器卫生与注册验收（decision-instrument-protocol）。
---

# 建造／机时之前先算判不判得开

## Overview

"要不要跑这一发"之前还有一问没人问：**这一发跑完，它被要求判的那件事判得开吗**。判不开时，跑它是花钱买一个注定 UNRESOLVED 的格子，不跑它反而是一个能被引用的判决。

本技能把这类问题固定成三个模式（additivity / pricing / escalation），零机时、零写入、只读盘上已有载体，输出一个带 `consequence` 的判决。它是 `decision-instrument-protocol` 的**子类型**——母协议管"怎么造一台判定型仪器并登记"，本技能只管"在花钱之前那一台该问的算式与判据"。卫生规则（对表、留格、注册、验收链）一律继承母协议，不在本文重复。

本技能**永不产出 GO**。它能撤回一句机时／发货请求（KAGG 那晚三台原件各撤回一次：联合臂、胡萝卜腿、cand_W 升档），能不能发仍由用户点名。

## 何时必须走这一遍

- 有人提议把两支各自量过的腿合成一臂（"1+1 应该更多"）。
- 有人为一支未 resolved 的候选要更多格／更多种子（"再加样本就能过线"）。
- 一个剂量将被拿去和"缺口"比，但它从没被换算进决策单位。
- 一句机时／额度 GO 请求正摆在面前，而你还没算过 `n_needed`。
- 升档线、阈值、bar 是从记忆里敲出来的一个数，而不是从某份载体的 CI 宽度推出来的。

以上任一条成立时，**先跑本技能再谈花钱**——它比一发模拟便宜三个数量级。

## 六步

### 步 1 · 声明只读面与底物

产物里显式写 `read_only`、`kaggle_writes: 0`、`sim_machine_minutes: 0`、`ran_at_utc`。每个输入数都要能被指回一份载体文件；指不回去的数不进算式。机时估算只准按"参照跑的格数线性外推"报，并写明是假设；负载机器的价若本轮无载体，写 `NOT_CARRIED`，不许用散文里的印象数顶上。

### 步 2 · 币种闸先于算术

两腿的 `currency` 字段必须逐字相同才能相加。不同侧（绝对 bank 与相对 me−rival、revenue 拆账与 paired bank）⇒ 立刻返回 `CURRENCY_MISMATCH_currencies`，**在任何求和之前**。要合侧必须显式折算并写下折算假设；没折算就不许出动作建议。

跨轴同理：钱那一侧的剂量不许被换算成强度那一侧的分数。两轴方向不一致时，**那个不一致本身就是发现**，不是要平均掉的毛病。

### 步 3 · 所需交互项只跟量到过的交互项比

```
I_needed = target − sum(legs)          # 让联合预测转正所需的交互项
ratio    = I_needed / max(本机实测的正向 interaction)
```

`ratio < 1` 才谈得上"可加是这台引擎的常态"。分母只能来自真做过两因子拆账的臂；一个都没有 ⇒ `largest_positive: None` ＋ 判决落 `NOT_COMPUTABLE`，**严禁凭空造一个先验常数**。SE 因 ρ 未测而三端全印（|se_a−se_b| / hypot / se_a+se_b），判决取悲观端，并在 `arithmetic` 里写清 ρ 为什么没量（两面板共享同一批底行）。

### 步 4 · 功效与"决策单位下的可探测底线"

```
n_needed = ceil((z × sd / target)²)        z=2.802（双边 80% 功效，P2_money 口径）
MDE      = z × sd / sqrt(n_panel)          n_panel 用真量到那两腿的面板
```

MDE 必须再走一次阶梯：**只取档底价，不许插值抬高**，低于最小档报"量不出"而不是 0，高于最大档 `NOT_EXTRAPOLABLE`。落在两档之间下取整。换算成"占缺口的百分之几"才是能拿去做动作的那个数（KAGG 实例：30 格盘的 MDE 折到档底＝缺口的 25.4% ⇒ **任何补不足四分之一缺口的联合效应，在那块面板上隐形，不论它真实大小**）。

同档内两个剂量算出同一个 points ⇒ 只算一次查表（`rung_collision`），不许各记一份证据。

### 步 5 · 升档线从参照载体自己的 CI 宽度现推

```
bar = reference.mean − (reference.ci_hi − reference.ci_lo)/2
```

不许手打。参照自己的 CI 盖住 0 ⇒ `NOT_A_LEVEL_RULER_reference_not_resolved`，它没资格定线。然后判两件事：均值本身够不够 `bar`；以及一个 `bar` 大小的效应**落在现有 CI 内还是外**。

- 落在外面 ⇒ `PROMOTION_RULED_OUT_AT_EXISTING_N`，`consequence` 必须明写**撤回那句机时 GO**——加样本只会把区间收紧在观测均值附近，永远推不过这条线。
- 用 CI 时取两条尺里较宽的那条（naive 与 clustered）；若 clustered 反而更窄，那是伪重复或簇单位选错，报出来，别拿窄的那条去判。
- 方向（`better_is`）没声明就拒绝出判决：符号一反，整个测试镜像翻转。

### 步 6 · 判决表——优先级先声明，后读数

`if/elif` 的顺序就是判决的优先级，**必须在看到数之前写完**，这样判决名不可能被挑出来。缺前提一律落 `INSTRUMENT_GAP_*` 并 `return`，不参与排序；产物里对应字段留 `None`（不是 0，不是空串）。

| verdict | 含义 | rc |
|---|---|---|
| `ADDITIVE_AND_FUNDED_worth_a_run` | 联合剂量为正且交互项判得开 | 0 |
| `PRICED_AND_RESOLVABLE_report_and_ask_for_GO` | 剂量看得得见，GO 仍归用户 | 0 |
| `ESCALATION_TESTABLE_more_n_may_resolve` | bar 大小落在现有 CI 内，加样本有意义 | 0 |
| `CURRENCY_MISMATCH_currencies` | 两腿不同币种，拒绝相加 | 0 |
| `SUBADDITIVE_sum_of_legs_is_negative` | 两腿相加为负 | 0 |
| `NOT_FUNDED_leg_resolved_worse_on_its_own_ruler` | 某腿在自己的升档尺上已判得更差 | 0 |
| `NOT_FUNDED_panel_cannot_resolve_dose` | 剂量小于面板 MDE，看不见 | 0 |
| `NOT_FUNDED_rung_collision_no_new_information` | 与已定价候选同档同价，一次查表 | 0 |
| `PROMOTION_RULED_OUT_AT_EXISTING_N_*` | bar 在 CI 外，加样本永远不能升档 ⇒ 撤机时 | 0 |
| `NOT_COMPUTABLE_panel_cannot_resolve_the_interaction` | 交互项判不开 | 0 |
| `NOT_PRICABLE_BELOW_LOWEST_RUNG` | 低于档底，报不可测而不是 0 | 0 |
| `INSTRUMENT_GAP_*` / `AMBIGUOUS_*` | 前提无载体或方向未声明 | 3 |

`rc=3` 是"这台仪器现在说不出话"，不是红也不是绿——它必须能被下游区分。

## 夹具纪律（两类缺一不可）

- **对表夹具（`--selftest-only`）**：期望值**抄自载体**，不手算。它专抓"有人把常数改了"——实测把 `Z_CI90` 从 1.645 改成 1.0，只有 `escalation_n_for_zero_matches_the_carrier` 这条对表断言变红，`--prove-red` 完全没反应。
- **破坏夹具（`--prove-red`）**：每次注入一个会改变判决形状的坏输入（币种、符号、缺件、凭空常数、插值抬价、分母、较窄 CI、重复档价），要求判决跟着变。实测把币种闸改成 `if False:`，两条夹具一起红；把档底 floor 改成就近取档，`ladder_must_floor_not_interpolate` 逃逸被抓。
- **必须验 FUNDED 分支可达**。只会拒绝的闸和永远绿的断言是同一种装饰：KAGG 线曾把一条 `claimed==got` 的恒等式 claim 记成"849/849 复现"的一格绿，它对任何数据都不可能是红。
- 自检全程不触盘；`main()` 的退出码由 selftest 返回值决定。

## 输出契约

JSON 落盘，字段至少含 `question`、`mode`、`read_only`、`sim_machine_minutes`、`verdict`、`rule_fired`、`conditions`、`consequence`、`limitations`。`limitations` 里必须写哪些数是外推、哪些尺没测（ρ、负载价、簇内相关）。向用户报数时**判决与底数一起给**，并说明用的是哪一端（悲观 SE 端 / 较宽 CI / 档底价）。

## 边界

| 邻居 | 它回答 | 本技能让位在哪 |
|---|---|---|
| `decision-instrument-protocol` | 怎么造一台判定型仪器、注册主张、跑验收链、记账 | 卫生与注册全归它，本技能只提供算式与判据 |
| `census-before-recommending-a-build` | 盘上是否已存在满足判据的工件 | 答案是"已有"就不再问判不判得开 |
| `cross-line-resource-tradeoff` | 同一资源池这一格给哪条线 | 本技能判"判不判得开"，不排优先级 |
| `kaggle-line-operations` | 今天这条线发不发、GO 菜单 | 本技能只递给它一个 NOT_FUNDED／RULED_OUT 判决 |
| `registered-experiment-contract-audit` | 登记后的实验身份与预算契约 | 那是登记之后，本技能在登记之前 |
| `measurement-ruler-attribution` | 报数之前尺有没有用错 | 本技能算完之后报数仍要过它 |
| `cross-check-new-instrument-before-citing` | 临时新尺第一次读数能不能引用 | 本技能这台件第一次出数要引用时，先过它的对表闸 |

## Resources

- `scripts/prebuild_testability.py` — 三个模式的通用算子（stdlib only）。`--input spec.json` 出判决，`--selftest-only` 跑 39 条对表夹具（实跑回执 `"n": 39`，改脚本后必须回来重数），`--prove-red` 跑 12 类注入。spec 的字段形状见脚本 docstring 与 `references/worked-examples.md`。
- `references/verdict-rules.md` — 判决表全展开、优先级声明写法、rc 语义、词表与常见误读。
- `references/worked-examples.md` — ADD-1／CRT-1／WES-1 三台原件的真实数字与产物字段、14 条原件 prove-red 夹具名、这一晚真发作过的错（含被撤回的那几条）。
