---
version: 0.0.0-local
name: verification-gate
description: 把「应该检查 X」这句口头纪律，做成有退出码、会变红、能自测、已接入既有管线的机器闸。当用户说「这个检查好像没在跑」「声称通过了但我怀疑」「要把某条方法论落地」「建个校验器 / 门禁 / gate」「这个脚本是不是空转的」，或发现某个声称存在的检查从未真正执行过时使用。触发词：建闸、门禁、gate、校验器、空转、假绿、没在跑、claim ledger、verify、selftest、重算。
---

# verification-gate — 从原则到闸

> 判据来源：pstack（cursor/plugins 官方插件仓）的 `You own X, never Y`、
> `verifier-blocked is not a pass`、`A check that you have never seen fail proves nothing`。

## 一句话原则

**闸没执行 ≠ 闸通过。** 这是全套判据的地基，其余都是它的推论。
`exit 3`（跑不起来）绝不允许与 `exit 0` 混为一谈。

## 动手前的两条强制检查（跳过就必然返工）

**1. 先找是否已存在同类闸门。**
新闸若独立存在，就是第二份副本，会各自放宽标准并周期性红回来。
做法：`grep` 既存管线里的门禁函数名、看它的实现认哪些文件模式。
真实案例：`paperpipe.py` 的 `gate_claims` 早已存在，但它只认 `claims.yaml` /
`claim_ledger.json`，而全部账本是 `CLAIM_LEDGER.md`——门禁存在了两年，一次都没检查过内容。

**2. 判定「不可验」之前，先确认证据是否真的不存在。**
不能只看相对路径在当前目录解不开就下结论。
真实案例：`verify-vs-gate-r5` 一度被判「source 列是描述式记法，不适用」。实际是它的
`emit_numbers.py` 把证据根目录硬编码在另一个工作区——账本搬走了、证据没跟着搬。
改用论文自带的重算器后 diff=0，它反而是四篇里验证强度最高的。

## 退出码约定

| 码 | 含义 | 下游如何判 |
|---|---|---|
| 0 | 全绿 | PASS |
| 1 | 查出问题 | **FAIL（Critical）** |
| 2 | 用法错 | — |
| 3 | 闸没执行 | WARN（Major），措辞必须含「不等于通过」 |

## 建闸八步

1. **定判据**：写清楚「什么算过、什么算不过」，且要可枚举不要形容词。
   反面：`verified` / `checked`。正面：`live-ui-verified > unit-test-verified > type-check-only`。
2. **找既有入口**：见上「动手前」第 1 条。找到就改它，不要新建。
3. **优先用领域自带重算器**：`emit_numbers.py` / `recompute*.py` 这类脚本重算的是作者
   自己定义的口径，比外人猜的字段路径可靠。没有才回落到自己解析。
4. **隔离执行重算**：重算器默认往自己所在目录写产物，原地跑会把账本改掉，diff 永远 0。
   把脚本单独复制进 `tempfile.TemporaryDirectory()` 跑，产出与原地文件 diff。
5. **绑定内容版本**：用 `sha256[:12]` 把裁决绑到内容而非文件名。内容一改即 `stale`，
   裁决保留不清零（删掉会丢「上次验的是什么」）。
6. **摘要首行必须能反映有问题**：
   ```
   ok=601 mismatch=0 stale=0 manuscript_stale=1 problems=1
   ```
   真实教训：首行曾写 `stale=0`（只计行级），稿件陈旧在下面第二行。用 `head -1` 看的人
   会读成全绿。**摘要必须带总数 `problems=N`，任何非零都能在首行看见。**
7. **写自测，每类故障都要见过红**：值漂移、哈希漂移、字段失效、枚举越界、缺列、
   重算漂移、重算器失效——各自一个用例，断言退出码与报错前缀都对得上。
   `A check that you have never seen fail proves nothing.`
8. **接入既有管线**：闸单独放着等于没建。改门禁函数，按退出码映射 PASS/FAIL/WARN。

## 验收自查（回答不上来就是还没做完）

- [ ] 我故意破坏了它，它红了吗？有几类故障就有几个用例，全 PASS？
- [ ] 摘要第一行能否看出有问题？
- [ ] 它接到既有管线里了吗，还是孤零零一个脚本？
- [ ] 退 3 的路径，措辞里有「不等于通过」吗？
- [ ] 有没有第二份副本在做同一件事？

