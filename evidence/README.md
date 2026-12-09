# 证阶 Lemmastep 13 · 13 演练批 —— 验收证据索引

- 验收工单：连续两轮整批五门同绿、红态先留、缺口真实收口、双渠道同轮一致、并发不抬异常。
-  canonical 验收时间：**2026-12-09 08:10:21–08:10:38（CST）**
- 机判结论：**61/61 项全部通过** → [`验收报告.md`](./验收报告.md) / [`acceptance-report.json`](./acceptance-report.json)
- 复跑日志：[`acceptance-run.txt`](./acceptance-run.txt)（脚本退出码 0）

## 1. 工单硬性条款 → 证据对照

| 工单条款 | 结论与数值 | 证据 |
| --- | --- | --- |
| 同轮：整批未过=0 / 异常退出=0 / 偷渡=0 / 异常缺口=0 / 耗时 ≤8000ms | R1 未过 0、进程异常 0、偷渡 0、异常缺口实际 0、回执耗时 **1528.67ms**；R2 对应 **1040.20ms** | `green-round-1/batch-receipt.json`、`green-round-2/batch-receipt.json`；报告第 15–21、41–47 项 |
| 缺一门整批不得标通过 | 红态基线中批次 `整批通过=false`（未过=2），且导出 `整包通过=true` 但 `门槛全绿=false`（修复前的撕通道缺陷，原样留存） | `red-baseline/batch-receipt.json`、`red-baseline/export.json`、`red-baseline/export-red.txt` |
| 先留缺一门红态导出，再留五门同绿 | 执行顺序即证据目录顺序：`red-baseline/`（修复前真实抓取 + 4 项 pytest 失败日志 + 三脚本红日志）→ `green-round-1/` → `green-round-2/` | `red-baseline/pytest-surface-baseline.txt`、`red-baseline/script-*.txt`、`server-baseline.log` |
| 五门同轮齐绿且门表与明细集合不打架 | 两轮门序均为 `进程异常/偷渡句/异常缺口/收口耗时/演练未过`，逐门 `通过=true`；明细均为 E01–E08 共 8 行，ID 集合 == `/api/drills` 列表集合 | 两轮 `batch-receipt.json`、`check.json`；报告第 19–24、45–50 项 |
| 五门勾对表写入各轮导出，不缺异常缺口 | 每轮 `export.json` 的 `五门勾对表` 恰为 5 行且含 `异常缺口`；`export.txt` 含逐门「：过」与勾对结论 | `green-round-1/export.json`+`export.txt`、`green-round-2/export.json`+`export.txt` |
| 禁止复用第一轮摘要/时间戳 | R1 导出序号 #1 `08:10:29.396` 正文哈希 `f8c1a7bd9de3ad9f`；R2 #2 `08:10:35.588` 哈希 `05b16ce99c534289`；序号、毫秒戳、正文哈希三者均不同 | 两轮 `export.json`；报告第 64–65 项 |
| 两轮之间班况刷新、演练 +8；二轮前再拉班况确认存活 | 首轮前演练=0 → 轮间刷新=8（`status-mid-refresh.json`）→ 二轮前=8 且进程异常=0（`status-pre-round2.json`）→ 二轮后=16 | `green-round-1/status-mid-refresh.json`、`green-round-2/status-pre-round2.json`、两轮 `status-after.json` |
| 应收口卡点真实收齐（不能靠缺口可见蒙混） | `加法结合卡点`（NatStep `add_assoc_gap`）、`映射长度卡点`（ListStep `length_map_gap`）、`相等反射辅证`（MapStep `beq_refl_gap`）三处 sorry 已替换为真实 Lean 证明，扫描状态均为 `已收口`；E01/E03 按「期望收口=是 → 必须已收口」语义通过 | `proofs/Lemmastep/NatStep.lean`、`ListStep.lean`、`MapStep.lean`；两轮 `check.json`；报告第 25、37、51、63 项 |
|  deliberately 保留的 9 个卡点仍为可见缺口，演练按缺口可见语义通过 | 卡点台 9 项全在：反转拼接辅证、反转对合卡点、镜像对合卡点、插入命中卡点、键表长度卡点、序传递卡点、序反对称卡点、偶加偶卡点、偶奇互斥卡点；E02/E04–E07 明细说明「卡点缺口可见」 | 两轮 `gaps.json`、`check.json`、`catalog.json` |
| E08 偷渡清零 | 全库 `axiom`/违规 `constant … :` 命中 0，E08 说明「偷渡句清零」 | 两轮 `batch-receipt.json` 明细 E08、`check.json` 统计 |
| 穿插单次扫描不抬高异常次数 | 并发窗内 4 个旁线程 `/api/check/run` 全部成功、`旁路错误=[]`；同窗整批 `进程异常合计=0、未过=0` | `concurrency/interleaved-scan.json`、`concurrency/script-concurrent-window-green.txt` |
| 双通道一致（接口回执 ↔ 页面门槛表/明细同轮） | 页面实际通道 Vite `:8010` 代理到 `:13010`：代理 `/api/status`、`/api/drills`（E01–E08）、`/api/check/run`（五门全绿、28 条目、19 收口/9 卡点/0 偷渡）；再经代理跑完整批次（批次#5，回执耗时 538.96ms）并取导出 #15，勾对表与回执五门逐门一致 | `page-channel/proxy-*.json`、`page-channel/proxy-crosscheck.json`、`page-channel/vite-dev.log`、`page-channel/npm-build.log`、`frontend/dist/` |
| 强制面测试 | `tests/test_surface_forced.py` 4/4 通过（修复前 4 failed，红日志留存） | `pytest-surface-green.txt`、`red-baseline/pytest-surface-baseline.txt` |
| 其它自带脚本独立复绿 | 门闸连跑 6 轮 6/6、探针 6 轮 6/6（时间戳/指纹均不同）、并发窗脚本退出 0 | `gate-harness-green.txt`、`probe-rounds-green.txt`、`concurrency/script-concurrent-window-green.txt` |
| 前端可构建、页面可服务 | `npm run build` 成功产出 `dist/`；Vite dev 在 8010 ready，`GET /` 200（907B），产物内含 `api/drill/run-all`、`api/export/summary`、`api/status` 与「异常缺口」渲染 | `page-channel/npm-ci.log`、`npm-build.log`、`vite-dev.log`、`page-index.html` |

