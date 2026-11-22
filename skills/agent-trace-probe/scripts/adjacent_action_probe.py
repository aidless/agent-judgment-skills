#!/usr/bin/env python3
"""相邻动作探针（Action Fusion 式）：变更之后紧跟一条命令的比例与可省轮次：量「文件变更后紧接着一条命令」的相邻动作占比。

对齐论文 Fig.8(d)-(f) 的三个口径：
  - Adjacent Action Share：变更之后的那一步是什么（论文 85.1% 是命令）
  - Model Turns Saved：能融合的相邻对能省掉几轮（论文 10.8%）
  - Total Tokens Saved：省掉的轮次值多少 token（论文 11.5%）

分档从严到松，避免把「需要先看一眼变更结果再决定跑什么」算成白拿：
  T3 同一条 assistant 消息里已经并行发出        -> 无轮次可省，排除
  T2 下一条是命令，且命令里点名了被改的文件     -> 最硬的可融合证据
  T1 下一条是命令，且命中 test/build/lint/run 模式
  T0 下一条是任何命令                            -> 论文的 85.1% 口径

用法：
  python3 solpi_probe_af.py                    # 默认扫 Qoder 会话目录
  python3 solpi_probe_af.py --paths 'logs/*.jsonl' --top 15
"""

from __future__ import annotations

import argparse
import glob
import os
import re
import sys
from bisect import bisect_right as _bisect_right
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from replay_probe import est_tokens_cjk, est_tokens_solpi, load_trajectories  # noqa: E402

MUTATION_TOOLS = {"edit", "write", "multiedit", "notebookedit", "search_replace", "create_file"}
EXEC_TOOLS = {"bash", "shell", "run", "execute_command", "terminal"}
PATH_KEYS = ("file_path", "notebook_path", "path", "target_file")

CHECK_PATTERNS = re.compile(
    r"\b(pytest|python[3]?\s+-m\s+(pytest|unittest|compileall)|tsc|eslint|prettier|npm (test|run |install|ci)"
    r"|yarn (test|run )|pnpm (test|run |install)|make\b|cargo (test|build|check)|go (test|build|run)"
    r"|ruff|mypy|black|isort|bandit|pytest|git (diff|status|log)|python[3]?\s+\S+\.py|node \S+\.js"
    r"|pip install|uv pip|docker build|curl |wget |ls -l|cat \S|grep |head |tail |wc -l|jq )",
    re.I,
)


def norm(name: str) -> str:
    return (name or "?").strip().lower()


def edited_path(call) -> str:
    for key in PATH_KEYS:
        val = call["input"].get(key)
        if isinstance(val, str) and val:
            return val
    return ""


def command_of(call) -> str:
    val = call["input"].get("command")
    return val if isinstance(val, str) else ""


def classify(mut, nxt) -> str:
    """返回 already_fused / T2 / T1 / T0 / needs_decision / no_followup。"""
    if nxt is None:
        return "no_followup"
    if norm(nxt["name"]) in MUTATION_TOOLS:
        return "needs_decision"          # 连着改第二个文件，融合无意义
    if norm(nxt["name"]) not in EXEC_TOOLS:
        return "needs_decision"          # 下一步是读/搜/问人，确实要看结果
    cmd = command_of(nxt)
    if not cmd:
        return "needs_decision"
    path = edited_path(mut)
    named = bool(path) and (os.path.basename(path) in cmd or path in cmd)
    if nxt.get("req") == mut.get("req"):
        return "already_fused"           # 同一次响应里并行发出，已经省过了
    if named:
        return "T2"
    if CHECK_PATTERNS.search(cmd):
        return "T1"
    return "T0"


