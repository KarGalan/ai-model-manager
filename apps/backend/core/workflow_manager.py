
from .model_manager import (
    get_model_path,
    get_model_status
)

from .download_manager import (
    download_model,
    verify_model
)

from .hardware_detector import get_hardware_info
from .compatibility_engine import check_compatibility
from .runtime_manager import RuntimeManager


class ModelWorkflow:
    def __init__(self, model):
        self.model = model
        self.runtime = RuntimeManager()

    def is_installed(self):
        return get_model_status(self.model) == "Installed"

    def check(self, action=None):
        if action is None:
            action = (
                "run" if self.is_installed()
                else "install"
            )

        hardware = get_hardware_info()

        result = check_compatibility(
            self.model,
            hardware,
            action=action
        )

        return action, result

    def install_if_missing(self):
        if self.is_installed():
            return get_model_path(self.model)

        path = download_model(self.model)

        if not self.is_installed():
            raise RuntimeError(
                "Model installation verification failed"
            )

        return path

    def start(self):
        # Always perform full offline integrity verification
        # when a local installation receipt is available.
        verify_model(self.model)

        if not self.is_installed():
            raise RuntimeError(
                "Model verification failed"
            )

        self.runtime.start(self.model)

    def chat(self, messages):
        return self.runtime.chat(
            self.model["id"],
            messages
        )

    def stop(self):
        self.runtime.stop()
