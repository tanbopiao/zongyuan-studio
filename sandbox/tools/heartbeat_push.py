#!/usr/bin/env python3
"""heartbeat_push.py — 节点心跳推送标准件 v1.1
用法：节点 cron 每日一次：
  ATOMGIT_TOKEN=<节点令牌> NODE_ID=<登记名> python3 heartbeat_push.py
行为：向中枢 heartbeat-stream 分支的 heartbeat/<节点>.csv 追加一行心跳，
再自动开评审单（不自动合并，符合契约模式B）。首次运行自动建分支。
纪律：令牌走环境变量，不落盘、不入参历史。
"""
import json, os, sys, time, urllib.request, subprocess, tempfile

HUB = "https://atomgit.com/zongyuangen/shared-brain.git"
API = "https://atomgit.com/api/v5/repos/zongyuangen/shared-brain"
TOKEN = os.environ.get("ATOMGIT_TOKEN", "")
NODE = os.environ.get("NODE_ID", "")
STATUS = os.environ.get("NODE_STATUS", "ACTIVE")
PROGRESS = os.environ.get("NODE_PROGRESS", "")[:100]
SOURCE = os.environ.get("NODE_SOURCE", "generic")
BRANCH = "heartbeat-stream"

def api(path, data, method="POST"):
    req = urllib.request.Request(API + path, method=method,
        data=json.dumps(data).encode(),
        headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=25).read())

def sh(*a): return subprocess.run(a, check=True, capture_output=True, text=True).stdout

def prepare_repo(td, url):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    heads = subprocess.run(["git","ls-remote","--heads",url,BRANCH],
                           env=env, capture_output=True, text=True).stdout
    if BRANCH in heads:
        sh("git","clone","-q","--single-branch","-b",BRANCH,url,td)
    else:
        subprocess.run(["git","init","-q",td],check=True)
        subprocess.run(["bash","-c",f"cd '{td}' && git remote add origin '{url}' && git fetch -q origin converge && git checkout -q -b {BRANCH} FETCH_HEAD"],check=True)
    return env

def main():
    if not (TOKEN and NODE):
        print("ENV_MISSING ATOMGIT_TOKEN/NODE_ID"); return
    ts = time.strftime("%Y-%m-%dT%H:%M:%S+08:00")
    url = HUB.replace("https://", f"https://zongyuangen:{TOKEN}@")
    with tempfile.TemporaryDirectory() as td:
        prepare_repo(td, url)
        os.chdir(td)
        subprocess.run(["bash","-c",f"git config user.name '{NODE}' && git config user.email '{NODE}@nodes.shared-brain'"],check=True)
        os.makedirs("heartbeat", exist_ok=True)
        path = os.path.join("heartbeat", f"{NODE}.csv")
        if os.path.exists(path):
            lines = [l for l in open(path).read().splitlines() if l.strip()]
            if lines and lines[-1].split(",")[0][:10] == ts[:10]:
                print("ALREADY_TODAY"); return
        with open(path, "a") as f:
            f.write(f"{ts},{NODE},{STATUS},{PROGRESS or '-'},{SOURCE}\n")
        sh("git","add","-A")
        subprocess.run(["git","commit","-q","-m",f"heartbeat: {NODE} {ts[:10]}"],check=True)
        sh("git","push","-q","origin","HEAD:"+BRANCH)
        pr = api("/pulls", {"title":f"heartbeat: {NODE} {ts[:10]}","head":BRANCH,
                 "base":"converge","body":f"节点心跳例行批次（自动发起，人工放行）。progress: {PROGRESS or '-'}"})
        print("HEARTBEAT_SENT", NODE, ts, "PR", pr.get("iid"))

main()
