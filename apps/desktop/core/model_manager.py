#инфо о моделях
import json
from . import CATALOG_PATH, MODELS_DIR


def get_models():
    with open(CATALOG_PATH, "r", encoding="utf-8") as file:
        data = json.load(file)

    return data["models"]


def get_model_path(model):
    model_id = model["id"]
    filename = model["file"]

    return MODELS_DIR / model_id / filename


def get_model_status(model):
    model_path = get_model_path(model)

    if model_path.is_file() and model_path.stat().st_size > 0:
        return "Installed"

    return "Not installed"