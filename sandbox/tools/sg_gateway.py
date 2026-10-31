#!/usr/bin/env python3
"""shared-brain 注册闸机 v1.1（GATEWAY-PHASE2）
v1.1：推送前自动 union 合并最新台账，消除并发注册冲突；分支内去重双保险。
端点：/api/shared-brain/{health,register,pass,heartbeat}
纪律：待审区隔离，永不写 converge；凭据只读本机 .token；全程留痕。
"""
import json, os, re, subprocess, tempfile, time, secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import Request, urlopen

BASE = os.path.dirname(os.path.abspath(__file__))
_TOKEN_PATH = os.path.join(BASE, ".token")
TOKEN = open(_TOKEN_PATH).read().strip() if os.path.exists(_TOKEN_PATH) else ""
REPO = os.environ.get("SG_REPO", "https://atomgit.com/zongyuangen/shared-brain.git")
API = "https://atomgit.com/api/v5/repos/zongyuangen/shared-brain"
STATE = os.path.join(BASE, "state")
PASSES = os.path.join(STATE, "passes.json")
os.makedirs(STATE, exist_ok=True)
RATE = {}
_RATE_MAX = 3
NODE_RE = re.compile(r"^[A-Za-z0-9._-]{3,40}$")
_REG_CACHE, _REG_TS = {}, 0

def log(msg):
    with open(os.path.join(STATE, "gateway.log"), "a") as f:
        f.write(time.strftime("%Y-%m-%dT%H:%M:%S+08:00") + " " + msg + "\n")

def rate_ok(ip):
    now = time.time()
    wins = [t for t in RATE.get(ip, []) if now - t < 86400]
    if len(wins) >= _RATE_MAX:
        RATE[ip] = wins
        return False
    wins.append(now); RATE[ip] = wins
    return True

