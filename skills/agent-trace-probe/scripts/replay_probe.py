#!/usr/bin/env python3
"""重放探针：量「大工具输出反复重发」能省多少 token / 多少钱。

先跑 --selfcheck 和 --usage-check，再信任何数字：
  python3 replay_probe.py --selfcheck          # 三态：PARSER_OK rc=0 / PARSER_BUG rc=2 / NOT_JUDGABLE rc=3
                                               # rc≠0 时本脚本不产出任何 token/credits/成本/轮次数字
  python3 replay_probe.py --usage-check
  python3 replay_probe.py --sweep
  python3 replay_probe.py --threshold 10240 --full-sends 2 --ratio 12.5 --json out.json

三条口径纪律（都踩过，别绕过）：
  1. 轮次按「响应 id」去重 —— 一次 API 响应会被拆成多行（thinking 行 + tool_use 行），
     按行数算轮次会虚高约 2.3 倍。
  2. 轨迹按自动压缩边界切段 —— 压缩前的原始消息不再进 prompt，
     不切段会把重放高估数倍。
  3. 断前缀的重写代价只发生在「首次改写那一次请求」，不是整个后续轨迹。
"""


from __future__ import annotations

import argparse
import bisect
import glob
import json
import math
import os
import sys
from bisect import bisect_left, bisect_right
from collections import defaultdict

# --- SoL-Pi 常量（observation.ts:13-19, 178-197）---
THRESHOLD_BYTES = 10 * 1024
FULL_SENDS = 2
EXCERPT_BYTES = 1024
RECALL_MAX_TOKENS = 4096  # 一次 obs_recall 上界：16 KiB / 4 ≈ 4K token
CHARS_PER_TOKEN = 4  # SoL-Pi 自己的估算公式
DEFAULT_CACHE_WRITE_READ_RATIO = 12.5  # 拿不到真值时的假设值，必须在报告里标成「未测量」

# --- 判据：跑之前先声明，跑完不许改 ---
CRITERIA = {
    "min_big_share_pct": 15.0,
    "min_avg_sends": 6.0,
}


def est_tokens_solpi(text: str) -> int:
    """SoL-Pi 的口径：UTF-16 长度 / 4。对 CJK 严重低估。"""
    return math.ceil(len(text) / CHARS_PER_TOKEN)


def est_tokens_cjk(text: str) -> int:
    """CJK 感知口径：中日韩字符按 1 字 1 token，其余按 4 字符 1 token。"""
    wide = sum(1 for ch in text if ord(ch) >= 0x2E80 or 0xAC00 <= ord(ch) <= 0xD7A3)
    other = len(text) - wide
    return wide + math.ceil(other / CHARS_PER_TOKEN)


def complete_line_excerpt(text: str, budget: int, from_end: bool) -> str:
    """复刻 observation.ts:158-176：只取完整行，按字节预算，不截半行。"""
    lines = text.split("\n")
    picked: list[str] = []
    used = 0
    idx = len(lines) - 1 if from_end else 0
    step = -1 if from_end else 1
    while 0 <= idx < len(lines):
        line_bytes = len(lines[idx].encode("utf-8")) + 1  # +1 是换行
        if used + line_bytes > budget:
            break
        if from_end:
            picked.insert(0, lines[idx])
        else:
            picked.append(lines[idx])
        used += line_bytes
        idx += step
    return "\n".join(picked)


def placeholder_tokens(text: str, tool_name: str, cjk: bool) -> int:
    """复刻 placeholderFor：header 7 行 + 前 512B + 后 512B + 尾注。"""
    head_budget = EXCERPT_BYTES // 2
    tail_budget = EXCERPT_BYTES - head_budget
    est = est_tokens_cjk if cjk else est_tokens_solpi
    body = "\n".join(
        [
            f"[large tool result replaced after its first {FULL_SENDS} provider requests]",
            "id: obs_" + "a" * 24,
            f"tool: {tool_name}",
            f"original_bytes: {len(text.encode('utf-8'))}",
            f"original_lines: {text.count(chr(10)) + 1}",
            "estimated_tokens: 00000",
            'retrieve: call obs_recall with {"id":"obs_' + "a" * 24 + '","offset":0}; continue with returned next_offset',
            f"[first complete lines, up to {head_budget} bytes]",
            complete_line_excerpt(text, head_budget, False),
            f"[middle omitted; last complete lines, up to {tail_budget} bytes]",
            complete_line_excerpt(text, tail_budget, True),
            f"[{len(text.encode('utf-8'))} original bytes omitted]",
        ]
    )
    return est(body)


