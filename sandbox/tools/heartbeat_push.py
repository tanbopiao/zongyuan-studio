#!/usr/bin/env python3
"""heartbeat_push.py — 节点心跳推送标准件 v1.0
用法：节点 cron 每日一次：
  ATOMGIT_TOKEN=<节点令牌> NODE_ID=<登记名> NODE_STATUS=ACTIVE python3 heartbeat_push.py
行为：向中枢 heartbeat-stream 分支的 heartbeat/<节点>.csv 追加一行心跳，
再自动开评审单（不自动合并，符合契约模式B）。
纪律：令牌走环境变量，不落盘、不入参历史。
"""
import json, os, sys, time, urllib.request, subprocess, tempfile

HUB = "https://atomgit.com/zongyuangen/shared-brain.git"
API = "https://atomgit.com/api/v5/repos/zongyuangen/shared-brain"
TOKEN = os.environ.get("ATOMGIT_TOKEN", "")
NODE = os.environ.get("NODE_ID", "")
STATUS = os.environ.get("NODE_STATUS", "ACTIVE")
PROGRESS = os.environ.get("NODE_PROGRESS", "")[:100]
BRANCH = "heartbeat-stream"

def api(path, method="POST", data=None):
    req = urllib.request.Request(API + path, method=method,
        data=json.dumps(data or {}).encode(),
        headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=25).read())

def sh(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout

def main():
    if not (TOKEN and NODE):
        print("ENV_MISSING ATOMGIT_TOKEN/NODE_ID"); return
    ts = time.strftime("%Y-%m-%dT%H:%M:%S+08:00")
    with tempfile.TemporaryDirectory() as td:
        env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
        url = HUB.replace("https://", f"https://zongyuangen:{TOKEN}@")
        sh("git", "clone", "-q", "--single-branch", "-b", BRANCH, url, td, env=env) \
            if subprocess.call(["git","ls-remote","--heads",url,BRANCH],env=env,capture_output=True)==0 \
            else None
        os.chdir(td)
        line = f'{ts},{NODE},{STATUS},{PROGRESS or "-"},{os.environ.get("NODE_SOURCE","generic")}\n'
        path = os.path.join("heartbeat", f"{NODE}.csv")
        os.makedirs("heartbeat", exist_ok=True)
        if os.path.exists(path):
            last = open(path).read().strip().splitlines()[-1].split(",")[0] if open(path).read().strip() else ""
            if last == ts[:10] + "T" and ts[:10] in last:
                pass
        with open(path, "a") as f: f.write(line)
        cfg = f"user.name={NODE}\nuser.email={NODE}@nodes.shared-brain\n"
        subprocess.run(["git","config","--local",*cfg.strip().split("\n")[0].split("=")],capture_output=True)
        subprocess.run(["bash","-c",f"git config user.name '{NODE}' && git config user.email '{NODE}@nodes.shared-brain'"],check=True)
        sh("git","add","-A"); sh("git","commit","-q",f"-m heartbeat: {NODE} {ts[:10]}") \
            if subprocess.call(["git","diff","--cached","--quiet"])!=0 else None
        sh("git","push","-q","origin","HEAD:"+BRANCH)
        api("/pulls", data={"title":f"heartbeat: {NODE} {ts[:10]}","head":BRANCH,"base":"converge",
             "body":f"节点心跳例行批次（自动发起，人工放行）。progress: {PROGRESS or '-'}"})
        print("HEARTBEAT_SENT", NODE, ts)

main()
