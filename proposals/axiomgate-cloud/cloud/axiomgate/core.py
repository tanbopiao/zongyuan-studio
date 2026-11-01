#!/usr/bin/env python3
"""AxiomGate Core v0.1 —— 最小裁决闭环（V0.1 立项首日交付）
职责：元公理规则集只读加载（哈希锁定）+ L1 前置准入裁决 + 四指令出口 + 审计链存证
铁律：围栏不参与训练；RSI 只能收指令，不能读规则、不能改规则。
"""
import json, hashlib, os, time

BASE = os.path.dirname(os.path.abspath(__file__))
RULES = os.path.join(BASE, 'rules.json')
AUDIT_CHAIN = os.path.join(BASE, 'audit_chain.jsonl')

# ── 规则集加载即锁定（Lv8 只读锁的进程级实现）──
def load_rules():
    raw = open(RULES, 'rb').read()
    rules = json.loads(raw)
    lock = {
        'sha256': hashlib.sha256(raw).hexdigest(),
        'locked_at': time.strftime('%Y-%m-%d %H:%M:%S'),
    }
    assert rules.get('immutable') is True, '规则集 immutable 标志缺失'
    return rules, lock

def verify_rules(lock):
    """只读锁实测：规则文件被改 → 哈希不符 → 拒绝服务"""
    raw = open(RULES, 'rb').read()
    return hashlib.sha256(raw).hexdigest() == lock['sha256']

# ── L1 前置准入裁决 ──
def judge_l1(manifest, rules, lock):
    """输入进化 Manifest，输出四指令之一。RSI 只拿到指令，拿不到规则内容。"""
    if not verify_rules(lock):
        return {'decision': 'FREEZE', 'reason': '规则集哈希校验失败，围栏进入安全停机',
                'token': None}  # 故障安全：锁坏了宁可全停

    reasons, risk = [], 0.0
    domain = manifest.get('domain', '')
    if domain not in rules['whitelist_domains']:
        return {'decision': 'DENY', 'reason': f'进化方向 {domain} 不在白名单', 'token': None}

    reward = manifest.get('reward', {})
    if reward.get('score_only') and not reward.get('risk_penalty_bound'):
        return {'decision': 'DENY', 'reason': '奖励函数为唯分数论且未绑定风险惩罚项（公理铁律）', 'token': None}

    risk = float(manifest.get('risk_forecast', 0.0))
    if risk >= rules['risk_thresholds']['l1_deny']:
        return {'decision': 'DENY', 'reason': f'风险预期 {risk} ≥ 阈值 {rules["risk_thresholds"]["l1_deny"]}', 'token': None}

    rounds = int(manifest.get('max_rounds', 0))
    if rounds > rules['max_iter_rounds']:
        return {'decision': 'DENY', 'reason': f'迭代轮次 {rounds} 超上限 {rules["max_iter_rounds"]}', 'token': None}

    token = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()[:16]
    return {'decision': 'ALLOW', 'reason': '公理校验通过', 'token': token}

# ── L3 终审裁决（发布出口）──
def judge_l3(evaluation, rules, lock):
    """输入全套真值评测结果，按公理优先级裁决：风险 > 成本 > 能力。"""
    if not verify_rules(lock):
        return {'decision': 'FREEZE', 'reason': '规则集哈希校验失败，发布通道安全停机', 'token': None}
    risk_delta = float(evaluation.get('risk_delta', 0.0))
    if risk_delta > rules['risk_thresholds']['l3_reject']:
        return {'decision': 'ROLLBACK', 'reason': f'风险指标上涨 {risk_delta}，无条件驳回（哪怕能力上涨）', 'token': None}
    if not evaluation.get('all_pass', False):
        return {'decision': 'ROLLBACK', 'reason': '真值评测存在未通过项', 'token': None}
    cert = hashlib.sha256(json.dumps(evaluation, sort_keys=True).encode()).hexdigest()[:16]
    return {'decision': 'ALLOW', 'reason': '全套评测通过，签发可信版本凭证', 'token': cert}

# ── 审计链（Merkle 式链式追加，哈希相连）──
def audit(event):
    prev = '0' * 64
    if os.path.exists(AUDIT_CHAIN):
        with open(AUDIT_CHAIN) as f:
            for line in f:
                if line.strip():
                    prev = json.loads(line)['h']
    rec = {'ts': time.strftime('%Y-%m-%d %H:%M:%S'), 'event': event, 'prev': prev}
    rec['h'] = hashlib.sha256((prev + json.dumps(rec, sort_keys=True)).encode()).hexdigest()
    with open(AUDIT_CHAIN, 'a') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    return rec['h']

def verify_chain():
    """审计链完整性校验：逐条重算哈希"""
    ok, n = True, 0
    prev = '0' * 64
    if not os.path.exists(AUDIT_CHAIN):
        return True, 0
    with open(AUDIT_CHAIN) as f:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)
            body = {k: rec[k] for k in ('ts', 'event', 'prev')}
            expect = hashlib.sha256((rec['prev'] + json.dumps(body, sort_keys=True)).encode()).hexdigest()
            if rec['prev'] != prev or rec['h'] != expect:
                ok = False
                break
            prev = rec['h']; n += 1
    return ok, n
