#!/usr/bin/env python3
"""
lint_skills.py — 技能库内部一致性检查（只读，不修改任何文件）

与 scan_skills.py 的分工：
  scan_skills.py  答"这个技能该不该留 / 有没有安全隐患"
  lint_skills.py  答"这个技能本身是不是坏的"

检查项（按严重度）：
  error  无 SKILL.md / 无 YAML frontmatter / 缺 name / 缺 description
  warn   name 与目录名不一致 / 引用死链 / Python 脚本语法错
  info   SKILL.md 体积超阈值（可能是该拆分，也可能是设计选择）

用法:
  python lint_skills.py ~/.workbuddy/skills
  python lint_skills.py ~/.workbuddy/skills --json
  python lint_skills.py ~/.workbuddy/skills --strict   # 死链不跳过占位符

退出码: 0 = 无 error/warn; 1 = 有; 2 = 无法检查
"""

import argparse
import json
import os
import py_compile
import re
import sys
from pathlib import Path

# 明显是占位符/示例的名字，不算死链
PLACEHOLDER = re.compile(
    r"(x{2,}|foo|bar|baz|example|placeholder|your[-_]?file|template[-_]?name"
    r"|filename|file[-_]?name)",
    re.I,
)
# 两类引用通道，判据强度不同（2026-11-13 实测：把两者混为一谈会造成批量假阳性）：
#   MD_LINK      markdown 链接目标 —— 明确的"去读这个文件"指令，强判据
#   INLINE_CODE  行内代码 —— 常是命令示例（`python scripts/x.py`），
#                路径相对用户项目而非技能目录，弱判据
MD_LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+\.\w+)\)")
INLINE_CODE = re.compile(r"`([^`\n]+\.\w+)`")
# 行内代码里只有这些前缀算"技能资源引用"，其余（scripts/ tests/ templates/ ../）
# 无法区分示例与资源，不判死链
INLINE_STRONG = re.compile(r"^(references/|~/|/|\$)")
CODE_EXT = {".py", ".sh", ".js", ".ts"}
# 中文字符上限：中文 1 字的信息量约等于英文 0.5–0.7 词，
# 故 4000 中文字 ≈ Anthropic 建议的 3000 英文词量级
CJK_LIMIT = 4000


def count_size(text):
    """中文字按字、英文按词，分开统计，不混算。"""
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    en = len(re.findall(r"[A-Za-z]+", text))
    return cjk, en


def parse_frontmatter(text):
    m = re.match(r"^---\s*\n(.*?)\n---\s*(\n|$)", text, re.S)
    if not m:
        return None, text
    return m.group(1), text[m.end():]


def get_field(fm, key):
    m = re.search(rf"^{key}:\s*(.+?)(?=\n\w+:|\Z)", fm, re.M | re.S)
    if not m:
        return None
    v = m.group(1).strip().strip("\"'").strip()
    return v or None


def strip_code_blocks(text):
    """把围栏代码块内容换成等量空行，保留行号对齐。

    代码块里出现的路径多半是命令示例（如 `pytest tests/test_new.py`），
    不是技能自身的文件引用，直接检查会产生大量假阳性。
    """
    lines = text.split("\n")
    out = []
    in_fence = False
    fence_pat = re.compile(r"^\s*(```|~~~)")
    for ln in lines:
        if fence_pat.match(ln):
            in_fence = not in_fence
            out.append("")          # 围栏行本身也清掉
            continue
        out.append("" if in_fence else ln)
    return "\n".join(out)


# 变量前缀（$HOME/ 或 ${HOME}/ 或 $KG_ROOT/）：静态期无法求值的路径，
# 不能判死链——判了就是假阳性（2026-11-13 实测：6 个技能因 scripts/test_regressions.py
# 实为 $HOME/.local/share/skill-ops/ 下的真实文件而被误报）。
VAR_PREFIX = re.compile(r"^\$(?:\{?[A-Za-z_][A-Za-z0-9_]*\}?)/")


