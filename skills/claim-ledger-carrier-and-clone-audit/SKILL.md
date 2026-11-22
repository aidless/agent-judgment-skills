---
version: 0.0.0-local
name: claim-ledger-carrier-and-clone-audit
description: Audit paper claim ledgers against the carriers they name, and detect numbered clone families that inflate a manifest's progress denominator. Use when a CLAIM_LEDGER/claims.yaml number disagrees with its evidence file, when asked whether a paper's ledger is trustworthy, whether a claim has a real carrier or a real consumer in the manuscript, whether many listed papers are clones of one draft, or when reporting how many papers remain to be done. Not for ledger pointer-grammar parsing, figure-provenance tracing, or verifying a criterion change.
---

# 账本↔载体↔正文消费 三联审计

## 概述

把每条 CLAIM 拿去做两件事：**逐位对账**（账本声称 vs 载体实测），**查消费方**（正文有没有真的用这个数）。再识别编号克隆族，校正"还剩多少篇"的分母。

只做第一条会漏掉孤儿声明——数对得上、载体也在，但正文从不引用它。

## 步骤

### 1. 三态，不是两态

每条声明判 `PASS` / `FAIL` / `NOT_ASSESSED`。

`NOT_ASSESSED` 必须写 `missing_evidence` 原因，例如：
- `Evidence 字段里没解析出载体路径（格式不认识？）`
- `载体在，但声明里没有可核的数字，无法用数判`
- `数对得上，但没给正文，无法判是否被消费`

没有第三态时，"空账本输出"与"全通过"无法区分。同理，无账本时返回 `NOT_ASSESSED` 且进程退出码 2。

### 2. 判据 A — 逐位对账

对账本里的每个 `k=v`：

- **该键在载体里确实存在** → 要求同名同值，不符记 FAIL（`b=44 载体里是 14`）。
- **该键在载体里不存在** → 记 NOT_ASSESSED，不记 FAIL。`n=90` 对 `n_cells=270`、`K=3..5` 这类区间、只出现在键名里的 `p`，都是记法差异不是造假。

无键值对时退回数字集合比对，报 `这些数在载体里找不到：0.018, 0.031, 0.14, 0.26`。

数值归一化：去千分位逗号、去尾零、剥掉小数点尾巴（`0.2500` 与 `0.25` 同值）。

报警数是**上界**。NOT_ASSESSED 占比高时先补载体与 Evidence 字段，再谈缺陷。

### 3. 判据 B — 消费方闸（最易漏）

数逐位对上了，仍要问：正文有没有真的用它？

做法：在正文（`main.tex` 及被它 `\input`/`\include` 的文件）里 grep 该声明的标志性数字。找不到 ⇒ **孤儿声明**，FAIL。

实测例：账本写 `P_mean 0.2502`，载体写 `0.2493`（已由判据 A 抓住）；同族另一条数对得上，但正文头条是 RD 0.110 / p=8.69e-6，0.2502 根本无消费方——只做 A 会漏掉这一条。

### 4. 克隆族识别

同一篇稿被复制成 N 个编号副本时，逐个审毫无意义。先聚族：

```bash
sed 's/PAPER[0-9]*//g' main.tex | md5sum
```

同 md5 即同族（实测 67 篇全等 `e6ddb8c7`，各自 `main.tex` 仅编号不同）。

辅助指纹（佐证，不单独定族）：`main.tex` 字节数与行数、标题里的头条数字、是否有编译产物（`has_pdf=0` 是占位符的强信号）。

按证据来源的路径判定"哪篇是正本"，不要按目录名去重。

### 5. 分母校正

某族占 manifest 比例（本轮 47%）时，它**不能按成员数计入分母**，否则"还剩多少篇没做"被稀释失真。

报三个数：活跃正本 / 克隆 / 冻结。冻结稿（躺在 `_archive/`、`_submission_package/` 下，或与活跃稿共用同一状态列）单独计。

### 6. 薄账本

"账本只有 1 行却标 PASS"比占位符更危险——占位符一眼看穿，绿灯不会骗人。

判定薄账本**不要只数行数**，要看它撑的正文有多长、以及每条是否都有真实载体与消费方。

### 7. 列语义先于闸

清单里 `claim_ledger=0` 可能是"有意决定不需要账本"（附 GAP 说明文件），不是缺文件。账本文件名也可能有两套约定（`CLAIM_LEDGER.md` 族 vs `claims.yaml` 族），而某个闸只读其中一族。

**在统一定义之前，任何基于该列的报警计数都没有意义**；读哪一族要说清，读不到就标 NOT_ASSESSED。

## 验证

造夹具，方向要**双向**——只配"该命中"例，闸会变成单向放行，等于没修：

| 夹具 | 期望 | 证伪的错误 |
|---|---|---|
| 值与载体矛盾 | FAIL | 漏抓 |
| 载体路径不存在 | FAIL | 把缺载体读成"无法判" |
| 孤儿声明（数对得上但正文不消费） | FAIL | 漏抓 |
| 干净条目 | PASS | **空门**——唯一能证伪过度放行的方向 |
| 无账本 | NOT_ASSESSED + rc=2 | 把"尺坏"读成"变强" |
| 自由文本账本的干净条目 | PASS | 解析器只认表格形状 |
| 跨记录求和命中 | PASS | — |
| 跨记录求和不符 | FAIL | **求和读法是摆设** |

两条纪律：

- **收紧判据后看真数据判决有没有朝对方向变**，不是看夹具全过——收紧前后"全过"是同一个信号，证明不了你收对了。
- 解析器只认一种载体形状（只认行首 `{` 的 jsonl）会**静默漏掉 JSON 数组载体**，且报得很像真的。先单独调解析函数看它对真载体返回什么。

## 风险

- 人手写的判读和闸冲突时，**先去核载体，别默认自己写的那版更谨慎**。实测：人手稿判 NOT_ASSESSED（"协议文件格式不认识"），闸报 CARRIER_MISMATCH；回去核 `evidence/protocol.md` 全文 3 行、grep 阈值 0 命中 ⇒ 锚点确实为空，闸对。
- 判据 A 的键匹配规则是在一个 141 篇库上收敛出来的，换库可能过严。

## 不覆盖

CLAIM_LEDGER 指针文法与无源引用解析、图与脚本的血缘追溯、改判据后验证闸的通用配方——各有其主，本 Skill 只管"声明↔载体↔正文消费"这条链与克隆族。

## 建造时的具体故障与修法

来自 2026-09-27 给 141 篇论文建此闸时的实测：

1. `KV.findall` 返回 tuple，直接喂给归一化函数 `norm()` 会 `AttributeError` 崩在自检里。**自检要真跑**，`rc=1` 就是崩在你那处。
2. "载体路径不存在"首版报 `NOT_ASSESSED` 而非 FAIL——闸把缺证据读成了无法判。夹具当场抓住。
3. 收紧键匹配判据后，33 条报警几乎没降，但性质全变：从"记法差异"变成"F4 的 0.2502 真的不在载体里"。**要看性质变化，不是只看条数变化。**
4. 解析器只认行首 `{`，JSON 数组载体完全没进视野，闸却照常报 `b=44 载体里是 14`——**报得很像真的**。先单独调解析函数，别直接看闸的判决。
5. 载体是逐记录（jsonl / JSON 数组）时，`b=44` 这类合计值要跨记录求和才查得到；求和读法必须配反向夹具（合计 33、声明 44 ⇒ 必红），否则加不加它结果一样。
6. 夹具要用**真实载体形状**（复制该论文原文的 jsonl/数组结构），不要用简写形状凑。
