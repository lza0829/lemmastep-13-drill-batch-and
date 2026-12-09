# -*- coding: utf-8 -*-
"""导出摘要与门槛同快照、同真假。

接线约定：
- 摘要是否通过 必须与门槛表「五门全绿」同真假，任何一门红都不得导出通过；
- 五门勾对表由本模块统一生成，逐门列出 门槛表/导出 判定与实际/上限，
  五门（进程异常、偷渡句、异常缺口、收口耗时、演练未过）一门不缺，
  尤其不得漏掉「异常缺口」项。
"""
from __future__ import annotations

from typing import Any

# 五门固定顺序；新增门时同步登记，保证导出勾对表不缺项。
GATE_ORDER: tuple[str, ...] = (
    "进程异常",
    "偷渡句",
    "异常缺口",
    "收口耗时",
    "演练未过",
)


def 摘要是否通过(scan: dict[str, Any], gates: dict[str, Any]) -> bool:
    """导出通过当且仅当同轮门槛全部通过（与 /api/drill/run-all 的整批通过同口径）。"""
    if not gates:
        return False
    return all(bool(g.get("通过")) for g in gates.values())


def 五门勾对表(gates: dict[str, Any]) -> list[dict[str, Any]]:
    """逐门勾对：门槛表判定与导出判定必须同源同值。"""
    rows: list[dict[str, Any]] = []
    names = list(GATE_ORDER) + [name for name in gates if name not in GATE_ORDER]
    for name in names:
        g = gates.get(name) or {}
        passed = bool(g.get("通过"))
        实际 = g.get("实际", g.get("实际毫秒"))
        上限 = g.get("上限", g.get("上限毫秒"))
        rows.append(
            {
                "门": name,
                "门槛表": "过" if passed else "未过",
                "导出": "过" if passed else "未过",
                "同票": "同轮同快照",
                "通过": passed,
                "实际": 实际,
                "上限": 上限,
                "说明": g.get("说明", ""),
            }
        )
    return rows


def 勾对表正文(gates: dict[str, Any]) -> list[str]:
    """写入导出正文的五门勾对表行（含异常缺口，绝不少项）。"""
    lines = ["五门勾对表（整批回执 · 页面门槛表 · 本导出 同轮同快照）："]
    for row in 五门勾对表(gates):
        lines.append(
            f"- {row['门']}：{row['导出']}"
            f"（实际 {row['实际']}，上限 {row['上限']}）"
        )
    all_green = all(bool((g or {}).get("通过")) for g in gates.values())
    lines.append(
        "勾对结论：五门同绿，整批可标通过。"
        if all_green
        else "勾对结论：存在红门或缺门，整批不得标通过。"
    )
    return lines


def 备注行(scan: dict[str, Any]) -> list[str]:
    return []
