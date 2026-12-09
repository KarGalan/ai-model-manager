from core.model_manager import (
    get_models,
    get_model_status,
    delete_model
)

from core.download_manager import verify_model
from core.hardware_detector import get_hardware_info
from core.workflow_manager import ModelWorkflow


def list_models(models=None):
    if models is None:
        models = get_models()

    print("\nAvailable models:")

    if not models:
        print("Catalog is empty")
        return

    for index, model in enumerate(models, start=1):
        print(f"\n{index}. {model['name']}")
        print(f"   ID: {model['id']}")
        print(f"   Status: {get_model_status(model)}")


def select_model():
    models = get_models()

    if not models:
        print("No models available")
        return None

    list_models(models)

    choice = input(
        "\nEnter model number or ID: "
    ).strip()

    if choice.isdigit():
        index = int(choice) - 1

        if 0 <= index < len(models):
            return models[index]

    for model in models:
        if model["id"] == choice:
            return model

    print("Model not found")
    return None


def show_compatibility(workflow, action=None):
    try:
        action, result = workflow.check(action)

    except Exception as error:
        print(f"Compatibility check failed: {error}")
        return None

    print("\n========== COMPATIBILITY ==========")
    print(f"Model: {workflow.model['name']}")
    print(f"Action: {action}")
    print(f"Status: {result['status']}")

    for error in result["errors"]:
        print(f"[ERROR] {error}")

    for warning in result["warnings"]:
        print(f"[WARNING] {warning}")

    if result["status"] == "Compatible":
        print("Basic requirements are satisfied")

    print("Compatibility is not guaranteed")
    print("===================================")

    return result


def confirm_compatibility(workflow, action):
    result = show_compatibility(workflow, action)

    if result is None:
        return False

    if result["status"] == "Incompatible":
        print("Operation blocked")
        return False

    if result["status"] == "Warning":
        answer = input(
            "Continue despite warnings? (y/n): "
        ).strip().lower()

        return answer in ("y", "yes")

    return True


def chat_session(workflow):
    try:
        print("\nStarting model...")

        workflow.start()

        print("Model is ready!")
        print("Type /exit to stop the chat.\n")

        messages = []

        while True:
            prompt = input("You: ").strip()

            if prompt.lower() == "/exit":
                break

            if not prompt:
                continue

            updated = messages + [
                {"role": "user", "content": prompt}
            ]

            try:
                answer = workflow.chat(updated)

            except Exception as error:
                print(f"Chat error: {error}")
                continue

            print(f"\nAI: {answer}\n")

            messages = updated + [
                {"role": "assistant", "content": answer}
            ]

            # Сохранение последних сообщений в узком контексте
            messages = messages[-6:]

    except Exception as error:
        print(f"Runtime error: {error}")

    finally:
        workflow.stop()
        print("Runtime stopped")


def install_and_run():
    model = select_model()

    if model is None:
        return

    workflow = ModelWorkflow(model)

    # Check requirements before installation or startup.
    action = (
        "run" if workflow.is_installed()
        else "install"
    )

    if not confirm_compatibility(workflow, action):
        return

    try:
        if workflow.is_installed():
            print("Model already installed")
        else:
            print("\nPreparing model...")
            path = workflow.install_if_missing()
            print(f"Model ready: {path}")

    except Exception as error:
        print(f"Installation failed: {error}")
        return

    # Runtime Manager handles backend selection
    # and runtime installation automatically.
    chat_session(workflow)


def install_model():
    model = select_model()

    if model is None:
        return

    workflow = ModelWorkflow(model)

    if workflow.is_installed():
        print("Model is already installed")
        return

    if not confirm_compatibility(workflow, "install"):
        return

    try:
        path = workflow.install_if_missing()
        print(f"Model installed: {path}")

    except Exception as error:
        print(f"Installation failed: {error}")


def run_model():
    model = select_model()

    if model is None:
        return

    status = get_model_status(model)

    if status not in ("Installed", "Unverified"):
        print("Model is not ready. Use Install & Run.")
        return

    workflow = ModelWorkflow(model)

    if not confirm_compatibility(workflow, "run"):
        return

    chat_session(workflow)


def verify_selected_model():
    model = select_model()

    if model is None:
        return

    try:
        path = verify_model(model)
        print(f"Verification successful: {path}")

    except Exception as error:
        print(f"Verification failed: {error}")


def delete_selected_model():
    model = select_model()

    if model is None:
        return

    print(f"\nDelete model: {model['name']}")
    print("Local model files will be removed.")
    print("Shared runtimes will not be removed.")

    answer = input(
        "Type DELETE to confirm: "
    ).strip()

    if answer != "DELETE":
        print("Deletion cancelled")
        return

    try:
        delete_model(model)
        print("Model deleted successfully")

    except Exception as error:
        print(f"Deletion failed: {error}")


def check_model_compatibility():
    model = select_model()

    if model is None:
        return

    workflow = ModelWorkflow(model)

    action = (
        "run"
        if get_model_status(model) in ("Installed", "Unverified")
        else "install"
    )

    show_compatibility(workflow, action)


def show_system_info():
    try:
        info = get_hardware_info()

    except Exception as error:
        print(f"Hardware detection failed: {error}")
        return

    print("\n========== SYSTEM INFORMATION ==========")

    print(f"\nOS: {info['os']} {info['os_version']}")
    print(f"Architecture: {info['architecture']}")

    cpu = info["cpu"]
    print(f"\nCPU: {cpu['name']}")
    print(f"Physical cores: {cpu['physical_cores']}")
    print(f"Logical cores: {cpu['logical_cores']}")

    memory = info["memory"]
    print(f"\nRAM total: {memory['total_gib']} GiB")
    print(f"RAM available: {memory['available_gib']} GiB")

    disk = info["disk"]
    print(f"\nDisk total: {disk['total_gib']} GiB")
    print(f"Disk free: {disk['free_gib']} GiB")

    print("\nGPU:")

    if not info["gpus"]:
        print("  Could not detect GPU information")
    else:
        for gpu in info["gpus"]:
            print(f"  Name: {gpu['name']}")

            if gpu["vram_gib"] is not None:
                print(f"  VRAM: {gpu['vram_gib']} GiB")
            else:
                print("  VRAM: Unknown")

    print("\n========================================")


def main():
    while True:
        print("\nAI Model Manager")
        print("1. Install & Run")
        print("2. List models")
        print("3. Install model")
        print("4. Run model")
        print("5. Check compatibility")
        print("6. System information")
        print("7. Verify model")
        print("8. Delete model")
        print("9. Exit")

        try:
            choice = input("\nChoose option: ").strip()

            if choice == "1":
                install_and_run()

            elif choice == "2":
                list_models()

            elif choice == "3":
                install_model()

            elif choice == "4":
                run_model()

            elif choice == "5":
                check_model_compatibility()

            elif choice == "6":
                show_system_info()

            elif choice == "7":
                verify_selected_model()

            elif choice == "8":
                delete_selected_model()

            elif choice == "9":
                print("Goodbye!")
                break

            else:
                print("Invalid option")

        except (KeyboardInterrupt, EOFError):
            print("\nOperation interrupted")


if __name__ == "__main__":
    main()
