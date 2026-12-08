"""Run the API server: ``python -m opsagent.api``."""

from __future__ import annotations

import logging

import uvicorn

from ..config import get_settings
from .main import app


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    settings = get_settings()
    uvicorn.run(app, host=settings.api_host, port=settings.api_port, log_config=None)


if __name__ == "__main__":
    main()
