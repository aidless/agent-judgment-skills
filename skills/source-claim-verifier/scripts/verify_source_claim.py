#!/usr/bin/env python3
"""源码声明核验器：四道检查（绑身份/符号逐字/语义消歧/反向+反证）。

把报告里「源码有 X / 某词 0 命中」的声明，变成对齐快照上的可复算判定。

用法：
  python3 verify_source_claim.py --repo /tmp/openclaw-src --head ff84bdb5 --symbols 'ATIF_fn,BaseClawAdapter,DENY_TOOLS'
  python3 verify_source_claim.py --repo /tmp/openclaw-src --prove-red
  # 符号表也可在下方 CLAIMED_SYMBOLS / REAL_COUNTERPARTS 里预先填好
"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

SKIP_DIRS = {"node_modules", ".git", "dist", "i18n", ".i18n", "__traces__", "target", "vendor", "build"}
CODE_EXT = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".py", ".rs", ".go", ".java", ".rb", ".swift"}

# 声明点名的符号（期望 0 命中 = 幻觉候选）。改成你要核验的真实声明。
CLAIMED_SYMBOLS: list[str] = []
# 真实对应物标签 -> 期望有命中的符号（反向守卫）。
REAL_COUNTERPARTS: dict[str, str] = {}
# 语义白名单：词 -> 已知非目标语义子串（命中全是这些则不违约）。
SEMANTIC_BENIGN: dict[str, list[str]] = {
    # atif 是 4 字母通用子串：法语 facultatif/印尼语 Adaptatif 翻译，
    # 以及 lstatIfExists（l-s-TATIF-Exists）里的 token 内子串，全是假阳。
    "atif": [
        "facultatif", "adaptatif", "indikatif",  # 翻译
        "lstatifexists", "statifexists", "lstatifpresent", "statifpresent",  # fs helper token
        "skipatifalreadyran", "lstatifexistssync",  # 其它 token 内子串
    ],
}
INJECTED = "INJECTED_PROVE_RED.ts"


def head_of(repo: Path) -> str:
    try:
        return subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], stderr=subprocess.DEVNULL, text=True).strip()
    except Exception:
        return ""


def build_index(repo: Path) -> list[tuple[str, list[str]]]:
    index: list[tuple[str, list[str]]] = []
    for root, dirs, files in os.walk(repo):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            if Path(name).suffix not in CODE_EXT or name == INJECTED:
                continue  # prove-red 注入文件单独处理
            p = Path(root) / name
            try:
                index.append((str(p.relative_to(repo)), p.read_text(encoding="utf-8", errors="ignore").splitlines()))
            except OSError:
                pass
    return index


def find(index: list[tuple[str, list[str]]], kw: str) -> list[tuple[str, int, str]]:
    needle = kw.lower()
    out = []
    for rel, lines in index:
        for i, line in enumerate(lines, 1):
            if needle in line.lower():
                out.append((rel, i, line.strip()))
    return out


def non_benign(kw: str, hits: list[tuple[str, int, str]]) -> list[tuple[str, int, str]]:
    benign = SEMANTIC_BENIGN.get(kw.lower(), [])
    return [h for h in hits if not any(b in h[2].lower() for b in benign)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--head", default="", help="声明声称的 HEAD，逐字比")
    ap.add_argument("--symbols", default="", help="逗号分隔的声明符号（覆盖 CLAIMED_SYMBOLS）")
    ap.add_argument("--prove-red", action="store_true")
    args = ap.parse_args()
    repo = Path(args.repo)
    if not repo.is_dir():
        print(f"FATAL: 快照不存在 {repo}")
        return 2

    claimed = [s.strip() for s in args.symbols.split(",") if s.strip()] or CLAIMED_SYMBOLS
    if not claimed:
        print("FATAL: 未给任何待核验符号（--symbols 或 CLAIMED_SYMBOLS）")
        return 2

    # §0 绑身份
    actual = head_of(repo)
    print("=== §0 绑身份 ===")
    print(f"  实际 HEAD: {actual or '<非git目录>'}")
    print(f"  声明 HEAD: {args.head or '<未提供>'}")
    if args.head and actual and not actual.startswith(args.head):
        print("  FAIL 声明与快照 HEAD 不一致 —— 后续核验无意义，停")
        return 1
    print("  OK 身份对齐（或声明未给 HEAD）")

    injected = repo / INJECTED
    if args.prove_red:
        injected.write_text(f"export function {claimed[0]}() {{}}\n", encoding="utf-8")

    index = build_index(repo)
    # prove-red 注入文件被 build_index 跳过，这里手动并入索引
    if args.prove_red and injected.exists():
        index.append((INJECTED, injected.read_text(encoding="utf-8").splitlines()))
    fail: list[str] = []
    ok: list[str] = []

    try:
        print(f"=== §1/§2 符号逐字 + 语义消歧（索引 {len(index)} 文件）===")
        for sym in claimed:
            raw = find(index, sym)
            real = non_benign(sym, raw)
            if real:
                fail.append(f"声明符号 {sym}: 命中 {len(real)} 处（非语义白名单）-> {real[0][0]}:{real[0][1]}")
                print(f"  FAIL {sym:<40} {len(real)} 命中 {real[0][0]}:{real[0][1]}")
            else:
                ok.append(f"{sym}=0（语义净化后）")
                print(f"  OK   {sym:<40} 0 命中（原始{len(raw)}全属白名单）" if raw else f"  OK   {sym:<40} 0 命中")

        print("=== §3 反向守卫：真实对应物必须有命中 ===")
        for label, sym in REAL_COUNTERPARTS.items():
            h = non_benign(sym, find(index, sym))
            if h:
                ok.append(f"{label} present")
                print(f"  OK   {label:<22} {h[0][0]}:{h[0][1]}")
            else:
                fail.append(f"真实对应物 {label} 未找到 {sym}")
                print(f"  FAIL {label}: 未找到")

        sig1 = tuple(len(non_benign(s, find(index, s))) for s in claimed)
        sig2 = tuple(len(non_benign(s, find(index, s))) for s in claimed)
        if sig1 != sig2:
            fail.append("确定性失败")
        else:
            print(f"  OK   确定性重跑一致 {sig1}")
    finally:
        if injected.exists():
            injected.unlink()

    print("\n=== VERDICT ===")
    if args.prove_red:
        if any(claimed[0] in x for x in fail):
            print("PROVE_RED_OK — 注入真实符号后本门正确报红")
            return 0
        print("PROVE_RED_FAIL — 注入后仍全绿，门是空的")
        return 1
    if fail:
        print(f"CLAIM_VERIFICATION_FAILED — {len(fail)} 项失败")
        for x in fail:
            print(f"  - {x}")
        return 1
    print(f"CLAIM_VERIFICATION_PASSED — {len(ok)} 项断言通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
