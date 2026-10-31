# 节点心跳台账
- 各节点按期追加一行：timestamp | node_id | status(ACTIVE/LAGGING/OFFLINE) | progress(一句话) | source(所在环境)
- 频率建议：常驻节点每日一条；任务节点每闭环一条。追加走候补分支→评审合并（与契约一致）。
- 判定：超 72 小时无心跳的节点标记 OFFLINE，由下次整理时登记，不自动改历史行。
