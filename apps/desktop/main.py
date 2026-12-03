from core.model_manager import get_models, get_model_status
from core.download_manager import download_model
from core.runtime_manager import RuntimeManager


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


def install_model():
    model = select_model()

    if model is None:
        return

    if get_model_status(model) == "Installed":
        print("Model is already installed")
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


def main():
    while True:
        print("\nAI Model Manager")
        print("1. List models")
        print("2. Install model")
        print("3. Run model")
        print("4. Exit")

        try:
            choice = input("\nChoose option: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nGoodbye!")
            break

        if choice == "1":
            list_models()

        elif choice == "2":
            install_model()

        elif choice == "3":
            try:
                run_model()
            except (KeyboardInterrupt, EOFError):
                print("\nChat interrupted")

        elif choice == "4":
            print("Goodbye!")
            break

        else:
            print("Invalid option")


if __name__ == "__main__":
    main()
