---
version: 0.0.0-local
name: rederive-caliber-before-overturning
description: throwaway 复算出的数与已注册或已审计的数冲突时，先判「我的尺错了」而不是「注册数错了」——冲突即硬停，读生产函数逐轴确认口径（字段路径／实体边界／聚合单位／匹配粒度），同口径重跑，仍冲突才准推翻。两把尺落阈值两侧时，产物必须并排印两把尺并用 verdict_basis 点名承重那把。Trigger phrases include 复算结果对不上、这个数和注册的不一致、我该不该推翻它、是不是我算错了、口径不一样、同一批数据两个结论、归因翻转。不用于对表现役量具（cross-check-new-instrument-before-citing）、不用于尺本身的错（measurement-ruler-attribution）、不用于切分设计的符号（split-method-agreement-before-verdict）、不用于新造判定型仪器（decision-instrument-protocol）。
---

# 复算数与注册数冲突时，先验自己的尺

## Overview

临时脚本复算出 0.52，已注册的是 0.0。**第一反应若是「注册数错了」，就已经错了。**
注册数背后有验收链、账本、已被下游引用的载体；throwaway 背后什么都没有。
先把口径对齐——对齐之后往往发现两个数根本不是同一个量。

对齐之后仍冲突，才轮到推翻。推翻要带落盘载体，不许口头推翻。

## §0 分界

| 你的问题 | 去哪 |
|---|---|
| 复算数与**注册/已审计数**冲突，怕自己算错 | **本文件** |
| 复算数与我方**现役量具**对表（逐实体、mismatches） | `cross-check-new-instrument-before-citing` |
| 这把尺本身错了（路径手抄／字面量／恒零／分母） | `measurement-ruler-attribution` |
| 分段／切分设计决定符号（R² 正负） | `split-method-agreement-before-verdict` |
| 要造一台注册进账本、走验收链的判定型仪器 | `decision-instrument-protocol` |

**分界判据是「冲突的对象是谁」**：对面是**已注册的数**走本文件；对面是**没注册的现役尺**走对表闸；对面是**我预期**两个都不是，走正常分析。

## §1 触发条件（四条同时成立）

1. 我写了个临时脚本／探针／一次性算式，复算出了一个数；
2. 它与**已注册或已审计的数**冲突；
3. 这个冲突会推翻一条现役判决，或要进结论句；
4. 我还没读过生产函数的口径。

第 3 条不成立 ⇒ 探索阶段随便读，但不许把中间量说成"已核实"。

## §2 默认假设倒置

冲突时先问：**我的尺在哪一步偷偷换了口径**，而不是「世界变了」。

不对称是明摆着的：注册数有验收链和账本，冲突成本高；我的脚本没有。**先验低成本那个。**

## §3 硬停

冲突状态下，以下动作全部禁止，直到口径对齐完成：

- 汇报差异（"差 0.52" 本身就是一句无口径的话）
- 给出任何动作建议／GO 菜单
- 修改注册数或其产物
- 把差异写进偏差表、账本或结论句

只允许继续查自己的尺。

## §4 口径四轴 —— 逐轴现读生产函数

不许猜、不许凭记忆、不许照文档反推。**打开生产函数读它实际怎么算的。**

| 轴 | 问什么 | 本轮实例 |
|---|---|---|
| 字段路径 | 真实键名在哪一层 | 抽 `scores` ✗ → 真实在 `sections.binary_scores` |
| 实体边界 | 什么进分母、谁被算作一个实体 | 13 个 title 聚合 vs 3 篇须解析出 arXiv id |
| 聚合单位 | 先合并再算 vs 先分后算 | 全池化 69/132 = 0.52 vs 逐篇算完取中位 = 1.0 |
| 匹配粒度 | 逐维 vs 整串精确匹配 | 逐维 0.52 vs 整串 0.0 |

**读取位置**：函数的 docstring、常量注释、旗标参数。生产代码里常已写明——本轮 `_upstream_patterns` 的 docstring 写"压成七维档位**整串**（定长）"，
`band_char(..., already_band=True)` 注释写"两者混用会把 7 分当成 +1"。**这些注释是口径的唯一权威，比任何文档都准。**

**恒零即尺坏。** 第一次复算出 `cmp=0`／`agree=0` 时，那是"没抽到"，不是"无一致"——
真实结构里根本没有 `scores` 键。**尺测不了该量时输出 0，不输出 None**，会被读成"量到了 0"。

