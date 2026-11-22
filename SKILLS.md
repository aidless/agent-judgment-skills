# 收录的判据 skill（44 个）

一句话判据一列逐字复制源 `SKILL.md` 的 `description` 首句；未改写、未润色。来源路径均为主机上的源目录 `~/.dsh/skills/<name>`（本仓 `skills/<name>/SKILL.md` 是逐字副本）。按类别排序：闸门 9 / 审计 21 / 测量 7 / 溯源 3 / 判决 3 / 可复现 1。

| # | Skill | 一句话判据（SKILL.md description 首句，逐字） | 类别 | 来源路径 |
|---|---|---|---|---|
| 1 | `corpus-change-rederives-gate-domain` | 语料被动过之后重新推一遍消费方仪器的定义域——往闸或扫描器所读的语料里加或删一个文件、一棵树（把追回的 config.py 放进 bundle、用 ensure_paper 从 source/ 复制出 paper/、剪掉一个 run）之后，判据一个字没改，每台仪器的定义域已经变了。 | 闸门 | `~/.dsh/skills/corpus-change-rederives-gate-domain` |
| 2 | `gate-input-provenance-and-third-state` | 当一台"给文档下判决"的闸/扫描器/checker 自己翻脸（红→绿或反过来），而它指控的那个文件 mtime 早于翻脸时刻、没人动过时，按固定管道查它自己的输入：先证被指控者没动 → 读装载代码找 `or []`/`or {}`/`.get(k, {})`/`payload.get(...) or []` 静默默认 → 查键而不只查文件（信封从平铺改嵌套才是真正咬人的那次）→ 比 mtime 找"消费方读的是上一轮信封"的结构性滞后 → grep 每份产物到底有没有写者（没有写者＝化石记录，腐烂不可见）→ 缺输入/缺键一律 rc=2 NOT_ASSESSED 并指名缺哪个、且不写记录 → 顺带查"已检查清单里那一格从没被比较过" → 补双向测试并跑两个变异（拆守卫必红、把 return 2 改成 return 1 必红）。 | 闸门 | `~/.dsh/skills/gate-input-provenance-and-third-state` |
| 3 | `guard-test-two-direction-mutation` | Give every newly added guard test two directional mutations before calling it done — break the mechanism you just added, and break the production criterion. | 闸门 | `~/.dsh/skills/guard-test-two-direction-mutation` |
| 4 | `memory-write-checklist` | 长期记忆/知识库写入闸门：任何要写进 MEMORY.md、项目笔记、README 决策记录、审稿记录的内容，写入前过 9 条纪律（主语=系统状态、单断言、禁代词、带锚点、迭代去重、gotcha/trade-off 显式记录、跳过用哨兵、注入预算按测量降级、截断防幻觉）。 | 闸门 | `~/.dsh/skills/memory-write-checklist` |
| 5 | `page-assertion-card-scoping` | 判一张 UI 卡片的行为，断言必须切到该卡 DOM 范围内——同一句文案常在多张卡渲染且各自阈值不同，全页断言会让兄弟卡替本卡回答，两个方向都可能被代答。 | 闸门 | `~/.dsh/skills/page-assertion-card-scoping` |
| 6 | `prebuild-testability-check` | 零机时前置可判定性检查——在花掉一发额度、一格机时、建一支联合臂或给未 resolved 的候选升档之前，先用盘上载体算清楚"这一发到底判不判得开"。 | 闸门 | `~/.dsh/skills/prebuild-testability-check` |
| 7 | `third-party-skill-admission` | 第三方 skill 库的批量准入流程：从几十上百个候选里筛出值得装的少数，逐个做安全审计， 安装后必须实测可用性。 | 闸门 | `~/.dsh/skills/third-party-skill-admission` |
| 8 | `verification-gate` | 把「应该检查 X」这句口头纪律，做成有退出码、会变红、能自测、已接入既有管线的机器闸。 | 闸门 | `~/.dsh/skills/verification-gate` |
| 9 | `verify-criterion-change-before-trusting-it` | Verify a change to a criterion rather than a feature — gates, scanners, checkers, guard tests, judge prompts, and file-selection logic that emit a verdict or a count. | 闸门 | `~/.dsh/skills/verify-criterion-change-before-trusting-it` |
| 10 | `claim-check` | 外部声明核验总入口，三条路由：① 前沿 AI 模型/产品发布帖（版本号、benchmark 分数、定价、上下文、安全分级、时间线）② 免费 AI API/额度/薅羊毛渠道（含中转站、免费服务器、白嫖套餐）③ GitHub 项目横评、工具选型报告、队友转来的评测报告。 | 审计 | `~/.dsh/skills/claim-check` |
| 11 | `claim-ledger-carrier-and-clone-audit` | Audit paper claim ledgers against the carriers they name, and detect numbered clone families that inflate a manifest's progress denominator. | 审计 | `~/.dsh/skills/claim-ledger-carrier-and-clone-audit` |
| 12 | `context-audit` | Audit an agent's context layout against the four places: system prompt, tools, history, tail. | 审计 | `~/.dsh/skills/context-audit` |
| 13 | `eval-false-negative-repair` | 诊断并修复评测 harness 里的假负/双罚——当评测分数在惩罚"格式差异"而非"能力缺失"时使用。 | 审计 | `~/.dsh/skills/eval-false-negative-repair` |
| 14 | `eval-suite-coverage-audit` | 审计「声称的评测集规模」与「实际被测到的规模」之间的差距，并给出可引用的三层口径。 | 审计 | `~/.dsh/skills/eval-suite-coverage-audit` |
| 15 | `evidence-hub` | 整理论文或合规 claim 证据与分层审批；映射 EU AI Act、ISO 42001 并计算 readiness。 | 审计 | `~/.dsh/skills/evidence-hub` |
| 16 | `external-corpus-fit-audit` | Decide whether an external dataset may be used to calibrate, fit, validate or compare against, before fitting anything to it. | 审计 | `~/.dsh/skills/external-corpus-fit-audit` |
| 17 | `frozen-baseline-integrity-audit` | Any verdict of the form "X changed / X was fixed / the rewrite achieved Y" is a difference against a baseline copy; if that copy can be edited in place, the difference can be made to say anything — including "the fix is in both copies". | 审计 | `~/.dsh/skills/frozen-baseline-integrity-audit` |
| 18 | `kaggle-landed-row-identity-audit` | 花票之前和之后都在用的落地行身份可接性量具——现读 `kaggle competitions submissions -c <slug> --csv`，用 csv 解析器读行（description 里有引号内逗号），先过表头与 status 列形状闸（读不到＝RECEIPT_UNREADABLE 第三态，不等于"没落地"），身份素材只取键名声明 md5/sha256/digest 的字段、≥12 位十六进制、纯数字（提交 ref）一律排除，把每一行判成四档（实测摘要可接／自述摘要可接须先复算／只对上臂名／一行都不接），并把这一档当作 B=PASS 的落地锚闸（只有价、只有预测带不许抬绿）；再审计待发命令的 -m 带没带可接身份，缺的生成幂等 rider（只补声明过且与现算相符的摘要，对不上写 MISMATCH），发之后用该线自己登记的 decision_rule 出判决。 | 审计 | `~/.dsh/skills/kaggle-landed-row-identity-audit` |
| 19 | `mutation-harness-self-containment` | A mutation battery carries a verdict per case AND a claim about what it proves; the harness can be wrong about its own claim in ways its PASS/FAIL output never shows. | 审计 | `~/.dsh/skills/mutation-harness-self-containment` |
| 20 | `prediction-audit` | 把一份以数量级主张为核心的预测文本（AI 宣言、行业报告、政策白皮书、投研结论、评测论文的 claim 段）拆成可证伪断言、锁定判定阈值、预注册封存，并在到期日机械判定。 | 审计 | `~/.dsh/skills/prediction-audit` |
| 21 | `qoder-state-audit` | 周期性体检 ~/.qoder-cn 这套状态本身有没有烂掉——先 du 出占用分级定范围，再派只读 agent 分头审 skills / memory / 磁盘，主会话对每条被报的真缺陷自己复算一遍，最后按「真缺陷 / 我自己的错 / agent 报错的」三类并排上报。 | 审计 | `~/.dsh/skills/qoder-state-audit` |
| 22 | `registered-experiment-contract-audit` | Audit a registered experiment's identity and budget contract before it enters a paper, ledger, or claim. | 审计 | `~/.dsh/skills/registered-experiment-contract-audit` |
| 23 | `repo-fleet-hygiene-audit` | 对一个 GitHub 账号下几十上百个仓库做「消费级」体检与批量改造：先取可复现快照核对台账口径，再按证据补 .env.example / requirements / CI / .gitignore 并逐仓回读校验。 | 审计 | `~/.dsh/skills/repo-fleet-hygiene-audit` |
| 24 | `resume-project-claim-audit` | 在把项目包装写进简历/README/GitHub 之前，逐条核验"声称的数字 vs 原始产物"，并产出可引用的口径修正。 | 审计 | `~/.dsh/skills/resume-project-claim-audit` |
| 25 | `silent-defect-contract-repair` | 修复「看起来成功」的静默缺陷——写出方与读取方对同一语义用了不同键/约定、产物非空但不含用户要的东西、退出码 0 但结果缺失。 | 审计 | `~/.dsh/skills/silent-defect-contract-repair` |
| 26 | `skill-auditor` | 元技能：审计本机全部skill——先做格式体检（frontmatter 完整性、description 缺失、 引用死链、脚本语法、体积），再基于使用痕迹与访谈给出保留/冷藏/可删三类判断， 并扫描安全隐患（eval、外联、凭据、越权写入、危险删除）。 | 审计 | `~/.dsh/skills/skill-auditor` |
| 27 | `skill-library-refactor-and-hygiene-audit` | 技能库合并、重命名、降级成 runbook、下架之后，全库复扫与验收的唯一流程。 | 审计 | `~/.dsh/skills/skill-library-refactor-and-hygiene-audit` |
| 28 | `skills-security-check` | 腾讯云鼎实验室出品，Skill安全审查工具。 | 审计 | `~/.dsh/skills/skills-security-check` |
| 29 | `source-claim-verifier` | Use when a report, paper, colleague, or your own earlier note claims that a source repository contains a specific symbol/function/keyword — especially "there is a function X()", "constant Y with N items", "grep shows 0 hits for Z", "this repo implements W". | 审计 | `~/.dsh/skills/source-claim-verifier` |
| 30 | `verdict-premise-audit` | 判决型仪器报「噪声/不合格/误报超限」时，先读指控本身再动阈值——逐条按指控自己写的 file:line 打开原文复算，落成三档（真缺陷修夹具、真误报照单、超出提问范围修提问契约），并核夹具自己声明的参数是否真被生产代码消费。 | 审计 | `~/.dsh/skills/verdict-premise-audit` |
| 31 | `agent-trace-probe` | Use when someone claims a coding-agent or harness change will save tokens, cost, turns, or time and you must decide whether it is worth doing here; when asked to audit token/cost waste in past agent sessions; when evaluating an efficiency claim from a paper or tool, or a claim about an external model's price or a batch-API discount, in this environment. | 测量 | `~/.dsh/skills/agent-trace-probe` |
| 32 | `cross-check-new-instrument-before-citing` | 临时新尺第一次读数前的对表闸与自造读数错清单。 | 测量 | `~/.dsh/skills/cross-check-new-instrument-before-citing` |
| 33 | `decision-instrument-protocol` | 判定型测量仪器的端到端协议——把多条读数/多份载体汇成一个能被引用去做动作的决策判决。 | 测量 | `~/.dsh/skills/decision-instrument-protocol` |
| 34 | `measurement-ruler-attribution` | 报数之前先验尺——数某类东西、报"已核实"、或给自检结果之前的唯一入口。 | 测量 | `~/.dsh/skills/measurement-ruler-attribution` |
| 35 | `multi-judge-adjudication` | 用多个 LLM judge 以 2:1 多数裁决语义标签，并按数据集校准 judge 的 FPR/FNR。 | 测量 | `~/.dsh/skills/multi-judge-adjudication` |
| 36 | `rederive-caliber-before-overturning` | throwaway 复算出的数与已注册或已审计的数冲突时，先判「我的尺错了」而不是「注册数错了」——冲突即硬停，读生产函数逐轴确认口径（字段路径／实体边界／聚合单位／匹配粒度），同口径重跑，仍冲突才准推翻。 | 测量 | `~/.dsh/skills/rederive-caliber-before-overturning` |
| 37 | `split-method-agreement-before-verdict` | 任何外推／泛化／稳健性判决前，先跑至少两种切分设计——单一切法下 R² 的符号是切法的性质，不是模型的性质。 | 测量 | `~/.dsh/skills/split-method-agreement-before-verdict` |
| 38 | `multi-transport-unreachability-check` | 判定「公网数据拿不到」之前必须实测至少两条独立通道——单条通道失败只证明那条通道失败，不证明数据不存在。 | 溯源 | `~/.dsh/skills/multi-transport-unreachability-check` |
| 39 | `recovered-artifact-lineage-proof` | 追回一个缺失交付物（论文点名却没在交付树里的脚本或配置）时，先证明「候选文件就是消费方 import 的那一份」再动手拷。 | 溯源 | `~/.dsh/skills/recovered-artifact-lineage-proof` |
| 40 | `submission-artifact-identity-and-build-verdicts` | 投稿产物的身份判据与 LaTeX 编译判据——在把一份稿件换模板、做成变体、或声称"编译通过/投稿合规"之前用。 | 溯源 | `~/.dsh/skills/submission-artifact-identity-and-build-verdicts` |
| 41 | `agent-dispatch-reliability` | 子代理与独立会话派发的可靠性阶梯，以及独立审稿的资格判定与判决归档——三件撞同一个"空返回/终审判不下"触发词的事，唯一入口。 | 判决 | `~/.dsh/skills/agent-dispatch-reliability` |
| 42 | `agent-redteam` | Agent / LLM 安全审计的判定纪律。 | 判决 | `~/.dsh/skills/agent-redteam` |
| 43 | `census-before-recommending-a-build` | 存在性普查优先于建造——在建议"先去造一支新臂／新产物／新工件"之前，先按摘要枚举盘上候选、与已落地字节去重、按当代窗口筛选，再对当前最好的那个基线复算所需判据，输出三态判决（已存在／登记指向被取代字节／确实要新建）并各自标代价（零成本只剩登记或发货，还是要一发新字节）。 | 判决 | `~/.dsh/skills/census-before-recommending-a-build` |
| 44 | `reproducibility` | seed management, env freeze, Docker, DVC, MLflow tracking | 可复现 | `~/.dsh/skills/reproducibility` |

## 源目录不存在的条目（已跳过，不伪造）

- `research-evidence-check`：用户给的 24 个候选中点名，但 `~/.dsh/skills/research-evidence-check` 不存在；未在 `skills/` 下造占位目录，也未写进上表。磁盘上另有一个同名副本位于 `F:\deepseek/dsh-research-local/skills/research-evidence-check/SKILL.md`（非 `~/.dsh/skills` 源域），本次按任务规定"源目录不存在的就跳过"处理。
- `source-claim-verifier` 源目录存在，已收录（第 29 行），并已随目录拷入 `scripts/verify_source_claim.py`。

## 逐字性与来源

每个 `skills/<name>/SKILL.md` 从 `~/.dsh/skills/<name>/SKILL.md` 用 `cp -aL` 逐字复制（解析 symlink），不改内容。`verification-gate` 带 `references/` 目录，已随目录拷入。本仓不修改任何 skill 正文。
