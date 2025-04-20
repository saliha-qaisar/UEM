from rest_framework.exceptions import ValidationError
from users.enums import UserStatus
from users.enums.user_types import UserTypes
from users.models import BaseUser
from users.utils import decode_token


def activate_user(user):
    if user.status != UserStatus.ACTIVE.value:
        user.is_active = True
        user.status = UserStatus.ACTIVE.value
        user.save(update_fields=["status"])


def get_user_or_404(phone_number):
    try:
        return BaseUser.objects.get_user_by_phone_number(phone_number)
    except BaseUser.DoesNotExist:
        raise ValidationError("No user found with this phone number.")


def get_user_from_token(request):
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return None

    token = auth_header.split(" ")[1]

    try:
        from users.models import Client, Employee, Coordinator, ServiceProvider

        payload = decode_token(token)
        user_id = payload.get("id")
        user = BaseUser.objects.get(id=user_id)
        if user._get_user_type() == UserTypes.CLIENT:
            user = Client.objects.get(id=user_id)
        elif user._get_user_type() == UserTypes.EMPLOYEE:
            user = Employee.objects.get(id=user_id)
        elif user._get_user_type() == UserTypes.COORDINATOR:
            user = Coordinator.objects.get(id=user_id)
        elif user._get_user_type() == UserTypes.SERVICE_PROVIDER:
            user = ServiceProvider.objects.get(id=user_id)

        if token != user.token:
            raise ValidationError("Invalid token")

        return user

    except Exception as e:
        raise ValidationError(f"An error occurred while processing the token. {str(e)}")


def get_user_by_id(id):
    try:
        return BaseUser.objects.get_user_by_id(id)
    except BaseUser.DoesNotExist:
        raise ValidationError("No user found with this id.")
