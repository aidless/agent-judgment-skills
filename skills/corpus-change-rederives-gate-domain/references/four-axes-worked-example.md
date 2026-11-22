# 四轴工作样例 — 2026-09-27 那一轮

载体全部在 `/home/liuzewen/Projects/agi-paper-pipeline`。**行号是 2026-09-27 当天的快照**，
引用前用 `grep -n <函数名>` 现读；本文件按函数名承重，不按行号承重。凡标"会话回执"的数字
是来源会话当时印出的，不是本文件作者复算的——要用就现跑一次取新值。

## 时间线（都是同一天，UTC+8）

| 时刻 | 事件 | 类型 |
|---|---|---|
| ~11:40 | 把追回的 `config.py` 放进 emnlp-2027 的 bundle | **语料写入** |
| 同轮 | `FIGNAME` 子串正则 → 词元匹配 | 判据变更（走另一条 Skill） |
| 11:46 / 11:53 | 另一会话做 paper5 与 github-release 的脚本追回 | **并发语料写入** |
| ~12:00 | `ensure_paper` 给 `tmlr-paper4` 从 `source/` 复制出 `paper/` | **语料写入（一棵树）** |
| 12:26:11 | 另一会话重写 `runs/tmlr-paper6-consolidated/CUSTOM_REQUIREMENTS.md` | 并发，非我所为 |

四把尺里轴一、轴二、轴三、轴四各被咬一次，全部靠实跑/对表发现，**没有一次是靠推理预见的**。

---

## 轴一 分类键 · 载体 `looks_like_figure_script`

`tools/audit_figure_provenance.py`（当日 32 行起）。坏版本是

```python
FIGNAME = r'fig|plot|chart|graph'
...
FIGNAME.search(script.name)          # 子串
```

`con**fig**.py` 命中 `fig` ⇒ 追回的配置文件被当成画图脚本，给画图普查加了 **2 条假阳性**，
而回执读起来像"普查变严了"。修法是切词后按词元匹配：

```python
stem = path.stem
return any(FIGTOKEN.match(tok) for tok in re.split(r'[_\-. ]+', stem) if tok)
```

该函数 docstring 自己点名了受害对象（`emnlp-2027` 那个"什么都不画"的 config.py）。

**两端夹具的真实形状**（`tests/test_figure_provenance_script_selection.py`，当日 7 条）：

- 仍命中 `fig_concurrency.py`、`plot_convergence.py`、`generate_figures.py`；
- 不命中 `config.py`、`configuration.py`；
- 躺在 `figures/` 目录里的 config 模块**不许**因为目录名被升级成画图脚本。

## 轴二 计数键 · 载体 `_distinct_data_files`

`tools/audit_draft_divergence.py`（当日 84 行起）。坏版本按 `rglob('*')` 数原始路径，
docstring 记下的是这段：

> Counting raw paths made the reading depend on whether a run had been bootstrapped:
> creating `paper/` for `tmlr-paper4` doubled its count, moved it out of the `bare`
> class, and quietly removed it from this tool's domain.

`source/` 是只读 ingest、`paper/` 是它的工作副本 ⇒ 同一个 CSV 在两个名下是**一个工件**。
修法是按逻辑路径去重：

```python
rel = f.relative_to(RUNS / run).parts
seen.add(rel[1:] if rel and rel[0] in ('source', 'paper') else rel)
```

跳过 `.backups`、`build`、`__pycache__`。

**两端夹具**：复制一棵逐字节相同的树 ⇒ 计数不变；新增一个内容不同的数据文件 ⇒ 计数 +1。
只注第一条，"去重把真新增吞掉"这个 bug 就活着——和轴一是同一个病（只有一端夹具）。

**泛化那一步值得单独记**：这台尺是"逐实体计数 + 一个分类阈值（`bare`）"。一次写入把实体
从阈值一侧搬到另一侧，它就**退出定义域**，而且**全程没有报错**。任何这类尺都要问阈值两侧
各住着谁。

## 轴三 解析作用域 · 载体 `manuscripts_for`

`tools/audit_release_promises.py`（当日 418 行起）。坏版本硬编码 `source/main.tex`，
docstring 记下的是：

> for the nine runs with a `paper/` rewrite every finding described the author's ingest
> rather than the document that would be shipped -- and it could not see a promise the
> rewrite introduced.

修法是固定顺序取活稿：

