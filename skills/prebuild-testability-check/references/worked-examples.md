# 三台原件与这一晚真发作过的错

本文的每个数字都是从落盘载体／脚本现读抄来的，不是回忆。原件属 KAGG 线（2026-09-26 夜）。

## 三台原件

| 代号 | 问的问题 | 判决 | 省下的东西 | 载体 |
|---|---|---|---|---|
| `ADD-1` | cand_Q(劳动) × cand_L(地块) 合成一臂，剂量能不能按两腿相加预测 | `NOT_FUNDED_one_leg_resolved_worse_on_the_escalation_ruler`（rule 1） | 一整支联合臂的配对批次 | `_carriers/additivity_check_QxL.json` |
| `CRT-1` | 胡萝卜这条腿的剂量折进榜分值多少 | `NOT_FUNDED_carrot_leg` | 一次发送额度 + 一个改冻结常数的请求 | `_carriers/carrot_leg_price.json` |
| `WES-1` | cand_W 加样本能不能过升档线 | `PROMOTION_RULED_OUT_AT_EXISTING_N_bar_outside_ci_and_mean_far_below_bar` | 明写"withdraw the machine-time GO for cand_W"，撤掉当时最后一个要机时的条目 | `_carriers/escalation_worthiness_candW.json` |

三台共同字段：`read_only: true`、`kaggle_writes: 0`、`sim_machine_minutes: 0`、
`board_impact_this_round_sends: 0`、`ran_at_utc`、`self_test.red: []`、`limitations`。

## ADD-1 的关键格（也是通用件夹具的来源）

```
legs         Q  mean −6397.1  sd 15020.0  se 2742.3（由 sd/sqrt(n) 推）   currency "ABS bank $/paired-game"
             L  mean  −696.9  sd 12862.2  se 2348.3（载体直接带）          同币种
sum(legs)    −7094.0
se_band      rho −1 → 394.0 | rho 0 → 3610.4 | rho +1 → 5090.6   判决取 +1（rho 未测：两面板共享同一批 base 行）
I_needed     打平 7094.0；够到"已定价最好的另一候选"(i13b, 2745.1) 需 9839.1
交互项先验   本机只量到 2 个臂：+6.0 与 −2256.7 ⇒ 比值 1182.3（正向）／3.14（绝对值），且唯一那个大的符号是负
功效         n(打平)=36 | n(量到最大那个交互项)=348 | 面板只有 30 格 ⇒ 要 11.6 块这样的面板
MDE@30       7683.8 $/局 → 按档底 5000 定价 = 575.5 分 = 缺口 2265.21 的 25.41%
land_offset  抵掉 Q 需要 69.53 格（边际价 92.0 $/格·局）；整片可解锁地图只有 50.78 格 ⇒ STRUCTURALLY_IMPOSSIBLE
             ——用平均价 2296.1 会算成只要 2.79 格。这个替换被 ESS-1 撤回过，标成 FORBIDDEN caliber
机时         参照跑 30 格 / 195.8 s，线性外推 348 格 ≈ 37.9 min；负载机器的价本轮无载体 ⇒ NOT_CARRIED
```

三条限制原文照抄进产物：两腿 sd 不同源（用 Q 的 15020 是保守方向）、rho 未测、
交互项先验只有两个臂——"比它大的一切说法都是外推"。

## CRT-1 的关键格

```
cell 缺口    我方 0.0 vs 同版前十 1.2012（45 席池）= 小麦缺口的 9.8%
钱的观察上界 sold 2002.0 − spend 254.3 = net 1747.7 $/局；池只有 7 个非零观测 ⇒ insufficient_sample
             池是 MIXED build ⇒ 只能当上界
折进决策单位 net → 档 1000 → 0.998 pp → 82.2 分 → 缺口的 3.63%
             gross → 档 2000 → 197.3 分 → 8.71%
档碰撞       i13b 剂量 2745.1 也 floor 到档 2000 ⇒ 同为 197.3 分 ⇒ "一次查表，不是两份证据"（§Z483）
面板分辨力   MDE 7683.8 ⇒ net 只有它的 22.7%；CI 下端 366.4 低于最小档 ⇒ BELOW_LOWEST_RUNG，那一格全 None
冻结域       carr_t 属冻结闭包（从代码 §Z490 规则读出），要抬它得用户点头
```

判决的四条理由按顺序：格缺口只是小麦通道的一小份；乐观价与已定价候选重复（无新信息）；
给臂定价的那块面板分辨不出这个剂量；支撑价格的非零观测只有 7 个。

## WES-1 的关键格

