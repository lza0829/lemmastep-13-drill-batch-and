#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""lemmastep-13 工单全量验收：红态留存 → 连续两轮五门同绿 → 穿插扫描。

严格按工单顺序执行并逐条断言：
  0. 校验已留存的「缺一门红态导出」基线证据（red-baseline/）。
  1. 拉班况确认服务活；拉演练列表作为编号集合基准。
  2. 连续两轮 POST /api/drill/run-all（轮间仅插一次班况刷新，第二轮前再拉班况）：
       - 整批未过条数=0、进程异常合计=0、耗时毫秒<=8000、整批通过=True；
       - 五门齐全且同轮全绿（含「异常缺口」实际=0）；
       - 明细行数==演练列表长度，明细编号集合==演练编号集合（无缺号/错号/重号）；
       - 每一条明细核对通过；门槛表与回执门判定逐门一致；
       - 同轮导出 整包通过/门槛全绿 与回执同真假；导出正文含五门勾对表且不缺异常缺口；
       - 两轮导出时间戳（毫秒）可区分、导出序号/正文哈希不复用；
       - 轮间班况演练次数恰好累加 8（一批 8 个演练）。
  3. 页面通道对拍：/api/catalog、/api/gaps 与同轮 /api/check/run 快照集合一致；
     三个已收口卡点不在卡点台，九个期望卡点仍在。
  4. 穿插单次扫描：整批进行中旁线程 4 次 /api/check/run 全部成功，
     且整批进程异常合计仍为 0（穿插扫描不抬高异常次数）。
  5. 写 acceptance-report.json 与 验收报告.md，失败退出码 1。

仅用标准库；可对任意已运行服务执行：
    python3 scripts/acceptance_two_rounds.py --base http://127.0.0.1:13010 \
        --out /workspace/evidence
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

FIVE_GATES = ["进程异常", "偷渡句", "异常缺口", "收口耗时", "演练未过"]
EXPECTED_DRILL_IDS = [f"E{i:02d}" for i in range(1, 9)]
# 证册中「期望收口=是」且本批演练覆盖、必须真实收齐的卡点
MUST_SEAL_TITLES = ["加法结合卡点", "映射长度卡点", "相等反射辅证"]
# 证册中「期望收口=否（卡点）」、必须原样保留且缺口可见的九个卡点
MUST_KEEP_GAPS = [
    "反转拼接辅证",
    "反转对合卡点",
    "镜像对合卡点",
    "插入命中卡点",
    "键表长度卡点",
    "序传递卡点",
    "序反对称卡点",
    "偶加偶卡点",
    "偶奇互斥卡点",
]
MS_LIMIT = 8000.0


