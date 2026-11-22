---
version: 0.0.0-local
name: multi-judge-adjudication
description: 用多个 LLM judge 以 2:1 多数裁决语义标签，并按数据集校准 judge 的 FPR/FNR。
metadata:
  local-revision: 2026-10-26.1
---

# multi-judge-adjudication — 多模型标签共识裁决

## 何时用 / 何时不用

**硬清单 — 满足任一即用本 skill：**

1. **语义等价判定**：需判定“模型回答 vs gold”是否语义等价（非字面匹配），答案含长句/数值+单位/英文同义词/中英混排/下标化学式（如 H₂O/ascorbic acid/“H 氢元素”）
2. **匹配器漏判风险**：字符串/规则匹配器系统性漏判语义正确答案（360行实证：匹配器 acc0.600 vs 共识0.781，ECE 0.258→0.133），需替代脆弱匹配器
3. **judge 分歧高**：已试单/双 judge 且 κ<0.7、分歧>15%，或需论文/评测可辩护的最终真值来源（偏差画像以共识/人工为参照，非匹配器）

**不用本 skill：**

- 纯字面精确匹配即可（如 ID/代码输出 exact match）→ 用 `label_match.py` 字符串匹配器
- 单一确定性规则无歧义（如正则可全覆盖）→ 无需 LLM judge
- 已有 κ≥0.85 且无系统偏差证据 → 单 judge + 人工抽检即可，过度裁决浪费

## 核心结论(实证, 2026-08-16)

- **3-judge 2:1 共识 >> 字符串匹配器**: 360 行上 acc 0.781 vs 0.600, ECE 0.133 vs 0.258(−48%)。
- **单 judge 偏差会骗过匹配器校准**: 严 judge 与脆弱匹配器"同病相怜"→ acc 虚高;
  宽容 judge 判对匹配器漏掉的答案 → FPR 虚高。偏差画像必须以共识/人工为参照, 不能以匹配器为真值。
- **弱 judge 会拖垮简单多数**: 剔除策略(acc<0.6 不投票)或 acc 加权, 而非简单多数。
- **共识残余错误** = judge 共同偏差(如两个 judge 都误判"是的…"开头), 需第 4+ 异源 judge 或分歧人工复核。

## 流程

1. **收集判定**: 每答案由 ≥2 个异源 LLM judge 判定(语义等价 prompt, temperature=0,
   输出 JSON {semantically_correct, confidence})。云端 ollama: `judge_answers.py --judges "m1,m2,..."`;
   增量补判(不覆盖现有): `add_judge_qwen3.py --judge <新模型> --only-disagreement`(只判分歧对, 省时)。
2. **偏差画像(数据集校准)**: 对每 judge 算 acc/FPR/FNR(gold 为真值)——`analyze_cloud_results.py`。
3. **共识标签**: 2:1 多数(分歧对由第 3 judge 打破)——`consensus_label.py`。
4. **对比**: 共识 vs 匹配器/单 judge 的 acc/ECE/Brier——`consensus_ece.py`;
   翻转样例人工核对——`audit_flips.py`。
5. **声明**: 最终标签真值来源写入证据包(如 label_truth_consensus_declaration.md)。

## 纪律(血泪教训)

1. **join 键必须 (source, 组内idx)**: dual_judge.jsonl 的 idx 是全局 1-450(每 source 90 行连续),
   本地源文件顺序不同——按全局 idx join 会错配(曾出现"曹雪芹=曹雪芹判 False"的荒谬结果)。
2. **匹配器局限先承认**: 下标字符(H₂O)/英文同义词(ascorbic acid)/中英混排("H 氢元素")/长句数值
   是字符串匹配器的系统性漏判点; 升级 label_match 时保持向后兼容(旧规则不破坏),
   改权威实现后必须重跑 verify_labels + recompute 确认 outcome 变化(唯一权威在
   papers/calibration-self-improvement/scripts/label_match.py, 云端/技能侧只放镜像)。
3. **溯源**: 判定记录带 judge/模型/raw/时间; 结果 JSON 带 reviewer/mode 标记(同 E078)。
4. **负结果如实报**: 若多模型不提升(如只有 2 judge 且一强一弱), 报"加权退化为最优单 judge", 不硬凑。

## 工具位置

- 本机分析: `cloud-gpu-setup/judge-cloud/`(multi_judge_adjudication.py / analyze_cloud_results.py /
  consensus_label.py / consensus_ece.py / audit_flips.py / label_match.py 镜像)
