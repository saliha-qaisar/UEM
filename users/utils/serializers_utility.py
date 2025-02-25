def format_serializer_errors(serializer):
    """
    Format errors from a DRF serializer into a readable string.

    Args:
        serializer: A serializer instance that contains validation errors.

    Returns:
        A string containing formatted error messages.
    """
    error_messages = ""

    for field, messages in serializer.errors.items():
        for message in messages:
            error_messages += f"{field}: {message}\n"

    return error_messages.strip()


def format_service_provider_serializer_errors(serializer):
    """
    Format errors from a DRF serializer into a readable string.

    Args:
        serializer: A serializer instance that contains validation errors.

    Returns:
        A string containing formatted error messages.
    """
    error_messages = ""

    for field, messages in serializer.errors.items():
        for message in messages:
            if field == "phone_number" and "already exists" in message:
                message = "This service provider is already registered. Please enter a unique phone number."

            error_messages += f"{field}: {message}\n"

    return error_messages.strip()
