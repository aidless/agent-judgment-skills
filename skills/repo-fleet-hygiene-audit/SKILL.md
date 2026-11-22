---
version: 0.0.0-local
name: repo-fleet-hygiene-audit
description: 对一个 GitHub 账号下几十上百个仓库做「消费级」体检与批量改造：先取可复现快照核对台账口径，再按证据补 .env.example / requirements / CI / .gitignore 并逐仓回读校验。用于接手中断的批量仓库改造台账、给出全仓终态数字、判断"声称已补齐 N 个仓"是否等于真实覆盖率、或定期巡检 README/LICENSE/env/依赖/CI 六项基线。触发词：全仓体检、仓库体检、批量补 LICENSE/env.example/CI、台账核对、声称 vs 实测。
---

# 仓库舰队体检（快照 + 台账核对）

面向"一个账号 80+ 仓库"的批量卫生审计。核心不是逐个改文件，而是**先用一次低成本 API 快照拿到可复现的终态事实**，再拿它去核旧台账的说法。

## 为什么这么做

批量改造类任务最容易出的错不是改漏，而是**台账失真**：报告写"+15 个仓加了 CI"，实际覆盖率只涨了 3 个。所以顺序永远是：

1. 取快照（只读，几分钟）
2. 与旧台账做 delta
3. 逐条核旧报告的**口径**（数字是什么含义）
4. 才谈剩余工作

## Step 1：取全量快照（REST，别用 git 协议）

```bash
gh api --paginate "user/repos?per_page=100&affiliation=owner&sort=pushed" \
  --jq '.[] | [.name,.fork,.archived,.default_branch,.pushed_at,.disk_usage] | @tsv' > repos.tsv
awk -F'\t' '$2=="false" && $3=="false"{print $1"\t"$4}' repos.tsv > cand.tsv   # 排除 fork/archived
```

每仓一次递归树，**85 个仓 ≈ 85 次调用**，配额 5000/h 完全够：

```bash
while IFS=$'\t' read -r n b; do
  gh api "repos/OWNER/$n/git/trees/$b?recursive=1" > "trees/$n.json"
done < cand.tsv
```

坑：用 `xargs -I{} bash -c 'IFS=$"\t" read ...'` 会静默截断仓库名（`$"\t"` 不是制表符），只抓到一部分还以为是 API 限流。**用 while-read 最稳**；真要并行就写 Python ThreadPool。

## Step 2：六项判定（只看存在性）

README / LICENSE / .gitignore / .env.example / 依赖清单 / `.github/workflows/*.yml`。

**两个必踩的漏判**：

1. **只查根目录会误判**。依赖清单常在子目录（`backend/requirements.txt`、`venv/`、app 子包），`.env.example` 同理。要同时出 `root` 与 `any` 两套数，差值就是"藏在子目录里的"。
2. **`requirements_*.txt` 这一族**（`requirements_win3060.txt`、`requirements-dev.txt`）必须算依赖清单，否则会把"已修"读成"回退"，凭空造出一条假回退。

同时记 `truncated` 字段：超大仓的递归树会被 GitHub 截断（`approval-gates-r3` 这类上万文件的），截断仓的"没找到"不可当作"不存在"。

## Step 3：台账核对的三类结论

对旧报告的每条量化声称，只能落到这三类之一，不许含糊：

| 类型 | 判据 | 写法 |
|---|---|---|
| 成立 | 逐个点名仓在快照里确有该特征 | "15/15 可查" |
| **数字对但含义错** | 被点名的仓确有新文件，但其中多数本就有 → 覆盖率没涨 | "15 个仓新增 workflow，其中仅 3 个从无到有；净覆盖 +5" |
| 不成立 | 点名仓查不到 | 直接列名单，不解释 |

第 2 类是重灾区：**"改了多少个仓" ≠ "多少仓达标"**。给对外口径时永远报后者。

## Step 4：内容级抽查（快照之后的低成本高价值项）

树只能看路径。抽 1 类内容做全量扫，性价比最高的是 **README 正文**（每个仓 1 次 contents 调用）：

```bash
gh api "repos/OWNER/$n/contents/README.md" --jq '.content' | base64 -d > readme/$n.md
```

再正则扫 `/home/USER`、`[A-Za-z]:[\\/]{1,2}(Users|Temp|<项目目录>)`、`Administrator`。命中后必须人工分四类，**不要一律当泄漏**：

- 真残留（示例里写死作者盘符）→ 改
- 诚实披露（"本脚本绑定 X 主机环境，无法通用"）→ 保留，这是优点
- 读者占位符（`C:\Users\<你>`）→ 保留
- fork/上游正文 → 跳过

## Step 5：报告写法

必须开一节 **「不能由本快照声称的」**：只判存在性 → 不判 README 质量、不判 CI 是否真绿、不判依赖清单是否覆盖真实 import、不判 env 条目真伪。少了这节，报告就会把"文件在"当"功能好"。

另外核一遍**台账时差**：本地台账最后写入时间 vs GitHub `pushed_at`。会话中断常留下 20 分钟到几小时的未记录提交，靠这个差额能捞回来。

