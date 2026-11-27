"""Run the engine.

    OP_DB=postgresql://… OP_PASSWORD=… OP_AGENT_TOKEN=… op-engine        # http://127.0.0.1:8000

OP_HOST/OP_PORT choose where it listens (default only this computer). See server/engine/config.py for the rest.
"""
from __future__ import annotations

import logging
import os

import uvicorn

from .api import create_app
from .config import Settings


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # request lines would include the ntfy topic
    app = create_app(Settings.from_env())
    uvicorn.run(app, host=os.environ.get("OP_HOST", "127.0.0.1"), port=int(os.environ.get("OP_PORT", "8000")),
                proxy_headers=True, forwarded_allow_ips=os.environ.get("OP_PROXY_IPS", "127.0.0.1"),
                access_log=False, ws_max_size=1 << 20)


if __name__ == "__main__":
    main()
