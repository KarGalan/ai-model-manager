
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import zipfile

from pathlib import Path
from urllib.request import Request, urlopen

from . import ROOT_DIR
from .runtime_installer import download_archive


RUNTIMES_DIR = ROOT_DIR / "runtimes"

RELEASES_API = (
    "https://api.github.com/repos/"
    "ggml-org/llama.cpp/releases?per_page=10"
)

HEADERS = {
    "User-Agent": "AI-Model-Manager",
    "Accept": "application/vnd.github+json"
}

GPU_DIRS = {
    "cuda12": RUNTIMES_DIR / "llama.cpp-cuda12",
    "vulkan": RUNTIMES_DIR / "llama.cpp-vulkan"
}


def find_nvidia_smi():
    executable = shutil.which("nvidia-smi")

    if executable:
        return executable

    program_files = os.environ.get(
        "ProgramFiles", "C:\\Program Files"
    )

    candidate = Path(program_files) / (
        "NVIDIA Corporation/NVSMI/nvidia-smi.exe"
    )

    if candidate.is_file():
        return str(candidate)

    return None


def get_cuda_version():
    executable = find_nvidia_smi()

    if executable is None:
        return None

    try:
        result = subprocess.run(
            [executable],
            capture_output=True,
            text=True,
            timeout=10,
            check=True
        )

        match = re.search(
            r"CUDA Version:\s*(\d+)\.(\d+)",
            result.stdout
        )

        if match:
            return tuple(map(int, match.groups()))

    except (OSError, subprocess.SubprocessError):
        pass

    return None


def select_backend(hardware):
    names = [
        gpu["name"].lower()
        for gpu in hardware.get("gpus", [])
    ]

    if not names:
        return "cpu"

    # Prefer CUDA when the NVIDIA driver supports 12.4.
    if any("nvidia" in name for name in names):
        version = get_cuda_version()

        if version is not None and version >= (12, 4):
            return "cuda12"

    # Attempt Vulkan with a detected physical GPU.
    vendors = ("nvidia", "amd", "radeon", "intel")

    if any(
        any(vendor in name for vendor in vendors)
        for name in names
    ):
        return "vulkan"

    return "cpu"


def get_gpu_assets(backend):
    suffixes = {
        "cuda12": "-bin-win-cuda-12.4-x64.zip",
        "vulkan": "-bin-win-vulkan-x64.zip"
    }

    if backend not in suffixes:
        raise ValueError("Unsupported GPU backend")

    request = Request(RELEASES_API, headers=HEADERS)

    with urlopen(request, timeout=30) as response:
        releases = json.load(response)

    for release in releases:
        if release.get("draft"):
            continue

        assets = release.get("assets", [])

        binary = next(
            (
                asset for asset in assets
                if asset["name"].startswith("llama-")
                and asset["name"].endswith(
                    suffixes[backend]
                )
            ),
            None
        )

        if binary is None:
            continue

        if backend == "vulkan":
            return [binary]

        dependencies = next(
            (
                asset for asset in assets
                if asset["name"] ==
                "cudart-llama-bin-win-cuda-12.4-x64.zip"
            ),
            None
        )

        if dependencies is not None:
            return [binary, dependencies]

    raise RuntimeError(
        f"No complete release found for {backend}"
    )


def extract_archive(archive_path, destination):
    with zipfile.ZipFile(archive_path) as archive:
        root = destination.resolve()

        for member in archive.infolist():
            target = (
                destination / member.filename
            ).resolve()

            if not target.is_relative_to(root):
                raise RuntimeError("Unsafe archive path")

            mode = member.external_attr >> 16

            if stat.S_ISLNK(mode):
                raise RuntimeError(
                    "Archive contains a symbolic link"
                )

        archive.extractall(destination)


def find_gpu_devices(server_path, backend):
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

    prefix = "CUDA" if backend == "cuda12" else "Vulkan"

    pattern = rf"(?m)^\s*({prefix}\d+):"

    return re.findall(pattern, output, flags=re.I)


def install_gpu_runtime(backend):
    if backend not in GPU_DIRS:
        raise ValueError("Unknown GPU backend")

    runtime_dir = GPU_DIRS[backend]
    server_path = runtime_dir / "llama-server.exe"

    if server_path.is_file():
        devices = find_gpu_devices(server_path, backend)

        if not devices:
            raise RuntimeError(
                f"No usable {backend} device found"
            )

        return server_path

    print(f"Installing {backend} runtime...")

    assets = get_gpu_assets(backend)

    RUNTIMES_DIR.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(
        dir=RUNTIMES_DIR
    ) as temp:
        temp_dir = Path(temp)

        binary_dir = temp_dir / "binary"
        binary_dir.mkdir()

        for index, asset in enumerate(assets):
            archive_path = temp_dir / f"asset-{index}.zip"

            download_archive(asset, archive_path)

            if index == 0:
                extract_archive(
                    archive_path,
                    binary_dir
                )
            else:
                # CUDA libraries come in a second archive.
                dependencies_dir = temp_dir / "dependencies"
                dependencies_dir.mkdir()

                extract_archive(
                    archive_path,
                    dependencies_dir
                )

        servers = list(
            binary_dir.rglob("llama-server.exe")
        )

        if not servers:
            raise RuntimeError(
                "llama-server.exe missing"
            )

        server = servers[0]

        if backend == "cuda12":
            for dll in dependencies_dir.rglob("*.dll"):
                shutil.copy2(
                    dll,
                    server.parent / dll.name
                )

        print("Checking GPU devices...")

        devices = find_gpu_devices(server, backend)

        if not devices:
            raise RuntimeError(
                f"No usable {backend} GPU found"
            )

        print(f"Detected devices: {', '.join(devices)}")

        if runtime_dir.exists():
            raise RuntimeError(
                "Runtime directory already exists"
            )

        shutil.move(
            str(server.parent),
            str(runtime_dir)
        )

    print(f"{backend} runtime installed!")

    return server_path