- 云端执行: `judge-cloud/run_cloud_all.sh`(枚举 ollama 全部模型) / `add_judge_qwen3.py`(增量补判)
- SSH 助手: `cloud-gpu-setup/cloud_ssh.py`(paramiko, 密码经参数/CLOUD_PW 环境变量)
- 权威匹配器: `papers/calibration-self-improvement/scripts/label_match.py`(v3, 勿在别处另造)

## 验收

- selftest(合成 4 judge: 弱 judge 拖垮 simple, weighted/trimmed 恢复)
- 真实数据: 共识 vs 匹配器 ECE 对比落盘 + 翻转样例人工核对清单

## 决策框架

**五步分支树（匹配器 → κ → bias画像 → 2:1共识 → 第4 judge）：**

```
[步1 匹配器基线] ──▶ 跑权威 label_match.py (papers/.../scripts/label_match.py v3) → 输出 acc_match/ECE_match + 漏判清单（下标(H₂O)、同义词(ascorbic acid)、中英混排、同义长句）
    │ 若漏判>10% 或 含单位/同义词 → 直接进多 judge 流程

[步2 κ分歧检测] ──▶ 双 judge 先判 (temperature=0, JSON {semantically_correct, confidence}) → 计算 Cohen's κ
    ├─ κ ≥0.7 且分歧<15% → 单 judge + 抽检可接受，记录 κ
    └─ κ <0.7 或 分歧≥15% → 触发 3-judge 共识

[步3 bias画像] ──▶ 以共识/人工为真值（绝不以匹配器为真值）计算每 judge acc/FPR/FNR
    ├─ acc<0.6 → 弱 judge：剔除 (trimmed) 或 acc加权，不用简单多数
    └─ 系统偏差（同病相怜/过宽过严）→ 记录画像，校准后续权重

[步4 2:1共识] ──▶ 3-judge 2:1多数裁决 → consensus_label.py → 输出 consensus.jsonl (分歧由第3 judge打破)
    ├─ 对比 consensus vs 匹配器/单 judge：consensus_ece.py → acc/ECE/Brier
    └─ 翻转样例 audit_flips.py → 人工核对清单，必须落盘

[步5 第4 judge / 人工兜底] ──▶ 若 3-judge 仍有共识残余错误（共同偏差，如都误判“是的…”开头）→ 加第4异源 judge 或分歧人工复核
    └─ 声明真值来源 → label_truth_consensus_declaration.md (reviewer/mode 标记同E078)

跨域复合 → 先查 `_domain/*.md`；不确定 → 问用户一句或 `ask.py --list-routes`
```


## 输入输出

| 输入 | 输出 | 说明 |
|------|------|------|
| 答案集 `answers.jsonl` (id, context, gold, generated) + judge列表 `m1,m2,m3` | 判定表 `judgments.jsonl` (id, judge, semantically_correct, confidence, raw, time) | `judge_answers.py --judges "m1,m2"` temperature=0；增量补判 `add_judge_qwen3.py --only-disagreement` |
| 同上 + 真值 `gold_label` | bias画像 `per_judge_acc.csv` (acc/FPR/FNR/κ) | `analyze_cloud_results.py`；以共识/人工为真值，不以匹配器 |
| 判定表 (≥2 judge) | 共识标签 `consensus.jsonl` + `consensus_report.json` (acc/ECE/Brier) | `consensus_label.py` 2:1多数；`consensus_ece.py` 对比匹配器/单judge |
| 翻转样例 | 人工核对清单 `flips_audit.md` + 声明 `label_truth_consensus_declaration.md` | `audit_flips.py`；结果 JSON 带 reviewer/mode 标记；join键=(source, 组内idx)防错配 |

## Out of Scope

- 不做与 多法官仲裁 无关的通用工程/写作/评测实现（由对应域 skill 负责）
- 不自行改 preset/提示词（需用户批准，走 self-evolution 协议）
- 不编造数据/引用（需证据支撑）

## 示例请求

- "用 multi-judge-adjudication 帮我 需要多 judge 仲裁" → 调本 skill
- 真实示例：360行上匹配器漏判 H₂O/同义词 → `judge_answers.py --judges "qwen3-8b,llama-3-8b,mistral-7b"` → κ=0.62 (<0.7) → 2:1共识 acc0.781 vs 匹配器0.600，ECE 0.133 vs 0.258
- "分析一下 多法官仲裁 的效果" → 本 skill + `statistical-analysis` 联动（需以共识为真值的偏差画像）

> 补齐于 2026-08-26（E274 模板化，skydock 批量）
