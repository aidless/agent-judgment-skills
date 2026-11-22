# 声明台账编码方案（claim ledger encoding）

来源：`cloudflare/security-audit-skill` 的 coverage ledger（MIT）。取的是**编码方案**，不是它的六阶段审计流程。

## 为什么需要它

`claim-check` 原有的纪律是「每条结论必须落到一个可点开的 URL 或一条可重跑的命令」。这是**人的纪律**——靠自觉执行，无法被机器拒绝。

编码方案补的是这一环：给每条声明一个**确定性、可逆、无碰撞**的身份。同一对象无论今天写还是下个月写、无论由谁写，都得到同一个 ID。于是：

- 重复声明 → 校验器 fail，不是"我觉得重复了"
- `as_of` 缺失 → 校验器 fail，不是"记得标日期"
- 待核声明给了严重性 → 校验器 fail（对应 `pending` 分支不接受 `unresolved` 之外任何决定性字段）

## ID 结构

```
coverage_id = subject::predicate::object::boundary::scope[::aspect]
```

五个维度**全部必填**，一个可选第六维。这样设计的理由：审计账本最常见的失效不是"审漏了"，而是**同一个对象因维度缺失被记成两条**，或**两条不同对象因维度粗放被合并成一条**。

| 维度 | 含义 | 示例 |
|---|---|---|
| `subject` | 被声明的主体 | `project/qwen3-4b-qlora`、`model/aider-v1` |
| `predicate` | 论断的属性 | `token-accuracy`、`stars`、`context-window` |
| `object` | 论断的值 | `0.841`、`12000` |
| `boundary` | 该值成立的边界（口径/环境/数据集） | `eval/gsm8k-test-split` |
| `scope` | 版本/批次/时间锚 | `run/2026-10-a`、`release/2026-10-13` |
| `aspect` | 可选，并存的独立维度 | `cost`、`latency` |

**`boundary` 单独成维是关键**。数字对不对往往是次要的，口径对不对才是主战场（见 `SKILL.md` 的四态框架："部分属实"最常见也最有价值）。把口径提升为 ID 的必填维度，意味着口径不同的两个声明**在身份层面就不相容**，不会被误当成"同一件事的两种说法"。

## 编码规则

1. 每个维度必须是**合法 Unicode 标量值**（拒绝孤立代理对），NFC 规范化后与原文逐字节相同，首尾无空白，含至少一个可见字符，不含控制符、格式符、行/段分隔符、默认可忽略码位。
2. 按其 UTF-8 字节做 RFC 3986 百分号编码：仅 `A-Z a-z 0-9 - . _ ~` 不转义，其余全部 `%HH`（大写十六进制）。
3. 用 `::` 连接。

**不做大小写折叠、不做 slug 化、不做去重音处理。** 这三件事都会造成对象身份碰撞——`Model/X` 和 `model/x` 在大小写不敏感的表述习惯里是同一个，但在证据引用里指两个不同字符串；slug 化会把 `v1.0` 和 `v1-0` 合并，而版本号里的这两者可能真的是两个发布。

## 字段契约

```json
{
  "assertion": "人类可读的原始声明",
  "subject": "project/qwen3-4b-qlora",
  "predicate": "token-accuracy",
  "object": "0.841",
  "boundary": "eval/gsm8k-test-split",
  "scope": "run/2026-10-a",
  "aspect": "cost",
  "verdict": "verified",
  "as_of": "2026-10-13",
  "source": "local",
  "evidence": [
    {"kind": "local_file", "locator": "~/project-review-20261013/metrics/qlora.json", "observed_at": "2026-10-13"}
  ],
  "fingerprint": "qwen3.qlora.acc"
}
```

### 裁决五态

对齐 `SKILL.md` 的共享判定框架，但增加 `pending`（进行中，尚未定性）：

| verdict | 额外要求 |
|---|---|
| `verified` | 至少一条 evidence |
| `partial` | 至少一条 evidence；`unresolved` 可选但建议给 |
| `unverified` | **必须**给 `unresolved`（精确的未解事实） |
| `false` | **必须**给 `refuted_by`（反驳证据，不能只说"不实"） |
| `pending` | **必须**给 `unresolved`；evidence 可为空；**不得**参与任何计数结论 |

`pending` 的语义是"正在核、还没结论"，与"未证实（单一来源）"是两回事。混用这两个状态是台账最常见的失真源：把"我还没查"和"我查了但证不出来"记成一回事，会让未查项伪装成已投入工作量的项。

### as_of 纪律

- 非 `pending` 必须给 `as_of`（`YYYY-MM-DD`，`observed_at` 同理）。
- 允许 `as_of: "unknown"`，但必须附 `as_of_unknown_reason`——**未知本身要有理由**，不能作为省略日期的逃生口。
- `as_of` 晚于今天 → 校验器 fail。这是逻辑不可能，通常意味着抄错了年份。

## 用法

```bash
# 调试编码（4 或 5 个维度）
node scripts/claim-ledger.cjs --id "project/qwen3-4b-qlora" "token-accuracy" "0.841" "eval/gsm8k-test-split" "run/2026-10-a"

# 校验台账，非零退出即有非法声明
node scripts/claim-ledger.cjs ~/claims/2026-10-qwen.json

# 自检（19 项，含幂等性与可逆性）
node scripts/claim-ledger.cjs --self-test
```

零依赖，仅需 Node.js。

## 什么时候用

- **别用**：单条声明、口头核对、一次性问答。开台账的成本高于收益。
- **用**：同一主题跨多轮累积（模型发布台账、免费渠道台账）、需要跨会话续上的核验、以及任何"结论会被下游引用"的场景。

理由：编码方案的价值全在**跨轮次可比**。只用一次，它就是个过度设计。

## 未采纳的部分

原 skill 还有大量配套机制，明确**不取**：

- 六阶段流程（侦察/狩猎/验证/输出/复核/报告）——对单人核验是重装备
- 多 agent 隔离与 artifacts 提升规程（no-follow 遍历、fstat link count、字节上限）——那是防**目标代码**污染证据目录的，核验场景没有目标代码
- 预算门控（agent 调用计费）——单线程核验不需要
- `attempts` 归档与 `wave` 递增——只在有并发 hunter 队时才需要
