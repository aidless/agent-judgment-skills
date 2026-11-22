---
version: 0.0.0-local
name: external-corpus-fit-audit
description: Decide whether an external dataset may be used to calibrate, fit, validate or compare against, before fitting anything to it. Runs five gates — the question and target dimensions written down, the real schema read from actual rows, per-field non-null rate, whether the population contains the hard cases and the negatives, and the dimension-name intersection checked by hand — then returns one of three verdicts (answers the question / answers a neighbour question only / does not answer). Trigger phrases include 这份数据能用吗、这份语料能不能用、拿这个数据集拟合、找个数据集校准、这个源有没有拒稿、母体全是一个类、字段覆盖率是多少、维度对不对得上、抽样有没有偏、fit on external data、does this corpus support the claim. Not for getting past a bot check or a rate limit, and not for choosing between split designs once a model is fitted.
---

# 外部语料能不能用来回答我的问题

## Overview

一份外部数据集在下载那一刻就已经不可信了：它的筛选器可能只给已录用的，某一页可能正好把你要的那类记录挤到页外，schema 里有键不等于行里有值，名字相同的两个维度量程可能完全不同。这四件事都不会报错，只会安静地把结论做偏。

本技能只回答**一个问题**：这份语料能不能回答你手头那个具体问题。答案是"能"时，剩下的动作是取数；答案是"只能答近亲问题"时，那也是合法结论，**不是数据不合格**——把它写清楚比扔掉它有用。

## 先写下来，再取数

在碰数据之前，用一句话写死两样东西。写不出来，说明问题本身没定，语料再大也答不了：

- **要回答的问题**，一句话，须能被证伪。
- **目标维度名与量程**。列出你要的每个维度的名字和取值范围。

后面第 4 闸要拿这份名单去和语料逐名对。没有它，"维度对不上"会退化成一句感觉。

## 第 1 闸 — 读真 schema，不读 README

README 和数据卡片描述的是**作者想让你看到的**字段。字段名以**真实行**为准。

- Hugging Face 用 `datasets-server` 的 first-rows 端点，不要靠猜。
- 记下真实键名。实测里有一份语料的真实键是 `soundness_avg` 这类带后缀的，而加载器按不带后缀的名字取，全部落空。

**一个键在第一条样本里存在，不等于它在全部行里存在。** 交给第 2 闸。

## 第 2 闸 — 逐字段算真覆盖率

数**真带值的行数**，报百分比，不要报"该字段存在"。

覆盖率不是装饰，它有两个用处：低于某阈值时该字段不能进模型；以及它常常提前暴露"这份语料其实是为别的任务准备的"。

⚠ **报分母要说死是哪个分母。** 实测同一份语料里，`Review` 数组的**条目数**是 60,650，而其中**带数值 rating 的**是 47,318——两个数都是真的，混用会让覆盖率凭空变 28%。任何"多少条"的句子都要说清数的是条目、带值的条目，还是行。

## 第 3 闸 — 母体里有没有难例和负例

按标签/状态分组，把每组的**取值范围**和**低于某阈值的占比**都印出来。判别式：**如果某一类的占比是 0，那么关于这一类的任何结论都不是外推，是空谈。**

实测对照，同一个模型、同一份代码，只换母体：

| 母体 | 低分段占比 | 拟合 R² |
|---|---|---|
| 500 篇，全是已录用 | **0.0** | 0.359 |
| 11,856 篇，含拒稿 | **0.1932** | 0.778 |

低分段不是样本量不够，是**母体里根本没有那一段**。母体补上低分段，同一个模型的 R² 就翻了一倍多。

还要显式问一句**这个源在结构上 withhold 了哪一类**。会议平台的公开 API 典型地只暴露已录用的作品——那是筛选器的性质，不是抓取失败，别去"绕过"它，换源。而一个没有这类限制的源，同样容易被误读成有。

## 第 4 闸 — 维度对名，交集小就当近亲

