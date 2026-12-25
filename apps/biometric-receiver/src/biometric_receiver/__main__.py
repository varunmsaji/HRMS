import logging

import uvicorn

from biometric_receiver.app import create_app

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
# One process: SQLite has one writer. The port is reachable only from the nginx network.
uvicorn.run(
    create_app(),
    host="0.0.0.0",  # noqa: S104
    port=8100,
    access_log=False,
    server_header=False,
    proxy_headers=False,
    limit_concurrency=64,
    timeout_keep_alive=5,
    timeout_graceful_shutdown=10,
)
