#!/usr/bin/env bash
# 共享大脑节点自举 v1.0 —— 任何节点一条命令完成接入准备
# 用法：git clone https://atomgit.com/zongyuangen/shared-brain.git && bash shared-brain/bootstrap.sh
set -e
DEST="$(cd "$(dirname "$0")" && pwd)/node-workspace"
mkdir -p "$DEST"
echo "== [1/3] 体系规范 =="
echo "  先读 GOVERNANCE.md（总纲）：六公理、行为红线、AI五步学习协议"
echo "== [2/3] 拉取钩子（免令牌，30分钟自动同步经验卡） =="
CRON_LINE="*/30 * * * * /usr/bin/python3 $(pwd)/sandbox/tools/lesson_pull_hook.py >> $DEST/lesson_pull.log 2>&1"
# 拉取钩子依赖中枢发布点，仓内副本兜底
python3 sandbox/tools/lesson_pull_hook.py 2>/dev/null || echo "  （中枢发布点暂不可达，节点侧稍后重试）"
( crontab -l 2>/dev/null | grep -v lesson_pull_hook; echo "$CRON_LINE" ) | crontab - && echo "  cron 已挂载"
echo "== [3/3] 待节点自配 =="
echo "  1) 在 rule/nodes.md 登记节点名（找裁决人或提评审单）"
echo "  2) 领牌：注册放行后凭 node_id 向裁决人领取节点专属令牌（网关按节点发牌制，2026-11-21 起），写入本地凭据库；心跳配置见 sandbox/tools/heartbeat_push.py 头部说明"
echo "  3) 进化轮收尾对接炼卡：见 sandbox/tools/README-lesson-draft.md"
echo "== 自举完成 =="
