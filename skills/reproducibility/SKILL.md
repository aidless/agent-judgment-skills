---
version: 0.0.0-local
name: reproducibility
description: "seed management, env freeze, Docker, DVC, MLflow tracking"
allowed-tools: Read Write Edit Bash
compatibility: 需要 Python ≥3.10、git、Docker（可选）。
license: MIT license
metadata: {"version": "1.0", "skill-author": "ZCode"}
---

# 研究可复现性 (Reproducibility)

## 概述

可复现性不是"跑两遍得到一样的数"——是整个研究从原始数据到论文图表可以完整重跑。

## 可复现性层级

| 层级 | 含义 | 你的论文做到了？|
|------|------|-------------|
| L1: 可重复 | 同一个代码+同一个数据得到同样结果 | 种子固定就行 |
| L2: 可复现 | 同一个代码+同一个方法得到相似结果 | 需要发布代码 |
| L3: 可复现 | 不同实现+同一个方法得到相似结论 | 最难，但最有价值 |

## 种子管理（基本盘）

```python
import random
import numpy as np
import torch

def set_seed(seed: int = 42):
    """一个函数锁定所有随机源"""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    # 真正的确定性——牺牲速度
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    # sklearn 需要用 random_state 参数逐个设置
```

**陷阱**：GPU 上的浮点运算不一定按同样的顺序执行，`deterministic=True` 可以缓解但会慢 10-30%。

## 环境冻结

```bash
# 最佳实践：用 uv（你已经在用）
uv pip freeze > requirements.lock

# 或导出精确版本
pip list --format=freeze > requirements.txt

# Docker——终极可复现
FROM python:3.11-slim
COPY requirements.lock .
RUN pip install -r requirements.lock
COPY . /app
CMD ["python", "experiment.py"]
```

## 实验追踪

```python
import mlflow

mlflow.set_experiment("calibration_study")

with mlflow.start_run():
    # 记录参数
    mlflow.log_params({"n_estimators": 100, "max_depth": 10})
    # 记录指标
    mlflow.log_metrics({"ece": 0.034, "accuracy": 0.89})
    # 保存模型
    mlflow.sklearn.log_model(model, "rf_model")
    # 保存图表
    mlflow.log_artifact("reliability_diagram.png")
```

MLflow 让你回过头来知道哪次实验的结果对应于哪些参数。

## 数据版本控制

```bash
# DVC——给数据做 Git
dvc init
dvc add data/raw/
git add data/raw/.dvc .dvc/
git commit -m "Version raw data"

# git-lfs——大文件管理
git lfs track "*.csv" "*.h5" "*.parquet"
```

## ML Reproducibility Checklist（投稿必备）

NeurIPS/ICML 要求提交时回答：

1. ✅ 是否固定了随机种子？
2. ✅ 是否报告了每个模型的超参数及其选择方法？
3. ✅ 是否描述了计算资源（GPU 型号、训练时间）？
4. ✅ 是否报告了多次运行的均值 ± 标准差？
5. ✅ 代码是否公开？（GitHub + DOI via Zenodo）
6. ✅ 是否包含了环境配置？
7. ✅ 是否包含了数据处理管道的所有步骤？

## 快速上手指南

```bash
# 1. 固定种子
set_seed(42)

# 2. 冻结环境
uv pip freeze > requirements.lock

# 3. Git + tag 标记论文实验的版本
git tag -a paper-v1.0 -m "Experiments for ICML submission"
git push --tags

# 4. 打包 Docker（可选但推荐）
docker build -t my_experiment .
docker run my_experiment python run.py
```

## 相关 Skill

- 预注册选用 `registered-report`
- 数据管理选用 `data-management`
- 超参数优化（追踪实验）选用 `hyperparameter-optimization`
- Git 工作流是系统工具

## DVC 数据版本与流水线 (E229, treeverse/dvc)

\\\yaml
# dvc.yaml — 数据与流水线版本化
stages:
  prepare:
    cmd: python scripts/prepare.py
    deps: [scripts/prepare.py, data/raw.csv]
    outs: [data/processed.csv]
    params: [prepare.seed]
\\\
\\\ash
dvc add data/large.bin
dvc push  # 推送到远端存储 (S3/GCS)
git add data/large.bin.dvc dvc.yaml dvc.lock
\\\
- 与 \Docker\ / \pip freeze\ 同层，数据版本与代码版本分离；\dvc.yaml\ 即流水线契约。

## Turing Way 可复现手册引用 (E236, the-turing-way 2.1k)

- 手册: https://book.the-turing-way.org (Jupyter Book, 开源协作)
- 章节: Reproducible Research / Project Design / Collaboration / Ethical Research
- 与本 Skill 互补：本 Skill 讲 \种子/环境/数据\ 实操，Turing Way 讲流程与文化；投稿前可作为 checklist 互查。
- 证据: 本节落盘即 E236 doc-type landed

## 何时用 / 何时不用

**满足任一即用本 skill:**

- 需要种子管理、环境冻结时（关键词: reproducibility）
- 用户显式提到 "reproducibility" 或相关任务
- 需做投稿前可复现检查（NeurIPS/ICML Checklist）时

**不在本 skill，用别的:**

- 论文写作 → `paper-writing-agent` / `academic-writing`
- 通用评测 → `research-kit-usage` / `model-evaluation`
- 长程任务 → `continuous-memory`
- 仅做统计功效分析 → `statistical-analysis`


## 决策框架

**4步分支树（按需逐级启用）：**

