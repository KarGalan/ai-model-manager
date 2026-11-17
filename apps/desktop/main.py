from core.model_manager import get_models, get_model_status
from core.download_manager import download_model


def list_models():
    models = get_models()

    print("\nAvailable models:")

    for model in models:
        print(f"\nName: {model['name']}")
        print(f"ID: {model['id']}")
        print(f"Status: {get_model_status(model)}")


def install_model():
    models = get_models()

    list_models()

    model_id = input("\nEnter model ID: ").strip()

    model = next(
        (m for m in models if m["id"] == model_id),
        None
    )

    if model is None:
        print("Model not found")
        return

    if get_model_status(model) == "Installed":
        print("Model is already installed")
        return

    try:
        path = download_model(model)
        print(f"\nModel installed: {path}")

    except Exception as error:
        print(f"Installation failed: {error}")


def main():
    while True:
        print("\nAI Model Manager")
        print("1. List models")
        print("2. Install model")
        print("3. Run model")
        print("4. Exit")

        choice = input("\nChoose option: ").strip()

        if choice == "1":
            list_models()

        elif choice == "2":
            install_model()

        elif choice == "3":
            print("Runtime is not ready yet")

        elif choice == "4":
            print("Goodbye!")
            break

        else:
            print("Invalid option")


if __name__ == "__main__":
    main()