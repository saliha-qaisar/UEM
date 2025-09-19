from jobs.utils import validate_request_keys


def validate_refund_payload_structure(data):
    """
    Function to validate refund payload structure.
    """
    if data:
        validate_request_keys(
            request_data=data,
            required_keys=["job", "reason", "type"],
            optional_keys=[
                "description",
                "service",
                "additional_services",
                "additional_hours",
                "inventory_items",
            ],
            context="",
        )

        refund_items = {
            "service": {
                "type": dict,
                "required_keys": [
                    "job",
                    "charge_id",
                    "original_amount",
                    "refund_amount",
                ],
            },
            "additional_services": {
                "type": dict,
                "required_keys": [
                    "job_adds_on_request",
                    "charge_id",
                    "original_amount",
                    "refund_amount",
                ],
            },
            "additional_hours": {
                "type": dict,
                "required_keys": [
                    "job_adds_on_request",
                    "charge_id",
                    "original_amount",
                    "refund_amount",
                ],
            },
            "inventory_items": {
                "type": list,
                "required_keys": [
                    "inventory_request",
                    "item_assignment",
                    "charge_id",
                    "original_amount",
                    "refund_amount",
                    "barcode",
                ],
            },
        }

        if not any(data.get(key) for key in refund_items):
            raise Exception(
                "Please provide at least one refund item"
                " i.e service, additional_services, additional_hours, inventory_items."
            )

        for field, rules in refund_items.items():
            value = data.get(field)
            if value is None:
                continue

            if not isinstance(value, rules["type"]):
                raise Exception(
                    f"Please provide {field} in a valid format, must be a {rules['type'].__name__}."
                )

            if isinstance(value, dict):
                validate_request_keys(
                    request_data=value,
                    required_keys=rules["required_keys"],
                    context=f"{field} ",
                )

            if isinstance(value, list):
                if not value:
                    raise Exception(f"{field} must contain at least one item.")
                for i, item in enumerate(value, start=1):
                    if not isinstance(item, dict):
                        raise Exception(
                            f"Please provide {field} item at index {i} in a valid format, must be a dict."
                        )
                    validate_request_keys(
                        request_data=item,
                        required_keys=rules["required_keys"],
                        context=f"{field} at index {i} ",
                    )

        return True
    else:
        raise Exception("Request data cannot be empty.")
