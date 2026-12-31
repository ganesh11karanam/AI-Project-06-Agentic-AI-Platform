"""Local API entrypoint: python -m uvicorn main:app --host 127.0.0.1 --port 8060"""
from app.api import app

__all__ = ["app"]