def flatten_tool_result(content):
    """返回 (纯文本 or None, 是否含非文本块, 是否 error)。"""
    if isinstance(content, str):
        return content, False
    if not isinstance(content, list):
        return None, True
    parts, has_nontext = [], False
    for block in content:
        if isinstance(block, dict) and block.get("type") == "text":
            parts.append(block.get("text", ""))
        else:
            has_nontext = True
    return ("\n".join(parts) if not has_nontext else None), has_nontext


def load_trajectories(paths):
    """按 (sessionId, isSidechain) 切成轨迹；返回轨迹 -> {events, assistant_mids}。

    sends 的口径是「这条结果之后又发过多少次请求」，一次请求 = 一条 assistant
    消息，所以按消息序号（mid）计数，不能按 content block 计数——一条消息里
    thinking + text + 多个 tool_use 会重复算。
    """
    tool_names: dict[str, str] = {}
    events: dict[tuple, dict] = defaultdict(
        lambda: {"events": [], "assistant_mids": [], "calls": [], "seen_ids": set(), "usage": []}
    )
    meta: dict[tuple, dict] = {}
    segments: dict[tuple, int] = defaultdict(int)
    files_read = 0

    for path in paths:
        try:
            handle = open(path, encoding="utf-8", errors="replace")
        except OSError as error:
            print(f"[skip] {path}: {error}", file=sys.stderr)
            continue
        files_read += 1
        with handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                kind = row.get("type")
                base = (row.get("sessionId", os.path.basename(path)), bool(row.get("isSidechain")))
                if kind == "runtime-config":
                    meta.setdefault(base, {})["model"] = row.get("model")
                    continue
                if kind not in ("user", "assistant"):
                    continue
                message = row.get("message")
                if not isinstance(message, dict):
                    continue
                # 自动压缩之后，段前的原始消息不再进 prompt，重放只能算段内。
                if row.get("isCompactSummary") or row.get("compactMetadata"):
                    segments[base] += 1
                key = base + (segments[base],)
                traj = events[key]
                mid = len(traj["events"]) + len(traj["assistant_mids"])  # 单调行序号
                req_id = message.get("id") or f"row:{mid}"
                # 一次 API 响应会被拆成多行（thinking 行 + tool_use 行），
                # 轮次必须按 message.id 去重，否则 sends 虚高约 2.3 倍。
                if kind == "assistant" and req_id not in traj["seen_ids"]:
                    traj["seen_ids"].add(req_id)
                    traj["assistant_mids"].append(mid)
                if isinstance(message.get("usage"), dict):
                    traj["usage"].append(message["usage"])
                content = message.get("content")
                blocks = content if isinstance(content, list) else [{"type": "text", "text": str(content or "")}]
                for block in blocks:
                    if not isinstance(block, dict):
                        continue
                    btype = block.get("type")
                    if btype == "tool_use":
                        tool_names[block.get("id")] = block.get("name", "?")
                        traj["events"].append(("tool_use", block.get("name", "?"), 0, mid, req_id))
                        # calls 供 Action Fusion 探针用：有序的工具调用流水
                        traj["calls"].append(
                            {
                                "mid": mid,
                                "req": req_id,
                                "seq": len(traj["calls"]),
                                "name": block.get("name", "?"),
                                "id": block.get("id"),
                                "input": block.get("input") if isinstance(block.get("input"), dict) else {},
                            }
                        )
                    elif btype in ("text", "thinking", "reasoning", "redacted_thinking"):
                        text = block.get("text") or block.get("thinking") or block.get("content") or ""
                        if not isinstance(text, str):
                            text = str(text)
                        label = "assistant_text" if kind == "assistant" else "user_text"
                        traj["events"].append((label, kind, len(text), mid, req_id))
                    elif btype == "tool_result":
                        text, has_nontext = flatten_tool_result(block.get("content"))
                        tool = tool_names.get(block.get("tool_use_id"), "?")
                        traj["events"].append(
                            (
                                "tool_result",
                                tool,
                                {
                                    "text": text,
                                    "bytes": len(text.encode("utf-8")) if text else 0,
                                    "nontext": has_nontext,
                                    "error": bool(block.get("is_error")),
                                    "call_id": block.get("tool_use_id"),
                                },
                                mid,
                                req_id,
                            )
                        )
    return events, meta, tool_names, files_read


