# agent-judgment-skills

44 个可安装的判据 skill，把方法论变成会变红的机器闸。

> **English TL;DR**: 44 installable judgment skills for Claude Code, packaged as a marketplace plugin. Each skill turns a methodology (gate building, audits, measurement rulings, provenance checks, adjudication, reproducibility) into a machine gate with exit codes and a runnable self-test.

[![CI](https://github.com/aidless/agent-judgment-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/aidless/agent-judgment-skills/actions/workflows/ci.yml)

## Install via the Claude Code marketplace (recommended)

```bash
claude plugin marketplace add aidless/agent-judgment-skills
claude plugin install agent-judgment-skills@aidless-judgment-skills
```

Or inside a Claude Code session: `/plugin marketplace add aidless/agent-judgment-skills`,
then `/plugin install agent-judgment-skills@aidless-judgment-skills`.
The 44 skills then load as `/agent-judgment-skills:<skill-name>` (e.g. `/agent-judgment-skills:verification-gate`).
The marketplace packaging itself is gated by `tests/selftest.sh` section 5 (names match, source valid, skill count stated).

## 直接安装到 skills 目录（不走市场）

一条命令安装（默认装到 `~/.claude/skills`）：

```bash
git clone https://github.com/aidless/agent-judgment-skills.git && cd agent-judgment-skills && ./install.sh --target ~/.claude/skills
```

可核对的数字：`skills/` 下 **44 个**完整 `SKILL.md`（44 个目录，每个一个），覆盖 6 类——闸门 9 / 审计 21 / 测量 7 / 溯源 3 / 判决 3 / 可复现 1。清单逐项见 [SKILLS.md](SKILLS.md)（每条 description 首句逐字摘自源 SKILL.md，不改写）；为什么必须新建这个仓（普查判决 `MUST_BUILD_NEW`）见 [CENSUS.md](CENSUS.md)。

安装脚本支持 `--dry-run`（只打印、不写文件）与 `--target DIR`（默认 `~/.claude/skills`），重复执行是幂等的。自检：`bash tests/selftest.sh`，结果见 [TESTING.md](TESTING.md)。

判据 skill 一句话说明：它们不是"记得去检查"的提示词，而是带退出码、可自测、会变红的机器闸——覆盖闸门构建、审计、测量口径、证据溯源、多判据裁决和可复现性。每个 skill 为收集时从 `~/.dsh/skills/<name>/SKILL.md` 逐字拷贝的快照（源目录此后可能继续演化，本仓以收集时的字节为准）；若源目录带 `references/` 或 `scripts/`，已随目录一并拷入。

## 同套工具：判据工具链四仓

四仓独立可装、互相引用，同一主题——把"判据"从注释变成会变红的退出码。都是从抖音收藏 63 批判读里长出来的可复用资产：

| 仓 | 回答的问题 | 核验数字 |
|---|---|---|
| [agent-judgment-skills](https://github.com/aidless/agent-judgment-skills) | 判据 skill 从哪来？ | 44 个逐字保留的 SKILL.md，6 类 |
| [token-ruler](https://github.com/aidless/token-ruler) | 省了多少 token、什么口径？ | char4/word/tiktoken 三方法，8 unittest |
| [gate-runner](https://github.com/aidless/gate-runner) | 任意产物过不过一组规则？ | 四类规则 + 正控/三注入违规 selftest |
| [judge-pipeline](https://github.com/aidless/judge-pipeline) | 一份判读稿结构合格吗？ | 五组断言 + tier63 真样例 A2/B6/C2 |

顶层汇总：[JUDGMENT_TOOLKIT.md](https://github.com/aidless/aidless/blob/master/JUDGMENT_TOOLKIT.md)。四仓均 v0.1.0、CI 全绿。

License: MIT © Liu Zewen / aidless.
