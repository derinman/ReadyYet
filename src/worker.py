"""Cloudflare Python Worker entry point (wrangler.jsonc `main`).

The same FastAPI app as the local server, on D1: see readyyet/worker_app.py.
"""

import logging
import sys

from workers import WorkerEntrypoint

from readyyet.worker_app import create_worker_app

# stdout: wrangler shows stderr lines as errors.
logging.basicConfig(stream=sys.stdout, level=logging.INFO, format="%(name)s %(message)s")

app = create_worker_app()


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        import asgi  # provided by the Workers runtime

        return await asgi.fetch(app, request.js_object, self.env)
