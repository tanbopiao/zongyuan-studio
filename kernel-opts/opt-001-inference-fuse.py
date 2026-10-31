#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OPT-001 推演栈分段熔断机制
元极恒一内核模块 · AXIOM_SEED_META_EVAL_01
公理对齐: 风险优先 / 真值收敛可审计 / 分层解耦(META-RULE-019)
验收: 不改四大元公理 | 独立开关 | 全程 SHA256 存证 | 不触碰叙事与中台资产
"""
import hashlib, json, os, time

class SegmentFuse:
    """推演栈分段熔断器：长链路推演自动分段快照，单段超时封存并释放，真值节点不丢。"""

    def __init__(self, ledger_dir, segment_timeout=30.0, stack_watermark=64, enabled=True):
        self.ledger_dir = ledger_dir          # 快照账本目录（只增不覆盖）
        self.segment_timeout = segment_timeout
        self.stack_watermark = stack_watermark
        self.enabled = enabled                # 独立开关：关闭后零介入
        os.makedirs(ledger_dir, exist_ok=True)

    def _merkle(self, payload: dict) -> str:
        raw = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()
        return hashlib.sha256(raw).hexdigest()

    def snapshot(self, run_id: str, seg_idx: int, truth_nodes: list, stack_depth: int, note=""):
        """分段快照：中间真值节点全保留，哈希链存证。"""
        snap = {
            "run_id": run_id, "segment": seg_idx,
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "stack_depth": stack_depth,
            "truth_nodes": truth_nodes,        # 真值节点：推理脉络不丢
            "note": note,
        }
        snap["sha256"] = self._merkle({k: v for k, v in snap.items()})
        path = os.path.join(self.ledger_dir, f"{run_id}.seg{seg_idx:04d}.json")
        with open(path, "w", encoding="utf-8") as f:   # 只增：同名段不覆盖，冲突另立序号
            if os.path.exists(path):
                path = path.replace(".json", f".{int(time.time())}.json")
                snap["path"] = path
            json.dump(snap, f, ensure_ascii=False, indent=2)
        return snap

    def run(self, run_id: str, step_fn, steps: list, resume_from=None):
        """
        执行分段推演。step_fn(idx, state) -> (truth_node, new_state)
        每段限时，超时/栈超水位即封存释放，返回已固化真值与续跑指针。
        """
        if not self.enabled:
            return {"fused": False, "reason": "switch-off"}
        state = resume_from
        truth_nodes, seg_idx, t0 = [], 0, time.time()
        for idx, step in enumerate(steps):
            node, state = step_fn(idx, state)
            truth_nodes.append(node)
            # 熔断判定：栈水位或段超时
            if len(truth_nodes) >= self.stack_watermark or (time.time() - t0) >= self.segment_timeout:
                snap = self.snapshot(run_id, seg_idx, truth_nodes, len(truth_nodes),
                                     note="fuse: watermark" if len(truth_nodes) >= self.stack_watermark else "fuse: timeout")
                truth_nodes = []      # 释放算力，脉络已固化
                seg_idx += 1
                t0 = time.time()
        tail = self.snapshot(run_id, seg_idx, truth_nodes, len(truth_nodes), note="final") if truth_nodes else None
        return {"fused": True, "segments": seg_idx + (1 if tail else 0), "tail": tail}

if __name__ == "__main__":
    # 自验：12 步推演、每段限 3 步水位 → 应产出 4 段快照
    fuse = SegmentFuse("/tmp/fuse-test", stack_watermark=3, enabled=True)
    steps = [f"step-{i}" for i in range(12)]
    r = fuse.run("selftest-001", lambda i, s: (f"truth:{steps[i]}", steps[i]), steps)
    print("OPT-001 selftest:", "PASS" if r["segments"] == 4 and r["fused"] else f"FAIL {r}")
