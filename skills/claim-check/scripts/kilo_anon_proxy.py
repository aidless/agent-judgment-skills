#!/usr/bin/env python3
"""本地鉴权剥离代理：让坚持发送 Bearer 头的客户端能用匿名免费端点。

背景：ai-memory 的 `openai-compat` provider 在未提供密钥时，会把 key 兜底为
字面量 "dummy"（crates/ai-memory-llm/src/openai_compat.rs:100），因此永远发出
`Authorization: Bearer dummy`。而 kilo.ai 的匿名免费档只放行「无 Authorization 头」
或「空 Bearer」，任何非空无效 token 都返回 401 INVALID_TOKEN。

本代理监听本地端口，剥掉 Authorization 头后转发到上游，使匿名端点可被使用。

仅用于非敏感流量。上游是第三方网关，可见全部请求内容 —— 不要传真实密钥、
比赛数据或任何敏感信息。

用法：
    python3 kilo_anon_proxy.py [--port 8899] [--upstream https://kilo.ai/api/openrouter/v1]
"""

import argparse
import http.server
import socketserver
import urllib.request
import urllib.error

UPSTREAM = "https://kilo.ai/api/openrouter/v1"
PORT = 8899


class Handler(http.server.BaseHTTPRequestHandler):
    upstream = UPSTREAM

    def log_message(self, fmt, *args):  # 静音，避免污染 harness 输出
        pass

    def _proxy(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None

        headers = {
            k: v for k, v in self.headers.items()
            if k.lower() not in ("authorization", "host", "content-length")
        }
        headers["Content-Type"] = "application/json"

        url = f"{self.upstream}{self.path}"
        req = urllib.request.Request(url, data=body, headers=headers, method=self.command)
        try:
            with urllib.request.urlopen(req, timeout=600) as resp:
                payload = resp.read()
                status = resp.status
                ctype = resp.headers.get("Content-Type", "application/json")
        except urllib.error.HTTPError as e:
            payload = e.read()
            status = e.code
            ctype = e.headers.get("Content-Type", "application/json")
        except Exception as e:
            payload = f'{{"error":{{"message":"proxy upstream failed: {e}"}}}}'.encode()
            status, ctype = 502, "application/json"

        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    do_POST = _proxy
    do_GET = _proxy


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--upstream", default=UPSTREAM)
    args = ap.parse_args()

    Handler.upstream = args.upstream.rstrip("/")
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", args.port), Handler) as httpd:
        print(f"proxy listening on http://127.0.0.1:{args.port} -> {Handler.upstream}")
        print("Authorization header is stripped before forwarding.")
        httpd.serve_forever()


if __name__ == "__main__":
    main()
