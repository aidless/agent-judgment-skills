---
version: 0.0.0-local
name: evidence-hub
description: 整理论文或合规 claim 证据与分层审批；映射 EU AI Act、ISO 42001 并计算 readiness。
metadata:
  local-revision: 2026-10-26.1
---

# evidence-hub — Evidence Hub 文件夹治理

VerifyWise 的 Evidence Hub 模式在 paper-writing-agent 上的最小落地。

## 什么时候用

- 组织 TMLR/EU AI Act/ISO 42001 合规证据时；
- 需要分层审批（Reviewer→Editor→Admin）时；
- 需要 readiness 评分时。

## 文件夹契约

```
evidence_hub/            # 或 study_repos/evidence_hub_template/
├── claims/              # 单条 claim 一 JSON，status: verified|inconclusive|draft
├── evidence/
│   ├── EU_AI_Act/
│   ├── ISO42001/
│   └── NIST_RMF/
├── approvals/           # 分层审批记录
├── readiness/           # readiness 快照 JSON
└── generated/
    └── evidence_manifest.json  # 自动生成（verify_claim_ledger 校验）
```

模板已落盘：`F:\deepseek\study_repos\evidence_hub_template\`（E211）

## claim → evidence 映射

- 每条 `CR-XXX` claim 在 `claims/CR-XXX.json` 记录 `evidence_refs[]`
- `evidence/<framework>/` 下按框架存放证据文件（与 `evidence_manifest.json` 一致）
- `verify_claim_ledger` 校验：无证据的 `verified` → FAIL；`inconclusive` 需命名缺失证据

## 分层审批

- `Reviewer` 读+批准/驳回，`Editor` 读+写，`Admin` 全量，`Auditor` 只读
- `approvals/<claim_id>.json` 记录 `approver / decision / trace_id / run_id`

## readiness 评分

`readiness/sample_readiness.json` 示例：
```json
{"claims":2,"frameworks":["EU_AI_Act","ISO42001"],"approvals":1}
```
实际：`requirements + assessments + evidence` 加权，Dashboard/Trust Center 双视图。

## 检查清单

- [ ] claims/ 每条有 evidence_refs
- [ ] evidence/<framework>/ 文件与 manifest 一致
- [ ] approvals/ 分层记录完整
- [ ] `verify_claim_ledger` PASS

## 证据

- `F:\deepseek\study_repos\evidence_hub_template\README.md`
- `F:\deepseek\.agent-memory\essence\ESSENCE_LEDGER.md` E211 verified + `ledger/lessons.md` L1003

## 何时用 / 何时不用

**满足任一即用本 skill（3类触发）：**

1. **组织 claim 证据**：需将 CR-XXX claim 与证据文件一一映射，建立 evidence_hub/ claims/ evidence/ 治理结构
2. **映射合规框架**：需按 EU AI Act / ISO 42001 / NIST RMF 等框架组织证据，生成 evidence_manifest.json
3. **分层审批与评分**：需 Reviewer→Editor→Admin 分层审批与 readiness 加权评分（requirements+assessments+evidence）

**不在本 skill，用别的:**

- 论文写作与 claim 起草 → `paper-writing-agent` / `academic-writing`
- 通用评测与 judge 校准 → `research-kit-usage` / `model-evaluation`
- 长程任务与跨会话记忆 → `continuous-memory`


## 决策框架（3分支决策树）

```text
claim→evidence映射 → 分层审批 → readiness评分
       │                │              │
       ├─每条CR-XXX.json写evidence_refs[] → 校验无证据verified→FAIL
       ├─Reviewer(读+批)/Editor(读+写)/Admin(全量)/Auditor(只读) → approvals/<claim>.json
       └─requirements+assessments+evidence加权 → Dashboard/Trust Center双视图
```

执行顺序：
1. **L1 映射**：为每条 claim 建 `claims/CR-XXX.json` 并填 `evidence_refs[]`，对齐 `evidence/<framework>/`
2. **L2 审批**：按角色写 `approvals/<claim>.json`（approver/decision/trace_id/run_id）
3. **L3 评分**：汇总 claims/frameworks/approvals 生成 `readiness/*.json`，`verify_claim_ledger` 必须 PASS


## 输入输出

| 输入 | 格式 | 说明 |
|------|------|------|
| 单条 claim | `claims/CR-XXX.json` | 含 `status: verified|inconclusive|draft` 与 `evidence_refs[]` |
| 证据文件 | `evidence/<EU_AI_Act|ISO42001|NIST_RMF>/...` | 按框架分目录存放 |
| 审批记录 | `approvals/<claim>.json` | 含 approver/decision/trace_id/run_id |
| 模板 | `F:\deepseek\study_repos\evidence_hub_template\` | E211 落盘模板 |

| 输出 | 路径/格式 | 校验 |
|------|-----------|------|
| 证据清单 | `generated/evidence_manifest.json` | 自动生成，与 evidence/ 一致 |
| 校验结果 | `verify_claim_ledger` PASS/FAIL | 无证据的 verified→FAIL；inconclusive 需列缺失证据 |
| 审批快照 | `approvals/*.json` | 角色权限与 trace 完整 |
| readiness 快照 | `readiness/*.json` | `claims/frameworks/approvals` 加权分 |

## Out of Scope

- 不做与证据中心无关的通用工程/写作/评测实现（由对应域 skill 负责）
- 不自行改 preset/提示词（需用户批准，走 self-evolution 协议）
- 不编造数据/引用（需证据支撑）
- 不替代外部审计，仅提供映射与审批痕迹供审计复核

## 示例请求

- "把 CR-001..CR-010 按 EU AI Act 组织证据" → 建 claims/ + evidence/EU_AI_Act/ + manifest
- "为这 5 条 claim 做 Reviewer→Editor→Admin 分层审批" → 生成 approvals/*.json 并验 trace_id
- "生成 readiness 评分并在 Dashboard 展示" → readiness.json 加权分 + 双视图
- "校验 claim ledger 是否有无证据的 verified" → 运行 verify_claim_ledger 报告 FAIL 项
- "按 ISO 42001 映射现有证据" → evidence/ISO42001/ 重组织并更新 manifest

> 补齐于 2026-08-26（E274 模板化，skydock 批量）
