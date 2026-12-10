"""The app. Run it with `python -m search_api` or `uvicorn search_api.__main__:app`."""

import logging

import uvicorn

from search_api.api import Api
from search_api.container import create_container

logging.basicConfig(level=logging.INFO)
logging.getLogger(__name__).info("Loading the local models. The first start downloads 1.2 GB.")

# Creating the app also loads the two local models, so no request waits for them.
app = create_container().resolve(Api).create_app()

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
