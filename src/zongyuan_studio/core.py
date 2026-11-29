"""展示工作室：清单投影算子。"""
from __future__ import annotations
from typing import Any, Dict, List


def serve(assets: List[Dict[str, Any]]) -> Dict[str, Any]:
    """生成展示清单：只收有内容的实体。"""
    shown = [a for a in assets if a.get("content") or a.get("url")]
    return {"exhibits": shown, "hidden": len(assets) - len(shown)}


DISPATCH = {"serve": serve}
TOOLS_META = {"serve": {"desc": "生成展示清单（无实不张）", "schema": {"type": "object", "properties": {"assets": {"type": "array"}}, "required": ["assets"]}}}
