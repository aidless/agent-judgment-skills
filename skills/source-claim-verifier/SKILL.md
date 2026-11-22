---
name: source-claim-verifier
description: Use when a report, paper, colleague, or your own earlier note claims that a source repository contains a specific symbol/function/keyword — especially "there is a function X()", "constant Y with N items", "grep shows 0 hits for Z", "this repo implements W". Verifies the claim against a bound snapshot before you cite it. Triggers: 引用源码声明前核实、报告里的函数名真的存在吗、0 命中靠谱吗、幻觉符号、符号核验、source-grounded claim、别把推断当事实.
agent_created: true
---

# 源码声明核验器

## Overview

转述者（含你自己上一轮的报告）说「源码里有 X 函数 / 某词 0 命中」时，**这句话在被执行前只是假设**。本 skill 把它变成可复算判定，抓三类病：幻觉符号（凭空造出的函数名）、语义假阳（词面命中≠功能兑现）、声明-快照错绑（A 仓库的 0 命中被安到 B 仓库）。

核心原则：**引用任何源码声明前，必须在与声明绑定的快照上逐字核验；核验门自己要能红。**

## When to Use

- 报告/笔记/论文里点名了具体符号：`foo()`、`class Bar`、`CONST_X`、`N 项`
- 出现「全库 0 命中 / 未实现 / no hits」这类否定声明
- 要把别人的调研结论、子代理产出、自己早期笔记当证据引用
- 多个项目/快照混在一起，怀疑张冠李戴
- 不该用：`ts-claim-verify`（验运行时行为，需跑测试）、`claim-check`（验报告元信息如星标/版本/定价）、`verification-gate`（把方法论做成常驻闸）。本 skill 专管「某个字面符号/关键词在指定快照里到底有没有、命中是什么」。

## 四道检查（缺一不可）

### 0. 绑身份（先做，否则后面全错）
声明必须绑定一个快照身份。核验前先确认：
- HEAD / commit、version、快照落盘时间
- 声明里写的仓库名 == 实际核验的快照（本skill抓过的真bug：把 superagent 的「cloud/watchdog 0命中」安到 OpenClaw 快照，后者代码里有 cloud 7500 处）

`synopsis = git -C <snap> rev-parse HEAD` 与声明里声称的 HEAD 逐字比；不一致就停。

### 1. 符号逐字核验（抓幻觉）
把声明里的每个符号名做**大小写不敏感子串**扫描：`openclaw_session_jsonl_to_atif_steps`、`BaseClawAdapter`、`DENY_TOOLS`、五个钩子名……
- 0 命中 → 幻觉（或版本错绑，先回检查 0）
- 有命中 → 记 `path:line` 与原文措辞
- 用子串而非 `\b` 词边界：`\brecall\b` 会漏 `recalled`，制造假绿

### 2. 语义消歧（抓假阳/假阴）
词面命中 ≠ 功能兑现，词面 0 命中 ≠ 功能缺失。逐行判断命中语义：
- 假阳例：`inline` 在 CSS 是 `display:inline`、在 GitHub 是 `inline review comment`，都不是「Inline-Spill 上下文机制」；`recall` 是飞书「消息撤回」；`atif` 命中 `facultatif`（法语）/`Adaptatif`（印尼语）翻译，以及 `lstatIfExists` 的 token 内子串（`l-s-TATIF-Exists`）
- 假阴例：只扫代码扩展名会漏配置/文档里的命中；`cloud` 在 .ts/.py/.rs 是 7500 处、全文件类型是 19444 处——口径不同数字差一个量级
- 辩证坑：子串匹配会假阳（`atif`⊂`lstatIfExists`），词边界 `\b` 会假阴（`\brecall\b` 漏 `recalled`）。正解是子串扫描 + 语义白名单逐行消歧，二者都不省。
- 把消歧白名单（哪些命中算非目标语义）**写进脚本**，否则别人复算得到不同数字

### 3. 反向守卫 + 反证（门要能红）
- 正向门：幻觉符号应 0 命中、真实对应物必须有命中（防止「全判不存在」的反向假门）
- 反证：注入一个已知真实符号，断言核验门会报红（`: PROVE_RED_OK`）。没看到红的门不可信
- 确定性：同输入重跑计数签名一致

## Quick Reference

| 失败类型 | 症状 | 检查 |
|---|---|---|
| 幻觉符号 | 函数名很具体但全库 0 命中 | §1 逐字子串扫描 |
| 语义假阳 | 词面命中数远大于声明的「0」 | §2 逐行消歧 + 白名单 |
| 声明-快照错绑 | 同一词在两快照命中数天差地别 | §0 核对 HEAD/version |
| 假绿门 | 用了 `\b` 漏掉复合词；或只扫一类文件 | §2 子串+全文件类型+§3 反证 |

## 实现

可复用脚本：`scripts/verify_source_claim.py`（单次 walk 建索引 + 四道检查 + 反证模式）。先核对快照身份，再填空三类符号表：

```python
CLAIMED_SYMBOLS = [...]        # 声明点名的符号，期望 0 命中（幻觉候选）
REAL_COUNTERPARTS = {...}      # 真实对应物，期望有命中（反向守卫）
SEMANTIC_BENIGN = {...}        # 词面命中的已知非目标语义正则
```

跑：`python3 scripts/verify_source_claim.py --repo <snap> --head <声明HEAD>`
反证：`python3 scripts/verify_source_claim.py --repo <snap> --prove-red`

## Common Mistakes

- **只信内置 grep 工具**：本环境的内置 grep 曾在超大快照上对所有词（含必然命中的 `session`）返回 0，是工具故障；换系统 `grep -r` 才拿到真实结果。符号核验若出现「所有词都 0」，先怀疑工具，用 `function`/`the` 做对照探针
- **扫得太慢**：几万文件的快照，逐词 `rglob` 会超时；单次 `os.walk` 建索引再多次匹配
- **把勘误写回原文却忘了标作废**：修正报告时，每个幻觉符号处要标「幻觉/作废」，避免残留被当有效引用

## Real-World Impact

本 skill 的 RED 场景来自真实事故：一份调研报告点名的 5 个 OpenClaw 符号（`openclaw_session_jsonl_to_atif_steps()`、`BaseClawAdapter`、`DENY_TOOLS`+13项、两个钩子）在同 HEAD 快照里全部 0 命中，且这个幻觉从子代理→报告→模式手册整条链无人拦截，直到专项核验才发现。另两例：superagent「0 命中」实为语义假阳（词面 79/3/13）；`\b` 正则让 recall 假绿。详见工作区 `experiments/*-redteam/RESULT.md`。
