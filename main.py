import uvicorn

from app.api import app
from app.cfg import cfg


if __name__ == "__main__":
    uvicorn.run(
        app,
        host=cfg.serverHost,
        port=cfg.serverPort,
        workers=cfg.serverWorkers,
    )
