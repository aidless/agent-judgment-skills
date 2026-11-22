# 建造前普查：为什么要新建这个仓

## 判决

**MUST_BUILD_NEW** —— 缺的是打包分发层，不是判据本身。

代价：1 份新字节（本仓）；不耗机时、不联网、不 push。

## 谓词（先落，后扫）

> 存在一个 GitHub 仓，含 **≥20 个可安装的 SKILL.md**（每个有 YAML frontmatter `name` + `description`），且**内容都是判据型**（gate/check/verif/audit/ruler 等）？

只要"判据字节已在盘上"，本谓词**仍判假**——谓词要求的是"一个仓里的可安装判据包"，散落在个人技能目录、工作区子目录的字节不算。

## 扫描域（显式）

1. `~/.dsh/skills/*/SKILL.md` —— 本机技能目录（判据字节的实际所在地）。
2. `/home/liuzewen` 下所有可识别为 aidless GitHub 仓的目录（读 `git config --get remote.origin.url`，匹配 `aidless/`），包括 `F:\deepseek`（symlink `dsh-workspace` 指向它）、`agent-gates`、`agent-redteam`、`eval-console`、`eval-sandbox`、`mcp-guard`、`auditable-llm-eval`、`trace-replay`、`rubric-support-qa`、`roofline-lint`、`r5-verify-vs-gate` 等；逐个 `find <repo>/ -name SKILL.md`。
3. `research-writing-skill`（`F:\deepseek/research-writing-skill`，github.com/aidless/research-writing-skill）—— 单仓内 skills 子目录。

## 现算事实（2026-11-22，本机实扫）

| 事实 | 数字 | 口径 |
|---|---|---|
| `~/.dsh/skills` 技能目录总数 | **306** | `ls -d */` |
| 其中有合法 `name` + `description` frontmatter | **304 / 306** | 逐份解析 YAML frontmatter |
| 判据型（本仓收录、源目录均存在） | **44** | 见 [SKILLS.md](SKILLS.md)；闸门 9 / 审计 21 / 测量 7 / 溯源 3 / 判决 3 / 可复现 1 |
| 判据命名 regex 命中（`gate\|check\|verif\|audit\|ruler\|verdict\|proof\|provenance\|criterion\|caliber\|evidence\|forensic\|inspect\|hygiene`） | 50（name）/ 124（name+description） | 宽松上界，含非判据用途 |
| aidless 仓总数（本地检出） | 100+ | remote URL 匹配 aidless |
| `F:\deepseek`（= deepseek-workspace）内 SKILL.md | **163** | 分散在 `.agents/skills`、各子仓与各项目目录，**任一单目录最多 37 个**；其中判据命名仅 **7 个** |
| `F:\deepseek/research-writing-skill` | 20 个 SKILL.md（19 个子 skill + 根 skill） | 论文写作流水线（writing-core / verification / peer-review 等），**不是判据专题仓**，也非"全部判据型" |
| `agent-gates` | 0 个 SKILL.md | Python 工具仓（`eval_gate.py` / `ledger_append.py`），不是 skill 分发仓 |
| `agent-redteam`、`accel-preflight`、`eval-console`、`eval-sandbox`、`mcp-guard`、`auditable-llm-eval`、`trace-replay`、`rubric-support-qa`、`roofline-lint`、`r5-verify-vs-gate` 等 | 0 个 SKILL.md | 每个 `find <repo>/ -name SKILL.md` 均为 0 |
| 用户点名的 `research-evidence-check` | 在 `~/.dsh/skills` **不存在** | 副本在 `F:\deepseek/dsh-research-local/skills/`，不属源域，已跳过 |
| 用户点名的 `source-claim-verifier` | 存在 | 已收录，含 `scripts/verify_source_claim.py` |

## 为什么判 MUST_BUILD_NEW（而不是 ALREADY_EXISTS）

- 判据字节**确实已在盘上**：`~/.dsh/skills` 里有 44 个现成判据型 skill，本仓只是把它们逐字拷进来。
- 但**没有任何一个 aidless 仓满足谓词**：
  - 最大的候选 `F:\deepseek` 把 163 个 SKILL.md 分散在几十个子目录，最大单目录 37 个、判据命名仅 7 个，不是"≥20 个全是判据"的可安装仓；
  - `research-writing-skill` 是写作流水线，20 个里绝大多数是 writing/latex/figures，只有 1 个 `verification` 沾判据；
  - 名字像判据仓的 `agent-gates` / `agent-redteam` / `eval-gate` / `mcp-guard` 等 SKILL.md 数均为 0。
- 缺的那一层正是"打包分发"：一个 `skills/` 全集 + 安装器（幂等、`--dry-run`）+ 自检 + 可核对清单。新建这一层 = 1 份新字节，零机时，零网络。

## 普查读出与引用边界

- 本普查只答"存在性"，不证明任何 skill 在别人机器上可跑；安装后可用性归 `tests/selftest.sh` 与使用者自己验证。
- "已存在 44 个判据字节"与"须新建分发仓"不矛盾：前者是素材，后者是包装。
- 所有数字由本机 `find` / `ls` / frontmatter 解析现场读出，未推测、未联网；源域外同名副本不计入。
