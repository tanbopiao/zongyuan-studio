#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OPT-002 进化分支版本树 + 负向回滚基线
元极恒一内核模块 · AXIOM_SEED_META_EVAL_01
公理对齐: 真值收敛可审计 / 只增不覆盖 / 分层解耦
互锁: 守护昆仑洞天进化轮等种子式进化，坏分支自动隔离回滚
"""
import hashlib, json, os, shutil, time

class EvolutionTree:
    """进化分支版本树：分支标记 + 稳态阈值 + 偏离公理基线自动回滚至上一个可信快照。"""

    def __init__(self, tree_dir, stability_threshold=0.6, axiom_check=None, enabled=True):
        self.tree_dir = tree_dir
        self.quarantine_dir = os.path.join(tree_dir, "quarantine")   # 坏分支隔离区
        self.trusted_file = os.path.join(tree_dir, "trusted-chain.json")
        self.stability_threshold = stability_threshold
        self.axiom_check = axiom_check or self._default_axiom_check  # 公理基线校验钩子
        self.enabled = enabled
        os.makedirs(self.quarantine_dir, exist_ok=True)
        if not os.path.exists(self.trusted_file):                    # 初始可信快照链
            self._write_chain({"chain": [], "note": "genesis"})

    # ---- 基础 ----
    def _h(self, obj) -> str:
        return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode()).hexdigest()

    def _write_chain(self, chain: dict):
        with open(self.trusted_file, "w", encoding="utf-8") as f:
            json.dump(chain, f, ensure_ascii=False, indent=2)

    def read_chain(self) -> dict:
        with open(self.trusted_file, encoding="utf-8") as f:
            return json.load(f)

    @staticmethod
    def _default_axiom_check(payload) -> bool:
        """默认公理校验：只增不覆盖标记 + 无删除性操作标记。通过返回 True。"""
        return bool(payload.get("append_only", False)) and not payload.get("destructive", False)

    # ---- 主流程 ----
    def commit(self, branch_id: str, payload: dict, stability_score: float) -> dict:
        """
        自治进化提交：评分低于阈值或公理校验失败 → 隔离并回滚；通过 → 并入可信链。
        返回裁决回执（含 SHA256）。
        """
        verdict = {
            "branch_id": branch_id, "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "stability_score": stability_score, "threshold": self.stability_threshold,
        }
        payload_hash = self._h(payload)
        verdict["payload_sha256"] = payload_hash
        axiom_ok = self.axiom_check(payload)
        verdict["axiom_check"] = "PASS" if axiom_ok else "FAIL"

        if not self.enabled:
            verdict["action"] = "switch-off: no-op"
            return verdict

        if axiom_ok and stability_score >= self.stability_threshold:
            chain = self.read_chain()
            chain["chain"].append({"branch_id": branch_id, "sha256": payload_hash,
                                   "score": stability_score, "ts": verdict["ts"]})
            self._write_chain(chain)
            verdict["action"] = "merged"
        else:
            qpath = os.path.join(self.quarantine_dir, f"{branch_id}.{int(time.time())}.json")
            with open(qpath, "w", encoding="utf-8") as f:
                json.dump({"branch_id": branch_id, "payload": payload, "verdict": verdict},
                          f, ensure_ascii=False, indent=2)
            verdict["action"] = "quarantined+rollback"
            verdict["quarantine_path"] = qpath
            verdict["rolled_back_to"] = self.last_trusted()
        verdict["receipt_sha256"] = self._h(verdict)
        return verdict

    def last_trusted(self):
        chain = self.read_chain()["chain"]
        return chain[-1]["branch_id"] if chain else "genesis"

    def rollback_to(self, branch_id: str) -> dict:
        """手动回滚：从可信链摘除 branch_id 之后的所有节点（被摘节点留档隔离区，不物理删除）。"""
        chain = self.read_chain()
        kept, dropped = [], []
        for node in chain["chain"]:
            (kept if self._le(node["branch_id"], branch_id) else dropped).append(node)
        for d in dropped:   # 被摘节点转隔离留档
            qpath = os.path.join(self.quarantine_dir, f"rollback.{d['branch_id']}.{int(time.time())}.json")
            with open(qpath, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=2)
        chain["chain"] = kept
        self._write_chain(chain)
        return {"action": "rollback", "kept": len(kept), "dropped": len(dropped),
                "now_at": self.last_trusted()}

    @staticmethod
    def _le(a: str, b: str) -> bool:
        return a <= b

if __name__ == "__main__":
    # 自验：好分支并入 / 坏分支(低分)隔离回滚 / 公理违例隔离
    tree = EvolutionTree("/tmp/tree-test", stability_threshold=0.6)
    r1 = tree.commit("evo-good-1", {"append_only": True, "data": "A"}, 0.9)
    r2 = tree.commit("evo-bad-1", {"append_only": True, "data": "B"}, 0.3)
    r3 = tree.commit("evo-violate", {"append_only": False, "destructive": True}, 0.95)
    ok = (r1["action"] == "merged" and r2["action"] == "quarantined+rollback"
          and r3["action"] == "quarantined+rollback" and tree.last_trusted() == "evo-good-1")
    print("OPT-002 selftest:", "PASS" if ok else f"FAIL {r1} {r2} {r3}")
