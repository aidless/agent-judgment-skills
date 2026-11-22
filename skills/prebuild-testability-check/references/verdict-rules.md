# 判决规则全展开

本文是 `scripts/prebuild_testability.py` 的判据说明。**优先级顺序在看到数之前就是固定的**；
下面每张表的行序就是 `if/elif` 序，不许在读完数之后回头挑一个名字。

## 通用三态与退出码

| 状态 | 长什么样 | 下游怎么读 | rc |
|---|---|---|---|
| 有判决 | `verdict` 非 GAP／非 AMBIGUOUS | 可以拿去写 consequence | 0 |
| 尺说不出话 | `INSTRUMENT_GAP_*` | 前提没有载体。**不是红，不是绿**，是欠一件载体 | 3 |
| 方向没声明 | `AMBIGUOUS_*` | 符号一反判决镜像翻转，所以拒绝出判决 | 3 |
| 夹具被削牙 | `--prove-red` 出现 `prove_red_escaped` | 那条判据是装饰，去修判据，别删那一行 | 2 |

`rc=3` 与 `rc=2` 必须能被下游区分开。把它们都读成"失败"就等于把"尺坏"读成"变强"。

## mode = additivity（两支腿合成一臂）

| 序 | 触发 | verdict | 为什么在这个位置 |
|---|---|---|---|
| 1 | 腿少于 2，或任一腿缺 `mean_delta`/`currency` | `INSTRUMENT_GAP_leg_premise_missing` | 没底物就不做算术 |
| 2 | 两腿 `currency` 字符串不相等 | `CURRENCY_MISMATCH_currencies` | **先于任何求和**。加不动的两侧一旦先加起来，后面每个数都带着这个错 |
| 3 | 任一腿在自己的升档尺上已判得更差（`escalation.resolved` 且方向不利） | `NOT_FUNDED_leg_resolved_worse_on_its_own_ruler` | 一条腿已被否证 ⇒ 联合臂不必再测 |
| 4 | `sum(legs) <= 0` | `SUBADDITIVE_sum_of_legs_is_negative` | 相加为负，联合预测本身就没钱 |
| 5 | `n_needed(最大实测交互项) > n_panel` | `NOT_COMPUTABLE_panel_cannot_resolve_the_interaction` | 判不开＝跑了也得不到答案，这一格是"值不值得跑"的正面回答 |
| 6 | `I_needed / 最大实测正向交互 >= 1` | `NOT_COMPUTABLE_interaction_prior_too_small_to_fund_the_sum` | 需要的交互比这台引擎有史以来量到的都大 |
| 7 | 以上都不成立 | `ADDITIVE_AND_FUNDED_worth_a_run` | 联合臂值得一跑（GO 仍归用户） |

第 7 行**必须可达**。一个只会走到 1–6 的判决表是"永远拒绝"的假闸；夹具里
`additivity_FUNDED_branch_is_reachable` 与 `PROVE_RED_the_FUNDED_branch_is_reachable` 就是守这一条。

### 交互项先验只准从载体来

`interactions_measured` 只能放**真做过两因子拆账**的臂。列表为空 ⇒
`largest_positive: None`、比值 `None`、判决落 `NOT_COMPUTABLE`。
**严禁**在这里填一个"经验值"。KAGG 那轮的实测先验只有两个臂，其中一个还是负的。

### SE 带为什么三端全印

`rho` 通常没被量过（两块面板常常共享同一批底行）。这时报 `rho=-1/0/+1` 三个端点、
判决取 `rho_plus1`（悲观端），并在 `arithmetic` 里写清 rho 为什么没测。
只印 `rho=0` 是把"没测"当成"独立"，那是往乐观方向偏。

## mode = pricing（一个剂量折进决策单位）