```
recompute    40 条轨迹 / 208 配对格；mean −0.0215、sd 0.6285；20 簇，cluster_sd 0.5255
             se_naive 0.0994 vs se_cluster 0.1175 ⇒ 取较宽的 clustered
对表         重算与载体逐位到 1 位小数一致、CI 重叠 ⇒ 允许引用
升档线       1.839 = 2.300 − 0.461，来自参照载体 handon_pairwise_base_vs_candN2.json 自己的 CI 宽度
             与 cand_Q 判决里声明的那条对表 ⇒ declared_matches_derived: true
判决         |mean|/bar = 1.17%；CI 下沿 −0.208 只到 bar 的 11.3% ⇒ bar 大小的效应落在现有 CI 之外
加样本       n(让 CI90 排除 0，观测均值) = 2313 条轨迹 = 1617 簇；n(真效应为 bar) = 1
             ⇒ "more cells buy a tighter interval around ~0, never a promotion"
机时         5.2 格/轨迹 ⇒ 21.8 小时（线性外推，§Z495 同一假设，未实测）
两轴不互换   cand_W 的钱侧剂量登记在别处，不在此折算成强度；两轴量级方向不一致"这个不一致就是发现"
```

## 原件的 prove-red 夹具（14 条，全部实测抓得住）

```
ADD-1  sign_of_the_L_leg_is_load_bearing | average_rate_is_not_the_marginal_rate
       interaction_prior_must_come_from_carriers | two_currencies_do_not_add
       ladder_must_floor_not_interpolate | missing_leg_stays_an_instrument_gap
CRT-1  n_backing_the_price_is_load_bearing | wheat_denominator_is_load_bearing
       ladder_floor_vs_interpolation | frozen_reach_is_load_bearing
WES-1  wider_ci_must_be_the_clustered_one | bar_value_is_load_bearing
       sign_direction_matters | n_is_recomputed_from_rows
```

归类：符号 2 条、分母/口径 4 条、币种与尺 3 条、凭空数 2 条、缺件 1 条、伪重复 1 条、重算 1 条。

## 这一晚真发作过的错（本技能为何长成这样）

| 错 | 症状 | 落成的哪条规则 |
|---|---|---|
| `out=$(cmd \| tail -2); rc=$?` | 取到的是 `tail` 的退出码，"5 绿 0 红"是假汇总 | `main()` 的 rc 由判决本身决定；汇总前先看 rc 是从哪条命令取的 |
| 一次 `replace` 只命中 `analyze()`，而 `prove_red()` 走 `bars()` | "反向对照 rc=0"其实根本没打到被测码 | 破坏例必须确认崩在我那一处；`rc==0` 不等于断言没该红 |
| 夹紧上界被删后 `--prove-red` 仍绿 | 那条支路在主路径上永不激活（`slots<=tied` 恒成立）＝死分支冒充保护 | 每条判决分支都要验可达性（含 FUNDED 分支） |
| §Z486 第三条 claim 写成 `claimed==got` | 对任何数据都绿，给"849/849 复现"贡献一格零信息 | 对表两侧必须各读各的载体；恒等式 claim 不算复算 |
| §Z487 把"取低不报高"改成插值 | 421.6 冒充 197.3 | 档底规则 + `stored_price_is_rung_floor` 型闸 |
| `io.open(p,"w").write(s + 正文.format(...))` | 先求值 `open(p,"w")` 把账本截成 0 字节，随后 `format` 才抛错 | 本技能的产物一律"先算完整对象，再单独开文件写" |
| 平均价抵边际亏损（ESS-1） | 2.79 格 vs 真需 69.53 格 | `rate_kind != marginal` 直接拒绝出判决 |
| naive SE 当独立用 | 席位不独立，区间偏窄 ⇒ 把判不开读成判得开 | 两把尺同报、判决取较宽 |

## 参照实现怎么找

原件是 `kagg_additivity_check.py` / `kagg_carrot_leg_price.py` / `kagg_escalation_worthiness.py`
（本轮现读位置：`/home/liuzewen/F:\deepseek/scripts/`，判决与字段以它们为准）。
**别手打这个路径**——一行代码根常换，先 `grep -rl kagg_additivity_check <候选根>` 现读，
再 `--selftest-only` / `--prove-red` 各跑一次确认闸还有牙。

## 通用件的 spec 形状

`--input` 吃的 JSON（缺任何一件前提都会落 `INSTRUMENT_GAP_*` 而不是猜）：

```json
{"mode":"additivity|pricing|escalation", "question":"...", "gap":2265.21,
 "legs":[{"arm":"Q","mean_delta":-6397.1,"currency":"ABS bank USD/paired-game",
          "n":30,"sd":15020.0,"se":2742.3,
          "escalation":{"mean":0.814,"resolved":true,"better_is":"lower"}}],
 "target":{"kind":"best_priced_other_candidate","dose":2745.1},
 "interactions_measured":[{"arm":"f","interaction":6.0}],
 "rungs":[{"dose":5000.0,"pp":6.986,"points":575.5,"rate_kind":"marginal"}],
 "panel":{"n":30,"sd":15020.0}, "candidate":{"arm":"W","mean":-0.0215,"sd":0.6285,
   "ci90":[-0.176,0.141],"ci90_clustered":[-0.208,0.167],"better_is":"lower"},
 "reference":{"mean":2.300,"ci90":[1.839,2.761]},
 "already_priced":[{"arm":"i13b","points":197.3}],
 "cost":{"reference_elapsed_s":195.8,"reference_cells":30,"cells_per_trajectory":5.2},
 "z":2.802}
```

每个数都要能被指回一份载体。金额一律写 `USD` 字面量——`$` 紧跟数字在模板化投递的文本里会被吃掉。
