#!/usr/bin/env python3
"""memory_index_consistency.py — 只读检查 MEMORY.md 索引与 topic 文件的一致性。

管的四类缺陷（都是 2026-09-29 体检时手工量出来、当时没有任何可执行载体的）：
  DANGLING        索引指向不存在的文件
  ORPHAN          有正文文件、索引里没有
  STALE_SIZE      索引行自述「（N KB）」与现值差 >3 倍
  INDEX_ABSENT    目录里有 topic 文件但没有 MEMORY.md
  LONG_INDEX_LINE 索引单行 >300 字符（>500 记 SEVERE）
  LOAD_RISK       单个 topic 文件 >200 KB，被 fetch 会吃进整份上下文
  NAME_STEM       frontmatter name 与文件名主干不一致（低危）

本工具永不写任何记忆文件。退出码：0 干净 / 1 有缺陷 / 2 底物不可判（没扫到目录）。
自检：python3 memory_index_consistency.py --selftest
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

LINK_RE = re.compile(r"\]\(([^)\s]+\.md)\)")
TOPIC_RE = re.compile(r"\.md$")
SIZE_RE = re.compile(r"[（(]\s*([\d][\d,\.]*)\s*(KB|MB|kb|mb)\s*[）)]")
NAME_RE = re.compile(r"^name:\s*(.+?)\s*$", re.M)
LONG_LINE = 300
SEVERE_LINE = 500
BIG_FILE = 200 * 1024
STALE_RATIO = 3.0


def scan_dir(d: Path):
    """返回一个索引目录的读数。d 是含 MEMORY.md 与 *.md 的目录。"""
    files = sorted(p for p in d.glob("*.md") if p.name != "MEMORY.md")
    idx = d / "MEMORY.md"
    row = {
        "dir": str(d),
        "index_present": idx.is_file(),
        "topic_files": len(files),
        "index_bytes": 0,
        "index_lines": 0,
        "links": 0,
        "link_targets": 0,
        "dangling": [],
        "orphans": [],
        "stale_size": [],
        "long_index_lines": 0,
        "severe_index_lines": 0,
        "load_risk": [],
        "name_stem": [],
        "bytes_total": 0,
    }
    row["bytes_total"] = sum(p.stat().st_size for p in files)
    for p in files:
        if p.stat().st_size > BIG_FILE:
            row["load_risk"].append({"file": p.name, "bytes": p.stat().st_size})
        head = p.open(encoding="utf-8", errors="replace").read(2000)
        m = NAME_RE.search(head)
        if m and m.group(1).strip() + ".md" != p.name:
            row["name_stem"].append({"file": p.name, "name": m.group(1).strip()})
    if not row["index_present"]:
        return row
    text = idx.read_text(encoding="utf-8", errors="replace")
    row["index_bytes"] = idx.stat().st_size
    lines = text.split("\n")
    row["index_lines"] = len(lines)
    sizes = {p.name: p.stat().st_size for p in files}
    targets = set()
    for line in lines:
        if not line.strip():
            continue
        n = len(line)
        if n > LONG_LINE:
            row["long_index_lines"] += 1
        if n > SEVERE_LINE:
            row["severe_index_lines"] += 1
        row["links"] += len(LINK_RE.findall(line))
        found = LINK_RE.findall(line)
        targets.update(found)
        for t in found:
            if not (d / t).is_file():
                row["dangling"].append({"target": t, "line_preview": line[:80]})
        # 自述尺寸只在「这一行恰好一个链接」时归因，否则多目标会互相顶
        if len(found) == 1 and found[0] in sizes:
            actual = sizes[found[0]]
            for num, unit in SIZE_RE.findall(line):
                stated = int(float(num.replace(",", ""))) * (1024 if unit.upper() == "KB" else 1024 * 1024)
                ratio = actual / stated if stated else float("inf")
                if ratio > STALE_RATIO or ratio < 1 / STALE_RATIO:
                    row["stale_size"].append(
                        {"file": found[0], "stated_bytes": stated, "actual_bytes": actual, "ratio": round(ratio, 2)}
                    )
    row["link_targets"] = len(targets)
    row["orphans"] = [{"file": p.name, "bytes": p.stat().st_size} for p in files if p.name not in targets]
    return row


def defects(row):
    out = []

    def names(items, key=lambda x: x["file"]):
        got = [key(x) for x in items]
        return "，".join(got[:5]) + (f" …(+{len(got) - 5})" if len(got) > 5 else "")

    if not row["index_present"]:
        if row["topic_files"] > 0:
            out.append(("INDEX_ABSENT", f'{row["topic_files"]} 个 topic 文件无索引'))
        return out
    if row["dangling"]:
        out.append(("DANGLING", f'{len(row["dangling"])} 条链接指向不存在的文件：'
                                + names(row["dangling"], lambda x: x["target"])))
    if row["orphans"]:
        out.append(("ORPHAN", f'{len(row["orphans"])} 个正文文件不在索引里：' + names(row["orphans"])))
    if row["stale_size"]:
        out.append(("STALE_SIZE", f'{len(row["stale_size"])} 行自述尺寸与现值差 >{STALE_RATIO:g}×：'
                                + names([f'{s["file"]}(说 {s["stated_bytes"]}B→实 {s["actual_bytes"]}B={s["ratio"]}×)'
                                         for s in row["stale_size"]], key=lambda x: x)))
    if row["load_risk"]:
        out.append(("LOAD_RISK", f'{len(row["load_risk"])} 个文件 >{BIG_FILE // 1024} KB：'
                                + names([f'{x["file"]}({x["bytes"]}B)' for x in row["load_risk"]], key=lambda x: x)))
    if row["severe_index_lines"]:
        out.append(("LONG_INDEX_LINE", f'{row["severe_index_lines"]} 行 >{SEVERE_LINE} 字符'))
    elif row["long_index_lines"]:
        out.append(("LONG_INDEX_LINE", f'{row["long_index_lines"]} 行 >{LONG_LINE} 字符'))
    if row["name_stem"]:
        out.append(("NAME_STEM", f'{len(row["name_stem"])} 个 name 与文件名不一致'))
    return out


def find_roots(qoder_dir: Path):
    dirs = []
    user = qoder_dir / "memory"
    if user.is_dir():
        dirs.append(user)
    proj = qoder_dir / "projects"
    if proj.is_dir():
        dirs.extend(sorted(p for p in proj.glob("*/memory") if p.is_dir()))
    return dirs


def run(qoder_dir: Path):
    dirs = find_roots(qoder_dir)
    rows = [scan_dir(d) for d in dirs]
    populated = [r for r in rows if r["topic_files"] > 0]
    if not dirs:
        return {"verdict": "NOT_DECIDABLE", "reason": "底物为空：一个索引目录都没扫到，0 不等于一致",
                "dirs_scanned": 0, "substrate_digest": None, "codes": {}, "entities": {},
                "rows": []}, 2
    bad = {}
    for r in rows:
        for code, note in defects(r):
            bad.setdefault(code, []).append({"dir": r["dir"], "note": note})
    digest = hashlib.sha256(
        "\x00".join(f"{r['dir']}|{r['topic_files']}|{r['bytes_total']}|{r['index_bytes']}" for r in rows).encode()
    ).hexdigest()[:16]
    verdict = "CLEAN" if not bad else "DEFECTS"
    summary = {
        "verdict": verdict,
        "dirs_scanned": len(rows),
        "dirs_with_topic_files": len(populated),
        "topic_files_total": sum(r["topic_files"] for r in rows),
        "orphan_files_total": sum(len(r["orphans"]) for r in rows),
        "dangling_total": sum(len(r["dangling"]) for r in rows),
        "stale_size_total": sum(len(r["stale_size"]) for r in rows),
        "load_risk_total": sum(len(r["load_risk"]) for r in rows),
        "name_stem_total": sum(len(r["name_stem"]) for r in rows),
        "substrate_digest": digest,
        "codes": {k: len(v) for k, v in sorted(bad.items())},
        "codes_are": "命中该码的目录数，不是实体数；实体数看 *_total 与 entities",
        "detail": bad,
        "entities": {
            "dangling": [{"dir": r["dir"], **x} for r in rows for x in r["dangling"]],
            "orphans": [{"dir": r["dir"], **x} for r in rows for x in r["orphans"]],
            "stale_size": [{"dir": r["dir"], **x} for r in rows for x in r["stale_size"]],
            "load_risk": [{"dir": r["dir"], **x} for r in rows for x in r["load_risk"]],
            "name_stem": [{"dir": r["dir"], **x} for r in rows for x in r["name_stem"]],
        },
        "rows": [
            {k: v for k, v in r.items() if k not in ("orphans", "dangling", "stale_size", "name_stem", "load_risk")}
            | {"orphans": len(r["orphans"]), "dangling": len(r["dangling"]),
               "stale_size": len(r["stale_size"]), "load_risk": len(r["load_risk"]),
               "name_stem": len(r["name_stem"])}
            for r in rows
        ],
    }
    return summary, (0 if not bad else 1)


# ---------------- 自检：注入坏夹具证红，干净夹具也必须绿 ----------------

def build_fixture(base: Path, kind: str):
    """造一个假的 qoder 状态目录。kind 决定注入哪种坏。"""
    m = base / "memory"
    m.mkdir(parents=True, exist_ok=True)
    (m / "good.md").write_text("---\nname: good\ndescription: d\n---\n\n正文\n", encoding="utf-8")
    (m / "extra.md").write_text("---\nname: extra\ndescription: d\n---\n\n正文\n", encoding="utf-8")
    lines = ["# Memory index", "- [Good](good.md) — 钩子"]
    if kind == "orphan":
        pass  # extra.md 有正文无索引
    elif kind == "clean":
        lines.append("- [Extra](extra.md) — 钩子")
    elif kind == "dangling":
        lines.append("- [Ghost](ghost.md) — 钩子")
        (m / "extra.md").unlink()
    elif kind == "stale_size":
        big = "x" * (600 * 1024)
        (m / "big.md").write_text(f"---\nname: big\ndescription: d\n---\n\n{big}\n", encoding="utf-8")
        lines.append("- [Big](big.md) — 全清单在该文件（3 KB）")
        lines.append("- [Extra](extra.md) — 钩子")
    elif kind == "absent_index":
        (m / "MEMORY.md").unlink() if (m / "MEMORY.md").exists() else None
        (m / "MEMORY.md").write_text("", encoding="utf-8")
        m.rglob("MEMORY.md")  # noqa
        (base / "projects" / "p1" / "memory").mkdir(parents=True, exist_ok=True)
        (base / "projects" / "p1" / "memory" / "only.md").write_text("正文\n", encoding="utf-8")
    (m / "MEMORY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if kind == "absent_index":
        (m / "MEMORY.md").unlink()
    return base


def selftest():
    import shutil
    import tempfile
    cases = [
        ("clean", "CLEAN", "干净夹具必须绿：多要求一格就会把一致报成缺陷"),
        ("orphan", "DEFECTS", "少挂一格必须报 ORPHAN"),
        ("dangling", "DEFECTS", "索引多一条死链必须报 DANGLING"),
        ("stale_size", "DEFECTS", "自述 3 KB 现值 600 KB 必须报 STALE_SIZE 与 LOAD_RISK"),
        ("absent_index", "DEFECTS", "有正文无 MEMORY.md 必须报 INDEX_ABSENT"),
    ]
    fails = 0
    for kind, want, why in cases:
        tmp = Path(tempfile.mkdtemp(prefix=f"mic-{kind}-"))
        try:
            build_fixture(tmp, kind)
            got, rc = run(tmp)
            ok = got["verdict"] == want
            codes = sorted(got.get("codes", {}))
            print(f"[{'RED-OK' if ok and want == 'DEFECTS' else 'GREEN-OK' if ok else 'MISMATCH'}] {kind:13s} "
                  f"want={want} got={got['verdict']} codes={codes} rc={rc}")
            print(f"          夹具意图：{why}")
            if not ok:
                fails += 1
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    # 反空底物：一个目录都没有时不许报 CLEAN
    tmp = Path(tempfile.mkdtemp(prefix="mic-empty-"))
    try:
        got, rc = run(tmp)
        ok = got["verdict"] == "NOT_DECIDABLE" and rc == 2
        print(f"[{'RED-OK' if ok else 'MISMATCH'}] empty-substrate want=NOT_DECIDABLE(rc=2) got={got['verdict']}(rc={rc})")
        print("          夹具意图：空搜索根不能伪装成「一致」")
        if not ok:
            fails += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    # 归因唯一性：一行两个链接时不得把尺寸错挂到另一支
    tmp = Path(tempfile.mkdtemp(prefix="mic-twoleg-"))
    try:
        m = tmp / "memory"
        m.mkdir(parents=True)
        (m / "a.md").write_text("x" * (600 * 1024), encoding="utf-8")
        (m / "b.md").write_text("y", encoding="utf-8")
        (m / "MEMORY.md").write_text("- [A](a.md) 与 [B](b.md)（3 KB）\n", encoding="utf-8")
        raw = scan_dir(m)  # 读原始逐实体行，不读汇总后的计数
        attributed = any(s["file"] == "b.md" for s in raw["stale_size"])
        hit_a = any(s["file"] == "a.md" for s in raw["stale_size"])
        print(f"[{'RED-OK' if not attributed else 'MISMATCH'}] two-link-line 兄弟代答={attributed} 本行唯一链接才归因(a.md 命中={hit_a})")
        print("          夹具意图：尺寸只归因给「本行唯一链接」，否则兄弟链接替它回答")
        if attributed:
            fails += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    # 逐实体身份：孤儿必须指名到具体文件，不能只给个数
    tmp = Path(tempfile.mkdtemp(prefix="mic-named-"))
    try:
        build_fixture(tmp, "orphan")
        raw = scan_dir(tmp / "memory")
        named = [o["file"] for o in raw["orphans"]]
        ok = named == ["extra.md"]
        print(f"[{'RED-OK' if ok else 'MISMATCH'}] per-entity 孤儿指名={named}")
        print("          夹具意图：报数不指名 ⇒ 下游无法据此动手，也算尺缺格")
        if not ok:
            fails += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\n自检结论：", "全部按预期" if fails == 0 else f"{fails} 条不合预期 ⇒ 尺不可信")
    return 0 if fails == 0 else 1


def main():
    ap = argparse.ArgumentParser(description="MEMORY.md 索引一致性检查（只读）")
    ap.add_argument("--qoder-dir", default=str(Path.home() / ".qoder-cn"))
    ap.add_argument("--json", help="把读数落到这个文件（默认落盘）")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    qd = Path(a.qoder_dir).expanduser()
    got, rc = run(qd)
    txt = json.dumps(got, ensure_ascii=False, indent=1)
    if not a.quiet:
        print(txt)
    out = Path(a.json) if a.json else qd / "tmp" / "memory_index_consistency_latest.json"
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(txt + "\n", encoding="utf-8")
        back = json.loads(out.read_text(encoding="utf-8"))
        print(f"\n[落盘] {out}")
        print(f"[回读] verdict={back['verdict']} dirs_scanned={back['dirs_scanned']} "
              f"digest={back['substrate_digest']}")
    except OSError as e:
        print(f"\n[落盘失败] {out} :: {e}（判决只取自上面的 stdout，别引本轮产物）")
    sys.exit(rc)


if __name__ == "__main__":
    main()
