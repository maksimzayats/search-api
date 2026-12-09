import uvicorn

from search_api.delivery.fastapi.factory import FastAPIFactory
from search_api.ioc.container import get_container

# Composition root: the only place in app code that resolves from the container.
app = get_container().resolve(FastAPIFactory).create()

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
