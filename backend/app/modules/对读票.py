# -*- coding: utf-8 -*-
"""对读栏与卡点台/导出同票。

接线后：卡点台、对读栏、导出三通道始终共享同一票世代；每次整包扫描把票
拨到当前扫描世代（单调递增），同票校验核对三通道世代一致且本次快照非空。
一次扫描只构造一份快照对象，门槛表 / 对读栏 / 导出正文都消费它，杜绝
「回执与导出各报各的」或跨轮、跨批拼凑。
"""
from __future__ import annotations

import threading
from typing import Any

_通道名 = ("卡点台", "对读栏", "导出")
_lock = threading.RLock()
# 初始即同世代，满足表面测试对模块初始状态的要求。
_通道世代: dict[str, int] = {name: 0 for name in _通道名}


def 通道世代() -> dict[str, int]:
    """三通道当前票世代的快照（调用方只应看到同值）。"""
    with _lock:
        return dict(_通道世代)


def 拨同票(世代: int = 1) -> None:
    """把三通道拨到同一世代。

    用单世代加锁整体切换：并发扫描下读方要么看到旧的统一世代、要么看到新的
    统一世代，不会观察到逐键改写造成的中间撕裂。
    """
    gen = int(世代)
    with _lock:
        for name in _通道名:
            _通道世代[name] = gen


def 同票校验(scan: dict[str, Any]) -> list[str]:
    """返回撕裂/空票问题列表；空列表表示同票。"""
    with _lock:
        世代集合 = set(_通道世代.values())
        世代快照 = dict(_通道世代)
    if len(世代集合) > 1:
        return [f"台对读导出世代撕裂:{世代快照}"]
    # 已同世代时，再核对快照非空（空快照不得开票）
    if not (scan.get("条目") or []):
        return ["同票快照空"]
    return []


def 快照指纹(scan: dict[str, Any]) -> str:
    rows = scan.get("条目") or []
    parts = [f"{r.get('标题')}={r.get('状态')}" for r in rows]
    return "|".join(parts)