def analyze(traj, cjk: bool, threshold: int, full_sends: int, ratio: float):
    """单条轨迹 -> 该阈值下的收益账。"""
    est = est_tokens_cjk if cjk else est_tokens_solpi
    traj_events = traj["events"]
    assistant_mids = traj["assistant_mids"]
    n = len(traj_events)

    def requests_after(mid: int) -> int:
        """mid 之后有多少条 assistant 消息 = 这条结果之后又被重放了几次。"""
        lo, hi = 0, len(assistant_mids)
        while lo < hi:
            probe = (lo + hi) // 2
            if assistant_mids[probe] <= mid:
                lo = probe + 1
            else:
                hi = probe
        return len(assistant_mids) - lo

    after = [requests_after(ev[3]) for ev in traj_events]
    toks = [event_tokens(e, est) for e in traj_events]
    cum = [0] * (n + 1)
    for i in range(n):
        cum[i + 1] = cum[i] + toks[i]
    mids = [ev[3] for ev in traj_events]  # 轨迹内单调不减

    total_replay = sum(toks[i] * max(1, after[i]) for i, e in enumerate(traj_events))
    big_replay = 0
    packed = []
    for i, ev in enumerate(traj_events):
        if ev[0] != "tool_result":
            continue
        tool, payload = ev[1], ev[2]
        if payload["nontext"] or payload["error"] or payload["bytes"] <= threshold:
            continue
        tokens = est(payload["text"])
        sends = after[i]  # 参与过的请求数
        big_replay += tokens * max(1, sends)
        packable = max(0, sends - full_sends)
        if packable == 0:
            continue
        ph = placeholder_tokens(payload["text"], tool, cjk)
        saved = packable * max(0, tokens - ph)
        # 断前缀只发生在首次打包那一次请求：代价 = 当时从该观测到请求末尾的那段
        # 由读价改按写价，多付 (ratio - 1) 倍。
        idx = bisect_right(assistant_mids, ev[3])
        a_pack = assistant_mids[idx + full_sends]
        k = bisect_left(mids, a_pack, i)
        rewrite_span = cum[k] - cum[i]
        penalty = rewrite_span * max(0.0, ratio - 1.0)
        packed.append(
            {
                "tool": tool,
                "bytes": payload["bytes"],
                "tokens": tokens,
                "sends": sends,
                "packable_requests": packable,
                "placeholder_tokens": ph,
                "saved_tokens": saved,
                "rewrite_span_tokens": rewrite_span,
                "cache_penalty_read_equiv": penalty,
                "net_read_equiv": saved - penalty,
            }
        )
    sizes = [e[2]["bytes"] for e in traj_events if e[0] == "tool_result"]
    return {
        "events": n,
        "assistant_turns": len(assistant_mids),
        "total_tokens": cum[n],
        "total_replay_tokens": total_replay,
        "big_result_replay_tokens": big_replay,
        "packed": packed,
        "sizes": sizes,
        "n_error": sum(1 for e in traj_events if e[0] == "tool_result" and e[2]["error"]),
        "n_nontext": sum(1 for e in traj_events if e[0] == "tool_result" and e[2]["nontext"]),
    }


def event_tokens(ev, est) -> int:
    if ev[0] == "tool_result":
        return est(ev[2]["text"]) if ev[2]["text"] else 0
    if ev[0] == "tool_use":
        return 8  # 工具调用骨架的粗估
    return est("x" * ev[2])


def pct(part, whole) -> float:
    return 100.0 * part / whole if whole else 0.0


def _fingerprint(path):
    """文件身份＝(size, mtime_ns)。两遍读之间变了，就说明它被写过。"""
    try:
        stat = os.stat(path)
    except OSError:
        return None
    return (stat.st_size, stat.st_mtime_ns)


def _fingerprints(paths):
    """一批文件各自的「读前/读后」指纹。"""
    return {p: _fingerprint(p) for p in paths}