def _link_status(skill_dir, raw, pool_root, strict):
    """单条引用的判定。返回 (status, shown_path)。

    status:
      external     ~/、绝对路径、$VAR/ —— 静态期不求值，跳过
      placeholder  占位符名（xxx/foo/example），非 strict 下跳过
      ok           按本技能目录或 ../ 解析后真实存在
      shared       本技能没有，但技能池内别的技能有（跨技能共享 references）
      dead         两处都找不到 —— 这才是真死链
    """
    if raw.startswith(("http://", "https://", "mailto:", "~/", "/")) or VAR_PREFIX.match(raw):
        return "external", raw
    # 带模板标记的路径是示意（references/<section>.md、genres-*.md）而非真文件
    if any(c in raw for c in "<>*{}"):
        return "placeholder", raw
    # 占位符判定必须在 ../ 之前：`../Figure/Figure/foo.pdf` 这类示例路径
    # 以 ../ 开头，早先放在后面会被判死链（2026-11-13 实测假阳）。
    if not strict and PLACEHOLDER.search(raw):
        return "placeholder", raw
    if raw.startswith("../"):
        target = Path(os.path.normpath(os.path.join(str(skill_dir), raw)))
        return ("ok" if target.exists() else "dead"), raw
    rel = raw[2:] if raw.startswith("./") else raw
    if (skill_dir / rel).exists():
        return "ok", rel
    if pool_root is not None:
        try:
            peers = list(pool_root.iterdir())
        except OSError:
            peers = []
        for other in peers:
            if other != skill_dir and other.is_dir() and (other / rel).exists():
                return "shared", rel
    return "dead", rel


def check_links(skill_dir, body, strict=False, pool_root=None):
    """返回 {"dead": [...], "shared": [...], "picked": [...], "weak": [...]}

    picked 是所有被识别到的强引用——selftest 用它防止
    「没被抓到 => 没报 dead => 以为通过」的假绿。
    weak 是只被弱判据命中的路径（命令示例类），只作 info 提示。
    """
    scan = strip_code_blocks(body)
    buckets = {"dead": [], "shared": []}
    picked, weak = [], []
    hits = []
    for m in MD_LINK.finditer(scan):
        hits.append((m.start(), m.group(1), True))
    for m in INLINE_CODE.finditer(scan):
        raw = m.group(1)
        if INLINE_STRONG.match(raw):
            hits.append((m.start(), raw, True))
        else:
            weak.append({"path": raw, "line": scan[:m.start()].count("\n") + 1})
    hits.sort()
    for pos, raw, _strong in hits:
        picked.append(raw)
        status, shown = _link_status(skill_dir, raw, pool_root, strict)
        if status not in buckets:
            continue
        line = scan[:pos].count("\n") + 1
        buckets[status].append({"path": shown, "line": line})
    out = {"picked": picked}
    for k, items in buckets.items():
        seen, dedup = set(), []
        for d in items:
            if d["path"] not in seen:
                seen.add(d["path"])
                dedup.append(d)
        out[k] = dedup
    seen_w, weak_dedup = set(), []
    for w in weak:
        if w["path"] not in seen_w:
            seen_w.add(w["path"])
            weak_dedup.append(w)
    out["weak"] = weak_dedup
    return out


def check_scripts(skill_dir):
    """纯内存编译校验，不写任何字节码文件（保持只读）。"""
    bad = []
    # 只编译"技能真正要执行的脚本"：assets/ 与 references/ 下的是素材
    # （Markdown 教程正文、BOM 夹具等），把它们当 .py 编译是取错底物。
    SKIP_DIRS = {"assets", "references"}
    for root, _dirs, files in os.walk(skill_dir):
        parts = set(Path(root).relative_to(skill_dir).parts)
        if parts & SKIP_DIRS:
            continue
        for n in files:
            if os.path.splitext(n)[1].lower() not in CODE_EXT:
                continue
            fp = Path(root) / n
            rel = fp.relative_to(skill_dir).as_posix()
            if fp.suffix.lower() != ".py":
                continue
            try:
                src = fp.read_text(encoding="utf-8", errors="replace")
            except OSError as e:
                bad.append({"file": rel, "error": f"读取失败: {e}"})
                continue
            try:
                compile(src, str(fp), "exec")
            except SyntaxError as e:
                bad.append({"file": rel,
                            "error": f"L{e.lineno}: {e.msg}"})
            except (ValueError, RecursionError) as e:
                bad.append({"file": rel, "error": f"{type(e).__name__}: {e}"})
    return bad


