from rest_framework.exceptions import ValidationError

from users.enums import UserStatus
from users.enums.user_types import UserTypes
from users.models import BaseUser
from users.enums.user_types import UserTypes
from users.utils import decode_token
from users.utils.serializers_utility import clean_error_message
from users.utils.employee_utility import get_employee_or_service_provider


def activate_user(user):
    if user.status != UserStatus.ACTIVE.value:
        from jobs.utils.slot_utility import append_employee_in_associated_slots

        user.is_active = True
        user.status = UserStatus.ACTIVE.value
        user.save(update_fields=["status"])
        user_type = user._get_user_type()
        if user_type == UserTypes.EMPLOYEE or user_type == UserTypes.SERVICE_PROVIDER:

            from notifications.utils import push_notification_to_coordinators

            append_employee_in_associated_slots.delay(user.id)
            user = get_employee_or_service_provider(user.id)
            title = (
                "Worker Activated"
                if user_type == UserTypes.EMPLOYEE
                else "Service Provider Activated"
            )
            type = (
                "WORKER_ACTIVE"
                if user_type == UserTypes.EMPLOYEE
                else "SERVICE_PROVIDER_ACTIVE"
            )
            message = (
                f"{user.first_name} is now active and available for jobs user utility"
                if user_type == UserTypes.EMPLOYEE
                else f"{user.company_name} is now active and available for jobs user utility"
            )
            push_notification_to_coordinators(
                title=title, message=message, type=type, data_id=user.id
            )


def get_user_or_404(phone_number):
    try:
        return BaseUser.objects.get_user_by_phone_number(phone_number)
    except BaseUser.DoesNotExist:
        raise ValidationError("No user found with this phone number.")


def get_coordinator_or_404(phone_number):
    try:
        from users.models.coordinator import Coordinator

        return Coordinator.objects.get_coordinator_by_email_or_phone(phone_number)
    except BaseUser.DoesNotExist:
        raise ValidationError("No Coordinator found with this phone number.")


def get_client_or_404(phone_number):
    try:
        from users.models.client import Client

        return Client.objects.get_client_by_email_or_phone(phone_number)
    except BaseUser.DoesNotExist:
        raise ValidationError("No client found with this phone number.")


def get_employee_or_404(phone_number):
    try:

        from users.models.employee import Employee

        return Employee.objects.get_employee_by_phone_number(phone_number)
    except BaseUser.DoesNotExist:
        raise ValidationError("No Employee found with this phone number.")


def get_user_from_token(request):
    from users.models import Client, Employee, Coordinator, ServiceProvider, UserToken

    auth_header = request.headers.get("Authorization")

    if not auth_header or not auth_header.startswith("Bearer "):
        return None

    token = auth_header.split(" ")[1]

    try:

        payload = decode_token(token)
        user_id = payload.get("id")
        user = BaseUser.objects.get(id=user_id)
        if user._get_user_type() == UserTypes.CLIENT:
            user = Client.objects.get(id=user_id)
        elif user._get_user_type() == UserTypes.EMPLOYEE:
            user = Employee.objects.get(id=user_id)
        elif user._get_user_type() in [
            UserTypes.COORDINATOR,
            UserTypes.FINANCE_MANAGER,
            UserTypes.INVENTORY_MANAGER,
            UserTypes.HR,
            UserTypes.SUPERVISOR,
            UserTypes.SUPER_ADMIN,
        ]:
            user = Coordinator.objects.get(id=user_id)
        elif user._get_user_type() == UserTypes.SERVICE_PROVIDER:
            user = ServiceProvider.objects.get(id=user_id)

        user_token = UserToken.objects.filter(
            user=user, token=token, is_active=True
        ).first()

        if not user_token or token != user_token.token:
            raise ValidationError("Invalid token")

        return user

    except Exception as e:
        err_message = clean_error_message(str(e))
        raise ValidationError(
            f"An error occurred while processing the token. {err_message}"
        )


def get_user_by_id(id):
    try:
        return BaseUser.objects.get_user_by_id(id)
    except BaseUser.DoesNotExist:
        raise ValidationError("No user found with this id.")


from jobs.models import Media
from jobs.enums import MediaType

from django.contrib.contenttypes.models import ContentType


def save_media_for_employee(
    media_urls_json, obj, user, media_type=MediaType.DEFAULT.value
):
    """
    Function to save media for a employee
    This can be reused across create, update, and partial_update methods.
    """

    try:

        if media_urls_json is None:
            return
        content_type = ContentType.objects.get_for_model(obj)

        media_instances = [
            Media(
                content_type=content_type,
                object_id=obj.id,
                oss_object_key=url,
                upload_by=user,
                media_type=media_type,
                metadata={},
            )
            for url in media_urls_json
        ]

        Media.objects.bulk_create(media_instances)
    except Exception as e:
        print("Error saving media URLs:", e)
        raise ValidationError("Failed to save media URLs.")


def delete_media_of_employee(obj, type=None):
    """
    Function to delete media for a job category.
    This can be reused across create, update, and partial_update methods.
    """
    try:

        media = Media.objects.filter(
            content_type=ContentType.objects.get_for_model(obj),
            object_id=obj.id,
        )
        if type:
            media = media.filter(media_type=type)

        for med in media:
            med.delete()

    except Exception as e:
        return Exception(
            f"Error occurred while deleting the attachments for subcategory {obj}"
        )
