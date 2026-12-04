
import hashlib
import json
import platform
import shutil
import subprocess
import tempfile
import zipfile

from pathlib import Path
from urllib.request import Request, urlopen

from . import ROOT_DIR


RUNTIME_DIR = ROOT_DIR / "runtimes" / "llama.cpp"
SERVER_PATH = RUNTIME_DIR / "llama-server.exe"

RELEASES_API = (
    "https://api.github.com/repos/"
    "ggml-org/llama.cpp/releases?per_page=10"
)

HEADERS = {
    "User-Agent": "AI-Model-Manager",
    "Accept": "application/vnd.github+json"
}


def get_runtime_asset():
    request = Request(RELEASES_API, headers=HEADERS)

    with urlopen(request, timeout=30) as response:
        releases = json.load(response)

    for release in releases:
        if release.get("draft"):
            continue

        for asset in release.get("assets", []):
            name = asset["name"].lower()

            if name.endswith("-bin-win-cpu-x64.zip"):
                return asset

    raise RuntimeError("Windows CPU runtime not found")


def download_archive(asset, destination):
    print(f"Downloading {asset['name']}...")

    request = Request(
        asset["browser_download_url"],
        headers=HEADERS
    )

    sha256 = hashlib.sha256()
    downloaded = 0
    total = asset.get("size", 0)

    with urlopen(request, timeout=60) as response:
        with destination.open("wb") as file:
            while True:
                chunk = response.read(1024 * 1024)

                if not chunk:
                    break

                file.write(chunk)
                sha256.update(chunk)
                downloaded += len(chunk)

                if total:
                    progress = downloaded / total * 100
                    print(
                        f"\rProgress: {progress:.1f}%",
                        end="",
                        flush=True
                    )

    print()

    if total and downloaded != total:
        raise RuntimeError("Incomplete runtime download")

    digest = asset.get("digest")

    if digest and digest.startswith("sha256:"):
        expected = digest.removeprefix("sha256:")

        if sha256.hexdigest() != expected:
            raise RuntimeError("Runtime checksum mismatch")
    else:
        print("Warning: SHA-256 digest unavailable")


def install_runtime():
    if SERVER_PATH.is_file():
        print("llama.cpp is already installed")
        return SERVER_PATH

    if (
        platform.system() != "Windows"
        or platform.machine().lower() not in ("amd64", "x86_64")
    ):
        raise RuntimeError("Only Windows x64 is supported")

    print("Searching for llama.cpp runtime...")

    asset = get_runtime_asset()

    RUNTIME_DIR.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with tempfile.TemporaryDirectory(
        dir=RUNTIME_DIR.parent
    ) as temp:
        temp_dir = Path(temp)
        archive_path = temp_dir / "runtime.zip"
        extract_dir = temp_dir / "extracted"

        download_archive(asset, archive_path)

        extract_dir.mkdir()

        print("Extracting runtime...")

        with zipfile.ZipFile(archive_path) as archive:
            # Reject files outside the target folder.
            for member in archive.infolist():
                target = (
                    extract_dir / member.filename
                ).resolve()

                if not target.is_relative_to(
                    extract_dir.resolve()
                ):
                    raise RuntimeError("Unsafe archive path")

            archive.extractall(extract_dir)

        servers = list(
            extract_dir.rglob("llama-server.exe")
        )

        if not servers:
            raise RuntimeError(
                "llama-server.exe missing in archive"
            )

        server = servers[0]

        print("Checking runtime...")

        subprocess.run(
            [str(server), "--version"],
            cwd=server.parent,
            capture_output=True,
            check=True,
            timeout=20
        )

        if RUNTIME_DIR.exists():
            raise RuntimeError(
                "Runtime directory already exists"
            )

        shutil.move(
            str(server.parent),
            str(RUNTIME_DIR)
        )

    print("llama.cpp installed successfully!")

    return SERVER_PATH
