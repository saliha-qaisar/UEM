class CommonUserFieldsMixin:
    """Mixin containing common fields for User serializers."""

    common_fields = [
        "email",
        "first_name",
        "last_name",
        "phone_number",
        "profile_picture",
        "date_of_birth",
        "gender",
        "status",
        "is_blocked",
    ]
