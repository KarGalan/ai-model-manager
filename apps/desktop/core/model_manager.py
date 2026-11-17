
import json
from . import CATALOG_PATH, MODELS_DIR


def get_models():
    with open(CATALOG_PATH, "r", encoding="utf-8") as file:
        data = json.load(file)

    return data["models"]


def get_model_path(model):
    return MODELS_DIR / model["id"] / model["file"]


def get_model_status(model):
    path = get_model_path(model)

    if not path.is_file():
        return "Not installed"

    if path.stat().st_size < 1_000_000:
        return "Not installed"

    with path.open("rb") as file:
        if file.read(4) == b"GGUF":
            return "Installed"

    return "Not installed"
