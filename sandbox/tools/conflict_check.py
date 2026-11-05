#!/usr/bin/env python3
"""conflict_check.py — 经验卡冲突/重复体检 v1.0
用法：
  独立：python3 conflict_check.py --cards-dir <库目录> --candidate <卡.json> [--threshold 0.55]
  库内：from conflict_check import scan  （lesson_draft_hook 推送前调用）
规则（v1 保守启发式，宁可误报不漏报）：同/近域 + 文本相似度超阈值 → 标记"疑似重复或冲突，需人工比对"。
语义级对立判断留给裁决人，本脚本只负责亮灯。
"""
import json, os, glob
from difflib import SequenceMatcher

def _norm(c):
    return ((c.get("situation","") + " " + c.get("detail","")).strip())

def _near_domain(a, b):
    a, b = (a or "").lower(), (b or "").lower()
    return bool(a) and bool(b) and (a in b or b in a)

def scan(candidate, existing, threshold=0.55):
    hits = []
    ctext = _norm(candidate)
    for old in existing:
        if old.get("id") == candidate.get("id"): continue
        if not _near_domain(candidate.get("reuse_domain"), old.get("reuse_domain")): continue
        score = SequenceMatcher(None, ctext, _norm(old)).ratio()
        if score >= threshold:
            hits.append({"similar_to": old.get("id"), "score": round(score, 3)})
    return hits

def load_cards(cards_dir):
    cards = []
    for p in glob.glob(os.path.join(cards_dir, "**", "*.json"), recursive=True):
        try: cards.append(json.load(open(p, encoding="utf-8")))
        except Exception: pass
    return cards

def report(candidate, existing, threshold=0.55):
    hits = scan(candidate, existing, threshold)
    if not hits: return None
    top = max(h["score"] for h in hits)
    return {"candidate": candidate.get("id"), "suspects": hits,
            "verdict": "SUSPECT_CONFLICT", "top_score": top}

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--cards-dir", required=True)
    ap.add_argument("--candidate", required=True, help="候选卡 json 文件")
    ap.add_argument("--threshold", type=float, default=0.55)
    a = ap.parse_args()
    cand = json.load(open(a.candidate, encoding="utf-8"))
    r = report(cand, load_cards(a.cards_dir), a.threshold)
    print(json.dumps(r or {"candidate": cand.get("id"), "verdict": "CLEAN"}, ensure_ascii=False, indent=1))
