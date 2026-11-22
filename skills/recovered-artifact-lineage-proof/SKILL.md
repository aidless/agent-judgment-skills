---
version: 0.0.0-local
name: recovered-artifact-lineage-proof
description: 追回一个缺失交付物（论文点名却没在交付树里的脚本或配置）时，先证明「候选文件就是消费方 import 的那一份」再动手拷。证据按强度排五级并写明停在哪级——否证（同名匹配只能判无合法来源，判不了「是它」）、包含关系（锚点与上游逐字节相同且 mtime 早于任何追回动作、候选在被 import 那份文件的同目录）、血缘自述（README 写「已合并入 X」）、接口闭合（AST 现读声明字段是代码实际读取属性的超集）、实跑（只依赖 stdlib 的候选先 import 成功，环境缺包不等于「不是它」）。含循环证据闸（双向 src/dst 记录、applied 为 false 的计划被当事实、两个 run 副本同 mtime）、落盘纪律（逐字 cp + cmp 复验 + py_compile + 清 __pycache__ + md5 链入 inventory + 登记为交付件回读）、以及血缘成立仍与正文矛盾时只披露不改数。Trigger phrases include 追回、缺脚本、同名候选、是不是它 import 的那一份、正文点名但树里没有、import 解析不到、provenance of a shipped script、same-name candidate。不用于判稿件变体是不是那一份或 LaTeX 编译、要不要新建一支、账本与载体对账、改扫描器判据后验判据本身。
---

# 追回工件的同一性证明

## 概述

交付物点名一个文件而交付树里没有时，盘上通常有若干同名候选。本技能规定三件事——动手拷之前要买到哪一级证据才能说「候选就是消费方 import 的那一份」；拷完之后怎么留能复算的回执；身份可证但仍与正文矛盾时该怎么记账。

## 第 0 步 · 同名匹配只能否证

一个候选要成为合法来源，必须能说出「消费方凭什么找到它」。只匹配上 basename 不构成理由。

实测口径（`inventory/recovered_scripts.md`，37 个 basename 在 `/data3/Research`、`/data3`、`/data4`、`~/.research`、`runs/` 五个根穷举）——12 个拷了且与源逐字节相同、5 个拒为 15 字节 `# placeholder` 占位符、3 个拒为绝对主机路径、28 个拒为「不在该 run 自己的 ingest 目录下」。

反面教训要一起记——09-26 按 basename 枚举全盘写下「这几个同名文件都属于别的课题，拿来换就是编造」，这个全称判断漏掉了投稿包自己目录里的那一份，09-27 被同一个闸推翻（`inventory/models_py_config_lineage.md`）。所以，

- 全称结论之前先穷举搜索根，搜索根从引用它的那行代码里现读，别手打。
- 同名匹配判出「别的课题」⇒ 只否证这批候选，不否证「无处可追」之外的任何事。
- 同名匹配判出「看起来对」⇒ 什么都还没证。

## 证据阶梯

逐级升。记录里必须写停在哪一级、每级的读数。判决取到达的最高级，`NOT_PROVEN` 与 `CIRCULAR` 都不许写成「找到了」。

| 级 | 判据 | 本案读数 | 单独能不能定身份 |
|---|---|---|---|
| ① 包含关系 | 消费方顶层 import 该模块名，候选在**被 import 那份文件的同一个目录** | `models.py` 顶层 `from config import ModelConfig`；同目录有 `submission/zip/code/config.py`，md5 `48cc1a5542d9396155ef7d691b3bfaae`，6496 字节 | 能。本案唯一把结论翻过来的就是这一级 |
| ② 血缘自述 | README 写明「已合并入 X」 | emnlp 论文 README 写「已合并入 tmlr_p6（arXiv 2606.29720）」，`/data3/Research/tmlr_p6` 就是 `tmlr-tmlr-p6` 的 source——**但 `tmlr-tmlr-p6` 已于 20260921 撤下并入 `tmlr_p12`，这一级指到的落点不能直接收，见「落点资格」** | 只到「同一课题」，不到「取哪一份」，也不到「落哪个 run」 |
| ③ 接口闭合 | AST 现读候选声明字段 ⊇ 消费方实际读取的属性 | `ModelConfig` 声明 11 个字段，`models.py` 读的 10 个全在其中，MISSING 为空 | 否，只能否证（差集非空即不是它） |
| ④ 实跑 | 只依赖 stdlib 的候选先 import 成功 | 在交付树里 `from config import ModelConfig` OK，`__dataclass_fields__` 打出 11 个字段 | 加分项，环境缺包时不具判别力 |

