
def check_compatibility(model, hardware, action="install"):
    if action not in ("install", "run"):
        raise ValueError("Unknown compatibility action")

    errors = []
    warnings = []

    requirements = model.get("requirements", {})

    # 1. Check supported model type
    if (
        model.get("runtime") != "llama.cpp"
        or model.get("task") != "text-generation"
    ):
        errors.append("Unsupported model runtime or task")

    # 2. Check operating system
    os_name = hardware.get("os")
    architecture = str(
        hardware.get("architecture", "")
    ).lower()

    if os_name != "Windows":
        errors.append("Current runtime supports Windows only")

    if architecture not in ("amd64", "x86_64"):
        errors.append("Current runtime requires x64")

    # 3. Check total RAM
    memory = hardware.get("memory", {})

    total_ram = memory.get("total_gib")
    available_ram = memory.get("available_gib")

    min_ram = requirements.get("min_ram_gib")

    if min_ram is None or total_ram is None:
        warnings.append("Total RAM requirement or value unknown")

    elif total_ram < min_ram:
        errors.append(
            f"Total RAM: {total_ram} GiB, "
            f"required: {min_ram} GiB"
        )

    # 4. Check currently available RAM
    min_available_ram = requirements.get(
        "min_available_ram_gib"
    )

    if min_available_ram is None or available_ram is None:
        warnings.append("Available RAM requirement or value unknown")

    elif available_ram < min_available_ram:
        warnings.append(
            f"Available RAM: {available_ram} GiB, "
            f"recommended: {min_available_ram} GiB"
        )

    # 5. Check disk space for installation
    if action == "install":
        disk = hardware.get("disk", {})
        free_disk = disk.get("free_gib")

        min_disk = requirements.get("min_free_disk_gib")

        if min_disk is None or free_disk is None:
            warnings.append("Disk requirement or value unknown")

        elif free_disk < min_disk:
            errors.append(
                f"Free disk: {free_disk} GiB, "
                f"required: {min_disk} GiB"
            )

    # 6. Determine final status
    if errors:
        status = "Incompatible"

    elif warnings:
        status = "Warning"

    else:
        status = "Compatible"

    return {
        "status": status,
        "errors": errors,
        "warnings": warnings
    }