## §5 同口径重跑，然后分岔

对齐口径后重跑一次，两条路：

- **一致** ⇒ 我的尺原来错了。冲突作废，结论句不出现这个数。**不许报成"发现差异"。**
- **仍冲突** ⇒ 才准进下一步，且必须带**落盘载体**：原始底物、算式、复算命令。

## §6 跨阈值 ⇒ 判决是口径的产物

若两把尺落阈值**两侧**（本轮 0.52 过地板、0.0 不过），
那么"可归因／不可归因"是**口径的性质，不是世界的性质**。

此时产物**必须**三件事，缺一件即不合格：

1. **并排印两把尺的读数**——只报一个数＝把尺藏起来了，下一个人会再踩同一个坑；
2. **判决字段写 `verdict_basis`**，点名用的是哪一把、排除的是哪一把；
3. **落一个显式布尔格**（如 `caliber_straddles_floor`）记录"这次翻面由口径造成"。

```json
{
  "self_agreement_median": {"whole_vector": 0.0, "per_dimension": 0.857},
  "caliber_straddles_floor": true,
  "verdict": "not_attributable_reference_jitter",
  "verdict_basis": "whole_vector (median=0.0); the other caliper median=0.857; the two calipers land on OPPOSITE sides of the floor, so the verdict is a property of the caliber, not of the world"
}
```

**默认口径必须由生产方声明，不由复算方挑。** 谁定的口径谁承重；复算方自选口径
等于自己给自己挑好听的答案。

## §7 本轮真实案例（可回读）

来源会话 `2b438451-9678-4068-9657-2bd537483fb4`，2026-09-27：

- 临时脚本抽 `scores` ⇒ `cmp=0` ⇒ 一度要读成"上游零一致"。真因是字段在 `sections.binary_scores`。
- 改对字段后按**逐维**算出 0.52，与注册的 0.0 冲突，几乎推翻整条 `not_attributable_upstream_jitter` 归因。
- 读 `_upstream_patterns` 才发现生产口径是**整篇七维档位串精确匹配**（`band_char` 拼定长串），不是逐维。
- 同一批上游两种口径：逐维 0.52／整串 0.0，而地板是 0.5 ⇒ **翻面纯由口径造成**。
- 落盘形状见 `paperreview-local/pr/score_caliber.py`（`_per_dimension_self_agreement`、
  `DEFAULT_SELF_AGREEMENT_CALIPER`、`caliber_split`）与 `tests/test_score_caliber.py`
  的 `TheTwoSelfAgreementCalipersMustBothBeReported`。

## §8 现场验判别力

口径争议不该靠嘴说。用包内脚本当场验两把尺真的能给出不同答案：

```bash
python3 scripts/caliber_straddle.py --selftest
```

下面数字是 **2026-09-27 建包时的实跑快照**。脚本后来改过就可能不再是这些值——
**引用前先重跑，以你亲眼看到的输出为准，不要抄这张表。**

| 格 | 测什么 | 快照结果 |
|---|---|---|
| A | 全部测量逐位全同 ⇒ 两把尺的天花板都是 1.0 | PASS |
| B | 只差 1 维 ⇒ 整串 0.0、逐维 0.857（两把必须能不同） | PASS |
| C | 真实形状 ⇒ `caliber_straddles_floor` 为真且判决点名承重那把 | PASS |
| D | **注入只报一把尺的产物 ⇒ 必须红** | PASS |
| E | 恰好等于地板算过；换地板不许动读数本身 | PASS |
| F | 单次测量 ⇒ `unmeasured`，不是 0 | PASS |
| G | 换口径判决翻面；未知口径必须被拒 | PASS |

**D 与 G 是判别力格，必须先红才证明这两道闸不是装饰。**
只跑正例全绿等于没验——本包第一版就因为夹具多套了一层而崩在 B 与 F。

`--selftest` 全程不读盘，夹具自带。产物门：只报一把尺 ⇒ 非 0 退出码并打印缺哪一条。

## Resources

- `scripts/caliber_straddle.py` — 纯 stdlib。输入重复测量序列 + 地板，输出两把尺、判决块、
  `caliber_straddles_floor` 与 `verdict_basis`；`--selftest` 不读盘且含注入反例。
  用法：`--floor 0.5 --json`，或从 stdin 读 `{"papers": {"<实体>": [[维,维,...], ...]}}`。