```python
for rel in ('paper/main.tex', 'source/main.tex', 'main.tex'):
```

**方向读数的原始记录**：改成读活稿后这台闸的 live blockers **3 → 5**（`tmlr-f4-verification`
和 `tmlr-paper2` 在 `paper/` 里承诺了不存在的文件，不只是在 `source/`）。
**这是更正不是回退**——报数时必须把这句一起报，否则会被读成"你把闸改坏了"。

**镜像同病（本轮真实发生）**：`tests/` 里那个测试 helper 的 `read()` 仍然读 ingest ⇒
守卫在检查过期文本；选择器要防的 bug 在选择器外面重演了一遍。同文件还有一处 `named()`
只跟踪 `.py`/`.sh`/`.ipynb`（对应生产侧 `EXEC_EXT`，当日 166 行），fixture 里塞 `.csv`
当"可命名文件"必然失败——**那是夹具的错不是规则的错**，先把夹具改对再判规则。

**两端夹具**（`tests/test_release_scope_gap.py` 4 条 + `tests/test_manuscript_selection.py` 3 条
+ `tests/test_manuscript_order.py`）：改活稿句子 ⇒ 闸必须动；只改 ingest、活稿不动 ⇒ 闸不许动。
`verify.sh` 里"no gate prefers the ingest over the live draft"那条就是这道守卫。

## 轴四 tally 与记录 split · 载体 `audit_figure_provenance.py` 合并段

当日 205–255 行。三次连咬：

1. **记录是累加的** ⇒ 规则收窄后那 2 条 `config.py` 行仍在 JSON 里；工具不再报，
   但 `json.load` 数文件的人拿到旧数。
2. 修完又出：**没被本次扫描看到的行原样穿过**，带着上一次**窄根**扫描留下的 `superseded`
   ⇒ 工具印 `7 live`，记录数出 `6`。
3. 根因是 `seen` 的语义：必须是"**本次调用真扫到**的路径集合"。一次窄根调用给宽根发现打
   `superseded`，等于一次窄扫描抹掉一次宽扫描的结论——`6 → 5 → 6` 的抖动就是这么来的。

落成的两个状态（别合成一个词）：

```python
if k not in seen:                      # 本次没看到，两边都不判
    v.pop('superseded', None); v.pop('status', None)
    v['carried_unexamined'] = True
else:                                  # 看过了，且不再判它为发现
    v['superseded'] = <utc ts>
    v['status'] = 'SUPERSEDED_NOT_A_FINDING_NOW'
```

另有第三条通道：文件已不存在 ⇒ 打 `DROPPED (script no longer exists)` 并整行丢掉，
既不 live 也不 superseded。收尾回执从同一来源印：
`({len(live)} live, {len(superseded_rows)} superseded in the record)`。

当日最终一致读数：**6 re-found + 1 `carried_unexamined` + 2 superseded**。

**两端夹具**：注入"记录里有、本次没扫到、且带着 `superseded`" ⇒ 必须转 `carried_unexamined`
且**不进** superseded 计数；注入"本次扫到、以前是发现、现在不是" ⇒ 必须进 superseded。

---

## mtime 归属表（轴四之后、`verify.sh` 转 BLOCKED 时抓的）

`stat -c '%y %n'` 现读，钉与件并排印：

| 文件 | mtime (+08) |
|---|---|
| `runs/tmlr-paper6-consolidated/CUSTOM_REQUIREMENTS.md` | 2026-09-27 **12:26:11** |
| `runs/tmlr-paper6-consolidated/HASHES.txt` | 2026-09-26 **17:48:31** |

钉早于重写 ⇒ 别的会话在飞 ⇒ **不重钉、不碰、只报**。重钉器是 `tools/build_hashes_manifest.py`
（`grep -rn "HASHES" tools/*.py` 现读到的），别人在写的文件不许拿它跑。
纪律：报"这是别人的在制品"之前产物里要有**拷贝名 + 两侧时间戳**，缺一项写 `UNATTRIBUTED`；
不能因为"这些文件我没碰过"就默认归给别人，也不能默认归给自己。

## 这一轮的其他语料侧连锁（都在同一轮被全链抓到）

