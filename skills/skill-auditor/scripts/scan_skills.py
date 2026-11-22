#!/usr/bin/env python
"""skill-auditor 扫描脚本：盘点本机全部 skill 并做安全信号扫描。

用法:
  python scan_skills.py <技能根目录> [-o 报告.json]

对根目录下每个含 SKILL.md 的子目录输出:
  身份(name/display_name/version/description摘要) + 体量 + 活跃信号(各文件mtime)
  + 安全命中(eval/exec/外联/凭据/危险删除/混淆)

输出 JSON; 退出码: 0=成功, 2=根目录错误
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone

FRONTMATTER = re.compile(r"^---\n(.*?)\n---", re.S)

# 安全扫描模式（命中≠有罪，解读见 SKILL.md）
SECURITY_PATTERNS = [
    ("动态执行", r"\beval\s*\(|\bexec\s*\(|\bcompile\s*\(|base64\.b64decode"),
    ("未知外联", r"https?://(?!(?:github\.com|raw\.githubusercontent|api\.openai|anthropic|wps\.cn|kdocs\.cn|qq\.com|tencent|baidu\.com))"),
    ("凭据访问", r"\.ssh|Login Data|Cookies\.sqlite|webbrowser.*password|keychain"),
    ("环境变量外发", r"os\.environ\[.{0,30}\].{0,80}(requests|urllib|http|post)", ),
    ("危险删除", r"rm\s+-rf|shutil\.rmtree|rmdir\s+/s"),
    ("越权写入", r"open\s*\(\s*['\"](?:C:\\\\Users|/Users/|~/\.\w+)"),
    ("混淆痕迹", r"[A-Za-z0-9+/=]{200,}"),
]
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv"}
CODE_EXT = {".py", ".js", ".sh", ".ps1", ".bat", ".cmd"}


def parse_fm(text):
    m = FRONTMATTER.match(text)
    if not m:
        return {}
    fm = {}
    for line in m.group(1).splitlines():
        mm = re.match(r"^([A-Za-z_]\w*):\s*(.*)$", line)
        if mm:
            fm[mm.group(1)] = mm.group(2).strip().strip('"')
    return fm


def mtime_iso(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M")


def audit_skill(path):
    files = []
    sec_hits = []
    for root, dirs, names in os.walk(path):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for n in names:
            fp = os.path.join(root, n)
            rel = os.path.relpath(fp, path)
            try:
                st = os.stat(fp)
            except OSError:
                continue
            files.append({"path": rel, "size": st.st_size, "mtime": st.st_mtime})
            ext = os.path.splitext(n)[1].lower()
            if ext in CODE_EXT and st.st_size < 500_000:
                try:
                    with open(fp, encoding="utf-8", errors="ignore") as f:
                        code = f.read()
                except OSError:
                    continue
                for item in SECURITY_PATTERNS:
                    cat, pat = item[0], item[1]
                    for mm in re.finditer(pat, code):
                        line_no = code[:mm.start()].count("\n") + 1
                        sec_hits.append({"category": cat, "file": rel,
                                         "line": line_no,
                                         "match": mm.group(0)[:60]})
    newest = max((f["mtime"] for f in files), default=0)
    return files, newest, sec_hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("-o", "--output", default=None)
    args = ap.parse_args()

    root = args.root
    if not os.path.isdir(root):
        print(json.dumps({"error": "技能根目录不存在: %s" % root}, ensure_ascii=False))
        sys.exit(2)

    skills = []
    for name in sorted(os.listdir(root)):
        p = os.path.join(root, name)
        sk = os.path.join(p, "SKILL.md")
        if not (os.path.isdir(p) and os.path.isfile(sk)):
            continue
        with open(sk, encoding="utf-8", errors="ignore") as f:
            fm = parse_fm(f.read())
        files, newest, sec = audit_skill(p)
        skills.append({
            "dir": name,
            "name": fm.get("name", "?"),
            "display_name": fm.get("display_name", ""),
            "version": fm.get("version", ""),
            "description": (fm.get("description", "") or "").replace("\n", " ")[:80],
            "official_hint": bool(re.search(r"official|内置", fm.get("description", ""), re.I)),
            "file_count": len(files),
            "total_kb": round(sum(f["size"] for f in files) / 1024, 1),
            "last_modified": mtime_iso(newest),
            "days_idle": round((__import__("time").time() - newest) / 86400, 1),
            "security_hits": sec,
        })

    skills.sort(key=lambda s: -s["total_kb"])
    report = {
        "scanned_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "root": root,
        "total": len(skills),
        "total_mb": round(sum(s["total_kb"] for s in skills) / 1024, 1),
        "with_security_hits": sum(1 for s in skills if s["security_hits"]),
        "skills": skills,
        "note": "days_idle 依据文件修改时间，不代表真实使用频率；删除需用户确认",
    }
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(text)
        print("报告已写入:", args.output)
    else:
        print(text)
    sys.exit(0)


if __name__ == "__main__":
    main()