## 禁止事项

- **不得为了让闸变绿而改判据、放宽阈值、或改掉被比对的那一边。**
  真实教训：`MANUSCRIPT_STALE` 是告警生效，处置顺序是人工复核 → 更新锚 → 重跑，
  不是直接把锚里的哈希改成新值。
- 不要把「没跑起来」报成通过，也不要报成 FAIL——它是第三态。
- 不要把历史归档副本计入当前账本，单独计数并说明。

## 参考实现

- `~/arxiv-publication/scripts/verify_claim_ledger.py`（正本，含重算路径与字段级回落）
- `~/arxiv-publication/scripts/selftest_verify_claim_ledger.py`（12 个故意破坏用例）
- `~/arxiv-publication/scripts/CLAIM_LEDGER_GATE.md`（判据、误判记录、脆弱依赖）
- `~/arxiv-publication/tools/paperpipe.py` 的 `gate_claims` / `gate_numbers`（接入范例）

## 吸收的子技能（合并自 2026-11-20 技能库收敛）

以下 23 个原子技能已并入本入口，原件完整保留在 `~/.dsh/skill-archive-merged/<name>/SKILL.md`。
命中下表场景时：先 `read_file` 对应的 `skill-archive-merged/<name>/SKILL.md`，按它的流程执行；不要凭名字猜内容。