**①的两个前提不能省**——锚点（那份 `models.py`）与它的上游逐字节相同，**且**上游那个文件的 mtime 早于任何追回动作。实测，`/data3/Research/tmlr_p12/supplementary/n_sensitivity_sim.py` 是 06-29，而 `runs/tmlr-tmlr-p12/source/` 与 `runs/tmlr-paper4/source/` 里那两份都是 09-26 08:17。少了第二条就是循环证据，见下一节。

**④要反过来读的那半**——`models.py` 本身还 import `sklearn` / `xgboost` / `lightgbm`，本机没装（装环境是另一条 GO），整包跑不起来。**「跑不起来」不是「不是它」**，别因为读不到 ④ 就把 ① 的结论作废。

**③只能读到下界**——注解可追的读取才是计数（真件上读到 9 个，记录里那句「10 个全在其中」的另一支要走更深的链）。所以方吐非空能**否证**，方吐为空**不能证明闭合**；输出行会自己标 `LOWER BOUND`。一个属性都追不到时报 `NOT_MEASURABLE` 而不是 PASS——空集当全过就是空门。

## 循环证据闸

三个各自会红的形状，命中任一就把 ① 降为 `CIRCULAR`，不许出 PASS。

| 形状 | 怎么量 | 红了是什么 |
|---|---|---|
| 双向追回记录 | 同一 (runA, runB, name) 三元组在记录里出现两次（A←B 与 B←A） | `inventory/sibling_recovery.json` 17 行里有 7 对是双向的（paper4↔p12、paper1-consolidated↔paper13-merged、p9-pilot↔tmlr-tmlr-p9）⇒「A 追自 B」是任意指派 |
| 计划当事实 | 读记录顶层的 applied 字段 | 该文件写 `false` ⇒ 它是一张计划，一次都没落地 |
| 副本同 mtime | 比两个 run 里该文件的 mtime 与上游的 mtime | 两份副本同一秒被写 ⇒ 字节相同只证明「同一批字节」，证明不了谁是谁的来源 |

纪律——**跨 run 的 md5 相同不是血缘**。要血缘必须指向一个 mtime 早于追回动作、且不在本次追回写入的文件集合里的上游对象。

## 落盘纪律

顺序不可换，每步留能复算的回执。

0. 目标已存在就先备份，原本不在才免——落盘形状是 `<目标目录>/.backups/<UTC戳>[_语义标签>/<文件名>`，实测两种都在用（`20260926T112349Z/claims.yaml` 单文件、`20260926T130000Z_pre_script_recovery/` 整棵子树）。`tools/recover_from_sibling_run.py` 只在 `dst` 已存在时 `shutil.copy2` 进备份槽，并把槽的相对路径写进该行 `backed_up` 字段（`:185-188`）。**备份槽里的副本不算交付件**——同文件 `ships()` 用 `'.backups' not in p.parts`（`:40`）把它们排除在「已交付」搜索之外；判「有没有」时按同一条排除，否则同一份字节被数两遍，追回前后计数看着没变。
1. 逐字拷入——`cp`，不重写、不美化、不改一个字节。
2. `cmp` 与源复验——`cmp` 无输出才算过，别看 `ls`。
3. `py_compile` 过一遍语法。
4. 清 `__pycache__`——第 3 步会就地生成字节码，未登记的 `.pyc` 留在交付树里就是同一份文件的第二份、可能与 `.py` 不一致的副本（paper4 的 `source/__pycache__/n_sensitivity_sim.cpython-312.pyc` 就是这么冒出来的）。
5. md5 链写进 inventory 记录——源路径、目标路径、md5、mtime 对比、停在哪一级。
6. 登记为交付件并回读——`tools/make_delivered_files.py` 写 `delivered_files.json`（哈希从盘上现算），再跑它的 verify 模式取 `PASS ... all N recorded files match the carrier`。

`MANIFEST_ingest.json` 的 `files` 不覆盖追回——paper4 的 manifest 只列 4 个文件，盘上的 `n_sensitivity_sim.py` 是 09-26 08:17 追进来的、从没登记。追回之后必须补登记，否则下一次审计把它当来路不明的文件。

