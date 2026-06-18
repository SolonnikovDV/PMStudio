from __future__ import annotations

import os
import signal
import socket
import subprocess
import sys
from contextlib import closing


DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000
PORT_SCAN_LIMIT = 50


def is_port_available(host: str, port: int) -> bool:
    with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
        except OSError:
            return False
        return True


def choose_port(host: str = DEFAULT_HOST, preferred_port: int = DEFAULT_PORT, scan_limit: int = PORT_SCAN_LIMIT) -> int:
    for port in range(preferred_port, preferred_port + scan_limit):
        if is_port_available(host, port):
            return port
    raise RuntimeError(f"No free local port found in range {preferred_port}-{preferred_port + scan_limit - 1}.")


def terminate_process(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return
    try:
        if hasattr(os, "killpg"):
            os.killpg(process.pid, signal.SIGTERM)
        else:
            process.terminate()
        process.wait(timeout=5)
    except ProcessLookupError:
        return
    except subprocess.TimeoutExpired:
        if hasattr(os, "killpg"):
            os.killpg(process.pid, signal.SIGKILL)
        else:
            process.kill()
        process.wait(timeout=5)


def main() -> int:
    env = os.environ.copy()
    src_path = os.path.abspath("src")
    host = os.environ.get("PROXY_MART_HOST", DEFAULT_HOST)
    port = choose_port(host, int(os.environ.get("PROXY_MART_PORT", DEFAULT_PORT)))
    command = [
        sys.executable,
        "-m",
        "uvicorn",
        "proxy_mart.main:app",
        "--host",
        host,
        "--port",
        str(port),
        "--reload",
    ]
    process: subprocess.Popen[bytes] | None = None

    env["PYTHONPATH"] = src_path + os.pathsep + env.get("PYTHONPATH", "")
    env["PROXY_MART_PORT"] = str(port)
    if port != DEFAULT_PORT:
        print(f"Port {DEFAULT_PORT} is busy, using http://{host}:{port}", flush=True)
    else:
        print(f"Starting PMStudio on http://{host}:{port}", flush=True)

    def handle_exit(signum: int, _frame: object) -> None:
        if process is not None:
            terminate_process(process)
        raise SystemExit(128 + signum)

    for signal_name in ("SIGINT", "SIGTERM", "SIGHUP"):
        if hasattr(signal, signal_name):
            signal.signal(getattr(signal, signal_name), handle_exit)

    process = subprocess.Popen(command, env=env, start_new_session=hasattr(os, "killpg"))
    try:
        return process.wait()
    finally:
        terminate_process(process)


if __name__ == "__main__":
    raise SystemExit(main())

