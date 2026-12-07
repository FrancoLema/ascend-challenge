import logging
import os

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError

from app.api import router, validation_error

logging.basicConfig(level=logging.INFO)
logging.getLogger("app").setLevel(os.getenv("LOG_LEVEL", "INFO").upper())
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

app = FastAPI()
app.include_router(router)
app.add_exception_handler(RequestValidationError, validation_error)
