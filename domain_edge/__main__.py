import os

import uvicorn

from .app import create_app

uvicorn.run(create_app(os.environ.get("DOMAIN_EDGE_DB", "domain-edge.db")),
            host="127.0.0.1", port=int(os.environ.get("PORT", "8765")))