def _raw_counts(paths):
    """第一遍读：只按原始 JSONL 结构数，不经过解析器。逐文件记账，漂移才归得到具体文件。"""
    per_path: dict[str, dict] = {}
    for path in paths:
        rows = rows_asst = tr = tu = compact = 0
        ids: set[str] = set()
        try:
            handle = open(path, encoding="utf-8", errors="replace")
        except OSError:
            handle = None
        if handle is not None:
            with handle:
                for line in handle:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        row = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    rows += 1
                    if row.get("isCompactSummary") or row.get("compactMetadata"):
                        compact += 1
                    message = row.get("message")
                    if isinstance(message, dict) and row.get("type") == "assistant":
                        rows_asst += 1
                        ids.add(message.get("id") or f"norowid:{path}:{rows}")
                    content = message.get("content") if isinstance(message, dict) else None
                    if isinstance(content, list):
                        for block in content:
                            if not isinstance(block, dict):
                                continue
                            if block.get("type") == "tool_result":
                                tr += 1
                            elif block.get("type") == "tool_use":
                                tu += 1
        per_path[path] = {"rows": rows, "rows_asst": rows_asst, "tr": tr, "tu": tu,
                          "compact": compact, "ids": ids}
    return per_path


def selfcheck(paths, fingerprints=None):
    """解析器自检：同一份快照上，解析计数必须与原始计数完全一致。

    本工具量的是自己所在会话的轨迹，边跑边被追加：原始计数读一遍、解析器再读一遍，
    中间被写过的文件必然对不上。实测（444 文件）冻结子集 412 个差值 +0，
    活跃子集 35 个差 +3/+1/+1 —— 漂移来自读两遍，不是解析器缺陷。
    把漂移算成缺陷，会得到一道「只要有会话在跑就永远不绿」的闸。

    所以只在两遍之间没被改过的文件上判读。三态：
      PARSER_OK rc=0 可比子集一致（有漂移也照判，漂移单列）
      PARSER_BUG rc=2 可比子集不一致 —— 封锁全部 token/credits/成本/轮次数字
      NOT_JUDGABLE rc=3 无一文件可比（全在漂移）—— 换目录或先冻结快照
    fingerprints 只为测试注入过期的「读前」指纹，模拟两遍之间被写。
    """
    before = fingerprints if fingerprints is not None else _fingerprints(paths)
    raw = _raw_counts(paths)
    mid = _fingerprints(paths)
    drifted = [p for p in paths if before.get(p) != mid.get(p)]
    # 「原始那一遍」没被改过的文件才有资格进比较。
    cand = [p for p in paths if mid.get(p) is not None and before.get(p) == mid.get(p)]

    # 解析那一遍同样要几十秒，期间被写过的文件同样不可比 —— 所以指纹要打在两遍读的两端，
    # 收不敛（一直有文件在动）就判「量不了」，不能把「量不动」读成「解析器坏了」。
    trajs: dict = {}
    converged = False
    for _ in range(3):
        if not cand:
            break
        trajs, _, _, _ = load_trajectories(cand)
        after = _fingerprints(cand)
        survivors = [p for p in cand if after.get(p) == mid.get(p)]
        if len(survivors) == len(cand):
            converged = True
            break
        drifted += [p for p in cand if p not in set(survivors)]
        cand = survivors
    hot = bool(cand) and not converged
    stable = cand if converged else []
    drifted = sorted(set(drifted))

    parsed_tr = sum(1 for t in trajs.values() for e in t["events"] if e[0] == "tool_result")
    parsed_tu = sum(1 for t in trajs.values() for e in t["events"] if e[0] == "tool_use")
    parsed_resp = sum(len(t["assistant_mids"]) for t in trajs.values())
    raw_tr = sum(raw[p]["tr"] for p in stable)
    raw_tu = sum(raw[p]["tu"] for p in stable)
    raw_rows = sum(raw[p]["rows"] for p in stable)
    raw_rows_asst = sum(raw[p]["rows_asst"] for p in stable)
    raw_compact = sum(raw[p]["compact"] for p in stable)
    raw_ids: set[str] = set()
    for p in stable:
        raw_ids |= raw[p]["ids"]

    # tool_result / tool_use 两边口径一致，只能卡等号。
    # 响应这一项卡不了等号：原始侧是「跨文件全局唯一 id」，解析侧是「每个轨迹段内去重后相加」，
    # 同一个 id 被压缩边界或 sidechain 拆进两段时，解析侧会多算一次（实测 3,900 个 id 跨段）。
    # 这是两把尺的口径差，不是缺陷 —— 能卡的是区间：全局唯一 ≤ 段内相加 ≤ assistant 行数。
    # 越过上界才是真缺陷（去重失效或同一文件被读了两遍）。
    tr_eq, tu_eq = parsed_tr == raw_tr, parsed_tu == raw_tu
    resp_ok = len(raw_ids) <= parsed_resp <= raw_rows_asst
    same = tr_eq and tu_eq and resp_ok

    if not stable:
        status, rc = "NOT_JUDGABLE", 3
    elif same:
        status, rc = "PARSER_OK", 0
    else:
        status, rc = "PARSER_BUG", 2

    print(f"\n{'='*74}\n解析器自检（先过这关，再看结论）\n{'='*74}")
    print(f"文件 {len(paths)}：可比 {len(stable)}   漂移 {len(drifted)}（两遍读之间被写过，不计入判据）")
    if hot:
        print(f"未收敛：{len(cand)} 个文件三轮里都在被写 —— 本轮无法判读，先冻结快照")
    print(f"可比子集：原始行 {raw_rows:,}   压缩边界 {raw_compact}")
    for label, r_cnt, p_cnt, eq in (("tool_result", raw_tr, parsed_tr, tr_eq),
                                    ("tool_use", raw_tu, parsed_tu, tu_eq)):
        print(f"{label:<12} 原始 {r_cnt:>8,}  解析 {p_cnt:>8,}  差 {p_cnt - r_cnt:>+d}   "
              f"{'OK' if eq else '不一致'}")
    print(f"{'响应(去重)':<11} 全局唯一 {len(raw_ids):>7,} ≤ 解析 {parsed_resp:>7,} ≤ assistant 行 "
          f"{raw_rows_asst:>7,}   {'OK' if resp_ok else '不一致'}")
    if resp_ok and parsed_resp != len(raw_ids):
        print(f"   （解析比全局唯一多 {parsed_resp - len(raw_ids):+,} —— 同一 id 跨轨迹段被分段去重，口径差非缺陷）")
    print(f"轨迹段 {len(trajs)}（段均 {len(raw_ids) / max(1, len(trajs)):.1f} 次响应）")
    if drifted:
        print("漂移文件（前 5）：" + ", ".join(os.path.basename(p) for p in drifted[:5]))
    conclusions = {
        "PARSER_OK": "可比子集上解析器与原始格式一致"
                     + (f"；{len(drifted)} 个文件在漂移，属正常，不是缺陷" if drifted else ""),
        "PARSER_BUG": "不一致 —— 先修 load_trajectories，别用后面的数字",
        "NOT_JUDGABLE": ("语料一直在被写，三轮都没收敛 —— 先冻结一份快照再跑（cp -r 到临时目录），"
                         "或把 --paths 指到没有会话在写的目录" if hot
                         else "无一文件可比（全在漂移）—— 换一个没有会话在写的目录，或先冻结快照再跑"),
    }
    print(f"判定：{status}  rc={rc}")
    print("结论：" + conclusions[status])
    if status == "PARSER_BUG":
        print("复现路径：python3 ../tests/test_probes.py（内含 PARSER_BUG 注入例与正例对照，"
              "先确认是判据在响、不是判据坏了）\n"
              "          tool_* 差为负 → 原始数到了解析器按 kind 跳过的行（type 非 user/assistant）；"
              "差为正 → 解析器多算；响应越过 assistant 行上界 → 去重失效或同一文件被传了两遍")
    return {
        "status": status,
        "rc": rc,
        "ok": status == "PARSER_OK",
        "comparable": len(stable),
        "drifted": drifted,
        "diff": {"tool_result": parsed_tr - raw_tr, "tool_use": parsed_tu - raw_tu,
                 "resp_over_upper_bound": parsed_resp - raw_rows_asst,
                 "resp_over_global_unique": parsed_resp - len(raw_ids)},
    }


