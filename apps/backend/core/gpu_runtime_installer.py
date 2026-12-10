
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
from urllib.error import HTTPError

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

# скачка проверенных версий для обхода лимита GitHub API
PINNED_RELEASE = "b12962"

PINNED_FILES = {
    "cuda12": {
        "llama-b12962-bin-win-cuda-12.4-x64.zip":
            "304b1b03bcd137b785ab43630f6d3d8c7a8648d5be1a9190927997a148f66c8f",
        "cudart-llama-bin-win-cuda-12.4-x64.zip":
            "8c79a9b226de4b3cacfd1f83d24f962d0773be79f1e7b75c6af4ded7e32ae1d6"
    },
    "vulkan": {
        "llama-b12962-bin-win-vulkan-x64.zip":
            "084977dec35ddbe70910638a1da741c3c35325a313ddc5035f41c35ed12bc02f"
    }
}


def get_pinned_assets(backend):
    assets = []

    for filename, checksum in PINNED_FILES[backend].items():
        url = (
            "https://github.com/ggml-org/llama.cpp/"
            f"releases/download/{PINNED_RELEASE}/{filename}"
        )

        assets.append({
            "name": filename,
            "browser_download_url": url,
            "digest": f"sha256:{checksum}",
            "size": 0
        })

    return assets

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

        match = re.search( # уточнение поиска версии CUDA
            r"CUDA(?: UMD)? Version:\s*(\d+)\.(\d+)",
            result.stdout,
            re.IGNORECASE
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

    try:
        with urlopen(request, timeout=30) as response:
            releases = json.load(response)

    except HTTPError as error:
        if error.code in (403, 429):
            print(
                "GitHub API rate limit reached. "
                f"Using verified release {PINNED_RELEASE}."
            )
            return get_pinned_assets(backend)

        raise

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

    print("Suitable release not found. Using verified fallback.")
    return get_pinned_assets(backend)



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
