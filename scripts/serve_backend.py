#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""证阶后端启动器（评测/验收共用）。

用法：
    python3 scripts/serve_backend.py [端口]

默认 127.0.0.1:13010；证明目录默认仓库内 /workspace/proofs，
耗时上限默认 8000 毫秒（可用环境变量覆盖）。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"

os.environ.setdefault("证明目录", str(ROOT / "proofs"))
os.environ.setdefault("LEMMASSTEP_PROOFS", str(ROOT / "proofs"))
os.environ.setdefault("收口耗时上限毫秒", "8000")

sys.path.insert(0, str(BACKEND))

import uvicorn  # noqa: E402

if __name__ == "__main__":
    port = int(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("PORT", "13010"))
    uvicorn.run("app.main:app", host="127.0.0.1", port=port, log_level="info")
