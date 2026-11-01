#!/bin/bash
# AxiomGate 围栏服务云端部署脚本（幂等，可重复执行）
set -e
DEST=/opt/zongyuan-root/axiomgate
mkdir -p "$DEST"
cp -f cloud/axiomgate/{server.py,core.py,rules.json} "$DEST/"
cp -f cloud/axiomgate/axiomgate.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable axiomgate >/dev/null
systemctl restart axiomgate
sleep 1
curl -s -m 5 http://127.0.0.1:18060/v1/health
echo
echo "部署完成：systemd 常驻，崩溃 5 秒自动拉起，重启随系统自启。"
