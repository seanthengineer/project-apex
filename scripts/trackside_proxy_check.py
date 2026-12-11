"""Smoke-test the real loopback Next.js to FastAPI HTTP boundary."""
import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE = "/api/trackside/v1"


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def ask(url, method="GET", headers=None):
    request = Request(url, method=method, headers=headers or {})
    try:
        with urlopen(request, timeout=45) as response:
            return response.status, response.read()
    except HTTPError as error:
        return error.code, error.read()


def until(url, accepted, processes):
    deadline = monotonic() + 100
    while monotonic() < deadline:
        for p in processes:
            if p.poll() is not None:
                raise RuntimeError(f"Server process exited with status {p.returncode}.")
        try:
            status, data = ask(url)
            if status in accepted:
                return status, data
        except URLError:
            pass
        sleep(0.4)
    raise RuntimeError(f"Loopback route {url} was not ready.")


def run(session, output):
    api_port, web_port = port(), port()
    local_api = f"http://127.0.0.1:{api_port}"
    local_web = f"http://127.0.0.1:{web_port}"
    env = os.environ | {"TRACKSIDE_BACKEND_URL": local_api, "TRACKSIDE_LOCAL_REAL_DATA": "1",
                        "NEXT_TELEMETRY_DISABLED": "1", "TRACKSIDE_ALLOW_ACQUISITION": "0"}
    web = Path(__file__).resolve().parents[1] / "web"
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Node is required for the proxy smoke test.")
    processes = []
    output.mkdir(parents=True, exist_ok=True)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    with (output / "uvicorn.log").open("wb") as python_log, (
            output / "next.log").open("wb") as next_log:
        try:
            processes.append(subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "apex.trackside.api:create_app",
                 "--factory", "--host", "127.0.0.1", "--port", str(api_port)],
                env=env, stdout=python_log, stderr=subprocess.STDOUT, creationflags=flags))
            until(local_api + BASE + "/catalog", {403}, processes)
            processes.append(subprocess.Popen(
                [node, str(web / "node_modules" / "next" / "dist" / "bin" / "next"),
                 "dev", "--hostname", "127.0.0.1", "--port", str(web_port)],
                cwd=web, env=env, stdout=next_log, stderr=subprocess.STDOUT, creationflags=flags))
            _, catalogue = until(local_web + BASE + "/catalog", {200}, processes)
            records = json.loads(catalogue)["data"]["sessions"]
            assert any(row["session_id"] == session for row in records)
            assert ask(local_web + BASE + "/catalog", headers={"Origin": "http://example.org"})[0] == 403
            prepare_url = f"{local_web}{BASE}/sessions/{session}/prepare"
            assert ask(prepare_url, method="POST", headers={"Origin": f"http://localhost:{web_port}"})[0] == 403
            status, body = ask(prepare_url, method="POST", headers={"Origin": local_web})
            assert status in (200, 202), (status, body[:400])
            body = json.loads(body)["data"]
            if status == 202:
                progress = f"{local_web}{BASE}/jobs/{body['job_id']}"
                deadline = monotonic() + 60
                while monotonic() < deadline:
                    status, body = ask(progress)
                    assert status == 200
                    state = json.loads(body)["data"]
                    if state["state"] == "succeeded":
                        break
                    if state["state"] in {"failed", "cancelled"}:
                        raise RuntimeError(state["message"])
                    sleep(0.25)
                else:
                    raise TimeoutError("Session preparation did not complete.")
            status, body = ask(f"{local_web}{BASE}/sessions/{session}")
            assert status == 200 and json.loads(body)["data"]["drivers"]
            status, body = ask(local_web + "/research/m09")
            assert status == 200 and b"M09" in body
            print(json.dumps({"catalogue": 200, "private_api_without_key": 403,
                              "proxy_cross_origin": 403, "proxy_same_origin_prepare": True,
                              "session": 200, "research_m09": status,
                              "session_id": session, "catalogue_count": len(records)}))
        finally:
            for process in reversed(processes):
                if process.poll() is None:
                    if os.name == "nt":
                        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                                       capture_output=True, creationflags=flags, check=False)
                    else:
                        process.terminate()
                    try:
                        process.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=8)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("session")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.session, args.output)


if __name__ == "__main__":
    main()
