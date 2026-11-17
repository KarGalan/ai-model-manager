
from pathlib import Path
from huggingface_hub import hf_hub_download

from . import MODELS_DIR
from .model_manager import get_model_status


def download_model(model):
    model_dir = MODELS_DIR / model["id"]
    model_dir.mkdir(parents=True, exist_ok=True)

    print(f"Downloading {model['name']}...")

    file_path = hf_hub_download(
        repo_id=model["repository"],
        filename=model["file"],
        local_dir=model_dir
    )

    if get_model_status(model) != "Installed":
        raise RuntimeError("Downloaded file is not a valid GGUF candidate")

    return Path(file_path)
