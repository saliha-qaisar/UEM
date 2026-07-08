def validate_request_keys(
    request_data, required_keys=None, optional_keys=None, context=""
):
    required_keys = set(required_keys or [])
    optional_keys = set(optional_keys or [])
    allowed_keys = required_keys | optional_keys

    missing_keys = required_keys - request_data.keys()
    if missing_keys:
        raise Exception(f"{context}Missing required fields: {', '.join(missing_keys)}")

    unexpected_keys = set(request_data.keys()) - allowed_keys
    if unexpected_keys:
        raise Exception(f"{context}Unexpected fields: {', '.join(unexpected_keys)}")

    return None