把第 0 步的目标名单和语料字段**逐名求交**，分两档印：

- `shared_exact` — 归一化后名字完全相同。
- `shared_stem_only` — 只有词干相同（`soundness` 对 `soundness_of_experiments`）。**这只是一个"去把两边的定义都读一遍"的线索，绝不是"两者含义相同"的证据。**

交集为空或极小时，正确的结论不是"数据不行"，而是**它能回答一个近亲问题**。实测：ICLR 的三子维度对上游七维，逐名交集只有 `soundness` 一个名字。

⚠ **交集小的时候，必须明令禁止回填。** 当一个同名词在两边的含义和量程都不同，把它当成同一个维度用，是把近亲拟合伪装成原问题闭合。把这句禁令写进产物，让下一个人绕不过去。

## 第 5 闸 — 分页与计数

**不重写这一闸，去 `browser-fetch-past-bot-challenges` 第 5、6 节。** 它们已经处理了翻页、offset、以及 throttled / empty / 真正缺席 三档分开计数。

本技能只补一条上游视角的用法：**母体少了几百篇而分母正是覆盖率的时候，那不是取数问题，是结论问题。**

## 判决 — 三态，不许二态

| 判决 | 什么时候 | 该做什么 |
|---|---|---|
| `answers_the_question` | 维度对得上，母体含所需类别 | 用它 |
| `answers_a_neighbour_question` | 维度对不上，但能回答一个说得出名字的近亲问题 | **用它做近亲分析，并把近亲是哪件事写死** |
| `does_not_answer` | 两者都不成立 | 换源，或承认这个问题在这个源上无解 |

任何一态都要把**取样边界**写进产物、放在数字旁边。母体里只有已录用的作品，就撑不起任何关于被拒作品的论断，**无论样本内拟合多好**——那是外推，不是插值。

## 附 — 一个可直接跑的普查脚本

无第三方依赖。取一个语料文件，打印行数、逐字段非空率、标签分布、低于阈值的占比、以及维度名交集。

