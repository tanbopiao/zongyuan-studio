#!/usr/bin/env python3
"""register_node.py — 节点自助注册标准件 v1.0
用法：
  ATOMGIT_TOKEN=<令牌> NODE_ID=<节点名> ROLE=<角色> [CONTACT=<联系方式>] [CHANNEL=<通道>] python3 register_node.py
行为：向 registry/nodes.csv 追加一行注册记录，推送 register-incoming 分支并自动开评审单。
人工放行后正式在册。幂等：同名节点已在册则跳过。令牌不落盘。
"""
import json, os, sys, time, subprocess, tempfile, urllib.request

HUB = "https://atomgit.com/zongyuangen/shared-brain.git"
API = "https://atomgit.com/api/v5/repos/zongyuangen/shared-brain"
TOKEN, NODE = os.environ.get("ATOMGIT_TOKEN",""), os.environ.get("NODE_ID","")
ROLE = os.environ.get("ROLE","generic")[:60]
CONTACT = os.environ.get("CONTACT","-")[:60]
CHANNEL = os.environ.get("CHANNEL","git")[:30]
BRANCH = "register-incoming"

def sh(*a): return subprocess.run(a, check=True, capture_output=True, text=True).stdout

def main():
    if not (TOKEN and NODE): print("ENV_MISSING ATOMGIT_TOKEN/NODE_ID"); return
    url = HUB.replace("https://", f"https://zongyuangen:{TOKEN}@")
    with tempfile.TemporaryDirectory() as td:
        env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
        subprocess.run(["git","clone","-q",HUB,td],env=env,check=True)
        os.chdir(td)
        heads = sh("git","ls-remote","--heads",url,BRANCH)
        if BRANCH in heads: sh("git","fetch","-q","origin",BRANCH)
        else: sh("git","fetch","-q","origin","converge")
        base = "FETCH_HEAD" if BRANCH not in heads else "FETCH_HEAD"
        subprocess.run(["git","checkout","-q","-b",BRANCH,base],check=True)
        os.makedirs("registry", exist_ok=True)
        path = "registry/nodes.csv"
        if not os.path.exists(path):
            open(path,"w").write("registered_at,node_id,role,contact,channel,status\n")
        rows = [l.split(",")[1] for l in open(path).read().splitlines()[1:] if l.strip()]
        if NODE in rows: print("ALREADY_REGISTERED"); return
        ts = time.strftime("%Y-%m-%dT%H:%M:%S+08:00")
        with open(path,"a") as f:
            f.write(f"{ts},{NODE},{ROLE},{CONTACT},{CHANNEL},PENDING_REVIEW\n")
        sh("git","add","-A")
        subprocess.run(["git","commit","-q","-m",f"register: {NODE}"],check=True)
        sh("git","push","-q","origin","HEAD:"+BRANCH)
        req = urllib.request.Request(API+"/pulls", method="POST",
            data=json.dumps({"title":f"register: {NODE}","head":BRANCH,"base":"converge",
                "body":f"节点自助注册（自动发起，人工放行）。role: {ROLE} contact: {CONTACT} channel: {CHANNEL}"}).encode(),
            headers={"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
        pr = json.loads(urllib.request.urlopen(req,timeout=25).read())
        print("REGISTERED_SUBMITTED", NODE, "PR", pr.get("iid"))
main()
