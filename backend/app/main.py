import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .config import get_settings
from .db import init_db
from .routes import router
from .services import DeviceNotFound, DeviceUnreachable, DuplicateDevice, ImmutableField

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s level=%(levelname)s logger=%(name)s msg=%(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db(get_settings().db_path)  # create tables on startup if they do not exist
    yield


app = FastAPI(title="Network Device Controller", lifespan=lifespan)
app.include_router(router)


# Map service (domain) errors to HTTP status codes, always as JSON: {"detail": "..."}
ERROR_STATUS = {
    DeviceNotFound: 404,
    DuplicateDevice: 409,
    ImmutableField: 400,
    DeviceUnreachable: 504,
}

for error_type, status_code in ERROR_STATUS.items():
    def handler(request: Request, exc: Exception, status_code=status_code):
        return JSONResponse(status_code=status_code, content={"detail": str(exc)})
    app.add_exception_handler(error_type, handler)


@app.get("/healthz")
def healthz():
    return {"status": "ok"}