1. **需确定性？** → 是 → `set_seed(seed)` 全局锁定（random/numpy/torch/cuda deterministic）；需验证 → 跑两次同 seed 对比 hash；否则跳过
2. **需环境冻结？** → 是 → `uv pip freeze > requirements.lock` 或 `uv lock`；强可复现 → 加 `Dockerfile + docker build` 固化 OS/Python/CUDA；否则仅 lock 文件
3. **需数据版本？** → 是 → `dvc init + dvc add data/ + dvc push` 远端存储；大文件用 `git-lfs track`；`dvc.yaml` 定义流水线契约；否则跳过
4. **需实验追踪？** → 是 → `mlflow.set_experiment + mlflow.log_params/metrics/artifact` 或 W&B；Git tag 标记论文版本 `paper-v1.0`；报告用 Quarto/Jupyter Book 生成

每步独立可组合；跨域复合 → 查 `_domain/*.md`；不确定 → 问用户一句或 `ask.py --list-routes`。

## 输入输出

| 输入 | 输出 | 验收门 |
|------|------|--------|
| 随机性需求 + 种子值 | `set_seed()` 代码段 + 两次运行 hash 对比 | 同 seed 同结果，deterministic=True 可选 |
| 环境依赖（pyproject/requirements） | requirements.lock / uv.lock / Dockerfile | `pip freeze` 与运行环境字节一致 |
| 原始数据/大文件 + 远端配置 | `*.dvc + dvc.yaml + dvc.lock` + 远端存储 | `dvc status` clean，`git+dvc` 可完整重拉 |
| 超参/指标/产物 | MLflow run / W&B 记录 + Git tag + 可复现报告 | 指标-参数-代码三联可追溯，Checklist 7项 PASS |

## Out of Scope

- 不做与 可复现 无关的通用工程/写作/评测实现（由对应域 skill 负责）
- 不自行改 preset/提示词（需用户批准，走 self-evolution 协议）
- 不编造数据/引用（需证据支撑）
- 不诊改模型算法本身（仅保证“可重跑”）

## 示例请求

- "帮我给训练脚本加确定性种子并验证两次运行一致" → 本 skill 分支1 set_seed
- "冻结当前 uv 环境并给出 Dockerfile 保证可复现" → 本 skill 分支2 uv lock+Docker
- "用 DVC 版本化 data/raw 并用 MLflow 追踪超参" → 本 skill 分支3+4 组合

> 补齐于 2026-08-26（E274 模板化，skydock 批量）

## 吸收的子技能（合并自 2026-11-20 技能库收敛）

以下 16 个原子技能已并入本入口，原件完整保留在 `~/.dsh/skill-archive-merged/<name>/SKILL.md`。
命中下表场景时：先 `read_file` 对应的 `skill-archive-merged/<name>/SKILL.md`，按它的流程执行；不要凭名字猜内容。

| 子技能 | 一句话 |
|---|---|
| `gh-address-comments` | Help address review/issue comments on the open GitHub PR for the current branch using gh CLI |
| `gh-fix-ci` | Use when a user asks to debug or fix failing GitHub PR checks that run in GitHub Actions |
| `github-repo-takeover` | 将本地 git 仓库全托管到 GitHub 的完整接管流程：本地↔GitHub 映射、价值排序、推送前安全扫描、分叉/CRLF/Windows 残留钩子等推送障碍处置、ssh 远程备用通道、每周自动巡检 |
| `repo-fleet-hygiene-audit` | 对一个 GitHub 账号下几十上百个仓库做「消费级」体检与批量改造：先取可复现快照核对台账口径，再按证据补 .env.example / requirements / CI / .gitignore 并逐仓回读校验 |
| `safe-branch-merge` | 高风险 git 分支合并规程——长分叉、换行符污染、双侧重写同一文件、合并后"假绿"审计 |
| `safe-append-and-recover-shared-ledger` | 共享追加型账本（§Z 分节台账、决策卡、运行日志）的安全写法与毁档后的恢复流程 |
| `scheduled-task-hygiene` | Persistent monitoring and scheduled-automation hygiene — use when a user asks to keep watching a run until it finishes (持续监控…直到…完成 / 盯着 / 定时检查), asks  |
| `qoder-state-audit` | 周期性体检 ~/.qoder-cn 这套状态本身有没有烂掉——先 du 出占用分级定范围，再派只读 agent 分头审 skills / memory / 磁盘，主会话对每条被报的真缺陷自己复算一遍，最后按「真缺陷 / 我自己的错 / agent 报错的」三类并排上报 |
| `fs-project-inventory` | 扫描本机文件系统并生成"项目文件夹清单"报告（项目名/路径/技术栈/递归最近修改时间，按 mtime 排序） |
| `node-v8-oom-attribution` | node-v8-oom-attribution — use when: 适用：长时间运行的 Node 服务（dsh web、agent 守护进程等）报 |
| `cargo-offline-vendor` | 当 cargo 因网络受限或解包失败无法构建 Rust 项目时，用手工 vendor 策略绕过：解析 Cargo.lock → 并发下载 .crate → 自行 tarfile 解包 → 写 .cargo-checksum.json → --offline 编译 |
| `conda-environments` | 用 conda/mamba 管理可复现分析环境：创建、固定版本、导出 yaml/lock、恢复 |
| `remote-compute` | 远程计算（对应 Claude Science 的 Remote compute clusters / Computer）：SSH 连接目标服务器（实验室工作站/HPC 集群），远程跑生信分析，并对长时进程与任务做有效监控与反应 |
| `science-project-setup` | 初始化或整理一个科研项目：目录约定、研究清单（research-manifest.json）、数据与权限边界 |
| `data-inventory` | 登记数据清单：来源、下载命令、校验值、授权与使用边界（生物数据常有授权/隐私限制） |
| `data-management` | 数据管理计划、FAIR原则、元数据标准、数据仓储、敏感数据保护 |