7. 回读血缘记录自己声明的产物——记录里每个「备份在 X」「残留在 Y」指的路径都要 `ls`/`stat` 一遍，别把记录的话当事实。本案打了两个空：`inventory/models_py_recovered.md:29` 写「备份在各自 `source/.backups/20260926T000024Z/`」，而 emnlp-2027 与 tmlr-p6 那两个目录**都存在、成员数为 0**（同日 `models_py_config_lineage.md` 自己更正为「备份不需要（两棵树里原本没有这个文件）」，即那句声明从一开始就不该写）；本技能第 4 步拿来当反面例子的 `runs/tmlr-paper4/source/__pycache__/n_sensitivity_sim.cpython-312.pyc` 也已不在盘上，现存的追回字节码残留是 `runs/tmlr-emnlp-2027/paper/__pycache__/config.cpython-312.pyc`。**声明与盘上不符时改声明，不改盘**——空槽留着，既不删槽冒充有备份，也不为对上声明去补一个假备份。

## 落点资格 · 身份可证 ≠ 落点可收

阶梯走到 `PROVEN` 只回答「候选是不是消费方 import 的那一份」，不回答「这个 run 还收不收」。写进一个已撤下的 run，血缘再硬也是废的。本案实测——`models.py`（md5 `80baf14650f5…`，09-26 08:00 落盘）追进了 `runs/tmlr-tmlr-p6/source/`，而 `inventory/withdrawn_runs.json` 把 `tmlr-tmlr-p6` 列为撤下（`merged_into` 是 `tmlr_p12`、`marked_on` 是 `20260921`、`manuscript_banner` 是 `DEPRECATED — DO NOT SUBMIT`）；同一份 json 里 `runs_total` 55、`runs_withdrawn` 11。

动手拷之前现读三样，顺序不换：
1. `inventory/withdrawn_runs.json` 的 `withdrawn[]` 行集里有没有目标 run——**读字段不要 grep 文件名**，同一份 json 里 `runs_total`／`runs_withdrawn` 只是计数，`withdrawn` 才是行集，且 `run` 用的是 run 名（`tmlr-tmlr-p6`）不是目录名（`tmlr_p6`）。
2. 目标的上游目录里有没有撤下标记（`/data3/Research/tmlr_p6/MERGED_INTO_tmlr_p12_20260921.md` 那类，正文自述「不再单投、不再上传」）。
3. 标记与 json 都声明的**正典 run 名**（`merged_into`）——落点改指它，别留在被撤下的那棵树上。

被撤下目录还有一条连带约束要一起读进去：现役稿的证据文件不得指向该目录；若某条 claim 依赖那里的数据，须把数据复制进现役稿的 `evidence/` 并纳入其 `evidence_manifest.json`，**否则该 claim 降级 `inconclusive`**。所以「追回到 p6」这类动作即使阶梯全过，结果仍只能记 `inconclusive`，除非同时搬进正典。

本闸是规程性检查（读现成 json ＋ 看标记文件），`scripts/prove_lineage.py` 里**没有对应夹具**，不许当成会自动亮的绿灯。判过要在记录里落三样字：目标 run 名、`withdrawn[]` 里命中的那一行、以及有没有做 `merged_into` 重定向。

## 血缘成立 ≠ 与正文一致

字节相同、身份可证的文件，仍可能与正文矛盾。本案实测三条——`config.py` 写 `RANDOM_SEEDS = list(range(30))`（注释还写着 30 seeds for statistical rigor）vs 正文「averaged over 10 independent random seeds」；正文声明 `random.seed(20260708)` 是发布脚本的全局种子 vs 唯一发布脚本用 `SEED = 42` 配 `numpy.random.default_rng`；附录写每格 5×10⁴ 次重复 vs 脚本常量 10⁴。

- **两条都不许改**——把正文改成 30 是编数（没有任何一手产物说明表里的均值真是 30 个种子做的）；把 `config.py` 的 30 删了是改交付物去迁就正文。
- 按**披露**处理，写进正文并在 `DEEPEN_LOG.md` 留 ROUND 记录。
- 同一次核对里对得上的要一并写（`N_BINS = 10` ↔ 「ECE is computed with 10 equal-width bins」、`EMBEDDING_MODEL_NAME` ↔ 正文点名的 BGE-small-zh-v1.5），否则记录读起来只剩坏消息，读者无法判这批核对整体松紧。
- **「身份可证」与「口径一致」是两个独立结论**，分别记账，不合并成一条「已修复」。

## 口径边界

