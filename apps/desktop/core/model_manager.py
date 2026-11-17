#инфо о моделях
import json
from . import CATALOG_PATH


def get_models():
    with open(CATALOG_PATH, "r", encoding="utf-8") as file:
        data = json.load(file)
    return data["models"]
