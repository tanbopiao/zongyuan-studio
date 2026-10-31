#!/usr/bin/env python3
"""validate_lesson.py — 经验卡候选校验器 v1.0
用法：python3 validate_lesson.py <候选卡.json> [既有卡目录]
校验：四字段非空、ID 格式、与既有卡场景去重。通过输出 PASS，否则列出问题。
"""
import json, sys, re, os, glob

def main():
    if len(sys.argv) < 2: print("FAIL 缺参数"); return
    c = json.load(open(sys.argv[1], encoding="utf-8"))
    errs = []
    for k in ("situation", "detail", "result", "reuse_domain"):
        if not str(c.get(k, "")).strip(): errs.append(f"字段缺失: {k}")
    if not re.match(r"^LESSON\.[A-Z]+\.(\d{3})(-R\d+)?$", c.get("id", "")):
        errs.append("ID 不符合 LESSON.<域>.<序号>[-Rn] 格式")
    if len(sys.argv) > 2:
        for f in glob.glob(os.path.join(sys.argv[2], "**", "*.json"), recursive=True):
            try: old = json.load(open(f, encoding="utf-8"))
            except Exception: continue
            if old.get("id") == c.get("id"): errs.append(f"ID 与既有卡重复: {f}")
            elif old.get("situation") == c.get("situation"): errs.append(f"场景与既有卡重复: {old.get('id')}")
    print("PASS" if not errs else "FAIL " + "; ".join(errs))

main()
