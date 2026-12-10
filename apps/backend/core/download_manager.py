
import hashlib
import json
import os
import re
import shutil

from datetime import datetime, timezone
from pathlib import Path

from huggingface_hub import HfApi, hf_hub_download

from . import MODELS_DIR
from .model_manager import (
    get_model_dir,
    get_model_path,
    get_model_status,
    get_receipt_path,
    get_state_path,
    read_json
)


CHUNK_SIZE = 4 * 1024 * 1024


def write_json_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_name(path.name + ".tmp")

    with temp_path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=2)

    os.replace(temp_path, path)


def set_state(model, status, error=None):
    data = {
        "status": status,
        "updated_at": datetime.now(
            timezone.utc
        ).isoformat()
    }

    if error:
        data["error"] = str(error)

    write_json_atomic(get_state_path(model), data)


def clear_state(model):
    get_state_path(model).unlink(missing_ok=True)


def calculate_sha256(path):
    sha256 = hashlib.sha256()

    with path.open("rb") as file:
        while chunk := file.read(CHUNK_SIZE):
            sha256.update(chunk)

    return sha256.hexdigest()


def get_remote_metadata(model):
    api = HfApi()

    info = api.model_info(
        repo_id=model["repository"],
        revision=model.get("revision"),
        files_metadata=True
    )

    file_info = next(
        (
            item for item in info.siblings
            if item.rfilename == model["file"]
        ),
        None
    )

    if file_info is None:
        raise RuntimeError(
            "Model file not found on Hugging Face"
        )

    lfs = file_info.lfs or {}

    expected_sha = (
        lfs.get("sha256")
        if isinstance(lfs, dict)
        else getattr(lfs, "sha256", None)
    )

    expected_size = file_info.size

    if expected_size is None:
        expected_size = (
            lfs.get("size")
            if isinstance(lfs, dict)
            else getattr(lfs, "size", None)
        )

    if (
        not isinstance(expected_sha, str)
        or not re.fullmatch(
            r"[a-fA-F0-9]{64}", expected_sha
        )
        or not isinstance(expected_size, int)
        or expected_size <= 0
        or not info.sha
    ):
        raise RuntimeError(
            "Trusted SHA-256 or file metadata unavailable"
        )

    return {
        "sha256": expected_sha.lower(),
        "size_bytes": expected_size,
        "revision": info.sha
    }


def check_file(path, metadata):
    if not path.is_file():
        raise RuntimeError("Model file is missing")

    if path.stat().st_size != metadata["size_bytes"]:
        raise RuntimeError("Model size mismatch")

    with path.open("rb") as file:
        if file.read(4) != b"GGUF":
            raise RuntimeError("Invalid GGUF header")

    actual_sha = calculate_sha256(path)

    if actual_sha != metadata["sha256"].lower():
        raise RuntimeError("SHA-256 mismatch")


def save_receipt(model, metadata):
    receipt = {
        "id": model["id"],
        "file": model["file"],
        "repository": model["repository"],
        "revision": metadata["revision"],
        "sha256": metadata["sha256"],
        "size_bytes": metadata["size_bytes"],
        "verified_at": datetime.now(
            timezone.utc
        ).isoformat()
    }

    write_json_atomic(
        get_receipt_path(model),
        receipt
    )


def verify_model(model):
    path = get_model_path(model)

    if not path.is_file():
        raise FileNotFoundError("Model file is missing")

    receipt = read_json(get_receipt_path(model))

    if receipt and (
        receipt.get("id") == model["id"]
        and receipt.get("file") == model["file"]
        and receipt.get("repository") == model["repository"]
    ):
        metadata = {
            "sha256": receipt["sha256"],
            "size_bytes": receipt["size_bytes"],
            "revision": receipt.get("revision")
        }
    else:
        print("Obtaining official checksum...")
        metadata = get_remote_metadata(model)

    try:
        print("Verifying SHA-256...")
        check_file(path, metadata)

    except Exception as error:
        set_state(model, "corrupted", str(error))
        raise

    save_receipt(model, metadata)
    clear_state(model)

    return path


def download_model(model):
    if get_model_status(model) == "Installed":
        return get_model_path(model)

    model_dir = get_model_dir(model)
    model_dir.mkdir(parents=True, exist_ok=True)

    staging_dir = (
        MODELS_DIR / ".staging" / model["id"]
    )
    staging_dir.mkdir(parents=True, exist_ok=True)

    set_state(model, "downloading")

    try:
        print("Getting model metadata...")
        metadata = get_remote_metadata(model)

        target_path = get_model_path(model)

        # Recover an existing legacy model without downloading.
        if target_path.is_file():
            try:
                check_file(target_path, metadata)
                save_receipt(model, metadata)
                clear_state(model)

                print("Existing model verified successfully")
                return target_path

            except RuntimeError:
                print(
                    "Existing model is invalid. "
                    "Downloading a verified copy..."
                )

        # Allow room for the staged file and overhead.
        available = shutil.disk_usage(
            MODELS_DIR
        ).free

        required = (
            metadata["size_bytes"] + 128 * 1024 * 1024
        )

        if available < required:
            raise RuntimeError(
                "Not enough disk space for installation"
            )

        print(f"Downloading {model['name']}...")

        download_args = {
            "repo_id": model["repository"],
            "filename": model["file"],
            "revision": metadata["revision"],
            "local_dir": staging_dir
        }

        downloaded_path = Path(
            hf_hub_download(**download_args)
        )

        print("Checking downloaded file...")

        try:
            check_file(downloaded_path, metadata)

        except RuntimeError:
            # Do not trust a corrupted cached download.
            print("Retrying corrupted download...")

            downloaded_path.unlink(missing_ok=True)

            downloaded_path = Path(
                hf_hub_download(
                    **download_args,
                    force_download=True
                )
            )

            check_file(downloaded_path, metadata)

        # Move the verified file into the installed library.
        os.replace(downloaded_path, target_path)

        save_receipt(model, metadata)
        clear_state(model)

        shutil.rmtree(
            staging_dir,
            ignore_errors=True
        )

        print("Model installed and verified!")

        return target_path

    except Exception as error:
        set_state(model, "failed", str(error))
        raise
