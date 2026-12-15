"""Production entry point:  gunicorn --workers 1 --threads 4 --timeout 180 wsgi:app

One worker only: the app owns a single MCP server subprocess (and one copy of the embedding model),
which is what fits Render's 512 MB. Threads give concurrency.
"""
import logging
import os
import sys

logging.basicConfig(level=getattr(logging, os.environ.get("LOG_LEVEL", "INFO").upper(), logging.INFO), stream=sys.stderr, format="%(asctime)s %(name)s %(levelname)s %(message)s")

from app.api import create_app  # noqa: E402

app = create_app()
