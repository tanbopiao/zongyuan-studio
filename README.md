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

---

<!-- daotong-oss -->
## Open Source · 开源信息

**English**: 展示工作室 (zongyuan-studio) — part of the ZONGYUAN Daotong operator suite. 展示体：只展示已存在的实体；展示清单即资产清单的投影。 Ships with a zero-dependency MCP server (stdio JSON-RPC 2.0).

- **License / 许可证**: MIT
- **快速开始 / Quick Start**: `python3 mcp_server.py`（MCP stdio：initialize → tools/list → tools/call，无外部依赖）
- **算子 / Operators**: `studio.serve.v1`
- **MCP 工具 / Tools**: `serve`
- **关键词 / Keywords**: 道统、宗源、MCP、Model-Context-Protocol、AI-Agent、算子、ZONGYUAN、zongyuan-studio、展示工作室
- **总目录 / Catalog**: https://www.huodouai.com/daotong/ ｜ [机器可读目录](https://www.huodouai.com/daotong/daotong-catalog.json) ｜ [Agent 入口](https://www.huodouai.com/daotong/llms.txt)
- **仓库 / Repos**: https://gitcode.com/zongyuangen/zongyuan-studio · https://atomgit.com/zongyuangen/zongyuan-studio
