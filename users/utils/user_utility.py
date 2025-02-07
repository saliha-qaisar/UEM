from rest_framework.exceptions import ValidationError
from users.enums import UserStatus
from users.models import BaseUser


def activate_user(user):
    if user.status.lower() != UserStatus.ACTIVE.value:
        user.status = UserStatus.ACTIVE.value
        user.save(
            update_fields=["status"]
        )

def get_user_or_404(phone_number):
    try:
        return BaseUser.objects.get_user_by_phone_number(phone_number)
    except BaseUser.DoesNotExist:
        raise ValidationError({"error": "No user found with this phone number."})