- `mpl_toolkits` 是 matplotlib 的命名空间包 ⇒ `script-imports` 闸假阳性（判据侧，不是语料缺陷）。
- paper4 的 `n_sensitivity_sim.py` 是 09-26 08:17 从**另一个 run**（`tmlr-tmlr-p12`）追回的，
  晚于 ingest 且从未登记进 manifest；血缘按 sha256 逐字节核（`e2fdbe01…`）后才登记。
  **同名匹配 ≠ 是那一份**，见 `recovered-artifact-lineage-proof`。
- 正文与随包脚本互相打脸两处：正文说 `random.seed(20260708)` 是"released analysis scripts 的全局
  种子"，唯一 Released 脚本用的是 `SEED = 42` + `numpy.random.default_rng`；附录写每格
  5×10⁴ 次重复，脚本常数是 10⁴。
- 正文 include 的 `n_sensitivity_within_condition.pdf` 乍看不在脚本写出的四个图名里 —— 现读
  确认第 848 行确实写它，该 run 六个产物齐全，**是我想漏了不是缺陷**。

## 复算入口

```
grep -n "def looks_like_figure_script" tools/audit_figure_provenance.py
grep -n "def _distinct_data_files"     tools/audit_draft_divergence.py
grep -n "def manuscripts_for"          tools/audit_release_promises.py
grep -n "carried_unexamined"           tools/audit_figure_provenance.py
bash tools/verify.sh                    # 当日 28 项全 PASS（会话回执）
python3 -m pytest tests/ -q             # 见下——本文件的数就是先过期的一格
```

四个函数名本轮（2026-09-27）`grep -rn` 全部命中且各 1 处，未出现改名或消失。

**回执实测（两次相隔约八分钟，同一台机器，本轮 2026-09-27）**：

| 时刻 (UTC) | `pytest tests/ -q` | `bash tools/verify.sh` |
|---|---|---|
| 05:05Z 前后 | `3 failed, 449 passed`（总 452） | — |
| 05:13:03Z | `6 failed, 456 passed`（总 462） | 05:10:36Z 取到 `26 PASS` + 唯一 FAIL = pytest 行，verdict **BLOCKED** |

红的都在 `tests/test_hashes_manifest.py`，`AssertionError: 1 != 0 : MISMATCH CUSTOM_REQUIREMENTS.md`
⇒ **正是 §4 那张归属表**：别的会话 12:26 重写了 paper6 的 `CUSTOM_REQUIREMENTS.md`，钉没跟着动。
本轮按纪律**不重钉、不修**，只把这两行印在这里。

**这两个数都不许当引用值用** —— 八分钟内失败 3→6、总数 452→462，因为并发会话正在改这套树。
这恰好就是本 Skill 的论题：**动的是语料时，"绿不绿"和"被检查的对象是什么"会同时变。**
要引用就现跑，并把跑的时刻一起写。会话回执里那句"当日 446 passed / verify.sh 28 项全 PASS"
只是"当时印过什么"，一小时后已经不成立。

## 轴三 在这一轮之后仍未闭合的一格（未查，非缺陷断言）

`manuscripts_for` 现读的作用域只有三棵树 —— `paper/main.tex`、`source/main.tex`、`main.tex`。
`submission_variant/main.tex` **不在其中**。变体由 `tools/audit_submission_variants.py` 管，
但它的产物字段是 `path_kind`／`tmlr_active`／`anonymous`／`author_head`，**判的是模板身份，
不判正文承诺**。所以"重写稿里那句话被闸读到了吗"这个问题，对变体树还没有答案。

本轮现读的残留（`grep -rl 20260708 runs/tmlr-paper4/`，完整列表）：

| 文件 | 状态 |
|---|---|
| `paper/main.tex` | 已改掉（活稿，闸读的是这份） |
| `source/main.tex` | 仍含该句 |
| `source/main.pdf` | 仍含（渲染产物） |
| `paper/submission_variant/main.tex` | 仍含 |
| `source/submission_variant/main.tex` | 仍含 |
| `source/.backups/*/main.tex` ×2 | 仍含（备份，本就不该动） |

**本轮没有对它做任何处理**：`tmlr-paper4` 正被来源会话在飞修改（`runtimeState: running`），
按 §4 只报不碰。

**顺带一条自己踩的尺错**：第一次查这个残留时用了 `grep -rn ... | head -5`，
截断让我以为"只在变体里残留"；改成 `grep -rl` 取完整列表才发现 ingest 的 `main.tex`
和 `main.pdf` 也在列。**`head` 截断的是候选清单时，结论的方向会被它改掉**——
配合 [[measurement-ruler-attribution]] 一起用。