| 子技能 | 一句话 |
|---|---|
| `carrier-receipt-reexecution-audit` | Turn every number printed in a manuscript into an executable carrier receipt (value / line / artifact / locator | op+over / formula+inputs / where / q |
| `claim-ledger-carrier-and-clone-audit` | Audit paper claim ledgers against the carriers they name, and detect numbered clone families that inflate a manifest's progress denominator |
| `corpus-change-rederives-gate-domain` | 语料被动过之后重新推一遍消费方仪器的定义域——往闸或扫描器所读的语料里加或删一个文件、一棵树（把追回的 config.py 放进 bundle、用 ensure_paper 从 source/ 复制出 paper/、剪掉一个 run）之后，判据一个字没改，每台仪器的定义域已经变了 |
| `eval-false-negative-repair` | 诊断并修复评测 harness 里的假负/双罚——当评测分数在惩罚"格式差异"而非"能力缺失"时使用 |
| `eval-suite-coverage-audit` | 审计「声称的评测集规模」与「实际被测到的规模」之间的差距，并给出可引用的三层口径 |
| `external-corpus-fit-audit` | Decide whether an external dataset may be used to calibrate, fit, validate or compare against, before fitting anything to it |
| `frozen-baseline-integrity-audit` | Any verdict of the form "X changed / X was fixed / the rewrite achieved Y" is a difference against a baseline copy |
| `gap-triage-closable-vs-blocked` | 在回答「怎么弥补/怎么追平/这个差距能不能补」之前，把每个差距分诊成三档——A 不是差距（量纲或币种不可相减，减法无解）B 补不了也不该补（参照物自身不稳，读数不可判读）C 可动手但卡在机时/凭据/用户 GO |
| `gate-input-provenance-and-third-state` | 当一台"给文档下判决"的闸/扫描器/checker 自己翻脸（红→绿或反过来），而它指控的那个文件 mtime 早于翻脸时刻、没人动过时，按固定管道查它自己的输入：先证被指控者没动 → 读装载代码找 `or []`/`or {}`/`.get(k, {})`/`payload.get(...) or |
| `guard-test-two-direction-mutation` | Give every newly added guard test two directional mutations before calling it done — break the mechanism you just added, and break the production criterion |
| `mutation-harness-self-containment` | A mutation battery carries a verdict per case AND a claim about what it proves |
| `page-assertion-card-scoping` | 判一张 UI 卡片的行为，断言必须切到该卡 DOM 范围内——同一句文案常在多张卡渲染且各自阈值不同，全页断言会让兄弟卡替本卡回答，两个方向都可能被代答 |
| `prediction-audit` | 把一份以数量级主张为核心的预测文本（AI 宣言、行业报告、政策白皮书、投研结论、评测论文的 claim 段）拆成可证伪断言、锁定判定阈值、预注册封存，并在到期日机械判定 |
| `recovered-artifact-lineage-proof` | 追回一个缺失交付物（论文点名却没在交付树里的脚本或配置）时，先证明「候选文件就是消费方 import 的那一份」再动手拷 |
| `rederive-caliber-before-overturning` | throwaway 复算出的数与已注册或已审计的数冲突时，先判「我的尺错了」而不是「注册数错了」——冲突即硬停，读生产函数逐轴确认口径（字段路径／实体边界／聚合单位／匹配粒度），同口径重跑，仍冲突才准推翻 |
| `registered-experiment-contract-audit` | Audit a registered experiment's identity and budget contract before it enters a paper, ledger, or claim |
| `silent-defect-contract-repair` | 修复「看起来成功」的静默缺陷——写出方与读取方对同一语义用了不同键/约定、产物非空但不含用户要的东西、退出码 0 但结果缺失 |
| `split-method-agreement-before-verdict` | 任何外推／泛化／稳健性判决前，先跑至少两种切分设计——单一切法下 R² 的符号是切法的性质，不是模型的性质 |
| `submission-artifact-identity-and-build-verdicts` | 投稿产物的身份判据与 LaTeX 编译判据——在把一份稿件换模板、做成变体、或声称"编译通过/投稿合规"之前用 |
| `tier-corpus-before-spending-review` | 批量审稿或逐篇精修之前，先把语料 join 成每篇一个投入档位的分诊板——不新造测量，只读已有机器闸的记录，回答"这篇补上要动哪一类东西" |
| `ts-claim-verify` | 验证对 TypeScript/Node 仓库的静态阅读结论——把"我读了代码觉得它会 X"变成"我实际调用它，它返回了 X" |
| `verdict-premise-audit` | 判决型仪器报「噪声/不合格/误报超限」时，先读指控本身再动阈值——逐条按指控自己写的 file:line 打开原文复算，落成三档（真缺陷修夹具、真误报照单、超出提问范围修提问契约），并核夹具自己声明的参数是否真被生产代码消费 |
| `signed-ledger-ceiling-estimate` | 从有符号拆账件（净差 = 各项贡献）算天花板/包络的可复现配方 |

## 附录 A：trace/归属类闸的三条硬判据（2026-11-20，源自 compaction_trace 深研）

1. **归属夹具必须含错序实体。** 触发：任何按「事件窗口」归属的 trace 工具写 selftest。
   判据：夹具同时给 `prune.seq < start.seq` 与 `prune.seq > start.seq` 两种，且断言前者归属结果非零。
   反证：把归属改回窗口法，前者必须变红。**只喂顺序相符的夹具，等于没测归属**——
   （实测 `scripts/compaction_trace.py` 原 SYNTH 是 start→prune，真实日志却是 prune seq 3556… 早于 start 3670；
   换回窗口法后 8 项 selftest 仍全绿，2026-11-20 补 `SYNTH_REVERSED` 两周期夹具后才变红 A=1/B=6。）
2. **单周期夹具测不出 fallback。** 只有一个 event 时，`owner=None` 的兜底（`events[-1]`）
   会把孤立 prune 兜给它，和正确归属结果相同。夹具至少要两个压缩周期，才能把
   「之后最近 start」与「之前最近 / fallback」区分开。
3. **订正要回写标题与边界段。** 触发：报告正文出现「撤回/订正」。
   判据：`grep` 旧数在标题、`未核` 段是否残留；残留即标「订正未闭合」，不算修完。

## 附录 B：报数与量具的五条判据（同源）

4. **报数分母写进结论句。** 跨报告比较两个计数时，同句必须带「语料窗口 + 去重规则」。
   374（截断 18 会话）与 403（全盘 806 会话）分母不同，不写分母的比较无效。
5. **小数差先查序列化口径再归因。** 两份报告比率差 ≤0.1pp 时，先算摘要的
   `"".join` / `str(list)` / `json.dumps` 三种文本形态各一次中位——能复现各方读数才可谈
   「聚合顺序」（实测 2.4137% / 2.4325% / 2.4276%，0.02pp 差就是序列化口径）。
6. **`null` 字段与实测字段分栏。** 平台不记的字段（`checkCount`/`contextWindow`/
   `keepRecentTokens`）写 `null` 并在表里注明「平台不记录」，不猜、不用别的工具的默认值顶替
   （曾把 OpenMAIC 的 `keepRecentTokens` 当本机默认，本机 grep 零命中）。
