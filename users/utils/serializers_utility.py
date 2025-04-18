import ast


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


def clean_error_message(error):
    """Clean error messages and return a string."""
    error_str = str(error)
    try:
        parsed = ast.literal_eval(error_str)
        if isinstance(parsed, dict):
            return ", ".join(
                v[0] if isinstance(v, list) else str(v) for v in parsed.values()
            )
        elif isinstance(parsed, list):
            return ", ".join(str(item) for item in parsed)
    except (ValueError, SyntaxError):
        pass

    if ":" in error_str and "ErrorDetail" in error_str:
        import re

        pattern = r'[\'"]?(\w+)[\'"]?\s*:\s*\[?ErrorDetail\(string=[\'"]([^\'"]+)[\'"]'

        matches = re.findall(pattern, error_str)

        if matches:

            result = {}
            for field, message in matches:
                result[field] = message

            return ", ".join(
                [f"{field}: {message}" for field, message in result.items()]
            )

    elif "ErrorDetail" in error_str:
        import re

        match = re.search(r"string=[\'\"](.*?)[\'\"]", error_str)
        if match:
            return match.group(1)

    return error_str
