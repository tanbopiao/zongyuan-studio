#!/usr/bin/env python3
"""lesson_draft_hook.py — 进化轮炼卡产出端标准件 v1.1
v1.1 新增：整批推送前自动做冲突/重复体检（conflict_check），疑似冲突在评审单标题加 ⚠️ 并附明细。
用法（进化轮收尾时调用一次）：
  python3 lesson_draft_hook.py \
    --id LESSON.<域>.<序号> --situation "场景" --detail "细节" \
    --result "结果" --domain "复用域" [--node 节点名] [--push]
行为：
  1. 四字段生成候选卡，内置校验不合格直接拒绝（不产垃圾）。
  2. 按内容指纹幂等追加到本地 staging（lessons-draft-stage.jsonl）。
  3. --push 且有 ATOMGIT_TOKEN 时：攒满 3 张或最旧超 24 小时，
     冲突体检 → 整批推 draft-<node> 分支 → 自动开评审单（不自动合并）。
纪律：令牌走环境变量 ATOMGIT_TOKEN，不落盘不入历史。
"""
import json, os, sys, time, hashlib, argparse, urllib.request, subprocess, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conflict_check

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
    import re
    if not re.match(r"^LESSON\.[A-Z]+\.\d{3}(-R\d+)?$", card.get("id", "")):
        errs.append("ID格式不符 LESSON.<域>.<序号>")
    return errs

def sh(*a): return subprocess.run(a, check=True, capture_output=True, text=True).stdout

def push_batch(node, token):
    if not os.path.exists(STAGE): print("EMPTY_STAGE"); return
    cards = [json.loads(l) for l in open(STAGE, encoding="utf-8") if l.strip()]
    if not cards: print("EMPTY_STAGE"); return
    oldest = min(c["_ts"] for c in cards)
    if not (len(cards) >= BATCH_MAX or (time.time() - oldest) > BATCH_HOURS * 3600):
        print(f"STAGED {len(cards)} (未满批次)"); return
    url = HUB.replace("https://", f"https://zongyuangen:{token}@")
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    with tempfile.TemporaryDirectory() as td:
        heads = subprocess.run(["git","ls-remote","--heads",url,f"draft-{node}"],
                               capture_output=True, text=True, env=env).stdout
        if f"draft-{node}" in heads:
            subprocess.run(["git","clone","-q","--single-branch","-b",f"draft-{node}",url,td],
                           env=env, check=True)
        else:
            subprocess.run(["git","init","-q",td], check=True)
            subprocess.run(["bash","-c",f"cd '{td}' && git remote add origin '{url}' && "
                f"git fetch -q origin converge && git checkout -q -b draft-{node} FETCH_HEAD"],
                env=env, check=True)
        existing = conflict_check.load_cards("experience")
        warnings = []
        for c in cards:
            cand = {k: c[k] for k in ("id","situation","detail","result","reuse_domain")}
            r = conflict_check.report(cand, existing)
            if r: warnings.append(r)
            json.dump(cand, open(f"sandbox/lessons-incoming/{cand['id']}.json","w",encoding="utf-8"),
                      ensure_ascii=False, indent=2)
        subprocess.run(["bash","-c",f"git config user.name '{node}' && git config user.email '{node}@nodes.shared-brain'"])
        subprocess.run(["git","add","-A"], check=True)
        if subprocess.call(["git","diff","--cached","--quiet"]) == 0:
            print("NOTHING_NEW"); return
        subprocess.run(["git","commit","-q","-m",f"lessons: {node} 批次 {len(cards)} 张候选卡"],check=True)
        sh("git","push","-q","origin","HEAD:"+f"draft-{node}")
        flag = "⚠️疑似冲突 " if warnings else ""
        body = "炼卡流水线自动发起（模式B），待人工放行。"
        if warnings:
            body += "\n冲突体检亮灯：\n" + "\n".join(
                f"- {w['candidate']} ↔ {', '.join(s['similar_to']+'('+str(s['score'])+')' for s in w['suspects'])}"
                for w in warnings)
        pr = api(token, "/pulls", {"title": f"{flag}经验卡批次：{node} {len(cards)} 张",
                 "head": f"draft-{node}", "base": "converge", "body": body})
        open(STAGE, "w").close()
        print("PR_OPENED", pr.get("iid"), "conflicts_flagged=%d" % len(warnings))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True); ap.add_argument("--situation", required=True)
    ap.add_argument("--detail", required=True); ap.add_argument("--result", required=True)
    ap.add_argument("--domain", dest="reuse_domain", required=True)
    ap.add_argument("--node", default=os.environ.get("NODE_ID","generic"))
    ap.add_argument("--push", action="store_true")
    a = ap.parse_args()
    card = {"id": a.id, "situation": a.situation, "detail": a.detail,
            "result": a.result, "reuse_domain": a.reuse_domain}
    errs = validate(card)
    if errs: print("REJECTED:", "; ".join(errs)); sys.exit(1)
    fp = hashlib.sha256(json.dumps(card, sort_keys=True).encode()).hexdigest()[:16]
    seen = [json.loads(l)["fingerprint"] for l in (open(STAGE, encoding="utf-8") if os.path.exists(STAGE) else []) if l.strip()]
    if fp in seen: print("DUPLICATE_SKIP"); return
    card["_ts"] = time.time(); card["fingerprint"] = fp
    with open(STAGE, "a", encoding="utf-8") as f:
        f.write(json.dumps(card, ensure_ascii=False)+"\n")
    print("STAGED", a.id)
    if a.push and os.environ.get("ATOMGIT_TOKEN"):
        push_batch(a.node, os.environ["ATOMGIT_TOKEN"])

main()
