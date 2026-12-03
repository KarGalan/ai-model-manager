#установка и 

import json
import socket
import subprocess
import time

from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from . import ROOT_DIR
from .model_manager import get_model_path, get_model_status
from .runtime_installer import install_runtime


RUNTIME_DIR = ROOT_DIR / "runtimes" / "llama.cpp"

HOST = "127.0.0.1"
PORT = 8080
BASE_URL = f"http://{HOST}:{PORT}"


class RuntimeManager:
    def __init__(self):
        self.process = None

    def start(self, model):
        if get_model_status(model) != "Installed":
            raise RuntimeError("Model is not installed")

        # Auto-install runtime if havent
        server_path = install_runtime()

        with socket.socket() as sock:
            if sock.connect_ex((HOST, PORT)) == 0:
                raise RuntimeError("Port 8080 is already in use")

        command = [
            str(server_path),
            "--model", str(get_model_path(model)),
            "--alias", model["id"],
            "--host", HOST,
            "--port", str(PORT),
            "--ctx-size", "2048",
            "--n-gpu-layers", "0"
        ]

        log_path = RUNTIME_DIR / "server.log"

        with log_path.open("w", encoding="utf-8") as log:
            self.process = subprocess.Popen(
                command,
                cwd=RUNTIME_DIR,
                stdout=log,
                stderr=subprocess.STDOUT
            )

        try:
            self.wait_until_ready()
        except Exception:
            self.stop()
            raise

    def wait_until_ready(self):
        start_time = time.monotonic()

        while time.monotonic() - start_time < 90:
            if self.process.poll() is not None:
                raise RuntimeError(
                    "Server stopped. Check server.log"
                )

            try:
                with urlopen(
                    BASE_URL + "/health",
                    timeout=2
                ) as response:
                    if response.status == 200:
                        return
                    
            except (HTTPError, URLError, TimeoutError):
                pass

            time.sleep(1)

        raise TimeoutError("Server startup timed out")

    def chat(self, model_id, messages):
        payload = {
            "model": model_id,
            "messages": messages,
            "max_tokens": 256,
            "stream": False
        }

        request = Request(
            BASE_URL + "/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json"
            },
            method="POST"
        )

        with urlopen(
            request,
            timeout=180
        ) as response:
            result = json.load(response)

        return result["choices"][0]["message"]["content"]

    def stop(self):
        if self.process is None:
            return

        if self.process.poll() is None:
            self.process.terminate()

            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()

        self.process = None
