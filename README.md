# zongyuan-studio 展示工作室 · zongyuan-studio

> 铭文：有实方显，无实不张

## 逻辑本体

展示体：只展示已存在的实体（仓库、算子、成果），无实不张；展示清单即资产清单的投影。

## 架构

```
src/zongyuan_studio/core.py   # 核心算子
mcp_server.py # MCP stdio 服务入口
tests/test_core.py
```

## 算子注册

- `studio.serve.v1`

## 用法

```
python3 mcp_server.py（stdio）
```