```python
#!/usr/bin/env python3
"""Census an external corpus before fitting anything to it."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path


def load_rows(path: Path) -> list[dict]:
    if path.suffix.lower() in {".csv", ".tsv"}:
        delim = "\t" if path.suffix.lower() == ".tsv" else ","
        with path.open(encoding="utf-8", newline="") as fh:
            return list(csv.DictReader(fh, delimiter=delim))
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        for key in ("papers", "data", "rows", "records"):
            if isinstance(payload.get(key), list):
                payload = payload[key]
                break
        else:
            payload = next((v for v in payload.values() if isinstance(v, list)), [])
    if not isinstance(payload, list) or not all(isinstance(r, dict) for r in payload):
        raise ValueError("corpus is not a list of objects")
    return payload


def numeric(value) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if out == out else None


def normalise(name: str) -> str:
    return name.strip().lower().removesuffix("_avg").replace("-", "_")


def stem(name: str) -> str:
    base = normalise(name)
    for cut in ("_of_", "_to_", "_in_", "_for_", "_relative_"):
        i = base.find(cut)
        if i > 0:
            return base[:i]
    return base


def census(path, target_col, label_col, target_dims, corpus_dims, low_below):
    rows = load_rows(path)
    n = len(rows)
    if n == 0:
        raise ValueError("corpus has zero rows")
    keys = sorted({k for row in rows for k in row})
    per_field = {
        k: round(sum(1 for row in rows if row.get(k) is not None and row.get(k) != "") / n, 4)
        for k in keys
    }
    observed = [k for k in keys
                if corpus_dims is None or normalise(k) in {normalise(d) for d in corpus_dims}]
    target = {normalise(d) for d in target_dims}
    names = {normalise(k): k for k in observed}
    exact = sorted(set(names) & target)
    shared_stems = {stem(k) for k in observed} & {stem(d) for d in target_dims}
    stem_only = sorted(c for c in shared_stems if normalise(c) not in exact)

    labels = {}
    if label_col and label_col in keys:
        labels = dict(Counter(str(row.get(label_col)) for row in rows).most_common())

    values = [numeric(row.get(target_col)) for row in rows]
    usable = [v for v in values if v is not None]
    low_share = (round(sum(1 for v in usable if v < low_below) / len(usable), 4)
                 if low_below is not None and usable else None)

    groups = {}
    if label_col and label_col in keys and low_below is not None:
        buckets = {}
        for row, val in zip(rows, values):
            if val is not None:
                buckets.setdefault(str(row.get(label_col)), []).append(val)
        for label, vals in sorted(buckets.items()):
            groups[label] = {"n": len(vals), "mean": round(sum(vals) / len(vals), 3),
                             "share_below_threshold": round(
                                 sum(1 for v in vals if v < low_below) / len(vals), 4)}
    return {"corpus": str(path), "n_rows": n, "n_fields": len(keys),
            "target_col": target_col, "target_col_non_null": per_field.get(target_col),
            "target_col_range": [min(usable), max(usable)] if usable else None,
            "share_below_threshold": low_share, "field_non_null": per_field,
            "label_distribution": labels, "by_label": groups,
            "dimension_names": {"corpus_has": sorted(names), "target_needs": sorted(target),
                                "shared_exact": exact, "shared_stem_only": stem_only,
                                "target_only": sorted(target - set(names)),
                                "stem_note": ("a shared stem is a cue to read both definitions, "
                                              "never evidence the scales mean the same thing")}}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus")
    ap.add_argument("--target-col", required=True)
    ap.add_argument("--label-col", default=None)
    ap.add_argument("--target-dims", default="")
    ap.add_argument("--corpus-dims", default=None)
    ap.add_argument("--low-below", type=float, default=None)
    args = ap.parse_args()
    path = Path(args.corpus).expanduser()
    if not path.exists():
        print(f"UNREADABLE corpus: {path} does not exist", file=sys.stderr)
        return 2
    try:
        out = census(path, args.target_col, args.label_col,
                     [d for d in args.target_dims.split(",") if d],
                     [d for d in args.corpus_dims.split(",") if d] if args.corpus_dims else None,
                     args.low_below)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"UNREADABLE corpus: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(out, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

存成 `corpus_census.py`，然后：

```
corpus_census.py CORPUS --target-col rating_avg --label-col status \
  --target-dims originality,claims_well_supported,soundness_of_experiments \
  --corpus-dims soundness_avg,presentation_avg,contribution_avg --low-below 4
```

退出码 0 是普查成功，2 是语料读不了。**读不了要报"读不了"，不要报"没有这一类"。**

## 收尾 — 验完再说做完

改过脚本或改过阈值之后，按这三步收，顺序不能换：

1. **最后一次改动之后实跑一次**，拿到回执。
2. 用回执里的数去更新正文里引用的数。
3. **真调用一次本技能，读它被渲染后的样子**，而不是读盘上的文件。

第 3 步是唯一能抓到"投递时被吃掉"那类缺陷的路子——正文里的 `$` 紧跟数字会在渲染时变成空串，文件本身完全正常，只在写它的人和读它的人之间发作。正文里写金额一律用 `USD 5,000` 这种不带 dollar 符号的形式，连"别这么写"的那个反例也不要带字面 dollar 符号。

## 收尾清单

- [ ] 问题和目标维度名单已经写下来
- [ ] 真实 schema 从真实行读过，不是从 README
- [ ] 每个所需字段报了非空率，分母是行
- [ ] 报"多少条"时说清了数的是条目、带值条目还是行
- [ ] 标签分布和低分段占比都印了，没有哪一类占比是 0 却被当结论用
- [ ] 维度交集分 `shared_exact` / `shared_stem_only` 两档印过
- [ ] 交集小的话产物里写了"禁止回填"那句禁令
- [ ] 判决是三态之一，且取样边界写在数字旁边