## 输出物

```
snap-<HHMM>/
  repos.tsv cand.tsv trees/*.json snap.tsv readme/*.md
  analyze.py         # 六项判定 + 与旧台账 delta（regressed 项单独报）
  env_commits.py     # 逐文件查最近提交时间，用来核"本轮新增 N 个"的声称
  STATUS.md          # 快照口径 + 指标表 + 口径核对 + 剩余缺口 + 口径限制
```

`analyze.py` 的 `regressed`（旧台账没有、现在有）**必须单独打印**：它要么是真回退，要么是判定规则漏判，两种都必须当场定性，不能混在"仍缺"里。

---

# 第二阶段：按证据补缺口（2026-10-26 在 85 仓上实操沉淀）

快照只能告诉你"缺什么"，补的时候每条都必须有源码证据。四条流水线 + 四条踩坑。

## A. `.env.example`：只认读取点

```python
# 整文件 DOTALL 匹配，不要逐行 —— 跨行写法会把变量漏掉
re.compile(r"""os\.environ\.get\(\s*["']([A-Za-z0-9_]+)["']\s*(?:,\s*([^)\n]{0,60}))?""")
```
- 行号 = `text.count("\n", 0, m.start()) + 1`。
- **赋值点不算读取**：`os.environ["X"] = ...` 是输出。旧台账里"已清洗"的文件仍可能残留这类假条目，覆盖前要逐条核。
- 作者本机路径默认值（`F:/Research`、`/root/autodl-tmp/...`）必须置空并注明"code default is an author-local path"。
- 标准 OS/CI 变量进 blocklist；密钥类变量值一律留空。
- **必须打印"扫描了多少个源文件"**：大仓解包不全时会静默漏扫（实测一个 11.6k 文件的仓只解出 5k，env 扫描结果直接是 0）。
- 已知盲区：`os.environ.get(name)` 由 helper 传参的写法无法静态还原，要在报告里明写。
- shell / docker-compose 层另算：`${VAR:-default}` 与 compose 的 `environment:` 是真实配置源，但脚本内部变量（`SCRIPT_DIR`/`LOGDIR`）不是，别一股脑塞进去。

## B. `requirements.txt`：AST + 本地模块判定

- 只认顶层 import / from-import（`ast`），相对导入跳过。
- **本地模块判定要放宽**：根目录所有条目名 + 任意目录名 + 任意 `.py` 干名。只认 `__init__.py` 会把 `tools/`、`examples/` 判成第三方包。
- 核心/可选分组：try/except ImportError 与函数内 import 归入"optional"，单独注释掉。
- 子目录已有清单 → 根级只放 `-r <子路径>` 指针，不复制（复制必然漂移）。`pyproject.toml` 不能 `-r`，别硬指。
- 纯 stdlib 的仓写一份"no third-party runtime dependencies"的清单，比"什么都没有"更明确。
- 校验下线：所有发行名打 `https://pypi.org/pypi/<name>/json`，非 200 即错名。

## C. CI：先本地逐 step 执行，再谈推送

```python
doc = yaml.safe_load(open(wf));  steps = doc["jobs"][J]["steps"]
for st in steps:
    if "run" in st: subprocess.run(["bash", tmp], cwd=repo)   # 抽出来真跑
```
- 只做**确定性、离线**的检查（语法编译 + JSON 可解析），不装三方包、不联网 → 不会因环境差异红。
- 语法检查用内置 `compile(src, path, "exec")`，**不要 `py_compile(cfile=os.devnull)`**（会 100% 假失败），也不写 `__pycache__`。
- 源码/JSON 一律用 `utf-8-sig` 读：实测有仓的 `.json` 和 `.py` 带 BOM，严格 UTF-8 会抛 `Unexpected UTF-8 BOM`。
- 有测试套件但依赖装不动的仓，**不要**接 pytest（会红），只接静态闸，并在报告里说明"未达成先绿后推"。

## D. 推送与回读

- 本机 git 协议不可用时走 Git Data API：ref → base tree → blobs → tree(base_tree) → commit → patch ref，**一仓一 commit**。
- 推送后逐文件比 **Git blob sha**（`sha1(b"blob %d\0" % len) + 内容`）与 API 返回的 `sha`，别用文件大小或"看起来对"。
- spec 文件一行两列 `<仓库内路径>\t<本地路径>`；多写列会被熔断器当"本地文件不存在"拒掉——这是好事，别绕过。
- 沙箱环境会把长任务 SIGTERM：**每批 ≤5 仓**，日志用追加模式，避免一次失败把台账覆盖掉。

## E. 覆盖既有文件前必做

批量补文件最大的隐性风险是**覆盖别人（或上一轮）已写的同名文件**。
1. 先查快照里该路径是否已存在；存在则把旧内容拉下来对比变量/依赖集合。
2. 旧文件里"新文件没有"的条目要逐条判真伪（是不是 Python 变量名/只赋值不读取/标准变量）。
3. 只有确认旧条目为假，覆盖才是净改善；否则做并集，先追加不删除。
