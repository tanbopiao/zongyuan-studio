#!/usr/bin/env python3
"""lesson_pull_hook.py — 经验卡拉取钩子（节点侧标准件，v1.1）
用法：任意节点 cron 挂载（建议 30 分钟一次）。
新增 v1.1：同目录放 lessons.subs（一行一个领域关键词，# 开头为注释）即按域订阅，
只保留命中的经验卡；文件不存在或为空 = 全量订阅（v1.0 行为）。
幂等：bundle_id 未变则零写入。
"""
import json, os, time, urllib.request

PULL_URL = "https://www.huodouai.com/_zongyuan-assets/lessons/lessons-bundle-20261031.json"
BASE = os.path.dirname(os.path.abspath(__file__))
LOCAL_DIR = os.path.join(BASE, "lessons")
SUBS_FILE = os.path.join(BASE, "lessons.subs")
STATE = os.path.join(BASE, ".lesson_pull_state.json")

def load_subs():
    if not os.path.exists(SUBS_FILE): return []
    return [l.strip() for l in open(SUBS_FILE, encoding="utf-8")
            if l.strip() and not l.strip().startswith("#")]

def hit(domain, subs):
    d = (domain or "").lower()
    return any(s.lower() in d or d in s.lower() for s in subs)

def main():
    os.makedirs(LOCAL_DIR, exist_ok=True)
    subs = load_subs()
    try:
        req = urllib.request.Request(PULL_URL, headers={"User-Agent": "lesson-pull-hook/1.1"})
        data = json.loads(urllib.request.urlopen(req, timeout=25).read())
    except Exception as e:
        print(time.strftime("%F %T"), "PULL_ERR", str(e)[:100]); return
    bid = data.get("bundle_id", "?")
    prev = ""
    if os.path.exists(STATE):
        try: prev = json.load(open(STATE)).get("bundle_id", "")
        except Exception: pass
    if bid == prev:
        print(time.strftime("%F %T"), "UNCHANGED", bid); return
    if subs:
        before = len(data.get("cards", []))
        data["cards"] = [c for c in data.get("cards", []) if hit(c.get("reuse_domain"), subs)]
        note = "filtered %d->%d (subs=%d)" % (before, len(data["cards"]), len(subs))
    else:
        note = "full"
    out = os.path.join(LOCAL_DIR, bid + ".json")
    json.dump(data, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({"bundle_id": bid, "pulled_at": time.strftime("%F %T"), "subs": len(subs),
               "cards": len(data.get("cards", []))}, open(STATE, "w"))
    print(time.strftime("%F %T"), "UPDATED", bid, "cards=%d" % len(data.get("cards", [])), note)

main()