def lint_one(skill_dir, strict=False, pool_root=None):
    res = {"dir": skill_dir.name, "issues": []}

    def add(level, kind, detail, **extra):
        res["issues"].append({"level": level, "kind": kind,
                              "detail": detail, **extra})

    sk = skill_dir / "SKILL.md"
    if not sk.exists():
        add("error", "no_skill_md", "目录下没有 SKILL.md，技能无法加载")
        return res

    try:
        text = sk.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        add("error", "unreadable", f"读取失败: {e}")
        return res

    fm, body = parse_frontmatter(text)
    if fm is None:
        add("error", "no_frontmatter",
            "缺 YAML frontmatter（首行必须是 ---），现象是技能无法被自动触发")
    else:
        name = get_field(fm, "name")
        desc = get_field(fm, "description")
        res["name"] = name
        if not name:
            add("error", "no_name", "frontmatter 缺 name 字段")
        elif name != skill_dir.name:
            add("warn", "name_mismatch",
                f"name='{name}' 与目录名 '{skill_dir.name}' 不一致"
                f"（不影响加载，但会让调用记录与目录对应关系变模糊）")
        if not desc:
            add("error", "no_description",
                "frontmatter 缺 description 字段，技能无法按语义自动触发")
        elif len(desc) < 20:
            add("warn", "short_description",
                f"description 仅 {len(desc)} 字符，触发词可能不足")

    links = check_links(skill_dir, body, strict, pool_root)
    for d in links["dead"]:
        add("warn", "dead_link",
            f"引用了不存在的文件（L{d['line']}）", path=d["path"])
    for d in links["shared"]:
        add("info", "shared_link",
            f"引用的是技能池内其他技能的文件（L{d['line']}），本技能目录内没有",
            path=d["path"])

    for b in check_scripts(skill_dir):
        add("warn", "script_error", f"脚本语法/编译错误: {b['error']}",
            file=b["file"])

    cjk, en = count_size(body)
    res["size"] = {"cjk": cjk, "en_words": en}
    if cjk > CJK_LIMIT:
        add("info", "oversize",
            f"正文 {cjk} 中文字（建议 ≤{CJK_LIMIT}）。"
            f"可考虑把细节移到 references/ 做渐进披露；"
            f"若为设计选择可忽略")

    return res


def selftest():
    """check_links 的 RED→GREEN 自测（AGENTS.md 第 21/37 条）。

    两个方向都必须测：
      - RED：真违规必须判 dead（证明门会红）
      - GREEN：合规必须放行（证明门不乱杀）
    并且每条用例都断言「引用确实被 LINK_RE 抓到了」——否则
    「没抓到 => 没报 dead => 看着通过」是假绿（本轮实测踩到过）。
    """
    import tempfile
    fails = []
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        a = root / "skill-a"; a.mkdir()
        (a / "references").mkdir()
        (a / "references" / "real.md").write_text("x", encoding="utf-8")
        b = root / "skill-b"; b.mkdir()
        (b / "references").mkdir()
        (b / "references" / "shared.md").write_text("x", encoding="utf-8")

        # (body, 期望 status, 用例名, 期望被抓到的原文子串)
        cases = [
            ("见 `references/missing-xyz.md`。", "dead",
             "RED-本地缺失引真实死链", "references/missing-xyz.md"),
            ("见 `references/never-exists-anywhere.md`。", "dead",
             "G-假阳守卫-全池不存在仍判红", "references/never-exists-anywhere.md"),
            ("见 `references/real.md`。", "ok",
             "GREEN-本地存在", "references/real.md"),
            ("见 `references/shared.md`。", "shared",
             "GREEN-池内他技能共享", "references/shared.md"),
            ("见 [shared](../skill-b/references/shared.md)。", "ok",
             "GREEN-../ 跨技能真实存在", "../skill-b/references/shared.md"),
            ("见 [ux](../nonexistent-dir/x.md)。", "dead",
             "RED-../ 指向不存在", "../nonexistent-dir/x.md"),
            ("见 [站点](https://example.com/a.md)。", "external",
             "GREEN-http URL 不判死链", "https://example.com/a.md"),
            ("跑 `$HOME/.local/share/skill-ops/scripts/test_regressions.py`。",
             "external", "GREEN-$HOME 变量前缀豁免",
             "$HOME/.local/share/skill-ops/scripts/test_regressions.py"),
            ("跑 `${HOME}/.local/share/skill-ops/scripts/test_regressions.py`。",
             "external", "GREEN-${HOME} 变量前缀豁免",
             "${HOME}/.local/share/skill-ops/scripts/test_regressions.py"),
            ("见 `references/example.md`。", "placeholder",
             "GREEN-占位符豁免", "references/example.md"),
        ]
        for body, want, name, must_pick in cases:
            got = check_links(a, body, strict=False, pool_root=root)
            if not any(must_pick in p for p in got["picked"]):
                fails.append(f"{name}: 引用根本没被抓到（假绿）: {must_pick}")
                continue
            if want == "dead":
                actual = "dead" if got["dead"] else "not-dead"
            elif want == "shared":
                actual = "shared" if got["shared"] else ("dead" if got["dead"] else "not-dead")
            elif want == "ok":
                actual = "dead" if got["dead"] else "ok"
            else:
                actual = "dead" if got["dead"] else want
            if actual != want:
                fails.append(f"{name}: 期望 {want}，实得 {actual}")

        # 假阳守卫 2：本地命中不能被 shared 逻辑改写成 shared
        local = check_links(a, "见 `references/real.md`。", strict=False, pool_root=root)
        if local["shared"]:
            fails.append("G-假阳守卫: 本地存在的引用被误标 shared")

    if fails:
        print("SELFTEST FAIL")
        for f in fails:
            print("  -", f)
        return 1
    print("SELFTEST PASS: 9 用例 + 2 守卫（含 picked 反假绿断言）")
    return 0