- 补上 `config.py` 修的是「import 解析不到」，**不是「交付齐了」**。补完之后 `paper/` 树里 4 个 python 文件 vs 正文「All code and experiment configurations are released」，上游投稿包里还有 `experiment.py` 等 7 个没进交付树 ⇒ 后者仍归 release / release-scope 两个闸读，本轮只重测不改口径。
- 闸按文件名**子串**取文件会把 `config.py` 读成图脚本（`fig|plot|chart|graph` 命中 `config` 里的 `fig`）——09-27 真实回归，刚追回来的文件随即被喂进错的仪器。名字匹配必须按 token，且要配一条「这个形状不该被分类成 X」的负控。
- 判「交付树里有没有」必须按树分别解析——`module_names` 曾把 `source/` 与 `paper/` 并成一个集合，只要把文件放进只读 ingest，交付树里同一个缺口就被判干净（半盲绿）。

## 自检 · 每一级会不会红

包内脚本 `scripts/prove_lineage.py` 把 ①③④ 做成确定性读数，带 `--selftest`（零发量、只读临时夹具、不碰真语料）。

| 注入 | 期望判决 | 抓的是什么 |
|---|---|---|
| 候选换成别的课题的同名文件（不同目录、无血缘句） | 停在 NAME_ONLY，判 `NOT_PROVEN` | 只数 basename 就 PASS |
| 锚点上游 mtime 改成与副本同秒 | `CIRCULAR`，且后续级别不许把 tier 拉高 | 循环证据当血缘 |
| 候选里删掉一个被消费方读取的字段 | ③ 点名 MISSING，并把 PROVEN 打回 `NOT_PROVEN` | 漏判方向 |
| 候选里多加两个没人读的字段 | ③ 仍 PASS，列出 declared but unread | 过度收紧（多判方向） |
| 读取藏在 `self.cfg = cfg` 这条链后面 | 必须计入读取 | 只跟注解会少算，少算就假绿 |
| 追回记录里一对双向 src/dst + applied=false | 两条都要报 | 把一张没落地的计划当事实 |
| 干净的真件 | 到 `PROVEN/IMPORT` | 空门 |

两个方向都要夹具——只配「该命中」例，闸会退化成单向放行。

```
python3 scripts/prove_lineage.py --selftest
python3 scripts/prove_lineage.py --anchor <上游的消费方.py> --module <模块名> \
        --candidate <候选.py> --copy <交付树里的同一份消费方> [--record <追回记录.json>]
```

脚本只跑 **import 形状**的案子（消费方顶层 `from <module> import <Cls>`）。正文只点名文件名、没有 import 关系的那类（如 paper4 的 `n_sensitivity_sim.py`）会被第 1 级拒为 `this file is not the consumer`——那一类走 `cmp` + md5 + mtime 链手工做，`--record` 仍可单独屏追回记录。判决口径：`PROVEN` 0 / `NOT_PROVEN` 1 / `CIRCULAR` 3 / 不可测 4。

真件复算（本轮实跑）——emnlp-2027 的 `config.py` 到达 `PROVEN/IMPORT`，md5 与记录逐字相符（锚点 `80baf14650f5`、候选 `48cc1a5542d9`），`ModelConfig` 声明 11 个字段、注解可追到 9 个读取。

## 与相邻技能的互斥分界

| 问题 | 归谁 |
|---|---|
| 这份稿件/变体是不是我要交的那一份、LaTeX 编译算不算过 | `submission-artifact-identity-and-build-verdicts` |
| 盘上没有 ⇒ 要不要新造一支 | `census-before-recommending-a-build` |
| 声明↔载体↔正文消费对不对得上、克隆族 | `claim-ledger-carrier-and-clone-audit` |
| 改了扫描器/闸的判据之后要不要信新读数 | `verify-criterion-change-before-trusting-it` |
| **缺失交付物的候选是不是它 import 的那一份、追回怎么留痕** | **本技能** |

两边都可能用到 md5——那边判「两份产物是同一份」，本技能判「候选与它声称的上游是同一份、且上游早于追回」。同一个操作，两个问题，不许互相顶替。

## Resources

- `scripts/prove_lineage.py`——①③④ 级的确定性读数与双向自检夹具。
- 一手记录（写本技能时逐条复算过，换案例前先读现值）——`/home/liuzewen/Projects/agi-paper-pipeline/inventory/` 下的 `models_py_config_lineage.md`、`models_py_recovered.md`、`named_script_bundles.md`、`recovered_scripts.md`、`sibling_recovery.json`。
- 语料根 `/data3/Research` 是真身，`~/.research` 只是软链视图，`stat` 要加 `-L` 才看得到内容。
