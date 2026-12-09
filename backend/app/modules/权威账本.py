# -*- coding: utf-8 -*-
"""收口算不算过的权威账。

扫描轴：只认「异常条目」空（允许期望未收口卡点仍在）。
助手轴：要求全库未收口数为 0（所有缺口都收齐），与扫描轴在仍留邻卡点时结论相反。
空桩未选定 → 调用方按扫描轴回退，但导出仍可能谎绿。
"""
from __future__ import annotations

from typing import Any


def 选定权威() -> str:
    """返回 '扫描' 或 '助手'。

    本工单选定扫描轴：证册中「期望收口=否（卡点）」的底座缺口必须原样保留、
    由缺口可见演练核对；权威只裁「该收口却仍有缺口 / 卡点被提前收口 /
    邻包丢失 / 对读撕裂」这类异常条目。助手轴要求全库未收口为 0，与保留卡点互斥。
    """
    return "扫描"


def 整包是否过(scan: dict[str, Any]) -> bool | None:
    axis = 选定权威()
    if axis not in ("扫描", "助手"):
        return None
    smuggle = int((scan.get("统计") or {}).get("偷渡句") or 0)
    if smuggle != 0:
        return False
    if axis == "扫描":
        return not bool(scan.get("异常条目"))
    # 助手轴：全库未收口必须为 0（邻卡点也得收），与「保留期望未收口」题面互斥
    return int((scan.get("统计") or {}).get("未收口") or 0) == 0
