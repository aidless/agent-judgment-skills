---
version: 0.0.0-local
name: cross-check-new-instrument-before-citing
description: 临时新尺第一次读数前的对表闸与自造读数错清单。刚写的一次性脚本、探针或口头算式读出任何要引用的数之前，先与现役量具在同一底物上逐实体对表（mismatches 必须为空且作为字段落进产物）、注入已知错证明这道对表闸能红，再过三类自造读数错——容量除法误用中位数、累计前做了 in-place sort 打乱文件原序、把尾部日志行当成原因。Trigger phrases include 我刚算出、新写的脚本读出个、这两个数不一致、mismatch、逐线对表、覆盖率还剩几题、容量够不够、均值还是中位数、隐藏开销、这条日志是谁打的、err_tail、这个数能引用吗。不用于尺本身的四种错（路径手抄／字面量／恒零／分母口径，见 measurement-ruler-attribution）、不用于判据被改过之后要不要信（verify-criterion-change-before-trusting-it）、不用于要注册进账本走验收链的判定型仪器（decision-instrument-protocol）。
---

# 临时新尺先对表，再引用

## Overview

**探针自己就能造出假信号。** 本轮刚写的十行脚本、一次性的 `python3 -c`、嘴里念出的算式，
都可能产出一个"看起来和数据一样真"的错读数，而它没有注册仪器那道验收链兜着。
本 Skill 只管一个入口——**这个数第一次出现，且要拿去引用**。四道闸顺序执行，缺一道不许进结论句。

## §0 分界

| 你的问题 | 去哪 |
|---|---|
| 刚写的探针第一次吐数，能不能引用 | **本文件** |
| 尺本身的错（路径手抄／字面量／恒零／分母口径） | `measurement-ruler-attribution` |
| 判据或阈值被人改过，改后还信不信 | `verify-criterion-change-before-trusting-it` |
| 造一台要注册主张、进账本、走验收链的判定型仪器 | `decision-instrument-protocol`（它阶段 1 的对表是注册级形状，本文件是十行脚本的形状） |

## §1 什么算"临时新尺"（四条同时成立即触发）

1. 代码或算式是本轮刚写的；
2. 它没有 `--selftest` / `--prove-red`；
3. 这是这个数**第一次出现**（不是从已落盘载体读出来的）；
4. 它要进结论句、GO 卡、账本，或任何下游据此排产的地方。

第 4 条不成立 ⇒ 探索阶段随便读，但**不许把中间量说成"已核实"**。

## 闸 1 · 逐实体对表，结果必须落进产物

先点名**现役量具**是谁（逐线就绪板／现役读卡／平台 CLI 原文，三选一，写进产物的 `against` 字段）。
它的搜索根从引用它的那个脚本里现读，别手打。

- 对**每个实体**并排印判决字段——方向、我方行值、计数（严格更优数、同分数、剩余名额）。
  **不许只印一个"对过了"。**
- `mismatches` 必须是产物里的一个字段。作废的数会同时活在多份载体里，嘴上说过＝下一轮查不到。
- 换尺后读数必须变。逐位相同 ⇒ 第一嫌疑是尺根本没换（键写错、走了同一条分支）。
- 现役量具不自动是对的：它自己可能带着已被推翻的前提。

```python
# 对表闸的落盘形状（现读真身：grep -rl cross_check_gate ~/Documents/Qoder/ 取路径，别手打）
out['cross_check_gate'] = {'against': 'line_readiness direction', 'mismatches': mism,
                           'note': '改尺后 mismatch 必须归零'}
```

**反向纪律**：两把尺不一致时，**先查我调尺的手法，再查世界**。
本轮真实顺序就是先怀疑数据、后发现自己脚本里的 in-place sort（见 §5 第三行）。

## 闸 2 · 对表闸自己要能红

- 注入一个已知错——把方向判据写反、或把比对对象换成基线件——**必须红**。
- 导出量加区间断言。方向写错最先在这里炸（概率、比率、份额、gap 都要落合法区间）：

  ```python
  assert 0.0 <= p <= 1.0, ("p_out_of_range", need, p)
  ```
- **夹具必须自洽**：单调性、我方行与榜面对不对得上，先 assert 一次。
  自洽没验的夹具会让闸先手挡住目标分支，断言就成了装饰（本轮第一版夹具就踩了，
  结果"正确的尺"被判红、"写反的尺"被判绿）。
- 破坏例只准坏一份；且必读 traceback 确认崩在我那处——`rc != 0` 不等于断言 fired。
- 恒真写法（`assert x or True`）写完就 grep 掉。

## 闸 3 · 聚合算术三条

**① 容量／吞吐的除法一律用均值。** 总预算 ÷ 每题平均消耗才是题数。
右删失分布（有超时上限）上中位数系统性偏大 ⇒ 覆盖率被算低。
把 mean 与 median **两个值当场并排印出来**，算式随数一起印。中位数只准用来讲"典型值"。

**② 累计必须按文件原序。** 在算累计之前对同一个 list 做 in-place sort，会打乱累计顺序，
你会据此虚构出一笔根本不存在的开销。

```python
rows.sort(key=...)              # 坏：副作用留在同一个 list 上，后面的累计吃的是排过序的
ordered = sorted(rows, key=...) # 好：要排序就复制，rows 仍是文件原序
```

**③ 一个数被作废 ⇒ 扫它的消费者。** 只改上游不够；下游那格不重算就一直引旧数。

## 闸 4 · 证据行归因（把日志当证据时）

- 先看 **logger 名属于谁**。`LEVEL:logger:message` 三段格式里，归属在第二段，不在 level。
- **尾部行不是原因**。`err_tail` 是最后几行，不是抛错那一行。
- 引用前 `grep` 自己的配置／目录里到底有没有这个 token；grep 不到就不许建因果。

