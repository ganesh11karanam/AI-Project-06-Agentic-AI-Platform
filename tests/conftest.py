import asyncio
import os
import sys
import pytest
from fastapi.testclient import TestClient
from app.config import Settings
from app.runtime import Runtime
from app.planning import DeterministicPlanner, PlanningEngine
from app.api import create_app
from app.persistence import SQLiteStore

# Test-runner only: opt into SelectorEventLoop on Windows. Application startup
# never changes the host event-loop policy. Set PROJECT06_TEST_EVENT_LOOP=default
# to compare with the standard Proactor policy on a host with local TCP access.
if sys.platform == "win32" and os.getenv("PROJECT06_TEST_EVENT_LOOP", "selector").lower() == "selector":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

@pytest.fixture
def runtime(tmp_path):
    path=str(tmp_path / "p06.db")
    config=Settings(database_path=path,max_iterations=8,max_tool_calls=16)
    return Runtime(config,store=SQLiteStore(path),planner=PlanningEngine(DeterministicPlanner()))

@pytest.fixture
def app(runtime):
    return create_app(runtime.config,runtime)

@pytest.fixture
def client(runtime, monkeypatch):
    import app.security as security
    monkeypatch.setattr(security.settings,"local_tokens",'{"investigator-token":{"user_id":"alice","roles":["investigator"]},"approver-token":{"user_id":"bob","roles":["approver"]},"viewer-token":{"user_id":"reader","roles":["viewer"]},"admin-token":{"user_id":"admin","roles":["admin"]}}')
    with TestClient(create_app(runtime.config,runtime)) as test_client:
        yield test_client
