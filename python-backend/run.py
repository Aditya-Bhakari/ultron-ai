#!/usr/bin/env python3
"""Single-command launcher for PROJECT ULTRON."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402

from config.settings import settings  # noqa: E402


def main() -> None:
    port = int(os.getenv("PORT", str(settings.port)))
    host = "0.0.0.0" if os.getenv("K_SERVICE") else settings.host
    print(f"ULTRON ONLINE — http://localhost:{port}")
    print("Press CTRL+C to shut down safely.")
    uvicorn.run(
        "backend.main:app",
        host=host,
        port=port,
        reload=False,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()
