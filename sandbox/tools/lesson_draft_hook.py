#!/usr/bin/env python3
"""lesson_draft_hook.py — 进化轮炼卡产出端标准件 v1.0
用法（进化轮收尾时调用一次）：
  python3 lesson_draft_hook.py \
    --id LESSON.<域>.<序号> --situation "场景" --detail "细节" \
    --result "结果" --domain "复用域" [--node 节点名] [--push]
行为：
  1. 按四字段生成候选卡，先用 validate_lesson 同规则自检，不合格直接拒绝并退出（不产垃圾）。
  2. 合格卡按内容指纹幂等追加到本地 staging（lessons-draft-stage.jsonl）。
  3. 带 --push 且配置了 ATOMGIT_TOKEN 时：staging 攒满 3 张或最旧超 24 小时，
     整批推到 draft-<node> 候补分支并自动开评审单（不自动合并，符合契约模式B）。
纪律：令牌走环境变量 ATOMGIT_TOKEN，不落盘不入历史。
"""
import json, os, sys, time, hashlib, argparse, urllib.request, subprocess, tempfile

HUB = "https://atomgit.com/zongyuangen/shared-brain.git"
API = "https://atomgit.com/api/v5/repos/zongyuangen/shared-brain"
HERE = os.path.dirname(os.path.abspath(__file__))
STAGE = os.path.join(HERE, "lessons-draft-stage.jsonl")
BATCH_MAX, BATCH_HOURS = 3, 24

def api(token, path, data, method="POST"):
    req = urllib.request.Request(API + path, method=method, data=json.dumps(data).encode(),
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=25).read())

def validate(card):
    errs = []
    for k in ("situation", "detail", "result", "reuse_domain"):
        if not str(card.get(k, "")).strip(): errs.append(f"字段缺失:{k}")
    if not __import__("re").match(r"^LESSON\.[A-Z]+\.\d{3}(-R\d+)?$", card.get("id", "")):
        errs.append("ID格式不符 LESSON.<域>.<序号>")
    return errs

def sh(*a): return subprocess.run(a, check=True, capture_output=True, text=True).stdout

def push_batch(node, token):
    if not os.path.exists(STAGE): print("EMPTY_STAGE"); return
    cards = [json.loads(l) for l in open(STAGE, encoding="utf-8") if l.strip()]
    if not cards: print("EMPTY_STAGE"); return
    oldest = min(c["_ts"] for c in cards)
    due = len(cards) >= BATCH_MAX or (time.time() - oldest) > BATCH_HOURS * 3600
    if not due: print(f"STAGED {len(cards)} (未满批次)"); return
    fp = {c["fingerprint"] for c in cards}
    with tempfile.TemporaryDirectory() as td:
        env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
        url = HUB.replace("https://", f"https://zongyuangen:{token}@")
        subprocess.call(["git","ls-remote","--heads",url,f"draft-{node}"],env=env,capture_output=True)==0 and \
            subprocess.run(["git","clone","-q","--single-branch","-b",f"draft-{node}",url,td],env=env,capture_output=True)
        os.chdir(td)
        subprocess.run(["bash","-c",f"git config user.name '{node}' && git config user.email '{node}@nodes.shared-brain'"])
        os.makedirs("sandbox/lessons-incoming", exist_ok=True)
        for c in cards:
            c.pop("_ts", None); c.pop("fingerprint", None)
            json.dump(c, open(f"sandbox/lessons-incoming/{c['id']}.json","w",encoding="utf-8"), ensure_ascii=False, indent=2)
        sh("git","add","-A")
        if subprocess.call(["git","diff","--cached","--quiet"])==0: print("NOTHING_NEW"); return
        subprocess.run(["git","commit","-q","-m",f"lessons: {node} 批次 {len(cards)} 张候选卡"],check=True)
        sh("git","push","-q","origin","HEAD:"+f"draft-{node}")
        pr = api(token, "/pulls", {"title":f"经验卡批次：{node} {len(cards)} 张","head":f"draft-{node}",
              "base":"converge","body":"炼卡流水线自动发起（模式B），待人工放行。"})
        for c in cards: pass
        open(STAGE,"w").close()
        print("PR_OPENED", pr.get("iid"))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True); ap.add_argument("--situation", required=True)
    ap.add_argument("--detail", required=True); ap.add_argument("--result", required=True)
    ap.add_argument("--domain", dest="reuse_domain", required=True)
    ap.add_argument("--node", default=os.environ.get("NODE_ID","generic"))
    ap.add_argument("--push", action="store_true")
    a = ap.parse_args()
    card = {"id":a.id,"situation":a.situation,"detail":a.detail,"result":a.result,
            "reuse_domain":a.reuse_domain}
    errs = validate(card)
    if errs: print("REJECTED:", "; ".join(errs)); sys.exit(1)
    fp = hashlib.sha256(json.dumps(card, sort_keys=True).encode()).hexdigest()[:16]
    seen = [json.loads(l)["fingerprint"] for l in (open(STAGE, encoding="utf-8") if os.path.exists(STAGE) else []) if l.strip()]
    if fp in seen: print("DUPLICATE_SKIP"); return
    card["_ts"] = time.time(); card["fingerprint"] = fp
    with open(STAGE, "a", encoding="utf-8") as f: f.write(json.dumps(card, ensure_ascii=False)+"\n")
    print("STAGED", a.id)
    if a.push and os.environ.get("ATOMGIT_TOKEN"):
        push_batch(a.node, os.environ["ATOMGIT_TOKEN"])

main()
