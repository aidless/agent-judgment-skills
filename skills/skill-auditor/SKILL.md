---
name: skill-auditor
display_name: Skill审计官
display_name_en: Skill Auditor
description_zh: >-
  元技能：对本机安装的所有skill做年度审计。先做格式体检（frontmatter 完整性、
  description 缺失、引用死链、脚本语法、体积），再基于使用痕迹（修改时间、调用记录、用户访谈）
  给出三类判断——值得保留的核心技能、只用过几次的冷藏技能、可删除的候选清单；
  同时扫描全部skill代码的安全隐患（eval执行、未知外联、凭据窃取、越权写入、危险删除）。
  只出报告和建议，删除永远由用户确认后执行。当用户说"审计skill""整理我的技能"
  "哪些skill没用""skill安全检查""技能太多卡顿""技能没反应""技能不触发"时触发。
description_en: >-
  A meta-skill that audits all locally installed skills. Combines usage signals (mtimes,
  user interview) to classify each skill as core keeper, cold, or deletion candidate,
  and security-scans all skill code for eval execution, unknown callbacks, credential
  harvesting, out-of-scope writes and dangerous deletions. Reports only; deletion
  requires explicit user confirmation. Triggers on skill audit, tidy my skills, unused
  skills, or skill security check.
version: "1.0.0"
description: >-
  元技能：审计本机全部skill——先做格式体检（frontmatter 完整性、description 缺失、
  引用死链、脚本语法、体积），再基于使用痕迹与访谈给出保留/冷藏/可删三类判断，
  并扫描安全隐患（eval、外联、凭据、越权写入、危险删除）。只出报告，删除需用户确认。
  触发词：审计skill、整理我的技能、哪些skill没用、skill安全检查、技能没反应、
  技能不触发、检查技能、skill 坏了、死链。
---

# Skill 审计官

对用户本机安装的全部 skill 做一次结构化体检，替用户回答三个问题：**哪些值得留？哪些在吃灰？哪些有安全隐患？**

核心立场：审计是**判断辅助，不是判决**。每一条"建议删除"都必须给出依据，且永远由用户拍板——脚本只出报告，绝不执行删除。

## 标准审计流程

### 第 1 步：定位技能目录并全量扫描（必做）

```bash
python "<本skill目录>/scripts/scan_skills.py" "<技能根目录>" -o <报告.json>
```

默认技能根目录：`C:\Users\<user>\AppData\Roaming\WPS 灵犀\serverdir\target_skills`。脚本输出每个 skill 的：

- 身份：name、display_name、version、description 摘要
- 体量：文件数、总大小、最大文件
- 活跃信号：最后修改时间、SKILL.md 修改时间、脚本文件修改时间
- 安全信号：命中模式清单（见安全扫描说明）

### 第 1b 步：格式体检（只读，优先级高于去留判断）

```bash
python "<本skill目录>/scripts/lint_skills.py" "<技能根目录>"
python "<本skill目录>/scripts/lint_skills.py" "<技能根目录>" --json   # 机器可读
```

`scan_skills.py` 答"该不该留"，`lint_skills.py` 答"这个技能本身是不是坏的"。后者必须先跑——**一个格式坏掉的技能谈不上保留价值，先修再判**。

分级：

| 级别 | 含义 | 典型成因 |
|---|---|---|
| `error` | 技能已失效，无法按语义触发 | 无 SKILL.md / 无 YAML frontmatter / 缺 `name` / 缺 `description` |
| `warn` | 能加载但会误导模型 | 引用了不存在的文件 / 脚本语法错 / `name` 与目录名不符 |
| `info` | 仅供参考，不是缺陷 | 正文超 4000 中文字，可考虑拆到 `references/` |

两个高频陷阱（本机实测）：

- **只有 `description_zh` / `description_en` 而缺 `description`**：某些技能市场格式会这样写，但加载器只读 `description`，结果是技能静默退化为只能用目录名匹配。修法是把 `description_zh` 的内容复制成 `description`，不改一字。
- **死链**：正文写"读取 `references/xxx.md`"，但文件从未附带。模型会去读、读不到、然后可能编内容。要么补文件，要么把引用改成"（未附带，需现场构建）"。

