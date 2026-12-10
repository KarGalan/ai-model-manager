"""Local Electron API for the LLM stage of Nexus-AI.

No new model-running logic lives here: this module coordinates existing core
managers. API is accessible only on loopback and requires an Electron token.
"""

import os
import secrets
import threading
from contextlib import asynccontextmanager
from typing import Literal

import uvicorn
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel

from core.model_manager import get_models, get_model_status
from core.hardware_detector import get_hardware_info
from core.compatibility_engine import check_compatibility
from core.storage import init_db
from core.workflow_manager import ModelWorkflow


API_TOKEN = os.environ.get("NEXUS_BACKEND_TOKEN", "")
if not API_TOKEN:
    raise RuntimeError("NEXUS_BACKEND_TOKEN is required (start from Electron)")


class LaunchOptions(BaseModel):
    allow_warnings: bool = False


# Only one llama.cpp instance is managed at once.
_operation_lock = threading.Lock()
_shutting_down = threading.Event()
_running_workflow: ModelWorkflow | None = None
_runtime_state = {
    "phase": "idle",  # idle / installing / starting / running / stopping / error
    "model_id": None,
    "task": None,
    "backend": None,
    "device": None,
    "message": "Ready",
    "error": None,
}


def _state_copy():
    with _operation_lock:
        return dict(_runtime_state)


def _set_state(**changes):
    with _operation_lock:
        _runtime_state.update(changes)


def _find_model(model_id: str):
    for model in get_models():
        if model.get("id") == model_id and model.get("task") == "text-generation":
            return model
    raise HTTPException(status_code=404, detail="LLM model not found in catalog")


def _run_job(model: dict, task: Literal["install", "launch"]):
    global _running_workflow

    workflow = ModelWorkflow(model)
    try:
        if not workflow.is_installed():
            _set_state(phase="installing", message="Downloading and verifying model")
            workflow.install_if_missing()

        if _shutting_down.is_set():
            raise RuntimeError("Backend is shutting down")

        if task == "install":
            _set_state(
                phase="idle", task=None, backend=None, device=None,
                message="Model installed and verified", error=None,
            )
            return

        _set_state(phase="starting", message="Starting llama.cpp runtime")
        workflow.start()

        if _shutting_down.is_set():
            workflow.stop()
            return

        with _operation_lock:
            _running_workflow = workflow
            _runtime_state.update({
                "phase": "running",
                "model_id": model["id"],
                "task": None,
                "backend": workflow.runtime.backend,
                "device": workflow.runtime.device,
                "message": "Model is ready",
                "error": None,
            })

    except Exception as exc:
        try:
            workflow.stop()
        except Exception:
            pass
        _set_state(
            phase="error", task=None, backend=None, device=None,
            message="Operation failed", error=str(exc),
        )
        print(f"[Nexus API] {task} failed: {exc}", flush=True)


def _start_job(model_id: str, task: Literal["install", "launch"], options: LaunchOptions):
    model = _find_model(model_id)
    workflow = ModelWorkflow(model)
    action = "run" if task == "launch" and workflow.is_installed() else "install"
    _, compatibility = workflow.check(action)

    if compatibility["status"] == "Incompatible":
        raise HTTPException(status_code=422, detail={
            "message": "Model is incompatible with this computer",
            "errors": compatibility["errors"],
        })

    if compatibility["status"] == "Warning" and not options.allow_warnings:
        raise HTTPException(status_code=409, detail={
            "message": "User confirmation required for compatibility warnings",
            "warnings": compatibility["warnings"],
        })

    with _operation_lock:
        if _runtime_state["phase"] in ("installing", "starting", "running", "stopping"):
            raise HTTPException(status_code=409, detail="Another model operation is active")
        _runtime_state.update({
            "phase": "installing" if not workflow.is_installed() else "starting",
            "model_id": model_id,
            "task": task,
            "backend": None,
            "device": None,
            "message": "Preparing model",
            "error": None,
        })

    try:
        threading.Thread(
            target=_run_job,
            args=(model, task),
            name="nexus-model-operation",
            daemon=True,
        ).start()
    except Exception as exc:
        _set_state(phase="error", task=None, error=str(exc))
        raise HTTPException(status_code=500, detail="Could not start operation") from exc

    return _state_copy()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    try:
        yield
    finally:
        _shutting_down.set()
        with _operation_lock:
            workflow = _running_workflow
        if workflow is not None:
            workflow.stop()


app = FastAPI(
    title="Nexus-AI Local Backend",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    lifespan=lifespan,
)


def require_token(authorization: str | None = Header(default=None)):
    expected = f"Bearer {API_TOKEN}"
    if not secrets.compare_digest(authorization or "", expected):
        raise HTTPException(status_code=401, detail="Unauthorized")


@app.get("/health", dependencies=[Depends(require_token)])
def health():
    return {"status": "ok", "service": "nexus-ai-python"}


@app.get("/models", dependencies=[Depends(require_token)])
def models():
    return [
        {
            "id": model["id"],
            "name": model["name"],
            "status": get_model_status(model),
            "task": model.get("task", ""),
            "runtime": model.get("runtime", ""),
        }
        for model in get_models()
        if model.get("task") == "text-generation"
    ]


@app.get("/hardware", dependencies=[Depends(require_token)])
def hardware():
    return get_hardware_info()


@app.get("/models/{model_id}/compatibility", dependencies=[Depends(require_token)])
def compatibility(model_id: str, action: Literal["install", "run"] = "install"):
    model = _find_model(model_id)
    result = check_compatibility(model, get_hardware_info(), action=action)
    return {"model_id": model_id, "action": action, **result}


@app.get("/runtime", dependencies=[Depends(require_token)])
def runtime_status():
    return _state_copy()


@app.post("/models/{model_id}/install", dependencies=[Depends(require_token)])
def install_model(model_id: str, options: LaunchOptions):
    return _start_job(model_id, "install", options)


@app.post("/models/{model_id}/launch", dependencies=[Depends(require_token)])
def launch_model(model_id: str, options: LaunchOptions):
    return _start_job(model_id, "launch", options)


@app.post("/runtime/stop", dependencies=[Depends(require_token)])
def stop_runtime():
    global _running_workflow
    with _operation_lock:
        if _runtime_state["phase"] in ("installing", "starting", "stopping"):
            raise HTTPException(
                status_code=409,
                detail="Wait until the active installation or startup finishes",
            )
        workflow = _running_workflow
        _running_workflow = None
        _runtime_state.update({"phase": "stopping" if workflow else "idle"})

    if workflow is not None:
        try:
            workflow.stop()
        except Exception as exc:
            _set_state(phase="error", error=str(exc), message="Stop failed")
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    _set_state(
        phase="idle", task=None, model_id=None, backend=None, device=None,
        message="Model stopped", error=None,
    )
    return _state_copy()


if __name__ == "__main__":
    port = int(os.environ.get("NEXUS_BACKEND_PORT", "8765"))
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="info")