class Reporter:
    def __init__(self, out: Path):
        self.out = out
        self.checks: list[dict[str, Any]] = []
        self.rounds: dict[str, Any] = {}
        self.started = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def check(self, name: str, ok: bool, detail: Any = "") -> bool:
        rec = {"项": name, "通过": bool(ok), "详情": detail}
        self.checks.append(rec)
        flag = "PASS" if ok else "FAIL"
        print(f"[{flag}] {name} :: {detail}")
        return bool(ok)

    def write_json(self, path: Path, obj: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")

    def finish(self, base: str, concurrency: dict[str, Any], red: dict[str, Any]) -> int:
        passed = sum(1 for c in self.checks if c["通过"])
        total = len(self.checks)
        report = {
            "开始时间": self.started,
            "结束时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "服务地址": base,
            "全部通过": passed == total,
            "通过项数": passed,
            "检查项总数": total,
            "检查明细": self.checks,
            "两轮摘要": self.rounds,
            "穿插扫描": concurrency,
            "红态基线": red,
        }
        self.write_json(self.out / "acceptance-report.json", report)
        lines = [
            "# lemmastep-13 工单验收报告",
            "",
            f"- 服务地址：`{base}`",
            f"- 开始：{self.started}　结束：{report['结束时间']}",
            f"- 结果：**{'全部通过' if report['全部通过'] else '存在失败'}**"
            f"（{passed}/{total} 项）",
            "",
            "## 检查项",
            "",
            "| 结果 | 检查项 | 详情 |",
            "| --- | --- | --- |",
        ]
        for c in self.checks:
            detail = str(c["详情"]).replace("|", "\\|")
            if len(detail) > 240:
                detail = detail[:237] + "..."
            lines.append(f"| {'✅' if c['通过'] else '❌'} | {c['项']} | {detail} |")
        lines += ["", "## 两轮关键数据", ""]
        for key, r in self.rounds.items():
            lines.append(
                f"- {key}：批次序号={r.get('批次序号')}，未过={r.get('未过条数')}，"
                f"进程异常={r.get('进程异常合计')}，耗时={r.get('耗时毫秒')}ms，"
                f"明细行数={r.get('明细行数')}，时间戳={r.get('导出时间戳')}，"
                f"导出序号={r.get('导出序号')}"
            )
        lines += [
            "",
            "## 穿插单次扫描",
            "",
            f"- 旁线程成功扫描：{concurrency.get('窗内成功扫描')}；"
            f"旁路错误：{concurrency.get('旁路错误')}；"
            f"整批进程异常合计：{concurrency.get('进程异常合计')}；"
            f"整批未过：{concurrency.get('整批未过', concurrency.get('未过条数'))}",
            "",
            "## 红态基线（修复前真实抓取）",
            "",
            f"- 红批次未过条数：{red.get('batch_未过条数')}；"
            f"红导出门槛全绿：{red.get('export_门槛全绿')}；"
            f"红导出含「异常缺口：未过」：{red.get('red_gate_line')}",
            "",
            "证据文件：`evidence/red-baseline/`（修复前）、"
            "`evidence/green-round-1/`、`evidence/green-round-2/`、"
            "`evidence/concurrency/`。",
            "",
        ]
        (self.out / "验收报告.md").write_text("\n".join(lines), encoding="utf-8")
        print(f"\n报告已写入 {self.out / 'acceptance-report.json'}")
        print(f"报告已写入 {self.out / '验收报告.md'}")
        return 0 if report["全部通过"] else 1


def call(base: str, path: str, method: str = "GET", body: dict | None = None,
         timeout: int = 300) -> dict[str, Any]:
    data = None
    headers = {"Content-Type": "application/json"}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def as_int(v: Any, missing: int = -1) -> int:
    """安全取整：字段为 0 时必须保留 0，不能用 `or 缺省` 把零吞掉。"""
    if v is None:
        return missing
    return int(v)


def stamp_of(export: dict[str, Any]) -> str:
    return str(export.get("导出时间戳") or next(
        (ln.get("内容", "") for ln in export.get("行", [])
         if str(ln.get("内容", "")).startswith("时间：")), ""))


def body_hash(export: dict[str, Any]) -> str:
    return hashlib.sha256(str(export.get("正文", "")).encode("utf-8")).hexdigest()[:16]


def validate_red_artifact(out: Path, rep: Reporter) -> dict[str, Any]:
    red_dir = out / "red-baseline"
    info: dict[str, Any] = {"存在": (red_dir / "export.json").exists()}
    try:
        exp = json.loads((red_dir / "export.json").read_text(encoding="utf-8"))
        batch = json.loads((red_dir / "batch-receipt.json").read_text(encoding="utf-8"))
        text = exp.get("正文", "")
        info.update({
            "export_整包通过": exp.get("整包通过"),
            "export_门槛全绿": exp.get("门槛全绿"),
            "red_gate_line": "异常缺口：未过" in text,
            "batch_未过条数": batch.get("未过条数"),
            "batch_整批通过": batch.get("整批通过"),
        })
        rep.check("红态导出已留存且确为红态（缺一门）",
                  info["存在"] and info["red_gate_line"]
                  and exp.get("门槛全绿") is False
                  and int(batch.get("未过条数") or 0) > 0,
                  json.dumps(info, ensure_ascii=False))
    except Exception as ex:  # noqa: BLE001
        rep.check("红态导出已留存且确为红态（缺一门）", False, f"读取红态证据失败: {ex}")
    return info


def run_round(base: str, idx: int, out: Path, rep: Reporter,
              drill_ids: list[str], status_before: dict[str, Any]) -> dict[str, Any]:
    rdir = out / f"green-round-{idx}"
    rdir.mkdir(parents=True, exist_ok=True)

    # 第二轮开始前先拉班况确认服务仍活
    if idx == 2:
        pre = call(base, "/api/status")
        rep.check("第二轮开始前班况刷新且服务仍活",
                  bool(pre) and int(pre.get("扫描次数") or 0) >= 0,
                  f"演练次数={pre.get('演练次数')} 进程异常={pre.get('进程异常')}")
        rep.write_json(rdir / "status-pre-round2.json", pre)
        if status_before is not None:
            rep.check("第二轮前演练次数未被其它动作累加",
                      int(pre.get("演练次数") or 0) == int(status_before.get("演练次数") or 0),
                      f"轮间班况演练={status_before.get('演练次数')} → 二轮前={pre.get('演练次数')}")

    t0 = time.perf_counter()
    batch = call(base, "/api/drill/run-all", "POST", {})
    batch_wall_ms = round((time.perf_counter() - t0) * 1000, 2)
    rep.write_json(rdir / "batch-receipt.json", batch)

    # —— 整批回执硬性不变量 ——
    rep.check(f"R{idx} 整批未过条数=0", as_int(batch.get("未过条数")) == 0,
              f"未过条数={batch.get('未过条数')}")
    rep.check(f"R{idx} 异常退出(进程异常合计)=0",
              as_int(batch.get("进程异常合计")) == 0,
              f"进程异常合计={batch.get('进程异常合计')}")
    rep.check(f"R{idx} 整批回执耗时字段<=8000ms",
              float(batch.get("耗时毫秒") or 1e9) <= MS_LIMIT,
              f"回执耗时={batch.get('耗时毫秒')}ms；HTTP墙钟={batch_wall_ms}ms")
    rep.check(f"R{idx} 整批通过=True（缺一门不得标通过）",
              batch.get("整批通过") is True, f"整批通过={batch.get('整批通过')}")

    gates = batch.get("门槛") or {}
    rep.check(f"R{idx} 五门齐全（含异常缺口项）",
              set(gates.keys()) == set(FIVE_GATES), f"门集合={list(gates.keys())}")
    all_green = all(bool((g or {}).get("通过")) for g in gates.values()) and len(gates) == 5
    rep.check(f"R{idx} 五门同轮齐绿", all_green,
              json.dumps({k: g.get("通过") for k, g in gates.items()}, ensure_ascii=False))
    gap_gate = gates.get("异常缺口") or {}
    rep.check(f"R{idx} 异常缺口门实际=0",
              gap_gate.get("通过") is True and int(gap_gate.get("实际", -1)) == 0,
              f"异常缺口实际={gap_gate.get('实际')} 上限={gap_gate.get('上限')}")

    details = batch.get("明细") or []
    detail_ids = [str(r.get("编号")) for r in details]
    rep.check(f"R{idx} 明细行数==演练列表长度({len(drill_ids)})",
              len(details) == len(drill_ids) == 8,
              f"明细行数={len(details)} 演练列表={len(drill_ids)}")
    rep.check(f"R{idx} 明细编号集合==演练编号集合（无缺号错号重号）",
              sorted(detail_ids) == sorted(drill_ids) and len(set(detail_ids)) == len(detail_ids),
              f"明细编号={detail_ids}")
    row_fails = [r.get("编号") for r in details if not r.get("核对通过")]
    rep.check(f"R{idx} 每条明细核对通过且与未过条数自洽",
              not row_fails and int(batch.get("未过条数") or 0) == len(row_fails),
              f"未通过行={row_fails}")
    # 已收口语义：E01/E03 必须按「目标已收口」通过；保留卡点按「缺口可见」通过
    sem = {r.get("编号"): r.get("说明", "") for r in details}
    rep.check(f"R{idx} E01/E03 按已收口语义通过（真实收口）",
              sem.get("E01", "").startswith("目标已收口") and sem.get("E03", "").startswith("目标已收口"),
              f"E01={sem.get('E01')}；E03={sem.get('E03')}")
    rep.check(f"R{idx} E02/E04/E05/E06/E07 按缺口可见语义通过（卡点保留）",
              all(str(sem.get(e, "")).startswith("卡点缺口可见")
                  for e in ["E02", "E04", "E05", "E06", "E07"]),
              json.dumps({e: sem.get(e) for e in ["E02", "E04", "E05", "E06", "E07"]},
                         ensure_ascii=False))
    rep.check(f"R{idx} E08 偷渡清零语义通过",
               sem.get("E08", "").startswith("偷渡句清零"), f"E08={sem.get('E08')}")
    ch = batch.get("对读通道") or {}
    rep.check(f"R{idx} 回执对读通道三通道同世代",
              len(set(ch.values())) == 1 and len(ch) == 3, f"通道={ch}")

    # —— 同轮导出 ——
    exp = call(base, "/api/export/summary")
    rep.write_json(rdir / "export.json", exp)
    (rdir / "export.txt").write_text(str(exp.get("正文", "")), encoding="utf-8")
    estamp = stamp_of(exp)
    rep.check(f"R{idx} 导出与回执同真假（整包通过=True）",
              exp.get("整包通过") is True and exp.get("门槛全绿") is True,
              f"导出整包通过={exp.get('整包通过')} 门槛全绿={exp.get('门槛全绿')}")
    table = exp.get("五门勾对表") or []
    table_names = [r.get("门") for r in table]
    rep.check(f"R{idx} 导出写入五门勾对表且不缺异常缺口项",
              table_names == FIVE_GATES
              and all(r.get("通过") and r.get("门槛表") == "过" and r.get("导出") == "过"
                      for r in table),
              f"勾对表门={table_names}")
    text = str(exp.get("正文", ""))
    rep.check(f"R{idx} 导出正文逐门含「：过」且含异常缺口",
              all(f"- {name}：过" in text for name in FIVE_GATES)
              and "异常缺口：过（实际 0" in text,
              "正文门闩/勾对表齐全")
    rep.check(f"R{idx} 导出时间戳带毫秒且可解析",
              bool(re.search(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3}$", estamp)),
              f"时间戳={estamp}")

    # —— 同轮门槛表通道（/api/check/run，页面收口灯/对读栏所用） ——
    chk = call(base, "/api/check/run", "POST", {})
    rep.write_json(rdir / "check.json", chk)
    cgates = chk.get("门槛") or {}
    cch = chk.get("对读通道") or {}
    rep.check(f"R{idx} 门槛表通道三通道同世代",
              len(set(cch.values())) == 1 and len(cch) == 3, f"通道={cch}")
    c_green = all(bool((g or {}).get("通过")) for g in cgates.values()) and len(cgates) == 5
    rep.check(f"R{idx} 门槛表通道五门全绿且与回执门判定逐门一致",
              c_green and all(bool((cgates.get(n) or {}).get("通过"))
                              == bool((gates.get(n) or {}).get("通过")) for n in FIVE_GATES),
              json.dumps({k: g.get("通过") for k, g in cgates.items()}, ensure_ascii=False))

    # —— 页面通道：证册廊 / 卡点台 与同轮扫描快照对拍 ——
    cat = call(base, "/api/catalog")
    rep.write_json(rdir / "catalog.json", cat)
    gaps = call(base, "/api/gaps")
    rep.write_json(rdir / "gaps.json", gaps)
    scan_rows = (chk.get("扫描") or {}).get("条目") or []
    cat_rows = cat.get("条目") or []
    snap_a = sorted((r.get("标题"), r.get("状态")) for r in scan_rows)
    snap_b = sorted((r.get("标题"), r.get("状态")) for r in cat_rows)
    rep.check(f"R{idx} 页面证册廊与门槛扫描明细行集合一致（28 条）",
              snap_a == snap_b and len(cat_rows) == 28,
              f"check条目={len(scan_rows)} catalog条目={len(cat_rows)}")
    gap_titles = [r.get("标题") for r in (gaps.get("缺口") or [])]
    rep.check(f"R{idx} 页面卡点台=扫描未收口集合且九个期望卡点全在",
              sorted(gap_titles) == sorted(MUST_KEEP_GAPS),
              f"卡点台={gap_titles}")
    rep.check(f"R{idx} 三个应收口卡点已真实收齐（不在卡点台）",
              not any(t in gap_titles for t in MUST_SEAL_TITLES),
              f"应收口卡点当前状态=" + json.dumps(
                  {t: next((r.get("状态") for r in cat_rows if r.get("标题") == t), "缺失")
                   for t in MUST_SEAL_TITLES}, ensure_ascii=False))

    # —— 轮后班况 ——
    st_after = call(base, "/api/status")
    rep.write_json(rdir / "status-after.json", st_after)

    summary = {
        "批次序号": batch.get("批次序号"),
        "未过条数": batch.get("未过条数"),
        "进程异常合计": batch.get("进程异常合计"),
        "耗时毫秒": batch.get("耗时毫秒"),
        "明细行数": len(details),
        "明细编号": detail_ids,
        "导出序号": exp.get("导出序号"),
        "导出时间戳": estamp,
        "导出正文哈希": body_hash(exp),
        "导出正文长度": len(text),
        "班况_演练次数": st_after.get("演练次数"),
        "班况_扫描次数": st_after.get("扫描次数"),
        "班况_进程异常": st_after.get("进程异常"),
        "门槛通道世代": ch,
    }
    rep.rounds[f"round-{idx}"] = summary
    return summary, st_after


def run_concurrency(base: str, out: Path, rep: Reporter) -> dict[str, Any]:
    cdir = out / "concurrency"
    cdir.mkdir(parents=True, exist_ok=True)
    before = call(base, "/api/status")
    start_scans = int(before.get("扫描次数") or 0)
    ok = {"n": 0}
    errors: list[str] = []

    def side() -> None:
        time.sleep(0.05)
        for _ in range(4):
            try:
                call(base, "/api/check/run", "POST", {})
                ok["n"] += 1
            except Exception as ex:  # noqa: BLE001
                errors.append(repr(ex))
            time.sleep(0.08)

    t = threading.Thread(target=side, daemon=True)
    t.start()
    batch = call(base, "/api/drill/run-all", "POST", {})
    t.join(timeout=60)
    after = call(base, "/api/status")
    delta = int(after.get("扫描次数") or 0) - start_scans
    info = {
        "窗内成功扫描": ok["n"],
        "班况扫描增量": delta,
        "旁路错误": errors[:5],
        "整批未过": batch.get("未过条数"),
        "进程异常合计": batch.get("进程异常合计"),
        "演练世代": batch.get("演练世代"),
        "明细行数": len(batch.get("明细") or []),
    }
    rep.write_json(cdir / "interleaved-scan.json", info)
    rep.check("穿插单次扫描 4/4 成功且无旁路错误",
              ok["n"] == 4 and not errors, json.dumps(info, ensure_ascii=False))
    rep.check("穿插扫描后班况扫描次数确有累加", delta >= 4, f"扫描增量={delta}")
    rep.check("穿插扫描不抬高异常次数（整批进程异常合计=0）",
              as_int(batch.get("进程异常合计")) == 0
              and as_int(batch.get("未过条数")) == 0,
              f"进程异常合计={batch.get('进程异常合计')} 未过={batch.get('未过条数')}")
    return info


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:13010")
    ap.add_argument("--out", default="/workspace/evidence")
    ap.add_argument("--skip-concurrency", action="store_true")
    args = ap.parse_args()
    out = Path(args.out)
    rep = Reporter(out)

    try:
        health = call(args.base, "/api/health", timeout=15)
        rep.check("服务健康检查 /api/health 正常", health.get("状态") == "正常", health)
        status0 = call(args.base, "/api/status")
        rep.check("班况 /api/status 可拉取（服务仍活）",
                  bool(status0), json.dumps(status0, ensure_ascii=False))
        drills = call(args.base, "/api/drills")
        drill_list = drills.get("演练") or []
        drill_ids = [str(d.get("编号")) for d in drill_list]
        rep.check("演练列表覆盖 E01-E08 共 8 个编号",
                  sorted(drill_ids) == sorted(EXPECTED_DRILL_IDS),
                  f"演练编号={drill_ids}")

        red = validate_red_artifact(out, rep)

        s1, st1 = run_round(args.base, 1, out, rep, drill_ids, status0)
        # 两轮之间插入一次班况刷新（run_round 内轮后已拉取并落盘，这里再显式拉一次）
        mid = call(args.base, "/api/status")
        rep.write_json(out / "green-round-1" / "status-mid-refresh.json", mid)
        rep.check("两轮之间班况刷新：演练次数相对首轮前恰好累加 8",
                  int(mid.get("演练次数") or -1) == int(status0.get("演练次数") or 0) + 8,
                  f"首轮前演练={status0.get('演练次数')}，轮间刷新演练={mid.get('演练次数')}")

        s2, st2 = run_round(args.base, 2, out, rep, drill_ids, mid)

        # —— 跨轮防复用 / 集合相等 ——
        rep.check("两轮导出时间戳可区分",
                  s1["导出时间戳"] != s2["导出时间戳"],
                  f"R1={s1['导出时间戳']} R2={s2['导出时间戳']}")
        rep.check("第二轮未复用第一轮摘要（序号/正文哈希均不同）",
                  s1["导出序号"] != s2["导出序号"] and s1["导出正文哈希"] != s2["导出正文哈希"],
                  f"序号 {s1['导出序号']}→{s2['导出序号']}；哈希 {s1['导出正文哈希']}→{s2['导出正文哈希']}")
        rep.check("两轮明细行集合均与演练列表编号集合相等",
                  sorted(s1["明细编号"]) == sorted(drill_ids)
                  and sorted(s2["明细编号"]) == sorted(drill_ids),
                  f"R1={s1['明细编号']} R2={s2['明细编号']}")
        rep.check("连续两轮班况演练次数各累加 8（累计 +16）",
                  int(st2.get("演练次数") or -1) == int(status0.get("演练次数") or 0) + 16,
                  f"起始={status0.get('演练次数')} 二轮后={st2.get('演练次数')}")
        rep.check("连续两轮班况进程异常始终为 0",
                  as_int(st1.get("进程异常")) == 0 and as_int(st2.get("进程异常")) == 0,
                  f"R1后={st1.get('进程异常')} R2后={st2.get('进程异常')}")

        concurrency = {"跳过": True} if args.skip_concurrency else run_concurrency(
            args.base, out, rep)
    except (urllib.error.URLError, OSError) as ex:
        rep.check("连接服务失败", False, repr(ex))
        red = {}
        concurrency = {}
    except Exception as ex:  # noqa: BLE001
        rep.check("验收脚本异常", False, f"{type(ex).__name__}: {ex}")
        red = {}
        concurrency = {}
        return rep.finish(args.base, concurrency, red)
    return rep.finish(args.base, concurrency, red)


if __name__ == "__main__":
    sys.exit(main())
