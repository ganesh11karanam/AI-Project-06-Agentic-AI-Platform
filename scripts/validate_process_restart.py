"""Prove SQLite investigation retrieval across two bounded Uvicorn process lifetimes."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from uuid import uuid4
import httpx

ROOT=Path(__file__).resolve().parents[1]
DIAG=Path(tempfile.gettempdir())/"project06_runtime_validation"
DIAG.mkdir(parents=True,exist_ok=True)
DB=DIAG/("restart-"+uuid4().hex+".db")
LOG=DIAG/("restart-"+uuid4().hex+".log")
TOKEN="runtime-validation-investigator-token"

def free_port():
    sock=socket.socket(); sock.bind(("127.0.0.1",0)); port=sock.getsockname()[1]; sock.close(); return port

def start(port):
    stop_file=DIAG/("stop-"+uuid4().hex)
    env=os.environ.copy()
    env["PROJECT06_DATABASE_PATH"]=str(DB)
    env["PROJECT06_LOCAL_TOKENS"]=json.dumps({TOKEN:{"user_id":"restart-test-user","roles":["investigator"]}})
    env["PROJECT06_OLLAMA_URL"]="http://127.0.0.1:1" # bounded failure forces deterministic fallback
    env["PROJECT06_TEST_PORT"]=str(port)
    env["PROJECT06_TEST_STOP_FILE"]=str(stop_file)
    log=open(LOG,"a",encoding="utf-8")
    process=subprocess.Popen([sys.executable,"-B",str(ROOT/"scripts"/"uvicorn_test_worker.py")],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,"CREATE_NEW_PROCESS_GROUP",0))
    return process,log,stop_file

def await_health(port,process,timeout=6):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        if process.poll() is not None: raise RuntimeError("uvicorn exited before health check")
        try:
            response=httpx.get(f"http://127.0.0.1:{port}/health",timeout=.4)
            if response.status_code==200: return response
        except httpx.HTTPError: time.sleep(.1)
    raise TimeoutError("uvicorn health check timed out")

def stop(process,log,stop_file):
    if process.poll() is None:
        stop_file.touch()
        try: process.wait(timeout=4)
        except subprocess.TimeoutExpired:
            process.terminate(); process.wait(timeout=2)
    log.close()
    return process.returncode

def main():
    port=free_port(); headers={"Authorization":f"Bearer {TOKEN}"}
    first,log1,stop1=start(port)
    try:
        await_health(port,first)
        created=httpx.post(f"http://127.0.0.1:{port}/agent/investigations",headers=headers,json={"objective":"Investigate invoice INV10025"},timeout=8)
        created.raise_for_status(); investigation_id=created.json()["investigation_id"]
        print("process_1_create_status=",created.status_code,"investigation_id=",investigation_id)
    finally:
        first_exit=stop(first,log1,stop1)
    second,log2,stop2=start(port)
    try:
        await_health(port,second)
        fetched=httpx.get(f"http://127.0.0.1:{port}/agent/investigations/{investigation_id}",headers=headers,timeout=3)
        print("process_2_retrieval_status=",fetched.status_code,"persisted_id=",fetched.json().get("investigation_id"))
        assert fetched.status_code==200 and fetched.json()["investigation_id"]==investigation_id
    finally:
        second_exit=stop(second,log2,stop2)
    print("process_shutdown_exit_codes=",first_exit,second_exit)
    print("database_file_exists=",DB.exists(),"database_path=",DB)
    print("uvicorn_logs=",LOG)

if __name__=="__main__": main()