## 2. 目录清单

```
evidence/
├── 验收报告.md                 # 61 项逐条中文报告（canonical）
├── acceptance-report.json      # 同机判结构化结果（全部通过=true, 61/61）
├── acceptance-run.txt          # 验收脚本完整 stdout + 退出码
├── README.md                   # 本索引
├── green-server.log            # canonical 后端（:13010）运行日志
├── red-baseline/               # 修复前红态真实证据（不可由修复后代码再生，原样封存）
│   ├── batch-receipt.json      #   红批次：未过=2、整批通过=false
│   ├── export.json / export-red.txt  # 撕通道：导出lie-green、门槛全绿=false
│   ├── check.json / drills.json / status-before.json / health.json / limits.json
│   ├── pytest-surface-baseline.txt   # 修复前 pytest 4 failed
│   ├── script-gate-harness.txt / script-probe-rounds.txt / script-concurrent-window.txt
│   └── server-baseline.log
├── green-round-1/              # 第一轮完整快照（08:10:29）
│   ├── batch-receipt.json      #   整批回执（门槛+明细+耗时+通道世代）
│   ├── export.json / export.txt #   导出摘要（序号#1、五门勾对表、毫秒戳、指纹）
│   ├── check.json              #   /api/check/run 门槛表+28 条目扫描
│   ├── catalog.json / gaps.json
│   ├── status-mid-refresh.json#   轮间班况刷新：演练=8
│   └── status-after.json
├── green-round-2/              # 第二轮完整快照（08:10:35，结构同 R1）
│   ├── ...                     #   含 status-pre-round2.json（二轮前存活确认，演练=8）
├── concurrency/
│   ├── interleaved-scan.json   #   4 旁线程扫描原始结果
│   └── script-concurrent-window-green.txt
├── page-channel/              # 页面通道（:8010 Vite 代理）验证
│   ├── proxy-health/status/drills/check.json
│   ├── proxy-batch.json        #   经代理的完整批次回执（批次#5，全绿）
│   ├── proxy-export.json       #   经代理的导出（#15，五门勾对表）
│   ├── proxy-crosscheck.json   #   代理回执↔导出勾对逐门一致性断言结果
│   ├── page-index.html        #   GET http://127.0.0.1:8010/ 200 快照
│   ├── npm-ci.log / npm-build.log / vite-dev.log
├── pytest-surface-green.txt    # pytest 4 passed
├── gate-harness-green.txt     # scripts/gate_harness.py --rounds 6 → ok
└── probe-rounds-green.txt      # scripts/probe_rounds.py --rounds 6 → greens=6/6
```

## 3. 一键复现

### 3.1 启动后端（新进程即计数清零，适合干净复跑 canonical 两轮）

```bash
cd /workspace
python3 scripts/serve_backend.py 13010
# 等价于 uvicorn app.main:app --host 127.0.0.1 --port 13010，
# 启动器内置 设置 证明目录=/workspace/proofs、收口耗时上限毫秒=8000
```

