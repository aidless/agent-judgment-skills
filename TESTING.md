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
=== SELFTEST RESULT: ALL PASS ===
```

断言覆盖：① `skills/` 下 ≥20 个 SKILL.md（实测 44）；② 每个 SKILL.md 有 YAML frontmatter，`name` 与 `description` 均非空（44/44）；③ `install.sh --dry-run` 退出码 0、打印安装计划、不创建目标目录；④ 附加 sanity：临时目标下真实安装两次成功，验证幂等路径。

补充核对：44 份 SKILL.md 的 sha256 合计摘要 `3f43725756d65aab28bd29c97ad14de3db01872a9dad3b854d9bdbbd34f2fa2b`（按目录名排序后逐个拼接 bytes 再 SHA-256），总字节数 415,960。`verification-gate/SKILL.md` 与源 `~/.dsh/skills/verification-gate/SKILL.md` 字节一致（sha256 相同）。
