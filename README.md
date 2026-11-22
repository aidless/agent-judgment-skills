44 个可安装的判据 skill，把方法论变成会变红的机器闸。

[![CI](https://github.com/aidless/agent-judgment-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/aidless/agent-judgment-skills/actions/workflows/ci.yml)

一条命令安装（默认装到 `~/.claude/skills`）：

```bash
git clone https://github.com/aidless/agent-judgment-skills.git && cd agent-judgment-skills && ./install.sh --target ~/.claude/skills
```

可核对的数字：`skills/` 下 **44 个**完整 `SKILL.md`（44 个目录，每个一个），覆盖 6 类——闸门 9 / 审计 21 / 测量 7 / 溯源 3 / 判决 3 / 可复现 1。清单逐项见 [SKILLS.md](SKILLS.md)（每条 description 首句逐字摘自源 SKILL.md，不改写）；为什么必须新建这个仓（普查判决 `MUST_BUILD_NEW`）见 [CENSUS.md](CENSUS.md)。

安装脚本支持 `--dry-run`（只打印、不写文件）与 `--target DIR`（默认 `~/.claude/skills`），重复执行是幂等的。自检：`bash tests/selftest.sh`，结果见 [TESTING.md](TESTING.md)。

判据 skill 一句话说明：它们不是"记得去检查"的提示词，而是带退出码、可自测、会变红的机器闸——覆盖闸门构建、审计、测量口径、证据溯源、多判据裁决和可复现性。每个 skill 原文逐字保留，来源为 `~/.dsh/skills/<name>/SKILL.md`；若源目录带 `references/` 或 `scripts/`，已随目录一并拷入。

License: MIT © Liu Zewen / aidless.
