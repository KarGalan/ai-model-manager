
import json
import re
import socket
import subprocess
import time

from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from .model_manager import get_model_path, get_model_status
from .hardware_detector import get_hardware_info
from .runtime_installer import install_runtime

from .gpu_runtime_installer import (
    select_backend,
    install_gpu_runtime
)


HOST = "127.0.0.1"
PORT = 8080
BASE_URL = f"http://{HOST}:{PORT}"


def get_nvidia_vulkan_device(server_path):
    result = subprocess.run(
        [str(server_path), "--list-devices"],
        cwd=server_path.parent,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=30,
        check=True
    )

    output = result.stdout + result.stderr

    match = re.search(
        r"(?im)^\s*(Vulkan\d+)\s*:\s*[^\r\n]*NVIDIA",
        output
    )

    return match.group(1) if match else None


class RuntimeManager:
    def __init__(self):
        self.process = None
        self.backend = None
        self.device = None
        self.log_path = None

    def start(self, model):
        if self.process is not None:
            raise RuntimeError("Runtime is already managed")

        if get_model_status(model) != "Installed":
            raise RuntimeError("Model is not installed")

        with socket.socket() as sock:
            if sock.connect_ex((HOST, PORT)) == 0:
                raise RuntimeError("Port 8080 is already in use")

        hardware = get_hardware_info()

        preferred = select_backend(hardware)

        print(f"Preferred backend: {preferred}")

        if preferred == "cuda12":
            backends = ["cuda12", "vulkan", "cpu"]
        elif preferred == "vulkan":
            backends = ["vulkan", "cpu"]
        else:
            backends = ["cpu"]

        for backend in backends:
            self.log_path = None

            try:
                if backend == "cpu":
                    server_path = install_runtime()
                else:
                    server_path = install_gpu_runtime(backend)

                self.start_process(
                    server_path,
                    model,
                    backend,
                    hardware
                )

                self.wait_until_ready()

                self.backend = backend

                print(f"Active backend: {backend}")

                if self.device:
                    print(f"Active GPU device: {self.device}")

                return

            except Exception as error:
                print(f"Failed to start {backend}: {error}")

                if self.log_path is not None:
                    print(f"Log: {self.log_path}")

                self.stop()

                if backend == backends[-1]:
                    raise RuntimeError(
                        "All available runtimes failed"
                    ) from error

                print("Trying next backend...")

    def start_process(
        self, server_path, model, backend, hardware
    ):
        command = [
            str(server_path),
            "--model", str(get_model_path(model)),
            "--alias", model["id"],
            "--host", HOST,
            "--port", str(PORT),
            "--ctx-size", "2048"
        ]

        self.device = None

        if backend == "cpu":
            command += ["--n-gpu-layers", "0"]

        else:
            command += ["--n-gpu-layers", "auto"]

            if backend == "vulkan":
                has_nvidia = any(
                    "nvidia" in gpu["name"].lower()
                    for gpu in hardware.get("gpus", [])
                )

                if has_nvidia:
                    device = get_nvidia_vulkan_device(
                        server_path
                    )

                    if device is None:
                        raise RuntimeError(
                            "NVIDIA Vulkan device not found"
                        )

                    command += ["--device", device]
                    self.device = device

            elif backend == "cuda12":
                self.device = "CUDA"

        self.log_path = (
            server_path.parent / "server.log"
        )

        with self.log_path.open(
            "w", encoding="utf-8"
        ) as log:
            self.process = subprocess.Popen(
                command,
                cwd=server_path.parent,
                stdout=log,
                stderr=subprocess.STDOUT
            )

    def wait_until_ready(self):
        start_time = time.monotonic()

        while time.monotonic() - start_time < 180:
            if self.process.poll() is not None:
                raise RuntimeError(
                    "Server stopped during startup"
                )

            try:
                with urlopen(
                    BASE_URL + "/health",
                    timeout=2
                ) as response:
                    if response.status == 200:
                        return

            except (HTTPError, URLError, OSError):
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
        if self.process is not None:
            if self.process.poll() is None:
                self.process.terminate()

                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()

            self.process = None

        self.backend = None
        self.device = None