健康检查：`curl -s http://127.0.0.1:13010/api/health`

### 3.2  canonical 两轮全量验收（含红态基线校验、轮间班况、并发穿插）

```bash
cd /workspace
python3 scripts/acceptance_two_rounds.py --base http://127.0.0.1:13010 --out /workspace/evidence
echo "ACCEPTANCE_EXIT=$?"   # 期望 0
```

> 注意：该脚本会**覆写** `evidence/acceptance-report.json` 与 `evidence/验收报告.md`，
> 并在 `--out` 下写新一轮 `green-round-1/2`。`red-baseline/` 是修复前封存的真实红证据，
> 脚本只校验其内容确为红态，不会（也不应）用修复后代码重新生成。
> 若要保留 08:10 的 canonical 报告，请先备份 `acceptance-report.json` 与 `验收报告.md`。

### 3.3 独立门闸/探针/并发脚本

```bash
cd /workspace
python3 scripts/gate_harness.py    --rounds 6     # 门表↔导出同真假、时间戳不重
python3 scripts/probe_rounds.py    --rounds 6     # 跨轮时间戳/指纹可区分
python3 scripts/concurrent_window.py             # 批窗内旁扫 4 连，异常=0
python3 -m pytest tests/test_surface_forced.py -q   # 强制面 4 项
```

### 3.4 页面通道（前端）

```bash
cd /workspace/frontend
# 本机 /home/node/.npm 为 root 所有时，把缓存指到可写目录：
npm ci --no-audit --no-fund --cache /tmp/npm-cache-lem --logs-dir /tmp/npm-cache-lem/logs
npm run build          # 产物在 frontend/dist（已验证通过）
npm run dev            # Vite :8010，/api 代理到 http://127.0.0.1:13010
# 验证：
curl -s http://127.0.0.1:8010/api/status | python3 -m json.tool
curl -s -X POST http://127.0.0.1:8010/api/drill/run-all | python3 -m json.tool
```

生产模式也可直接用 `frontend/dist/` 静态托管 + 任意反代 `/api` 到 13010。

## 4. 修复要点（工作树改动，未提交 git）

- `backend/app/scanner.py`：整批共享同一份扫描快照（8 演练不再各扫一次）；锚点定理块正则缓存；扫描后统一 `对读票.拨同票(check_count)`，三通道单世代整体切换。
- `backend/app/main.py`：`/api/export/summary` 重写为带导出序号、毫秒时间戳、快照指纹、五门勾对表（`modules/导出闸.py`）与通道世代；门判定全部来自同一 `_gates()`，回执与导出同源。
- `backend/app/modules/对读票.py`：卡点台/对读栏/导出三通道统一票（RLock + 单世代），撕裂即报异常。
- `backend/app/modules/导出闸.py`：`五门勾对表` 固定门序且强制含 `异常缺口`；`摘要是否通过` = 五门全过（缺门/红门即 False）。
- `backend/app/modules/权威账本.py`：权威轴选定「扫描」——该轴允许保留的 9 个期望卡点（异常缺口门只统计「应收口却缺口」与「卡点被提前收口」）；lake/helper 轴要求零缺口，与保留卡点互斥。
- `backend/app/modules/并发窗.py`：`允许旁路扫描()` 放行同快照旁扫；演练互斥窗与属主/前哨计数保留。
- `proofs/Lemmastep/NatStep.lean`、`ListStep.lean`、`MapStep.lean`：三处应收口锚点补真实证明（`beq_refl_gap` 采用 `LawfulBEq.beq_self_eq_true` 必要前提）；其余 9 个 `sorry` 卡点原样保留。
- 新增验收/运维脚本：`scripts/serve_backend.py`、`scripts/acceptance_two_rounds.py`、`scripts/gate_harness.py`、`scripts/probe_rounds.py`、`scripts/concurrent_window.py`。

## 5. 运行中的服务（本会话留存，供抽查）

| 服务 | 地址 | 后台任务 | 日志 |
| --- | --- | --- | --- |
| 后端（最终代码） | http://127.0.0.1:13010 | `b94wpt9a0`（`python3 scripts/serve_backend.py 13010`） | `evidence/green-server.log` |
| 页面（Vite dev） | http://127.0.0.1:8010 | `b3thsytiu`（`npm run dev`，cwd `frontend/`） | `evidence/page-channel/vite-dev.log` |

> 注：canonical 报告之后，为固化页面通道证据，经 :8010 又跑了 1 个批次（后端批次序号 #5、导出序号 #15），
> 不影响 08:10 两轮 canonical 快照与 61/61 报告的有效性；报告中的计数为当时新鲜进程的累计值。