脚本已排除围栏代码块内的路径（命令示例里的测试文件名不算死链），以及 `xxx`/`foo`/`example` 一类占位符；`--strict` 可关闭占位符豁免。

### 第 2 步：补齐使用数据（脚本盲区，必做）

修改时间 ≠ 使用频率。脚本扫不出"装了但从没用过"和"天天用但不落盘"。三类途径补齐，按可靠性排序：

1. **平台数据**（最可靠）：若平台有安装量/调用记录入口，引导用户查看并报数
2. **用户访谈**（主途径）：把扫描结果按活跃信号排序后，逐批问用户（一次不超过 10 个，分批问）："这个还记得是什么用的吗？最近用过吗？"
3. **会话记忆**（辅助）：若本机 AI 助手有记忆系统，检索用户历史会话中提及各 skill 的频率

**禁止在没有任何使用数据时给"建议删除"结论**——只能标"待确认"。

### 第 3 步：三层判断

对每个 skill 给出且仅给出一个标签：

| 标签 | 判据（满足其一） | 报告话术 |
|------|----------------|---------|
| **核心保留** | 用户确认高频使用；或承担关键工作流（如 skill-packer 之于批量上架） | 建议保留，可作为个人技能体系的地基 |
| **冷藏观察** | 用户确认"偶尔用"；或 90 天未修改且用户想不起用途但不愿删 | 不占多少资源，放着无妨；建议半年后复查 |
| **删除候选** | 用户明确说没用了；或与已安装 skill 功能重复（说明与谁重复）；或有安全命中且无保留价值 | 给出删除收益（省多少空间/减少触发干扰），由用户确认 |

判断时额外考虑：**功能性依赖**（A 被 B 引用则 A 不能删）、**组合价值**（单个没用但属于某系列）、**重装成本**（配置复杂的 skill 删了重配很贵，标"高重装成本"提醒）。

### 第 4 步：安全扫描解读

脚本的安全扫描覆盖五类模式（详见脚本头部注释）：

1. **动态执行**：`eval(`、`exec(`、`compile(`、base64 解码后执行
2. **未知外联**：向非知名域名发请求、URL 藏在环境变量/编码字符串里
3. **凭据窃取**：读取 `.ssh`、浏览器密码库、`os.environ` 后外发
4. **越权写入/删除**：写用户目录之外、`rm -rf` 无绝对路径保护、改系统配置
5. **混淆痕迹**：长 base64/hex 字符串、超长单行代码

解读规则：命中 ≠ 有罪（如 skill-packer 自己就用 subprocess 类操作打包）。逐条给"命中原因 + 可能的正当解释 + 建议动作（确认/加固/卸载）"。**官方 skill 的命中要标注"官方来源，风险较低"**。

### 第 5 步：输出审计报告

```
【总览】共 N 个 skill：核心 X / 冷藏 Y / 待确认 Z / 删除候选 W；安全命中 H 处
【空间大头】Top5 占用（大小+路径）
【核心保留】…（一句话理由）
【删除候选】…（依据+收益，标注"待你确认后我才执行"）
【安全项】…（命中明细+解读）
【行动清单】按"确认删除→登记使用习惯→下轮复查时间"排列
```

## 脚本分工

| 脚本 | 回答的问题 | 是否改动文件 |
|---|---|---|
| `scripts/scan_skills.py` | 该不该留？有没有安全隐患？ | 否 |
| `scripts/lint_skills.py` | 这个技能本身是不是坏的？ | 否（纯内存编译校验，不写字节码） |

两者都只读，只出报告。`lint_skills.py` 的 `error` 级问题（技能已失效）优先于去留判断处理。

## 红线

- **绝不自动删除**：删除候选只进报告，用户明确确认后走正常删除流程（绝对路径、系统授权）
- 访谈一次不超过 10 问，不给用户填表的感觉
- 安全命中不过度渲染恐慌，正文给正当解释的可能性
- 报告保留原始数据路径，方便用户复核每一条判断
- 审计结论若与用户感情冲突（"这是我第一个 skill"），尊重用户决定，只记录不纠缠