def main():
    ap = argparse.ArgumentParser(description="技能库内部一致性检查（只读）")
    ap.add_argument("root", nargs="?", help="技能根目录，如 ~/.workbuddy/skills")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--strict", action="store_true",
                    help="死链检查不跳过占位符（xxx/foo/example 等）")
    ap.add_argument("--selftest", action="store_true",
                    help="跑 check_links 的 RED→GREEN 自测后退出（不扫真库）")
    args = ap.parse_args()

    if args.selftest:
        return selftest()

    if not args.root:
        ap.error("缺少技能根目录（或用 --selftest）")
    root = Path(os.path.expanduser(args.root))
    if not root.is_dir():
        print(f"不是目录: {root}", file=sys.stderr)
        return 2

    dirs = sorted(d for d in root.iterdir() if d.is_dir())
    # 技能根下可能有不是技能的共享资源目录（如 shared-references/）：
    # 没有 SKILL.md 的目录按资源目录处理，不算「技能缺 SKILL.md」。
    skill_dirs = [d for d in dirs if (d / "SKILL.md").exists()]
    resource_dirs = [d.name for d in dirs if d not in skill_dirs]
    results = [lint_one(d, args.strict, pool_root=root) for d in skill_dirs]

    order = {"error": 0, "warn": 1, "info": 2}
    tally = {"error": 0, "warn": 0, "info": 0}
    for r in results:
        for i in r["issues"]:
            tally[i["level"]] = tally.get(i["level"], 0) + 1

    if args.json:
        print(json.dumps({"root": str(root), "count": len(results),
                          "tally": tally, "skills": results,
                          "resource_dirs": resource_dirs},
                         ensure_ascii=False, indent=2))
    else:
        print(f"技能根目录: {root}")
        print(f"共 {len(results)} 个技能"
              + (f"（另有 {len(resource_dirs)} 个共享资源目录：{', '.join(resource_dirs)}）" if resource_dirs else "")
              + "\n")
        for r in results:
            if not r["issues"]:
                continue
            worst = min(order[i["level"]] for i in r["issues"])
            tag = [k for k, v in order.items() if v == worst][0].upper()
            print(f"[{tag}] {r['dir']}")
            for i in sorted(r["issues"], key=lambda x: order[x["level"]]):
                extra = ""
                if i.get("path"):
                    extra = f" → {i['path']}"
                if i.get("file"):
                    extra = f" → {i['file']}"
                print(f"    ({i['level']}) {i['detail']}{extra}")
        clean = sum(1 for r in results if not r["issues"])
        print(f"\n{'='*60}")
        print(f"无问题: {clean} / {len(results)}")
        print(f"error {tally['error']} · warn {tally['warn']} · info {tally['info']}")
        if tally["error"]:
            print("\nerror 项会让技能失效，建议优先处理。")

    return 1 if (tally["error"] or tally["warn"]) else 0


if __name__ == "__main__":
    sys.exit(main())