| 序 | 触发 | verdict |
|---|---|---|
| 1 | `dose` 缺 | `INSTRUMENT_GAP_price_missing` |
| 2 | 阶梯无档／档里没有 points | `INSTRUMENT_GAP_no_ladder` |
| 3 | `dose` 低于最小档 | `NOT_PRICABLE_BELOW_LOWEST_RUNG`（报"看不见"，不许报 0） |
| 4 | 档的 `rate_kind` 不是 `marginal` | `NOT_PRICABLE_AVERAGE_NOT_MARGINAL_refused` |
| 5 | `dose > 最大档` | `NOT_EXTRAPOLABLE_above_top_rung`（只报顶档，不外推） |
| 6 | `dose < 面板 MDE` | `NOT_FUNDED_panel_cannot_resolve_dose` |
| 7 | 折出的 points 与一个已定价候选相同 | `NOT_FUNDED_rung_collision_no_new_information` |
| 8 | 其余 | `PRICED_AND_RESOLVABLE_report_and_ask_for_GO` |

**档底规则**：落在两档之间下取整到已达档。不许插值抬高——插值等于凭空造一个没量过的价。
**一次查表不算两份证据**：同档内两个剂量必然折成同一个 points，那就是同一个读数。
**平均价 ≠ 边际价**：用"总收益／总格数"去抵"多一格能多挣多少"是币种/尺双重错位，
第 4 行专门为它存在（KAGG 线为这一条单独撤回过一次换算，见 worked-examples）。

## mode = escalation（加样本能不能升档）

| 序 | 触发 | verdict |
|---|---|---|
| 1 | 参照载体缺 mean 或 ci90 | `INSTRUMENT_GAP_bar_carrier_missing` |
| 2 | 参照自己的 CI 盖住 0（算出的 bar <= 0） | `NOT_A_LEVEL_RULER_reference_not_resolved` |
| 3 | 候选 mean/sd 缺 | `INSTRUMENT_GAP_candidate_premise_missing` |
| 4 | `better_is` 未声明 | `AMBIGUOUS_DIRECTION_better_is_not_declared` |
| 5 | 均值本身已够 bar | `ALREADY_AT_BAR_no_escalation_needed` |
| 6 | bar 大小的效应落在现有 CI 内 | `ESCALATION_TESTABLE_more_n_may_resolve` |
| 7 | bar 落在现有 CI 之外 | `PROMOTION_RULED_OUT_AT_EXISTING_N_*` ⇒ **撤回那句机时 GO** |

`bar = reference.mean − (ci_hi − ci_lo)/2`。这是"参照保守到能引用的那一端"，
不许手打，也不许从记忆里敲。第 7 行的意思是：**再加样本只会把区间收紧在观测均值附近，
永远推不过这条线**——所以那一发的机时是可以当场省下来的。

### CI 用哪一条

naive 与 clustered 两条尺一起报，判决用**较宽**的那条。
若 clustered 反而比 naive 窄，那是伪重复或簇单位选错（席位常常不独立），
必须报出来（`ci_used.which = "naive"` 配 `why` 说明），不许拿窄的那条去过判决。

## 常数

| 常数 | 值 | 口径 | 改动后果 |
|---|---|---|---|
| `Z_POWER` | 2.802 | 双边 80% 功效正态因子，KAGG `P2_money` 用这一把 | 由对表夹具抓（见下） |
| `Z_CI90` | 1.645 | 单边 90%，用于"CI 排除 0" | 同上 |

**谁抓哪种破坏**（实测，不是推测）：

| 变异 | `--selftest-only` | `--prove-red` |
|---|---|---|
| 币种闸改成 `if False:` | 红 | **抓到逃逸** |
| 档底 floor 改成就近取档 | 红 ×2 | **抓到逃逸** |
| `Z_CI90` 1.645 → 1.0 | 红（对表那条） | 绿（抓不到） |
| 机时按 `min` 而非 `max` 的 n 报价 | 红 ×2 | 绿（抓不到） |

⇒ 两类夹具缺一不可：**prove-red 抓"判据被拆"，对表夹具抓"常数/取值被换"**。
只做一类＝只验了一半判别力。
