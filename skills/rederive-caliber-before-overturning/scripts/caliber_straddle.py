#!/usr/bin/env python3
"""复算冲突时：两把尺并排算,判决必须点名它用的是哪一把。

抛away 脚本算出的数与注册数冲突时,别急着推翻注册数——先确认自己没算错。
就算算对了,只要两把尺落阈值两侧,"可归因/不可归因"就是口径的产物。
本脚本把这件事变成一个能红的闸。

两把尺(caliber):
  whole_vector  每次重复测量压成一个定长签名字符串,签名全等才算一对
  per_dimension 逐维各算一次一致率,再跨维汇总

用法:
  python3 caliber_straddle.py --selftest
  python3 caliber_straddle.py --floor 0.5 --json
  (读 stdin: {"papers": {"id": [[dim,dim,...], [dim,dim,...]], ...}, "floor": 0.5})
"""
from __future__ import annotations

import json
import sys

DEFAULT_FLOOR = 0.5
DEFAULT_CALIPER = "whole_vector"

CALIPERS = {
    "whole_vector": "整串精确匹配(每次测量的全部维度须逐位全同)",
    "per_dimension": "逐维(每一维各算一次一致率,再跨维汇总)",
}


def _pairs(counts: list[int]) -> tuple[int, int]:
    """同组内两两配对数 / 总配对数。groups 是各等价类的大小。"""
    agree = sum(c * (c - 1) // 2 for c in counts)
    total = sum(counts) * (sum(counts) - 1) // 2
    return agree, total


def whole_vector(paper: list[list[int]]) -> dict:
    counts: dict[tuple, int] = {}
    for run in paper:
        sig = tuple(run)
        counts[sig] = counts.get(sig, 0) + 1
    n = len(paper)
    if n < 2:
        return {"caliper": "whole_vector", "available": False, "n_runs": n,
                "reason": "single run; a ruler that cannot measure this quantity"}
    agree, total = _pairs(list(counts.values()))
    return {
        "caliper": "whole_vector",
        "available": True,
        "n_runs": n,
        "n_dimensions": len(paper[0]),
        "n_distinct_signatures": len(counts),
        "pairwise_agreement": round(agree / total, 3) if total else None,
    }


def per_dimension(paper: list[list[int]]) -> dict:
    n = len(paper)
    if n < 2:
        return {"caliper": "per_dimension", "available": False, "n_runs": n,
                "reason": "single run; a ruler that cannot measure this quantity"}
    agree = total = 0
    for d in range(len(paper[0])):
        counts: dict[int, int] = {}
        for run in paper:
            v = run[d]
            counts[v] = counts.get(v, 0) + 1
        a, t = _pairs(list(counts.values()))
        agree += a
        total += t
    return {
        "caliper": "per_dimension",
        "available": True,
        "n_runs": n,
        "n_dimensions": len(paper[0]),
        "pairwise_agreement": round(agree / total, 3) if total else None,
    }


def _median(xs: list[float]) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    m = len(s) // 2
    return s[m] if len(s) % 2 else round((s[m - 1] + s[m]) / 2, 3)


def measure(papers: dict[str, list[list[int]]], floor: float = DEFAULT_FLOOR,
            default_caliper: str = DEFAULT_CALIPER) -> dict:
    """两把尺都算,并排落进同一个判决块。"""
    if default_caliper not in CALIPERS:
        raise ValueError(f"unknown caliper {default_caliper!r}; "
                         f"known: {sorted(CALIPERS)}")

    per_paper = []
    medians: dict[str, float] = {}
    for pid in sorted(papers):
        rows = {c: fn(papers[pid]) for c, fn in
                (("whole_vector", whole_vector), ("per_dimension", per_dimension))}
        per_paper.append({"paper": pid, "n_runs": len(papers[pid]),
                          "whole_vector": rows["whole_vector"],
                          "per_dimension": rows["per_dimension"]})
        for c, row in rows.items():
            if row["available"]:
                medians.setdefault(c, []).append(row["pairwise_agreement"])

    med = {c: _median(v) for c, v in medians.items()}

    measurable = len(med) == 2
    below = {c: (med[c] is not None and med[c] < floor) for c in med}
    straddle = measurable and len(set(below.values())) == 2

    used = default_caliper
    val = med.get(used)
    if val is None:
        attribution = "unmeasured_reference_jitter"
        why = ("参照物自身的一致率没量到 ⇒ 归因边界未测;"
               "这不是「可归因」,是「没判」。")
    elif below[used]:
        attribution = "not_attributable_reference_jitter"
        why = (f"按 {used} 口径,参照物自身一致率中位数 {val} 低于地板 {floor} "
               "⇒ 参照物本身在抖,分歧不能归到被测这一侧。")
    else:
        attribution = "attributable"
        why = (f"按 {used} 口径,参照物自身一致率中位数 {val} ≥ 地板 {floor} "
               "⇒ 参照物是稳的,分歧可归因。")

    out = {
        "floor": floor,
        "n_papers": len(papers),
        "calipers": CALIPERS,
        "self_agreement_median": med,
        "caliber_straddles_floor": straddle,
        "verdict": attribution,
        "verdict_basis": (f"{used} (median={val}); "
                          f"the other caliper median="
                          f"{next((v for c, v in med.items() if c != used), None)}"
                          + ("; the two calipers land on OPPOSITE sides of the "
                             "floor, so the verdict is a property of the caliber, "
                             "not of the world" if straddle else "")),
        "why": why,
        "per_paper": per_paper,
    }
    if straddle:
        out["required_extra_fields"] = [
            "report BOTH medians beside each other",
            "name the caliper the verdict used (verdict_basis)",
            "record that the flip is caliber-induced, not a change in the world",
        ]
    return out


def verify_single_caliper_report(report: dict) -> list[str]:
    """只报一把尺的产物不许过关。这道闸必须能红。"""
    bad = []
    med = report.get("self_agreement_median", {})
    if len(med) < 2:
        bad.append("only_one_caliper_reported:产物里只有一把尺,另一把被藏起来了")
    if report.get("caliber_straddles_floor") and not report.get("verdict_basis"):
        bad.append("missing_verdict_basis:两把尺跨阈值但判决没点名用的是哪一把")
    if report.get("caliber_straddles_floor") and "OPPOSITE" not in \
            str(report.get("verdict_basis", "")):
        bad.append("straddle_not_disclosed:跨阈值这件事本身必须写进产物")
    return bad


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()

    floor = DEFAULT_FLOOR
    caliper = DEFAULT_CALIPER
    as_json = "--json" in argv
    for i, a in enumerate(argv):
        if a == "--floor" and i + 1 < len(argv):
            floor = float(argv[i + 1])
        if a == "--caliper" and i + 1 < len(argv):
            caliper = argv[i + 1]

    raw = sys.stdin.read().strip()
    if not raw:
        print("no input: pipe {\"papers\": {...}, \"floor\": 0.5} on stdin, "
              "or pass --selftest", file=sys.stderr)
        return 2
    try:
        payload = json.loads(raw)
        papers = payload["papers"]
        floor = float(payload.get("floor", floor))
    except (ValueError, KeyError) as exc:
        print(f"bad input: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2

    try:
        report = measure(papers, floor, caliper)
    except ValueError as exc:
        print(f"rejected: {exc}", file=sys.stderr)
        return 3

    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        w = report["self_agreement_median"].get("whole_vector")
        p = report["self_agreement_median"].get("per_dimension")
        print(f"papers={report['n_papers']} floor={floor}")
        print(f"  whole_vector  median = {w}")
        print(f"  per_dimension median = {p}")
        print(f"  straddle = {report['caliber_straddles_floor']}")
        print(f"  verdict   = {report['verdict']}")
        print(f"  basis     = {report['verdict_basis']}")
        if report["caliber_straddles_floor"]:
            for line in report["required_extra_fields"]:
                print(f"  REQUIRED: {line}")

    problems = verify_single_caliper_report(report)
    if problems:
        for p_ in problems:
            print(f"GATE RED: {p_}", file=sys.stderr)
        return 1
    return 0


# ---------------------------------------------------------------- selftest
# 夹具不读盘。坏例必须先红,否则这把尺没有判别力。
def _realistic() -> dict[str, list[list[int]]]:
    """三篇多跑次论文,复现 2026-09-27 那次真实的跨阈值翻面。

    整串口径 0.0(14 遍出了 4 种判法),逐维口径远高于地板 0.5。
    """
    z = [0, 0, 0, 0, 0, 0, 0]
    a = [1] + z[1:]              # 与 z 差 1 维
    b = z[:]
    b[1] = -1
    c = z[:]
    c[2] = 1
    paper14 = [z] * 6 + [a] * 5 + [b] * 2 + [c] * 1   # 4 种签名 ⇒ 整串 26/91
    return {
        "A_2runs": [z, a],          # 整串 0.0  逐维 6/7
        "B_14runs": paper14,        # 整串 0.286
        "C_2runs": [z, b],          # 整串 0.0  逐维 6/7
    }


def selftest() -> int:
    fails: list[str] = []

    def check(tag: str, cond: bool, detail: str = "") -> None:
        print(f"{'PASS' if cond else 'FAIL'} {tag}{(' :: ' + detail) if detail else ''}")
        if not cond:
            fails.append(tag)

    print("== A 两把尺的天花板:全部测量逐位全同 => 两把都必须是 1.0 ==")
    same = {"P": [[0] * 7] * 5}
    r = measure(same)
    check("A_whole_ceiling", r["self_agreement_median"]["whole_vector"] == 1.0,
          str(r["self_agreement_median"]))
    check("A_per_dim_ceiling", r["self_agreement_median"]["per_dimension"] == 1.0,
          str(r["self_agreement_median"]))

    print("\n== B 判别力:只差 1 维,整串判 0 但逐维判高 ==")
    one = measure({"P": [[0] * 7, [1] + [0] * 6]})
    w = one["self_agreement_median"]["whole_vector"]
    p = one["self_agreement_median"]["per_dimension"]
    check("B_whole_is_zero", w == 0.0, f"whole={w}")
    check("B_per_dim_is_partial", p == round(6 / 7, 3), f"per_dim={p}")
    check("B_two_calipers_differ", w != p, "两把尺必须能给出不同答案")

    print("\n== C 真实形状:整串 0.0 / 逐维 0.857,地板 0.5 两边都落 ==")
    real = measure(_realistic(), floor=0.5)
    rm = real["self_agreement_median"]
    check("C_whole_median_is_zero", rm["whole_vector"] == 0.0, str(rm))
    check("C_per_dim_above_floor", rm["per_dimension"] > 0.5, str(rm))
    check("C_straddle_detected", real["caliber_straddles_floor"] is True)
    check("C_verdict_uses_whole_vector",
          real["verdict"] == "not_attributable_reference_jitter", real["verdict"])
    check("C_verdict_basis_names_caliper",
          real["verdict_basis"].startswith("whole_vector"), real["verdict_basis"])
    check("C_straddle_disclosed", "OPPOSITE" in real["verdict_basis"])
    check("C_says_flip_is_caliber_not_world",
          any("caliber" in x for x in real["required_extra_fields"]),
          str(real["required_extra_fields"]))

    print("\n== D 这道闸必须能红:只报一把尺的产物 ==")
    check("D_full_report_passes", verify_single_caliper_report(real) == [],
          str(verify_single_caliper_report(real)))
    injected = dict(real)
    injected["self_agreement_median"] = {"whole_vector": 0.0}
    bad1 = verify_single_caliper_report(injected)
    check("D_red_when_only_one_caliper", bool(bad1), str(bad1))
    injected2 = {k: v for k, v in real.items() if k != "verdict_basis"}
    bad2 = verify_single_caliper_report(injected2)
    check("D_red_when_basis_missing", bool(bad2), str(bad2))

    print("\n== E 地板边界:恰好等于地板算过,差一点点就不算 ==")
    # 不写死中位数(那是夹具算出来的,不是常量)——直接拿脚本自己算的值当地板,
    # 这样这条断言测的是边界语义,不是我的算术。
    baseline = measure(_realistic(), floor=0.5)
    wmed = baseline["self_agreement_median"]["whole_vector"]
    at = measure(_realistic(), floor=wmed)
    check("E_equal_floor_passes",
          at["self_agreement_median"]["whole_vector"] == wmed
          and at["verdict"] == "attributable", f"{wmed} -> {at['verdict']}")
    just_below = measure(_realistic(), floor=round(wmed + 1e-9, 6) + 1e-6)
    check("E_just_above_floor_fails",
          just_below["verdict"] == "not_attributable_reference_jitter",
          just_below["verdict"])
    check("E_floor_is_the_only_thing_that_flipped_it",
          at["self_agreement_median"] == baseline["self_agreement_median"],
          "换地板不许动读数本身")

    print("\n== F 测不了的量不许读成 0 ==")
    single = measure({"P": [[0] * 7]})
    check("F_single_run_is_unmeasured",
          single["verdict"] == "unmeasured_reference_jitter", single["verdict"])
    check("F_single_run_not_zero",
          "whole_vector" not in single["self_agreement_median"],
          f"单次测量必须不报中位数,不是报 0: "
          f"{single['self_agreement_median']}")

    print("\n== G 换尺后读数必须变:逐维当整串报 ==")
    swapped = measure(_realistic(), floor=0.5, default_caliper="per_dimension")
    check("G_switching_caliper_flips_verdict",
          swapped["verdict"] == "attributable", swapped["verdict"])
    check("G_unknown_caliper_rejected", _raises(
        lambda: measure(_realistic(), 0.5, "median_of_medians")),
        "未知口径必须被拒,不许悄悄回退到某一把")

    print(f"\n{'ALL GREEN' if not fails else 'RED: ' + ', '.join(fails)}")
    return 0 if not fails else 1


def _raises(fn) -> bool:
    try:
        fn()
    except ValueError:
        return True
    except Exception:
        return False
    return False


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except SystemExit:
        raise
    except Exception as exc:  # 抑制 traceback,给一句能读的话
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(2)
