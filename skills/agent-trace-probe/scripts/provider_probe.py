#!/usr/bin/env python3
"""外部模型 / provider 的本机身份探针。

主张里出现某个模型名或某个 API 通道（batch、订阅、第三方网关）时，先问"这台机器上有没有它"。
这一步不查文档、不联网、不调用任何计费端点，只读本机配置，并且**永不打印密钥**。

  python3 provider_probe.py                  # 列出本机所有 provider（密钥字段一律打码）
  python3 provider_probe.py --match luna     # 判"本机有没有它"
  python3 provider_probe.py --match deepseek --json out.json

三态退出码（"读不到配置"不等于"没有"）：
  0 = 命中   2 = 未命中   3 = 配置文件不存在 / 解析不了 / providers 字段缺失
"""

from __future__ import annotations

import argparse
import json
import os
import sys

CONFIG = os.path.expanduser("~/.qoder-cn/settings.json")
SECRET_WORDS = ("key", "token", "secret", "password", "credential", "auth")


def redact(node):
    """递归打码：任何名字里带密钥字样的字段只留 <REDACTED>，值本身绝不进 stdout。"""
    if isinstance(node, dict):
        return {k: ("<REDACTED>" if any(w in k.lower() for w in SECRET_WORDS) else redact(v))
                for k, v in node.items()}
    if isinstance(node, list):
        return [redact(v) for v in node]
    return node


def flatten(cfg):
    """把一个 provider 压成可搜索的字符串集合 —— 名字、端点、以及它声明的每个 model id。"""
    hay = []
    for name, body in cfg.items():
        hay.append(str(name))
        if isinstance(body, dict):
            for field in ("baseUrl", "type", "protocol", "model"):
                if body.get(field):
                    hay.append(str(body[field]))
            for m in body.get("models") or []:
                if isinstance(m, dict):
                    hay.extend(str(m[f]) for f in ("model", "displayName") if m.get(f))
                else:
                    hay.append(str(m))
    return " ".join(hay).lower()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--match", default=None, help="要找的模型名/通道名（子串，忽略大小写）")
    ap.add_argument("--config", default=CONFIG)
    ap.add_argument("--json", dest="json_out")
    args = ap.parse_args()

    verdict, providers = "NO_CONFIG", {}
    try:
        with open(args.config, encoding="utf-8") as fh:
            doc = json.load(fh)
    except FileNotFoundError:
        doc = None
        verdict = "NO_CONFIG"
    except (OSError, json.JSONDecodeError) as error:
        doc = None
        verdict = f"UNREADABLE ({type(error).__name__})"
    if doc is not None:
        providers = doc.get("providers")
        if isinstance(providers, dict) and providers:
            verdict = "READ"
        else:
            verdict = "NO_PROVIDERS_FIELD"

    if verdict != "READ":
        print(f"判定：{verdict} —— 本机 provider 清单读不出来，"
              f"这不等于「没有这个模型」，先修配置读取再谈可用性。")
        print(f"配置路径：{args.config}")
        return 3

    rows = {}
    for name, body in providers.items():
        b = body if isinstance(body, dict) else {}
        rows[name] = {
            "baseUrl": b.get("baseUrl"),
            "type": b.get("type"),
            "model": b.get("model"),
            "models": [m.get("model") for m in (b.get("models") or []) if isinstance(m, dict)],
            "has_secret_field": any(w in k.lower() for k in b for w in SECRET_WORDS),
        }

    print(f"本机 provider {len(rows)} 个（配置 {args.config}；密钥字段一律不打印）")
    for name, r in rows.items():
        print(f"  {name}\n    baseUrl={r['baseUrl']} type={r['type']} model={r['model']}"
              f" models={r['models']}")

    rc = 0
    if args.match:
        hit = [n for n in rows if args.match.lower() in flatten({n: providers[n]})]
        verdict = "FOUND" if hit else "NOT_FOUND"
        print(f"\n找「{args.match}」：{verdict}" + (f" —— 命中 {hit}" if hit else
              f" —— 三个字段（provider 名 / baseUrl / model id）里都没有这个子串"))
        if not hit:
            print("这条主张在本机没有承载物：可用性与单价一律写「未测量」，"
                  "不许拿官方文档的参数当本机实测。")
        rc = 0 if hit else 2

    if args.json_out:
        payload = {"config": args.config, "verdict": verdict, "providers": redact(providers),
                   "match": args.match,
                   "match_hit": [n for n in rows if args.match and args.match.lower()
                                 in flatten({n: providers[n]})]}
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=1)
        print(f"\n已写出 {args.json_out}（密钥字段已打码）")
    return rc


if __name__ == "__main__":
    sys.exit(main())
