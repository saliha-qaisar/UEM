import ast

from django.forms import ValidationError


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


def format_validation_errors(errors):
    """
    Format errors from a DRF serializer into a readable string.

    Args:
        errors (dict or list or ValidationError): The errors from a DRF serializer or a ValidationError instance.

    Returns:
        str: A string containing formatted error messages.
    """
    error_messages = ""

    # If errors is a ValidationError instance, extract the error details
    if isinstance(errors, ValidationError):
        errors = errors.detail  # Get the error details (which is a dictionary)

    # If errors is a list (for cases like non-field errors)
    if isinstance(errors, list):
        for message in errors:
            error_messages += f"Non-field error: {message}\n"

    # If errors is a dictionary (common case)
    elif isinstance(errors, dict):
        for field, messages in errors.items():
            # If the error messages are a list
            if isinstance(messages, list):
                for message in messages:
                    error_messages += f"{field}: {message}\n"
            # If the error message is a string (non-field or custom errors)
            elif isinstance(messages, str):
                error_messages += f"{field}: {messages}\n"
            # Handle nested dictionaries (if any)
            elif isinstance(messages, dict):
                for sub_field, sub_messages in messages.items():
                    for sub_message in sub_messages:
                        error_messages += f"{field} - {sub_field}: {sub_message}\n"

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
    import re

    if ":" in error_str and "ErrorDetail" in error_str:

        pattern = r'[\'"]?(\w+)[\'"]?\s*:\s*\[?ErrorDetail\(string=[\'"]([^\'"]+)[\'"]'

        matches = re.findall(pattern, error_str)

        if matches:

            result = {}
            for field, message in matches:
                result[field] = message

            return ", ".join(
                [f"{field}: {message}" for field, message in result.items()]
            )
    if "ErrorDetail" in error_str:
        pattern = r"ErrorDetail\(string='([^']+)', code='[^']+'\)"

        matches = re.findall(pattern, error_str)

        if matches:
            result = {}
            for full_message in matches:
                if ":" in full_message:
                    field, message = full_message.split(":", 1)
                    result[field.strip()] = message.strip()
                else:
                    result["error"] = full_message.strip()

            return ", ".join(f"{field}: {msg}" for field, msg in result.items())

    if "ErrorDetail" in error_str:
        import re

        match = re.search(r"string=[\'\"](.*?)[\'\"]", error_str)
        if match:
            return match.group(1)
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

    return error_str