def usage_check(trajs):
    """真实用量核对：轨迹记录了 usage 就用它校准，别拿估算价替代账单。"""
    n_rec = n_in = n_cr = n_cw = n_cd = 0
    s_in = s_cr = s_cw = s_out = s_cd = 0.0
    for t in trajs.values():
        for u in t["usage"]:
            n_rec += 1
            it = u.get("input_tokens") or 0
            cr = u.get("cache_read_input_tokens") or 0
            cw = u.get("cache_creation_input_tokens") or 0
            ot = u.get("output_tokens") or 0
            cd = u.get("credits") or 0
            s_in += it; s_cr += cr; s_cw += cw; s_out += ot; s_cd += cd
            n_in += bool(it); n_cr += bool(cr); n_cw += bool(cw); n_cd += bool(cd)
    print(f"\n{'='*74}\n真实用量核对（轨迹里的 usage）\n{'='*74}")
    print(f"usage 记录 {n_rec:,} 条；含值：input {n_in:,} / cache_read {n_cr:,} / cache_write {n_cw:,} / credits {n_cd:,}")
    print(f"合计 input {s_in:,.0f}  cache_read {s_cr:,.0f}  cache_write {s_cw:,.0f}  output {s_out:,.0f}")
    denom = s_in + s_cr + s_cw
    if denom:
        print(f"输入侧构成：cache_read {100*s_cr/denom:.1f}%  未命中 {100*s_in/denom:.1f}%  cache_write {100*s_cw/denom:.1f}%")
    if s_cd:
        print(f"记录在案总成本 {s_cd:,.2f} credits —— 这是账单口径的真值，别用估算价替代")
    if n_rec and s_cw == 0:
        print("警告：cache_creation 全为 0 —— 缓存写入经济性拿不到真值，--ratio 只能是假设值，")
        print("      必须写进报告的「未测量」清单。")
    if not n_rec:
        print("轨迹没有 usage 记录：成本结论全部只能建立在估算价上，必须标注为估算。")
    return n_rec


