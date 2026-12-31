"""Structured log and correlation helpers; payloads are deliberately excluded."""
import contextvars
import json
import logging
from uuid import uuid4

correlation_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("correlation_id", default="")
logger = logging.getLogger("project06")


def configure_logging() -> None:
    if logger.handlers:
        return
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def emit(event: str, **fields) -> None:
    configure_logging()
    logger.info(json.dumps({"event": event, "correlation_id": correlation_id_var.get(), **fields}, default=str))


def new_correlation_id() -> str:
    return str(uuid4())
