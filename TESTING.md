# 自检结果（TESTING）

命令（在仓根目录）:

```bash
bash tests/selftest.sh
```

实际输出（退出码 0）：

```text
[1] SKILL.md count = 44
PASS  SKILL.md count >= 20 (44)
[2] frontmatter checked: 44 skills, 0 error(s)
PASS  all SKILL.md have non-empty name and description in YAML frontmatter
[3] install.sh --dry-run exit code = 0
PASS  install.sh --dry-run exits 0
PASS  install.sh --dry-run wrote no target directory
PASS  install.sh --dry-run printed the install plan
PASS  install.sh repeat install succeeded (idempotent paths present)
[5] marketplace checked: 1 plugin(s), 0 error(s)
PASS  marketplace.json + plugin.json consistent (names match, source valid, count stated)
=== SELFTEST RESULT: ALL PASS ===
```

断言覆盖：① `skills/` 下 ≥20 个 SKILL.md（实测 44）；② 每个 SKILL.md 有 YAML frontmatter，`name` 与 `description` 均非空（44/44）；③ `install.sh --dry-run` 退出码 0、打印安装计划、不创建目标目录；④ 附加 sanity：临时目标下真实安装两次成功，验证幂等路径；⑤ Claude Code 市场打包一致性（`marketplace.json` 与 `plugin.json` 同名、source 合法、描述写明 skill 数、每个 skill 的 frontmatter `name` 与目录名一致）。

补充核对（2026-12-11 复算，方法写死以便复现）：按目录名升序依次拼接 44 份 `skills/<name>/SKILL.md` 的 bytes 再 SHA-256，得 `337bbe97e18ab999dc1035d96f8a108f6d7cdcfa10b979fe1e18ff24e0a10fb2`；总字节数 415,960。注：本仓 skill 为收集时快照，源目录此后可能继续演化——例：`~/.dsh/skills/verification-gate/SKILL.md` 现为 938B 的指针型文件，与本仓 12,587B 的收集快照不同，故不再声称与现行源目录逐字节一致。