def report(results, args):
    agg = defaultdict(float)
    per_tool = defaultdict(lambda: defaultdict(float))
    sends_hist = defaultdict(int)
    sizes: list[int] = []
    n_err = n_nontext = 0
    all_big = []
    for key, res in results.items():
        agg["trajectories"] += 1
        agg["events"] += res["events"]
        agg["assistant_turns"] += res["assistant_turns"]
        agg["total_tokens"] += res["total_tokens"]
        agg["total_replay"] += res["total_replay_tokens"]
        agg["big_replay"] += res["big_result_replay_tokens"]
        sizes.extend(res["sizes"])
        n_err += res["n_error"]
        n_nontext += res["n_nontext"]
        for p in res["packed"]:
            all_big.append(p)
            per_tool[p["tool"]]["saved"] += p["saved_tokens"]
            per_tool[p["tool"]]["count"] += 1
            per_tool[p["tool"]]["bytes"] += p["bytes"]
            sends_hist[min(p["sends"], 20)] += 1
    saved = sum(p["saved_tokens"] for p in all_big)
    penalty = sum(p["cache_penalty_read_equiv"] for p in all_big)
    net = saved - penalty
    # 回看惩罚：假设被打包的内容里有 r 比例最终被 obs_recall 读回
    recall_cost = sum(p["tokens"] for p in all_big)

    print(f"\n{'='*74}")
    print(f"ObservationPack 探针  |  阈值 {args.threshold//1024} KiB  FULL_SENDS {args.full_sends}  "
          f"cache 写/读价比 {args.ratio}  token 口径 {'CJK 感知' if not args.solpi_tokens else 'SoL-Pi 原式'}")
    print(f"{'='*74}")
    print(f"轨迹数                {agg['trajectories']:>12,.0f}")
    print(f"事件数                {agg['events']:>12,.0f}")
    print(f"assistant 轮次        {agg['assistant_turns']:>12,.0f}")
    print(f"轨迹内 token 总量     {agg['total_tokens']:>12,.0f}")
    print(f"重放 token 总量       {agg['total_replay']:>12,.0f}   (每条 × 它参与过的请求数)")
    print(f"大输出重放 token      {agg['big_replay']:>12,.0f}   占重放 {pct(agg['big_replay'], agg['total_replay']):.1f}%")
    print(f"可打包的观测数        {len(all_big):>12,}")
    print()
    if sizes:
        sizes.sort()
        total_bytes = sum(sizes)
        print("--- 工具结果尺寸分布（这是 GO/NO-GO 的第一手依据）---")
        edges = [(0, 1024), (1024, 5 * 1024), (5 * 1024, 10 * 1024), (10 * 1024, 20 * 1024),
                 (20 * 1024, 50 * 1024), (50 * 1024, 200 * 1024), (200 * 1024, 1 << 60)]
        for lo, hi in edges:
            hit = [s for s in sizes if lo < s <= hi] if lo else [s for s in sizes if s <= hi]
            label = f"{lo//1024}–{hi//1024} KiB" if hi < (1 << 60) else f">{lo//1024} KiB"
            bar = "#" * min(40, int(40 * len(hit) / max(1, len(sizes))))
            print(f"  {label:<12} {len(hit):>6,} ({pct(len(hit), len(sizes)):>4.1f}%)  "
                  f"字节占比 {pct(sum(hit), total_bytes):>4.1f}%  {bar}")
        print(f"  合计 {len(sizes):,} 条，中位数 {sizes[len(sizes)//2]:,} B，"
              f"p99 {sizes[int(len(sizes)*0.99)]:,} B，最大 {sizes[-1]:,} B")
        print(f"  被准入规则排除：error {n_err} 条、含非文本块 {n_nontext} 条")
        print()
    print(f"原始省 token（不看 cache）  {saved:>14,.0f}")
    print(f"断前缀的重写代价（读等价）  {penalty:>14,.0f}")
    print(f"净省（读等价 token）        {net:>14,.0f}   = 省 - 代价")
    if args.price_read:
        print(f"折算美元                    ${net * args.price_read / 1e6:>13,.2f}   "
              f"(cache-read ${args.price_read}/Mtok，价目需你自己核对)")
    print("\n  口径警告：轨迹里没有系统提示、工具 schema 和每轮注入的 reminder，")
    print("  而它们每请求都重放。所以「占重放 x%」是**上界**，真实占比只会更低。")
    print()
    print("--- 判据 ---")
    share = pct(agg["big_replay"], agg["total_replay"])
    print(f"[A] 大输出占重放比例 {share:.1f}%  ≥ {args.min_share}% ?  "
          f"{'通过' if share >= CRITERIA["min_big_share_pct"] else '不通过'}")
    print(f"[B] 净省占重放 {pct(net, agg['total_replay']):.1f}%  > 0 ?  "
          f"{'通过' if net > 0 else '不通过（cache 重写吃掉全部收益）'}")
    avg_sends = (sum(p["sends"] for p in all_big) / len(all_big)) if all_big else 0
    print(f"[C] 可打包观测的平均后续请求数 {avg_sends:.1f}  > {args.min_sends} ?  "
          f"{'通过' if avg_sends > CRITERIA["min_avg_sends"] else '不通过（轨迹太短，省不出量）'}")
    if all_big:
        print(f"[D] 单条省 token 中位数 {sorted(p['saved_tokens'] for p in all_big)[len(all_big)//2]:,.0f}")
        print(f"[E] 可打包观测数 {len(all_big)} 条 / {len(sizes):,} 条工具结果 = "
              f"{pct(len(all_big), len(sizes)):.1f}%")
    print()
    print("--- 回看敏感性（每 1% 内容被 obs_recall 读回，净省损失）---")
    for r in (0, 5, 10, 20, 40):
        loss = recall_cost * r / 100.0
        print(f"  回看 {r:>2}%  ->  净省 {net - loss:>14,.0f}   ({'仍为正' if net - loss > 0 else '转负'})")
    print("  注：回看率无法从现有轨迹测得（没有 obs_recall 这个工具）。上面是敏感性，不是预测。")
    print()
    if per_tool:
        print("--- 按工具（省 token 前 10）---")
        for tool, d in sorted(per_tool.items(), key=lambda kv: -kv[1]["saved"])[:10]:
            print(f"  {tool:<16} 次数 {d['count']:>6,.0f}  平均 {d['bytes']/d['count']/1024:>7,.1f} KiB  "
                  f"省 {d['saved']:>14,.0f}")
    if args.verbose and all_big:
        print("\n--- 后续请求数分布（可打包观测）---")
        for s in sorted(sends_hist):
            print(f"  sends={s:>2}+  {sends_hist[s]:>6,}")


