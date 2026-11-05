#!/usr/bin/env python3
"""AxiomGate Core v0.1 常驻服务壳 —— HTTP API 暴露四指令裁决
端点：
  POST /v1/judge/l1   L1 前置准入裁决（body: 进化 Manifest）
  POST /v1/judge/l3   L3 终审裁决（body: 评测结果）
  GET  /v1/health     健康检查（含规则锁状态）
  GET  /v1/audit/verify  审计链完整性校验
"""
import json, os, sys
from http.server import HTTPServer, BaseHTTPRequestHandler
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core

RULES, LOCK = core.load_rules()

class Handler(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == '/v1/health':
            self._send(200, {'status': 'UP', 'rules_locked': core.verify_rules(LOCK),
                             'lock_sha256': LOCK['sha256'][:16], 'version': '0.1.0'})
        elif self.path == '/v1/audit/verify':
            ok, n = core.verify_chain()
            self._send(200, {'chain_ok': ok, 'entries': n})
        else:
            self._send(404, {'error': 'not found'})

    def do_POST(self):
        try:
            length = int(self.headers.get('Content-Length', 0))
            body = json.loads(self.rfile.read(length) or b'{}')
        except Exception:
            return self._send(400, {'error': 'bad json'})
        if self.path == '/v1/judge/l1':
            r = core.judge_l1(body, RULES, LOCK)
            core.audit({'gate': 'L1', 'decision': r['decision'], 'reason': r['reason']})
            self._send(200, r)
        elif self.path == '/v1/judge/l3':
            r = core.judge_l3(body, RULES, LOCK)
            core.audit({'gate': 'L3', 'decision': r['decision'], 'reason': r['reason']})
            self._send(200, r)
        else:
            self._send(404, {'error': 'not found'})

    def log_message(self, *a):
        pass  # 审计走链文件，不刷访问日志

if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 18060
    print(f"AxiomGate Core v0.1 serving on :{port} | lock={LOCK['sha256'][:16]}")
    HTTPServer(('127.0.0.1', port), Handler).serve_forever()
