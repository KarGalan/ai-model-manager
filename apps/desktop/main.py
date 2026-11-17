from core.model_manager import get_models, get_model_status


def list_models():
    models = get_models()

    print("\nAvailable models:")

    for model in models:
        status = get_model_status(model)

        print(f"\nName: {model['name']}")
        print(f"ID: {model['id']}")
        print(f"Status: {status}")


def main():
    while True:
        print("\nAI Model Manager")
        print("1. List models")
        print("2. Install model")
        print("3. Run model")
        print("4. Exit")

        choice = input("\nChoose option: ")

        if choice == "1":
            list_models()

        elif choice == "2":
            print("\nInstallation is not ready yet")

        elif choice == "3":
            print("\nRuntime is not ready yet")

        elif choice == "4":
            print("\nGoodbye!")
            break

        else:
            print("Invalid option")


if __name__ == "__main__":
    main()