def sweep(args, trajs):
    print(f"\n{'='*74}\n敏感性扫描：阈值 × FULL_SENDS（净省，读等价 token）\n{'='*74}")
    print(f"{'阈值':>8} | " + " | ".join(f"FS={fs}" for fs in (1, 2, 3, 5)))
    for kb in (5, 10, 20, 50):
        cells = []
        for fs in (1, 2, 3, 5):
            args.threshold = kb * 1024
            args.full_sends = fs
            results = {k: analyze(v, not args.solpi_tokens, args.threshold, fs, args.ratio) for k, v in trajs.items()}
            saved = sum(p["saved_tokens"] for r in results.values() for p in r["packed"])
            pen = sum(p["cache_penalty_read_equiv"] for r in results.values() for p in r["packed"])
            cells.append(f"{saved-pen:>14,.0f}")
        print(f"{kb:>5} KiB | " + " | ".join(cells))
    print("\n（FS = FULL_SENDS，前几次请求保留全文；净省为负 = cache 重写吃掉全部收益）")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--paths", nargs="*", default=None, help="JSONL 文件或 glob，默认 Qoder 会话目录")
    ap.add_argument("--threshold", type=int, default=THRESHOLD_BYTES)
    ap.add_argument("--full-sends", type=int, default=FULL_SENDS)
    ap.add_argument("--ratio", type=float, default=DEFAULT_CACHE_WRITE_READ_RATIO)
    ap.add_argument("--price-read", type=float, default=0.0, help="cache-read 单价 $/Mtok，给了才折算美元")
    ap.add_argument("--min-share", type=float, default=15.0, help="判据 A 的大输出占比门槛")
    ap.add_argument("--min-sends", type=float, default=6.0, help="判据 C 的平均后续请求数门槛")
    ap.add_argument("--solpi-tokens", action="store_true", help="用 SoL-Pi 原式（CJK 会低估）")
    ap.add_argument("--selfcheck", action="store_true", help="解析器自检：解析计数 vs 原始计数")
    ap.add_argument("--usage-check", action="store_true", help="真实用量核对：usage/credits 真值")
    ap.add_argument("--sweep", action="store_true")
    ap.add_argument("--json", dest="json_out")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    patterns = args.paths or [os.path.expanduser("~/.qoder-cn/projects/**/*.jsonl")]
    files: list[str] = []
    for pat in patterns:
        files.extend(sorted(glob.glob(pat, recursive=True)) if any(c in pat for c in "*?[") else [pat])
    if not files:
        print("没有找到输入文件", file=sys.stderr)
        sys.exit(1)

    events, meta, _, files_read = load_trajectories(files)
    TRAJS = {k: v for k, v in events.items() if v}
    print(f"读入 {files_read} 个文件 -> {len(TRAJS)} 条轨迹段"
          "（按 sessionId / sidechain / 自动压缩边界切分）")

    if args.selfcheck:
        gate = selfcheck(files)
        if not gate["ok"]:
            print(f"\n已封锁（{gate['status']}）：本次不产出任何 token / credits / 成本 / 轮次数字，"
                  f"也不写 JSON。先按上面的复现路径处理。", file=sys.stderr)
            sys.exit(gate["rc"])
    elif args.json_out:
        print("[warn] 未跑 --selfcheck 就写 JSON —— 这些数字没经过解析器把关", file=sys.stderr)
    if args.usage_check:
        usage_check(TRAJS)

    results = {k: analyze(v, not args.solpi_tokens, args.threshold, args.full_sends, args.ratio) for k, v in TRAJS.items()}
    report(results, args)
    if args.sweep:
        sweep(args, TRAJS)

    if args.json_out:
        payload = {
            "config": vars(args),
            "files": files_read,
            "trajectories": len(results),
            "per_trajectory": {
                "/".join(map(str, k)): {kk: vv for kk, vv in v.items() if kk != "packed"} | {"packed_count": len(v["packed"])}
                for k, v in results.items()
            },
            "packed_top": sorted(
                (p for r in results.values() for p in r["packed"]), key=lambda p: -p["saved_tokens"]
            )[:50],
        }
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=1)
        print(f"\n已写出 {args.json_out}")
