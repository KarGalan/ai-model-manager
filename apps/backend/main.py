from core.model_manager import (
    get_models,
    get_model_status,
    delete_model
)

from core.download_manager import verify_model
from core.hardware_detector import get_hardware_info
from core.workflow_manager import ModelWorkflow

from core.storage import (
    init_db,
    save_turn,
    list_chats,
    get_chat,
    get_chat_messages
)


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


def chat_session(workflow, chat_id=None):
    messages = []

    if chat_id is not None:
        messages = get_chat_messages(
            chat_id,
            limit=6
        )

    try:
        print("\nStarting model...")

        workflow.start()

        print("Model is ready!")
        print("Type /exit to stop the chat.\n")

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

            # Save the successful turn in SQLite.
            try:
                chat_id = save_turn(
                    chat_id,
                    workflow.model["id"],
                    prompt,
                    answer
                )

            except Exception as error:
                print(f"History save failed: {error}")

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


def show_chat_history():
    chats = list_chats()

    if not chats:
        print("\nNo saved chats yet")
        return

    print("\n========== CHAT HISTORY ==========")

    for chat in chats:
        print(
            f"\nID: {chat['id']} "
            f"| Model: {chat['model_id']}"
        )
        print(f"Title: {chat['title']}")
        print(f"Created: {chat['created_at']}")

    choice = input(
        "\nEnter chat ID to resume (Enter to return): "
    ).strip()

    if not choice:
        return

    if not choice.isdigit():
        print("Invalid chat ID")
        return

    chat_id = int(choice)
    chat = get_chat(chat_id)

    if chat is None:
        print("Chat not found")
        return

    model = next(
        (
            model for model in get_models()
            if model["id"] == chat["model_id"]
        ),
        None
    )

    if model is None:
        print("Chat model is not in the catalog")
        return

    if get_model_status(model) not in (
        "Installed", "Unverified"
    ):
        print("Model is not installed")
        return

    workflow = ModelWorkflow(model)

    if not confirm_compatibility(workflow, "run"):
        return

    print("\nPrevious messages:")

    for message in get_chat_messages(chat_id):
        print(
            f"{message['role']}: {message['content']}"
        )

    chat_session(workflow, chat_id=chat_id)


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
        print("Model files deleted")
        print(f"Status: {get_model_status(model)}")

    except Exception as error:
        print(f"Deletion failed: {error}")


def check_model_compatibility():
    model = select_model()

    if model is None:
        return

    workflow = ModelWorkflow(model)

    action = (
        "run"
        if get_model_status(model) in (
            "Installed", "Unverified"
        )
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
    try:
        init_db()
    except Exception as error:
        print(f"Database initialization failed: {error}")
        return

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
        print("9. Chat history")
        print("10. Exit")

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
                show_chat_history()

            elif choice == "10":
                print("Goodbye!")
                break

            else:
                print("Invalid option")

        except (KeyboardInterrupt, EOFError):
            print("\nOperation interrupted")


if __name__ == "__main__":
    main()
