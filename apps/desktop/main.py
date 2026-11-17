
from core.model_manager import get_models


while True:
    print("AI Model Manager")

    print("1. List models")
    print("2. Install model")
    print("3. Run model")
    print("4. Exit")

    choice = input("Choose option: ")

    if choice == "1":
        models = get_models()
        print("\n Available models: \n")
        for model in models:
            print(f" - {model['name']} \n")
            
    elif choice == "2":
        print("\n Installation is not ready yet\n")
    elif choice == "3":
        print("\n Model runtime is not ready yet\n")
    elif choice == "4":
        print("\nGoodbye!\n")
        break
    else:
        print("Invalid option\n")
        