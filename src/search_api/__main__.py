"""Composition root: builds the container and the app. Run with `python -m search_api`."""

import uvicorn

from search_api.delivery.fastapi.factory import FastAPIFactory
from search_api.ioc.container import get_container

app = get_container().resolve(FastAPIFactory).create()

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
