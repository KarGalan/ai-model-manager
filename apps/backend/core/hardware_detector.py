
import json
import os
import platform
import shutil
import subprocess

import psutil

from . import ROOT_DIR


GIB = 1024 ** 3


def get_cpu_info():
    return {
        "name": platform.processor() or "Unknown",
        "physical_cores": psutil.cpu_count(logical=False),
        "logical_cores": psutil.cpu_count(logical=True)
    }


def get_memory_info():
    memory = psutil.virtual_memory()

    return {
        "total_gib": round(memory.total / GIB, 2),
        "available_gib": round(memory.available / GIB, 2)
    }


def get_disk_info():
    disk = psutil.disk_usage(str(ROOT_DIR))

    return {
        "total_gib": round(disk.total / GIB, 2),
        "free_gib": round(disk.free / GIB, 2)
    }


def get_nvidia_gpus():
    executable = shutil.which("nvidia-smi")

    if not executable:
        program_files = os.environ.get(
            "ProgramFiles", "C:\\Program Files"
        )

        candidate = os.path.join(
            program_files,
            "NVIDIA Corporation",
            "NVSMI",
            "nvidia-smi.exe"
        )

        if os.path.isfile(candidate):
            executable = candidate

    if not executable:
        return []

    try:
        result = subprocess.run(
            [
                executable,
                "--query-gpu=name,memory.total",
                "--format=csv,noheader,nounits"
            ],
            capture_output=True,
            text=True,
            timeout=10,
            check=True
        )

        gpus = []

        for line in result.stdout.splitlines():
            name, separator, memory = line.rpartition(",")

            if not separator:
                continue

            gpus.append({
                "name": name.strip(),
                "vram_gib": round(
                    float(memory.strip()) / 1024, 2
                )
            })

        return gpus

    except (OSError, ValueError, subprocess.SubprocessError):
        return []


def get_windows_gpu_names():
    if platform.system() != "Windows":
        return []

    command = (
        "[Console]::OutputEncoding = "
        "[System.Text.Encoding]::UTF8; "
        "Get-CimInstance Win32_VideoController | "
        "Select-Object -ExpandProperty Name | "
        "ConvertTo-Json -Compress"
    )

    try:
        result = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                command
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            check=True
        )

        output = result.stdout.strip()

        if not output:
            return []

        names = json.loads(output)

        if isinstance(names, str):
            names = [names]

        return names if isinstance(names, list) else []

    except (OSError, ValueError, subprocess.SubprocessError):
        return []


def get_gpu_info():
    gpus = get_nvidia_gpus()
    windows_names = get_windows_gpu_names()

    for name in windows_names:
        if not isinstance(name, str):
            continue

        # NVIDIA devices are already detected by nvidia-smi.
        if gpus and "nvidia" in name.lower():
            continue

        if not any(
            gpu["name"].lower() == name.lower()
            for gpu in gpus
        ):
            gpus.append({
                "name": name,
                "vram_gib": None
            })

    return gpus


def get_hardware_info():
    return {
        "os": platform.system(),
        "os_version": platform.release(),
        "architecture": platform.machine(),
        "cpu": get_cpu_info(),
        "memory": get_memory_info(),
        "disk": get_disk_info(),
        "gpus": get_gpu_info()
    }