## §5 四条真实发作（都有带戳载体，可回读）

| 报出去的 | 真相 | 载体 |
|---|---|---|
| 七张榜全判成 `lower_is_better` | 方向判据写反（分数随名次下降才是越高越好）；靠"与现读卡逐线对方向＋对我方分数"抓出，改尺后 0 mismatches | `artifacts/TOP10_REACHABILITY_CARD_20260927T0131Z.json` 的 `amendment_0155Z.instrument_near_miss` |
| 覆盖 ~35 题（29.6%） | 用中位数 20.29 min 除 720 min；均值 14.68 ⇒ ~49 题（41%）；连带 0.169 那组数作废 | `artifacts/gemma_coverage_route_corrected_20260927T0204Z.json` |
| 每题还有 ~13.6 min 隐藏开销 | 累计前对同一 list 做了 in-place sort，163.39 min 差额是脚本自己造的；按文件原序重算 12/12 行 gap = 0.0 | 同上件 `2_phantom_overhead` |
| 5 题因 ensurepip 环境失败烧满 20 分钟 | 那条 warning 是主办方 harness 打的（logger `swegemma.sandbox.subprocess`），我方 arms 目录 grep 不到 pip/venv/ensurepip，且是从 `err_tail` 读的 | `artifacts/gemma_coverage_falsified_20260927T0207Z.json` 的 `retracts[1]` |

## §6 自检四格（下面每格的输出都是实跑结果）

**A 中位数当容量除数——必须看到两值分开**（不分叉＝这条夹具没判别力，不等于可以用中位数）：

```bash
python3 -c "import statistics as s; m=[1.0,5.0,20.29,25.0,28.9,30.0,20.0,20.0,20.0,12.0,3.0,9.0]; \
mean=sum(m)/len(m); print('mean',round(mean,2),'median',s.median(m), \
'| tasks_mean',round(720/mean,1),'tasks_median',round(720/s.median(m),1))"
# 实跑 mean 16.18 median 20.0 | tasks_mean 44.5 tasks_median 36.0   ⇒ 差 8.5 题，选错就换个结论
```

**B in-place sort 打乱累计——坏尺必须红，原序必须全零**：

```bash
python3 - <<'PY'
secs = [30, 1200, 60]
cum  = [sum(secs[:i+1])/60 for i in range(len(secs))]     # session_min 真身（累计值）
bad  = sorted(secs)                                        # 先排序（为了算均值）再累计＝坏尺
gb   = [round(cum[i] - sum(bad[:i+1])/60, 1) for i in range(len(bad))]
go   = [round(abs(cum[i] - sum(secs[:i+1])/60), 4) for i in range(len(secs))]
print('gap_bad', gb, ' gap_ok', go)
PY
# 实跑 gap_bad [0.0, 19.0, 0.0]   gap_ok [0.0, 0.0, 0.0]
```

**C 注入反向的夹具必须被两道闸各抓一次，且好尺必须是绿的**：

```bash
python3 - <<'PY'
board = [(1,0.90),(2,0.85),(10,0.80),(55,0.50)]           # higher_is_better 榜
bd    = dict(board); wall, ours = bd[10], bd[55]; incumbent = 'higher_is_better'
seq   = [sc for _, sc in sorted(board)]
assert all(b < a for a, b in zip(seq, seq[1:])), 'fixture_not_monotonic'   # 夹具自洽闸
def dir_of(rows, inv=False):
    s = [sc for _, sc in sorted(rows)]
    inc = sum(1 for a,b in zip(s,s[1:]) if b > a); dec = sum(1 for a,b in zip(s,s[1:]) if b < a)
    hi = (dec > inc) if not inv else (dec <= inc)
    return 'higher_is_better' if hi else 'lower_is_better'
for tag, d in (('good', dir_of(board)), ('injected_bad', dir_of(board, True))):
    need = (wall - ours) if d == 'higher_is_better' else (ours - wall)
    p = 0.5 if need > 0 else -0.5                          # 名额 1 / 同分 1 ⇒ 命中概率
    gate = 'agree' if d == incumbent else 'MISMATCH'
    try:
        assert 0.0 <= p <= 1.0, 'p_out_of_range'
        print(tag, d, gate, 'assert PASS')
    except AssertionError as e:
        print(tag, d, gate, 'assert FIRED', e.args[0], 'need', round(need, 3))
PY
# 实跑 good higher_is_better agree assert PASS
#     injected_bad lower_is_better MISMATCH assert FIRED p_out_of_range need -0.3
```

**D 尾部行不等于原因——两行的 owner 必须不同**：

```bash
python3 - <<'PY'
log = ['INFO:mine.arm1:run start',
       'WARNING:swegemma.sandbox.subprocess:ensurepip unavailable in sandbox',
       'ERROR:mine.arm1:Agent exceeded session timeout (20.0 min)']
owner = lambda l: l.split(':')[1]
tail, cause = owner(log[-1]), owner([l for l in log if 'ensurepip' in l][0])
print('tail_blames', tail, '| cause_logger', cause, '| same_owner', tail == cause)
PY
# 实跑 tail_blames mine.arm1 | cause_logger swegemma.sandbox.subprocess | same_owner False
# 再补一步（真做时必跑）：grep 自己的臂目录里有没有 ensurepip ⇒ 0 命中即不许建因果
```

## §7 出数格式

- 结论句带**尺名 + 对表对象**；派生数附算式。
- 说"0 mismatches"必须同时说对的是哪份现役量具、什么时候读的。
- 新数与旧数**并列写，不覆盖**；作废件标 `SUPERSEDED` 并扫消费者（闸 3③）。
