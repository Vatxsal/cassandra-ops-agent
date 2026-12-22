"""Run the API server: ``python -m opsagent.api``."""

from __future__ import annotations

import uvicorn

from ..config import get_settings
from ..logging_setup import setup_logging
from .main import app


def main() -> None:
    setup_logging()
    settings = get_settings()
    uvicorn.run(app, host=settings.api_host, port=settings.api_port, log_config=None)


if __name__ == "__main__":
    main()
