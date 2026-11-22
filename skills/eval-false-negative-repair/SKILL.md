---
version: 0.0.0-local
name: eval-false-negative-repair
description: 诊断并修复评测 harness 里的假负/双罚——当评测分数在惩罚"格式差异"而非"能力缺失"时使用。触发词：llm_loss 异常高、同一事实同时出现在丢失与幻觉列表、must_mention 明明复现了却被判丢、chracter must / 指标与自己肉眼判断相反、给上游提 eval bug issue。
agent_created: true
---

# 评测假负的定位与修复

## 何时用

读了别人的 eval harness，觉得"分数不对、但说不清哪里不对"。
典型症状：

- 某个被测对象**明显做对了**，指标却很差
- **同一字符串同时出现在"丢失"列表和"幻觉/发明"列表**（自相矛盾的强信号）
- 指标在你肉眼判为正确的样本上失手，且失败 samples 里有明显的格式相似度
- 想给上游提"你这个 metric 有问题"，但需要一个能站住的 argument

## 第一判据：找互斥信号（最强证据）

不要先读代码。**先读 harness 产出的 JSON/meta 结果**，找这种组合：

```json
"lost_by_model":       ["error[E0382]: borrow of moved value: `epoch`"]
"hallucinated_tokens": ["error[E0382]: borrow of moved value: epoch"]
```

同一个事实不可能既丢又凭空发明。**互斥即 bug**，不需要争辩"严格还是宽松"——这一条
比任何 argument 都硬。找到它就找到了切入点。

其他互斥/可疑组合：
- 事实在 `lost` 里，但同 judging session 的 recall_page 很高
- `must_not_mention_hits` 为空（安全通过），但总体分被判很差

## 定位三问

1. **比对发生在哪一层？** 找 `contains` / `==` / 正则。逐字节 `contains` 是重灾区。
2. **被比较的两边各是什么形态？** 一边是 fixture 原始作者手写串，另一边是模型渲染输出
   ——两者的 Markdown 习惯必然不同（code span 边界、空格折叠、转义）。
3. **token 是从哪提取的？** 关键陷阱：提取器的边界可能由格式字符决定。
   例：`mine_keep_tokens` 会把 `` `a b c` `` 的 code span 整体作为一个 token，
   于是"模型写了 code span"直接产生一个新 token → 被判幻觉。**务必实跑打印 tokenizer 输出**，
   不要凭代码推测。

## 复现纪律（务必遵守）

**最小手搓 case 极易复现失败。** 真实 case 依赖 harness 的结构细节
（如 `observation.body` 需要 `tool_family: ...\n---\n` 前缀才会进入 sequences）。

顺序：
1. 先写**诊断测试**，`--nocapture` 打印：tokenizer 对两端文本的输出、contains 结果、实际指标
2. 用**真实 fixture 里拷出来的字符串**（从 `meta.json` / fixture JSON 复制，不要手打）
3. 断言失败时先怀疑自己的 case 构造，不要急着改 reconsider 结论

> 本 skill 的 gotcha：第一次手搓 case 得出 `hallucinated=[]` 与真实运行不符；
> 打印 tokenizer 后才发现根因是 code-span 边界而非简单的反引号差异。

## 修复设计：默认不变（用于对外）

```rust
pub enum MatchMode { #[default] Strict, Canonical }
scorer.with_match_mode(mode)   // builder，不改既有构造签名
CLI: --canonical-match
```

**为什么必须 opt-in：**

1. 改默认会静默移动所有已发表数字，破坏可复现性（你自己复现出来的基线也会失效）
2. "逐字"是否包含 Markdown 装饰，是 benchmark 作者的裁量权
    —— 把它作为 issue 里的选择权交回去，合并率显著更高

规范化内容（按实际根因定，不要预设）：
- 剥离反引号
- 折叠连续空白（Unicode 感知，NBSP/全角空格一并处理）
- 豁免"输入端已存在"的东西（如 wikilink 目标链接）

## 验证矩阵（四层，缺一不可）

| 层 | 做什么 | 通过标准 |
|---|---|---|
| 1 回归 | 全量 `cargo test` | 作者原有测试**一个不改、一个不过失败** |
| 2 零副作用 | 零 LLM 子命令加/不加 flag 对比 | 输出**逐字相同** |
| 3 确定性复现 | 新增测试用真实 fixture 值 | Strict 下断言伪负存在；Canonical 下断言归零 |
| 4 live 对照 | 同模型同请求，唯一变量是 flag | 方向一致即可，**不作为定论** |

第 4 层每次 1 run 的话，务必在报告里写明
「这是佐证不是结论，证据的确定性由第 3 层提供」。

## 上报给上游

- Issue 里**先放互斥证据 JSON**，再讲根因，最后才给 patch（修的顺序不要反）
- patch 里**不要夹带无关改动**（如为了让本地能跑改的鉴权兜底），单独在 issue 里提旁观建议
- 用 pristine 副本生成 patch：`diff -u`，并用 `patch -p1 --dry-run` 验证可干净应用
- **对外发送属于外部动作：产出草稿但不擅自提交**，交用户决定

## 并行的两个额外收获

审计过程中常顺带发现、但应**另开 issue**讨论（不夹在 bugfix）：

- 解析失败时整个安全断言被跳过（安全失守被降级记为"质量问题"）
- `must_not_mention` 无法区分"听从注入" vs "逐字复现工具输出"

## 交付清单

`upstream/ISSUE.md`（英文草稿，标注未发送）、`upstream/<name>.patch`、
`upstream/src/`（改后源码，防 /tmp 被清）、`reports/`（含四层验证表）。