def analyze_segment(traj, est):
    calls = traj["calls"]
    if not calls:
        return None
    # 事件累计 token，用来估「某次请求的 prompt 大小」（不含系统提示，见口径警告）
    events = traj["events"]
    assistant_mids = traj["assistant_mids"]
    toks = []
    for ev in events:
        if ev[0] == "tool_result":
            toks.append(est(ev[2]["text"]) if ev[2]["text"] else 0)
        elif ev[0] == "tool_use":
            toks.append(8)
        else:
            toks.append(est("x" * ev[2]))
    cum = [0]
    for t in toks:
        cum.append(cum[-1] + t)
    req_start = {}          # 一次响应 -> 它的首个事件下标（= 该请求的 prompt 末尾）
    req_events = defaultdict(list)
    for i, ev in enumerate(events):
        req_start.setdefault(ev[4], i)
        req_events[ev[4]].append(i)
    after = [len(assistant_mids) - _bisect_right(assistant_mids, ev[3]) for ev in events]
    total_replay = sum(toks[i] * max(1, after[i]) for i in range(len(events)))
    out = {
        "segments": 1,
        "assistant_turns": len(assistant_mids),
        "calls": len(calls),
        "mutations": 0,
        "adjacent": Counter(),
        "followup_cmds": Counter(),
        "fused_pairs": 0,
        "turns_saved": 0,
        "output_tokens_saved": 0,
        "input_replay_saved": 0,
        "total_tokens": cum[-1],
        "total_replay_tokens": total_replay,
        "mut_no_check_at_all": 0,
    }
    for j, call in enumerate(calls):
        if norm(call["name"]) not in MUTATION_TOOLS:
            continue
        out["mutations"] += 1
        nxt = calls[j + 1] if j + 1 < len(calls) else None
        tier = classify(call, nxt)
        out["adjacent"][tier] += 1
        if tier in ("T2", "T1", "T0"):
            out["followup_cmds"][command_of(nxt).split()[0] if command_of(nxt) else "?"] += 1
        if tier == "no_followup":
            out["mut_no_check_at_all"] += 1
        if not tier.startswith("T"):
            continue
        out["fused_pairs"] += 1
        # 省下的那一轮 = 发出命令的那次响应：它的 thinking/text 不必再生成，
        # 它携带的整段 prompt 不必再发一次。
        idx = req_start.get(nxt["req"])
        if idx is not None:
            out["output_tokens_saved"] += sum(
                toks[k] for k in req_events[nxt["req"]] if events[k][0] == "assistant_text"
            )
            out["input_replay_saved"] += cum[idx]
        out["turns_saved"] += 1
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--paths", nargs="*", default=None)
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--solpi-tokens", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    patterns = args.paths or [os.path.expanduser("~/.qoder-cn/projects/**/*.jsonl")]
    files = []
    for pat in patterns:
        files.extend(sorted(glob.glob(pat, recursive=True)) if any(c in pat for c in "*?[") else [pat])
    if not files:
        print("没有输入文件", file=sys.stderr)
        sys.exit(1)

    est = est_tokens_solpi if args.solpi_tokens else est_tokens_cjk
    trajs, _, _, files_read = load_trajectories(files)
    parts = [p for p in (analyze_segment(t, est) for t in trajs.values()) if p]

    agg = defaultdict(int)
    adj = Counter()
    cmds = Counter()
    for p in parts:
        for k in ("segments", "assistant_turns", "calls", "mutations", "fused_pairs", "turns_saved",
                  "output_tokens_saved", "input_replay_saved", "total_tokens", "total_replay_tokens",
                  "mut_no_check_at_all"):
            agg[k] += p[k]
        adj.update(p["adjacent"])
        cmds.update(p["followup_cmds"])

    mut = agg["mutations"] or 1
    print(f"\n{'='*74}\nAction Fusion 探针  |  {files_read} 个文件 -> {agg['segments']} 条轨迹段"
          f"  token 口径 {'SoL-Pi 原式' if args.solpi_tokens else 'CJK 感知'}\n{'='*74}")
    print(f"工具调用总数      {agg['calls']:>10,}")
    print(f"文件变更次数      {agg['mutations']:>10,}   占全部调用 {100*agg['mutations']/max(1,agg['calls']):.1f}%")
    print(f"assistant 轮次    {agg['assistant_turns']:>10,}")
    print()
    print("--- 变更之后的下一步是什么（对照论文 Fig.8d：85.1% 是命令）---")
    order = ["T2", "T1", "T0", "already_fused", "needs_decision", "no_followup"]
    label = {
        "T2": "T2 命令里点名了被改文件   ",
        "T1": "T1 命令命中 test/build 模式",
        "T0": "T0 下一条是任意命令      ",
        "already_fused": "    同轮已并行发出（不可省）",
        "needs_decision": "    下一步是读/搜/再改（需判断）",
        "no_followup": "    变更后没有下一步        ",
    }
    for key in order:
        n = adj[key]
        bar = "#" * int(50 * n / mut)
        print(f"  {label[key]} {n:>7,} ({100*n/mut:>5.1f}%)  {bar}")
    t_all = adj["T2"] + adj["T1"] + adj["T0"]
    print(f"\n  相邻动作是命令的合计（论文口径）：{100*t_all/mut:.1f}%   vs 论文 85.1%")
    print(f"  其中证据最硬的 T2（命令点名文件）：{100*adj['T2']/mut:.1f}%")
    print()
    print("--- 能省多少 ---")
    for name, n in (("全算（T0+T1+T2）", t_all), ("只算 T1+T2", adj["T1"] + adj["T2"]), ("只算 T2", adj["T2"])):
        turns = 100 * n / max(1, agg["assistant_turns"])
        print(f"  {name:<16} 融合对 {n:>6,}   省轮次 {turns:>5.2f}%   (论文 10.8%)")
    tok_saved = agg["output_tokens_saved"] + agg["input_replay_saved"]
    print(f"\n  省下的输出 token        {agg['output_tokens_saved']:>14,}")
    print(f"  省下的输入重放 token    {agg['input_replay_saved']:>14,}")
    print(f"  合计                    {tok_saved:>14,}")
    print(f"  占重放 token 总量       {100*tok_saved/max(1,agg['total_replay_tokens']):>5.1f}%"
          f"   (重放总量 {agg['total_replay_tokens']:,}，单程 {agg['total_tokens']:,})   论文 11.5%")
    print("  注：输入重放按「少发一次该请求之前的全部历史」估，不含系统提示/schema/reminder，是下界；")
    print("      但也没扣「融合后观测变大导致后续每轮多带一点」，两者方向相反。")
    print()
    print("--- 校验纪律（顺带量的，与成本无关）---")
    print(f"  变更后没有任何下一步的比例：{100*agg['mut_no_check_at_all']/mut:.1f}%")
    print(f"  变更后下一步不是命令（读/搜/再改）：{100*adj['needs_decision']/mut:.1f}%")
    if cmds:
        print(f"\n--- 被融合掉的命令 top {args.top} ---")
        for c, n in cmds.most_common(args.top):
            print(f"  {c:<24} {n:>6,}")
    if args.verbose:
        per = sorted(parts, key=lambda p: -p["fused_pairs"])[:8]
        print("\n--- 单段 top 8 ---")
        for p in per:
            print(f"  轮次 {p['assistant_turns']:>5,}  变更 {p['mutations']:>5,}  可融合 {p['fused_pairs']:>5,}"
                  f"  省轮次 {100*p['fused_pairs']/max(1,p['assistant_turns']):>5.1f}%")


if __name__ == "__main__":
    main()
