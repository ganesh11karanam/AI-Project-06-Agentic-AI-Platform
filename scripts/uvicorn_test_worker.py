"""Test-only Uvicorn child with file-controlled graceful shutdown."""
import os
import sys
import threading
import time
from pathlib import Path
from pathlib import Path as _Path
sys.path.insert(0,str(_Path(__file__).resolve().parents[1]))
import uvicorn
from app.api import app

port=int(os.environ["PROJECT06_TEST_PORT"])
stop_file=Path(os.environ["PROJECT06_TEST_STOP_FILE"])
server=uvicorn.Server(uvicorn.Config(app,host="127.0.0.1",port=port,log_level="warning"))

def watch_stop():
    while not stop_file.exists():
        time.sleep(.05)
    server.should_exit=True

threading.Thread(target=watch_stop,daemon=True).start()
server.run()
