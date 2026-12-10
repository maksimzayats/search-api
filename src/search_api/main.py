"""The app. Run it with `uvicorn search_api.main:app`."""

import logging

from search_api.api import Api
from search_api.container import create_container

logging.basicConfig(level=logging.INFO)
logging.getLogger(__name__).info("Loading the local models. The first start downloads 1.2 GB.")

# Creating the app also loads the two local models, so no request waits for them.
app = create_container().resolve(Api).create_app()
