
import json
import re
import shutil

from pathlib import Path

from . import CATALOG_PATH, MODELS_DIR


def get_models():
    with CATALOG_PATH.open("r", encoding="utf-8") as file:
        data = json.load(file)

    return data["models"]


def get_model_dir(model):
    model_id = model["id"]

    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", model_id):
        raise ValueError("Invalid model ID")

    model_dir = MODELS_DIR / model_id

    if model_dir.resolve().parent != MODELS_DIR.resolve():
        raise ValueError("Unsafe model directory")

    return model_dir


def get_model_path(model):
    filename = model["file"]

    if not re.fullmatch(r"[A-Za-z0-9._-]+\.gguf", filename, re.I):
        raise ValueError("Invalid GGUF filename")

    return get_model_dir(model) / filename


def get_receipt_path(model):
    return get_model_dir(model) / "installation.json"


def get_state_path(model):
    return get_model_dir(model) / "install_state.json"


def read_json(path):
    if not path.is_file():
        return None

    try:
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)

        return data if isinstance(data, dict) else None

    except (OSError, ValueError):
        return None


def get_model_status(model):
    path = get_model_path(model)
    receipt = read_json(get_receipt_path(model))
    state = read_json(get_state_path(model)) or {}

    if state.get("status") == "corrupted":
        return "Corrupted"

    if path.exists():
        if not path.is_file() or path.stat().st_size < 4:
            return "Corrupted"

        with path.open("rb") as file:
            if file.read(4) != b"GGUF":
                return "Corrupted"

        if receipt is None:
            return "Unverified"

        valid_receipt = (
            receipt.get("id") == model["id"]
            and receipt.get("file") == model["file"]
            and receipt.get("repository") == model["repository"]
            and receipt.get("size_bytes") == path.stat().st_size
            and isinstance(receipt.get("sha256"), str)
            and re.fullmatch(
                r"[a-fA-F0-9]{64}",
                receipt["sha256"]
            ) is not None
        )

        return "Installed" if valid_receipt else "Corrupted"

    if state.get("status") == "downloading":
        return "Interrupted"

    if state.get("status") == "failed":
        return "Failed"

    return "Not installed"


def delete_model(model):
    model_dir = get_model_dir(model)

    staging_dir = (
        MODELS_DIR / ".staging" / model["id"]
    )

    if model_dir.is_symlink():
        raise RuntimeError("Refusing to delete a symlink")

    if staging_dir.is_symlink():
        raise RuntimeError("Unsafe staging directory")

    if model_dir.exists():
        shutil.rmtree(model_dir)

    if staging_dir.exists():
        shutil.rmtree(staging_dir)
