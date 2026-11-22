---
name: third-party-skill-admission
version: "1.0.0"
description: >-
  第三方 skill 库的批量准入流程：从几十上百个候选里筛出值得装的少数，逐个做安全审计，
  安装后必须实测可用性。当用户给来一个 skill 仓库/压缩包（scientific-agent-skills、
  anthropics/skills、awesome-* 之类）说「看看这个」「筛选一下」「装几个」时使用。
  与 skills-security-check（审单个已存在技能）、skill-auditor（审本机已装技能的去留）、
  batch-repo-research（研究仓库内容价值）职责正交，本技能管「从候选到可用」这条链路。
  触发词：skill 仓库、技能库、装几个技能、筛选技能、这个 skill 包怎么样、批量引入 skill。
---

# 第三方 Skill 库准入

把「一个装满技能的仓库」变成「少量已验证可用的技能」。核心立场：**批量引入几乎总是错的**，因为 description 会全量进入路由上下文；审计通过不等于能跑。

## 为什么不能整包安装

两个独立的理由，任一个都足以否决整包：

1. **上下文成本**：每个 SKILL.md 的 description 常驻路由。177 个技能 ≈ 2 万 token 的常驻描述，且大量语义相近的 description 会互相争抢触发权，导致该触发的没触发、不该触发的乱触发。
2. **攻击面**：库越大越不可能逐个审。实测在 `scientific-agent-skills` 全库扫到 `curl | bash` 出现在 paperclip、pi-agent 两个技能里——这两个恰恰是「装全部」时会被无差别放行的。

**默认动作：先筛 5–8 个，其余不装。** 筛选依据是用户当前主线，不是技能质量排序。

## 四步流程

### 第 1 步：结构盘点（不读 SKILL.md 正文）

```bash
du -sh */ | sort -rh | head        # 谁占了包体
ls skills | wc -l                  # 候选总数
for d in skills/*/; do [ -d "$d/scripts" ] && echo $d; done | wc -l   # 有多少带可执行代码
```

先看三件事：总候选数、带 `scripts/` 的比例、体积分布。常见陷阱是**包体大头是截图**（某库 246MB 里 230MB 是 `docs/images`），真正内容不到 12%。

### 第 2 步：价值筛选（对着用户主线挑，不按技能质量挑）

按用户在做的事反查技能，而不是按技能分类浏览。问三个问题：
- 这个技能服务用户当前的哪条主线？答不上来的跳过。
- 用户本地是否已有同类技能？有则比对后再决定，避免双技能争抢触发。
- description 是否与本地技能高度重叠？重叠的优先用本地（可控、可改）。

### 第 3 步：安全审计（判据如下，不要机械匹配关键词）

按 `skills-security-check` 的完整流程执行。以下是实战中反复出现的判定要点：

| 看到什么 | 怎么判 |
|---|---|
| `subprocess.run([...])` 参数列表 + 字面量命令名 | **合理**，尤其无 `shell=True` 时 |
| `subprocess.run(cmd, shell=True)` 且 cmd 含用户输入 | 危险，查是否有 `shlex.quote` |
| 读 `XXX_API_KEY` 并发往该服务的官方域名 | **标准服务鉴权，不是外泄**。必须核对域名与凭证是否对应 |
| 读凭证发往第三方/未知域名 | 外泄，定级 Malicious |
| skill 自动执行 vs 只是文档里建议命令 | 后者最高只能到 Suspicious，不构成 Malicious |
| 原子写入（`tempfile` + `chmod 0600` + `os.replace`） | **加分项**，说明作者懂安全 |
| `safe_output_path` 拒 symlink、默认不覆盖 | **加分项** |
| `pip install pkg` 无版本号 | 看是否在 venv 内；venv 内降为信息性提醒 |
| LaTeX 模板里 `\write18` | 查 shell-escape；`\special{html:...}` 是 bst 超链接，不是逃逸 |

必查四项，缺一不可：
1. **凭证清单**：所有 `os.getenv` / `os.environ` 命中，逐个核对目标域名。
2. **域名清单**：`grep -rhoE 'https?://[a-z0-9.-]+' | sort | uniq -c`，看有没有陌生域名。
3. **敏感路径**：`~/.ssh` `~/.aws` `.env` `Cookies` `Login Data`，零命中才算干净。
4. **硬编码密钥**：`(api_key|token|secret|password)\s*=\s*['"][A-Za-z0-9_-]{16,}`。

### 第 4 步：安装后必须实测

**审计通过 ≠ 能用。** 必须做到：

1. **逐个跑 `--help`**，确认 argparse 存在。
2. **识别「库 vs CLI」**：有些 `scripts/*.py` 的 `__main__` 只是冒烟测试，真实用法是 import 调用。直接执行会打印示例结果然后退出，容易误判成「这工具只会打 demo」。
3. **用一个真实输入跑一次**，不是造的 toy 数据。用用户自己的文件，这样顺带产出价值。
4. **核对输出数值**：拿标准答案验（如 `t_ind d=0.5, 80% power → n/group=64`，标准公式 63.77）。数值不对说明实现有问题。
5. **查工具的能力边界**：工具报 PASS 不代表没问题。找出它**不检查**的项目人工补查。

## 已知陷阱

- **依赖缺失可能只是环境选错**。先在系统 Python 和各 venv 里 `import` 探测一遍，再谈安装。某次判断 statsmodels 缺失，实际 `/usr/bin/python3` 里已有正版 0.15.0。
- **pip 可能被沙箱拦截**（读 `site-packages/pip/_internal/*` 被规则阻断）。此时不要重试、不要换等价命令，改为找现成环境或如实告知用户。
- **页面尺寸/纸张这类元数据常被格式检查工具漏掉**。`pdfinfo | grep "Page size"` 一行就能查。
- **安装后不重启会话不会进入路由**，要明确告知用户。
- **技能名冲突**：装前用 `ls ~/.workbuddy/skills/<name>` 逐个比对，重名会覆盖。

## 交付物

1. 一份审计报告：逐技能判定 + 证据行号 + 评分 + 依赖状态。
2. 安装清单：装了什么、没装什么、为什么。
3. 实测记录：哪个脚本跑通了、输出数值是否可校验。
4. **明确下一步**：哪些是「装上就能用」，哪些还需补依赖。
