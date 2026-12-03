from core.model_manager import get_models, get_model_status
from core.download_manager import download_model
from core.runtime_manager import RuntimeManager
from core.hardware_detector import get_hardware_info
from core.compatibility_engine import check_compatibility


def list_models():
    print("\nAvailable models:")

    for model in get_models():
        print(f"\nName: {model['name']}")
        print(f"ID: {model['id']}")
        print(f"Status: {get_model_status(model)}")


def select_model():
    list_models()
    model_id = input("\nEnter model ID: ").strip()

    for model in get_models():
        if model["id"] == model_id:
            return model

    print("Model not found")
    return None


def evaluate_compatibility(model, action):
    try:
        hardware = get_hardware_info()

        result = check_compatibility(
            model,
            hardware,
            action
        )

    except Exception as error:
        print(f"Compatibility check failed: {error}")
        return None

    print("\n========== COMPATIBILITY ==========")
    print(f"Model: {model['name']}")
    print(f"Action: {action}")
    print(f"CPU compatibility: {result['status']}")

    for error in result["errors"]:
        print(f"[ERROR] {error}")

    for warning in result["warnings"]:
        print(f"[WARNING] {warning}")

    if result["status"] == "Compatible":
        print("Basic requirements are satisfied")

    print("Note: This check does not guarantee startup")
    print("===================================")

    return result


def confirm_compatibility(model, action):
    result = evaluate_compatibility(model, action)

    if result is None:
        return False

    if result["status"] == "Incompatible":
        print("Operation blocked: incompatible hardware")
        return False

    if result["status"] == "Warning":
        choice = input(
            "Continue despite warnings? (y/n): "
        ).strip().lower()

        return choice in ("y", "yes")

    return True


def check_model_compatibility():
    model = select_model()

    if model is None:
        return

    if get_model_status(model) == "Installed":
        action = "run"
    else:
        action = "install"

    evaluate_compatibility(model, action)


def install_model():
    model = select_model()

    if model is None:
        return

    if get_model_status(model) == "Installed":
        print("Model is already installed")
        return

    if not confirm_compatibility(model, "install"):
        return

    try:
        path = download_model(model)
        print(f"Model installed: {path}")

    except Exception as error:
        print(f"Installation failed: {error}")


def run_model():
    model = select_model()

    if model is None:
        return

    if get_model_status(model) != "Installed":
        print("Model is not installed")
        return

    if not confirm_compatibility(model, "run"):
        return

    runtime = RuntimeManager()

    try:
        print("\nStarting model...")
        runtime.start(model)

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
                answer = runtime.chat(model["id"], updated)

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
        runtime.stop()
        print("Model stopped")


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
        print("1. List models")
        print("2. Install model")
        print("3. Run model")
        print("4. Check compatibility")
        print("5. System information")
        print("6. Exit")

        try:
            choice = input("\nChoose option: ").strip()

            if choice == "1":
                list_models()

            elif choice == "2":
                install_model()

            elif choice == "3":
                run_model()

            elif choice == "4":
                check_model_compatibility()

            elif choice == "5":
                show_system_info()

            elif choice == "6":
                print("Goodbye!")
                break

            else:
                print("Invalid option")

        except (KeyboardInterrupt, EOFError):
            print("\nOperation interrupted")


if __name__ == "__main__":
    main()
