#!/usr/bin/env python3
"""固定输入 -> 固定输出的回归测试。真实语料每天在长，不能当基线。

跑法：python3 tests/test_probes.py
覆盖的口径陷阱（每条都真实踩过）：
  1. 一次响应拆成多行（m1 出现两次）—— 轮次必须去重
  2. 压缩边界 —— 必须切段，否则重放被高估
  3. 大输出阈值 —— 12 KB 中选、8 KB 在 10 KB 阈值下落选
  4. 变更→命令配对分档 —— T2 / needs_decision / no_followup 各一例
  10. 自检的漂移三态 —— 漂移不封锁、真缺陷封锁 rc=2、且封锁时一个数字都不许出（配正例对照）
  11. 响应计数卡区间不卡等号 —— 同一 id 跨段不得误判成缺陷
  外部 provider 门 —— FOUND / NOT_FOUND / NO_CONFIG 三态 + 产物不得泄漏密钥
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))

import adjacent_action_probe as af  # noqa: E402
import replay_probe as rp  # noqa: E402

BIG = "\n".join(["abcdefghi"] * 1200)    # 11999 B > 10 KiB
MED = "\n".join(["abcdefghi"] * 800)     # 7999 B  5 KiB < x < 10 KiB


def row(kind, content, *, mid=None, usage=None, compact=False):
    r = {"type": kind, "sessionId": "s1", "timestamp": "2026-09-19T00:00:00Z"}
    msg = {"role": kind, "content": content}
    if mid:
        msg["id"] = mid
    if usage:
        msg["usage"] = usage
    r["message"] = msg
    if compact:
        r["isCompactSummary"] = True
    return json.dumps(r, ensure_ascii=False)


def build_fixture(path):
    rows = [
        row("user", [{"type": "text", "text": "start"}]),
        row("assistant", [{"type": "thinking", "thinking": "t"}], mid="m1",
            usage={"input_tokens": 100, "cache_read_input_tokens": 900, "output_tokens": 10, "credits": 1.5}),
        row("assistant", [{"type": "tool_use", "id": "t1", "name": "Edit",
                           "input": {"file_path": "/x/f.py"}}], mid="m1"),
        row("user", [{"type": "tool_result", "tool_use_id": "t1", "content": "done"}]),
        row("assistant", [{"type": "tool_use", "id": "t2", "name": "Bash",
                           "input": {"command": "python3 /x/f.py"}}], mid="m2"),   # T2：点名被改文件
        row("user", [{"type": "tool_result", "tool_use_id": "t2", "content": BIG}]),
        row("assistant", [{"type": "thinking", "thinking": "t"}], mid="m3"),
        row("assistant", [{"type": "tool_use", "id": "t3", "name": "Edit",
                           "input": {"file_path": "/x/g.py"}}], mid="m4"),
        row("user", [{"type": "tool_result", "tool_use_id": "t3", "content": "done"}]),
        row("assistant", [{"type": "tool_use", "id": "t4", "name": "Read",
                           "input": {"file_path": "/x/g.py"}}], mid="m5"),        # needs_decision
        row("user", [{"type": "tool_result", "tool_use_id": "t4", "content": MED}]),
        row("assistant", [{"type": "thinking", "thinking": "t"}], mid="m6",
            usage={"input_tokens": 0, "cache_read_input_tokens": 0, "output_tokens": 0, "credits": 0.0}),
        row("user", [{"type": "text", "text": "summary"}], compact=True),
        row("assistant", [{"type": "tool_use", "id": "t6", "name": "Edit",
                           "input": {"file_path": "/x/h.py"}}], mid="m7"),        # no_followup
        row("user", [{"type": "tool_result", "tool_use_id": "t6", "content": "done"}]),
    ]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(rows) + "\n")


def check(label, got, want):
    flag = "OK " if got == want else "FAIL"
    print(f"  [{flag}] {label}: got {got!r} want {want!r}")
    return got == want


def main():
    tmp = tempfile.mkdtemp(prefix="atp_fixture_")
    fixture = os.path.join(tmp, "s1.jsonl")
    build_fixture(fixture)
    failures = 0

    print("解析器自检")
    gate = rp.selfcheck([fixture])
    failures += not check("冻结 fixture 上的判定", gate["status"], "PARSER_OK")

    trajs, _, _, _ = rp.load_trajectories([fixture])
    print("\n轨迹切分（陷阱 1 与 2）")
    failures += not check("轨迹段数（压缩边界切一刀）", len(trajs), 2)
    failures += not check("响应数（m1 两行只算一次）",
                          sum(len(t["assistant_mids"]) for t in trajs.values()), 7)
    failures += not check("tool_use 总数",
                          sum(1 for t in trajs.values() for e in t["events"] if e[0] == "tool_use"), 5)
    failures += not check("每段响应数（压缩行落进新段：seg0=6, seg1=1）",
                          sorted(len(t["assistant_mids"]) for t in trajs.values()), [1, 6])
    big_sends = [
        r["packed"][0]["sends"] for r in (rp.analyze(t, True, 10240, 2, 12.5) for t in trajs.values()) if r["packed"]
    ]
    failures += not check("12 KB 观测在段内被追平 4 次（跨段的不算）", big_sends, [4])

    print("\n可打包判定（陷阱 3）")
    for name, thr, want_eligible, want_packed in (("10 KiB 阈值", 10240, 1, 1), ("5 KiB 阈值", 5120, 2, 1)):
        res = [rp.analyze(t, True, thr, 2, 12.5) for t in trajs.values()]
        eligible = sum(1 for r in res for s in r["sizes"] if s > thr)
        packed = sum(len(r["packed"]) for r in res)
        failures += not check(f"{name} 中选观测数", eligible, want_eligible)
        failures += not check(f"{name} 实际打包数", packed, want_packed)

    print("\n真实用量核对（有 usage 就核对，别拿估算价替代）")
    failures += not check("usage 记录数", sum(len(t["usage"]) for t in trajs.values()), 2)
    failures += not check("credits 合计",
                          round(sum(u.get("credits") or 0 for t in trajs.values() for u in t["usage"]), 2), 1.5)

    print("\n自检三态：漂移 ≠ 缺陷（陷阱 10）")
    # 模拟「两遍读之间被写过」：递一份过期的读前指纹 + 之后真的追加一行。
    drift_fixture = os.path.join(tmp, "drift.jsonl")
    shutil.copyfile(fixture, drift_fixture)
    stale = {fixture: rp._fingerprint(fixture), drift_fixture: rp._fingerprint(drift_fixture)}
    with open(drift_fixture, "a", encoding="utf-8") as fh:
        fh.write(row("assistant", [{"type": "tool_use", "id": "tz", "name": "Bash",
                                    "input": {"command": "ls"}}], mid="m9") + "\n")
    mixed = rp.selfcheck([fixture, drift_fixture], fingerprints=stale)
    failures += not check("一个漂移一个可比 → 仍判 PARSER_OK（不许锁死）", mixed["status"], "PARSER_OK")
    failures += not check("漂移文件被单独计出", len(mixed["drifted"]), 1)
    failures += not check("可比文件数", mixed["comparable"], 1)
    alone = rp.selfcheck([drift_fixture], fingerprints={drift_fixture: stale[drift_fixture]})
    failures += not check("唯一文件在漂移 → NOT_JUDGABLE（第三态，不是缺陷）", alone["status"], "NOT_JUDGABLE")
    failures += not check("NOT_JUDGABLE 的 rc", alone["rc"], 3)

    # 同一个 message.id 跨压缩边界出现在两段里：解析侧按段内去重会数两次，原始侧全局唯一只数一次。
    # 这是两把尺的口径差（真实语料上实测 +1），旧的「卡等号」口径会把它误判成解析器缺陷。
    resp_fixture = os.path.join(tmp, "resp_span.jsonl")
    shutil.copyfile(fixture, resp_fixture)
    with open(resp_fixture, "a", encoding="utf-8") as fh:
        fh.write(row("assistant", [{"type": "tool_use", "id": "ts", "name": "Bash",
                                    "input": {"command": "ls"}}], mid="shared") + "\n")
        fh.write(row("user", [{"type": "text", "text": "boundary"}], compact=True) + "\n")
        fh.write(row("assistant", [{"type": "text", "text": "again"}], mid="shared") + "\n")
    span = rp.selfcheck([resp_fixture])
    failures += not check("跨段重复 id 不再误判为缺陷", span["status"], "PARSER_OK")
    failures += not check("残差确实存在（旧等号口径会红）",
                          span["diff"]["resp_over_global_unique"] > 0, True)
    failures += not check("仍在 assistant 行上界内", span["diff"]["resp_over_upper_bound"] <= 0, True)

    # 真缺陷注入：type 非 user/assistant 的行，原始计数会数到它的 tool_use，解析器按 kind 跳过。
    bug_fixture = os.path.join(tmp, "bug.jsonl")
    shutil.copyfile(fixture, bug_fixture)
    with open(bug_fixture, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"type": "system", "sessionId": "s1",
                             "message": {"role": "assistant", "content": [
                                 {"type": "tool_use", "id": "tb", "name": "Bash", "input": {}}]}},
                            ensure_ascii=False) + "\n")
    bug = rp.selfcheck([bug_fixture])
    failures += not check("解析器漏计判 PARSER_BUG（不是漂移）", bug["status"], "PARSER_BUG")
    failures += not check("PARSER_BUG 的 rc", bug["rc"], 2)
    failures += not check("差值方向（原始多算）", bug["diff"]["tool_use"], -1)

    print("\n封锁闸（PARSER_BUG 时一个数字都不许出）")
    probe = os.path.join(os.path.dirname(HERE), "scripts", "replay_probe.py")
    blocked_json = os.path.join(tmp, "blocked.json")
    ok_json = os.path.join(tmp, "ok.json")
    bad = subprocess.run([sys.executable, probe, "--selfcheck", "--json", blocked_json,
                          "--paths", bug_fixture], capture_output=True, text=True)
    good = subprocess.run([sys.executable, probe, "--selfcheck", "--json", ok_json,
                           "--paths", fixture], capture_output=True, text=True)
    # 正例对照：同一套命令在不带缺陷的输入上必须出数字，否则「0 行净省」是空输入造成的假绿。
    failures += not check("正例 rc", good.returncode, 0)
    failures += not check("正例确实产出「净省」", good.stdout.count("净省") > 0, True)
    failures += not check("正例确实写出 JSON", os.path.exists(ok_json), True)
    failures += not check("缺陷输入 rc=2", bad.returncode, 2)
    failures += not check("缺陷输入 stdout 里「净省」行数", bad.stdout.count("净省"), 0)
    failures += not check("缺陷输入不写 JSON", os.path.exists(blocked_json), False)

    print("\nprovider 身份探针（外部模型成本主张的第 1 道门）")
    cfg = os.path.join(tmp, "settings.json")
    with open(cfg, "w", encoding="utf-8") as fh:
        json.dump({"providers": {
            "p-alpha": {"baseUrl": "https://gw.example/v1", "type": "openai-compatible",
                        "model": "alpha-x", "models": [{"model": "alpha-x"}],
                        "apiKey": "sk-ZZZ-not-a-real-key-9e7c"},
            "p-beta": {"baseUrl": "https://other.example/v1", "model": "beta-y"}}}, fh)
    probe2 = os.path.join(os.path.dirname(HERE), "scripts", "provider_probe.py")

    def run_probe(*extra):
        return subprocess.run([sys.executable, probe2, "--config", cfg] + list(extra),
                              capture_output=True, text=True)

    hit = run_probe("--match", "alpha")
    miss = run_probe("--match", "luna")
    gone = subprocess.run([sys.executable, probe2, "--config", os.path.join(tmp, "nope.json"),
                           "--match", "alpha"], capture_output=True, text=True)
    failures += not check("命中本机已有的 model id → rc=0", hit.returncode, 0)
    failures += not check("命中判定", "FOUND —— 命中 ['p-alpha']" in hit.stdout, True)
    failures += not check("本机没有 → rc=2 NOT_FOUND", miss.returncode, 2)
    failures += not check("未命中要写「本机没有承载物」", "承载物" in miss.stdout, True)
    failures += not check("配置读不出 → rc=3（≠ 没有这个模型）", gone.returncode, 3)
    failures += not check("NO_CONFIG 不得说成 NOT_FOUND", "NOT_FOUND" in gone.stdout, False)

    red_json = os.path.join(tmp, "providers.json")
    run_probe("--json", red_json)
    body = open(red_json, encoding="utf-8").read()
    failures += not check("产物里不许出现密钥明文", "sk-ZZZ-not-a-real-key-9e7c" in body, False)
    failures += not check("密钥字段改打 <REDACTED>", "<REDACTED>" in body, True)
    # 端点不是密钥，必须留着 —— 全打码会把探针变成读不出证据的哑器
    failures += not check("baseUrl 仍可读", "https://gw.example/v1" in body, True)

    print("\n相邻动作分档（陷阱 4）")
    parts = [af.analyze_segment(t, rp.est_tokens_cjk) for t in trajs.values()]
    parts = [p for p in parts if p]
    adj = {}
    for p in parts:
        for k, v in p["adjacent"].items():
            adj[k] = adj.get(k, 0) + v
    failures += not check("文件变更次数", sum(p["mutations"] for p in parts), 3)
    failures += not check("T2（命令点名文件）", adj.get("T2", 0), 1)
    failures += not check("needs_decision（下一步是读）", adj.get("needs_decision", 0), 1)
    failures += not check("no_followup（变更后没下一步）", adj.get("no_followup", 0), 1)
    failures += not check("可融合对数", sum(p["fused_pairs"] for p in parts), 1)
    failures += not check("省轮次", sum(p["turns_saved"] for p in parts), 1)

    print(f"\n{'='*60}")
    if failures:
        print(f"FAIL：{failures} 项不符 —— 先修脚本再信任何真实语料上的结论")
    else:
        print("PASS：全部断言通过")
    print(f"（fixture 在 {tmp}，可留作排查）")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
