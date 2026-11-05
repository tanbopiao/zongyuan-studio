# AxiomGate 围栏服务云端部署包 V1.0（宗源 2026-11-01 拍板）

## 内容
- cloud/axiomgate/：server.py（四端点 HTTP 壳）、core.py（裁决内核+规则锁+审计链）、rules.json（锁定规则）、axiomgate.service（systemd 常驻单元，崩溃 5 秒自动拉起、开机自启）
- cloud/deploy.sh：幂等部署脚本（复制→注册服务→重启→健康自检）

## 部署位置与验收
- 目标：宗源根 VM /opt/zongyuan-root/axiomgate，端口 127.0.0.1:18060
- 验收：`curl http://127.0.0.1:18060/v1/health` 返回 status UP 且 rules_locked true
- 回滚：systemctl stop axiomgate && rm -rf /opt/zongyuan-root/axiomgate

## 证据边界
- 本包由沙箱侧组装，V0.1 验收自测 8/8 通过；服务器侧执行 deploy.sh 后以 health 回执为准。
- 规则锁与审计链随包迁移；沙箱侧实例在云端验收通过后退役。