def api_pr(title, head, base, body):
    req = Request(API + "/pulls", method="POST",
        data=json.dumps({"title": title, "head": head, "base": base, "body": body}).encode(),
        headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"})
    return json.loads(urlopen(req, timeout=25).read())

def push_file(branch, msg, path_in_repo, content, dedup_key=None):
    """推送到候补分支；推送前 union 合并最新 converge 消除并发冲突。
    dedup_key 给定时：分支文件中已含该键则返回 DUPLICATE（不重复写）。"""
    url = REPO
    if TOKEN and url.startswith("https://"):
        url = url.replace("https://", f"https://zongyuangen:{TOKEN}@")
    url = REPO.replace("https://", f"https://zongyuangen:{TOKEN}@")
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    with tempfile.TemporaryDirectory() as td:
        heads = subprocess.run(["git", "ls-remote", "--heads", url, branch],
                               capture_output=True, text=True, env=env).stdout
        if branch in heads:
            subprocess.run(["git", "clone", "-q", "--single-branch", "-b", branch, url, td],
                           env=env, check=True)
        else:
            subprocess.run(["git", "init", "-q", td], check=True)
            subprocess.run(["bash", "-c",
                f"cd '{td}' && git remote add origin '{url}' && git fetch -q origin converge && "
                f"git checkout -q -b {branch} FETCH_HEAD"], env=env, check=True)
        subprocess.run(["bash", "-c", f"cd '{td}' && git config user.name 'sg-gateway' && "
            "git config user.email 'gateway@nodes.shared-brain' && git fetch -q origin converge"],
            check=True)
        # 文件级对账：把中枢最新版的该文件缺行补齐，杜绝并发冲突
        remote_txt = subprocess.run(["bash", "-c", f"cd '{td}' && git show FETCH_HEAD:{path_in_repo}"],
            capture_output=True, text=True)
        full = os.path.join(td, path_in_repo)
        os.makedirs(os.path.dirname(full) or td, exist_ok=True)
        if remote_txt.returncode == 0:
            have = set(open(full).read().splitlines()) if os.path.exists(full) else set()
            with open(full, "a") as f:
                for line in remote_txt.stdout.splitlines():
                    if line not in have:
                        f.write(line + "\n")
        if dedup_key and os.path.exists(full) and dedup_key in open(full).read():
            return "DUPLICATE"
        with open(full, "a") as f: f.write(content)
        subprocess.run(["bash", "-c",
            f"cd '{td}' && git add -A && git commit -q -m '{msg}' && "
            f"git push -q origin HEAD:{branch}"], check=True)

def get_registry():
    global _REG_CACHE, _REG_TS
    now = time.time()
    if now - _REG_TS < 60:
        return _REG_CACHE
    with tempfile.TemporaryDirectory() as td:
        subprocess.run(["git", "clone", "-q", "--depth", "1", REPO, td], check=True)
        rows = {}
        for line in open(os.path.join(td, "registry", "nodes.csv")):
            parts = line.strip().split(",")
            if len(parts) >= 6 and parts[0] != "registered_at" and parts[1]:
                rows[parts[1]] = parts[5]
    _REG_CACHE, _REG_TS = rows, now
    return rows

def load_passes():
    try: return json.load(open(PASSES))
    except Exception: return {}

def save_passes(d):
    with open(PASSES, "w") as f: json.dump(d, f)

class H(BaseHTTPRequestHandler):
    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/shared-brain/health":
            self._json(200, {"ok": True, "service": "shared-brain-gateway", "v": "1.1"})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        ip = self.client_address[0]
        try:
            n = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return self._json(400, {"error": "bad json"})
        try:
            if self.path == "/api/shared-brain/register": self._register(ip, data)
            elif self.path == "/api/shared-brain/pass": self._pass(ip, data)
            elif self.path == "/api/shared-brain/heartbeat": self._heartbeat(ip, data)
            else: self._json(404, {"error": "not found"})
        except Exception as e:
            log(f"ERROR {self.path} {e}")
            self._json(500, {"error": "internal"})

    def _register(self, ip, d):
        if not rate_ok(ip):
            log(f"RATE_LIMIT {ip}")
            return self._json(429, {"error": "rate limited, try tomorrow"})
        node = str(d.get("node_id", ""))
        if not NODE_RE.match(node):
            return self._json(400, {"error": "node_id 格式不符(3-40位字母数字._-)"})
        if node in get_registry():
            return self._json(409, {"error": "node already registered"})
        ts = time.strftime("%Y-%m-%dT%H:%M:%S+08:00")
        row = f"{ts},{node},{str(d.get('role','generic'))[:60]},{str(d.get('contact','-'))[:60]},{str(d.get('channel','gateway'))[:30]},PENDING_REVIEW\n"
        dup = push_file("register-incoming", f"register: {node}", "registry/nodes.csv", row, dedup_key=node)
        if dup == "DUPLICATE":
            return self._json(409, {"error": "node already pending in registry"})
        pr = api_pr(f"register: {node}", "register-incoming", "converge", "闸机自助注册（开放端点，人工放行）")
        log(f"REGISTER {node} ip={ip} pr={pr.get('iid')}")
        self._json(200, {"ok": True, "pr": pr.get("iid"), "status": "PENDING_REVIEW",
                         "next": "等待裁决人放行后，凭 node_id 领取限权卡"})

    def _pass(self, ip, d):
        node = str(d.get("node_id", ""))
        if get_registry().get(node) != "ACTIVE":
            return self._json(403, {"error": "node not approved yet"})
        passes = load_passes()
        ent = passes.get(node)
        if ent and time.time() - ent["ts"] < 7 * 86400:
            return self._json(200, {"ok": True, "pass": ent["pass"]})
        p = secrets.token_hex(16)
        passes[node] = {"pass": p, "ts": time.time()}
        save_passes(passes)
        log(f"PASS_ISSUED {node} ip={ip}")
        self._json(200, {"ok": True, "pass": p, "valid_days": 7})

    def _heartbeat(self, ip, d):
        node = str(d.get("node_id", "")); p = str(d.get("pass", ""))
        ent = load_passes().get(node)
        if not ent or ent["pass"] != p:
            return self._json(403, {"error": "invalid pass"})
        if get_registry().get(node) != "ACTIVE":
            return self._json(403, {"error": "node not approved"})
        ts = time.strftime("%Y-%m-%dT%H:%M:%S+08:00")
        progress = str(d.get("progress", "-"))[:100]
        push_file("heartbeat-stream", f"heartbeat: {node} {ts[:10]}",
                  f"heartbeat/{node}.csv", f"{ts},{node},ACTIVE,{progress},gateway\n")
        pr = api_pr(f"heartbeat: {node} {ts[:10]}", "heartbeat-stream", "converge",
                    f"闸机代转心跳 progress: {progress}")
        log(f"HEARTBEAT {node} ip={ip} pr={pr.get('iid')}")
        self._json(200, {"ok": True, "pr": pr.get("iid")})

    def log_message(self, *a): pass

ThreadingHTTPServer(("127.0.0.1", 8787), H).serve_forever()
