from django.contrib.auth.models import AbstractUser, PermissionsMixin
from django.db import models
from django.db.models import Q
from phonenumber_field.modelfields import PhoneNumberField

from users.enums import UserTypes, UserStatus, USER_STATUS_CHOICES
from users.enums.gender_type import GENDER_TYPE_CHOICES
from users.models.managers import UserManager
from users.models.timestamp import Timestamp


class BaseUser(AbstractUser, PermissionsMixin, Timestamp):
    """
    Base user model for the application, extending Django's AbstractBaseUser, PermissionsMixin, and Timestamp models.
    This model provides core fields such as email, first name, last name, and others. It also includes permissions-related fields
    like `is_active`, `is_staff`, and uses `email` as the username field for authentication.
    """

    email = models.EmailField(max_length=255, blank=True, null=True)
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    phone_number = PhoneNumberField(max_length=250, unique=True)
    profile_picture = models.ImageField(
        upload_to="assets/profile_pic", null=True, blank=True
    )
    date_of_birth = models.DateField(null=True, blank=True)
    authenticated_at = models.DateTimeField(null=True, blank=True)
    last_activity = models.DateTimeField(null=True, blank=True)
    is_logged_in = models.BooleanField(default=False, blank=True)
    is_blocked = models.BooleanField(default=False)
    gender = models.CharField(
        max_length=10, choices=GENDER_TYPE_CHOICES, null=True, blank=True
    )
    is_staff = models.BooleanField(default=False)
    token = models.CharField(max_length=256, blank=True, null=True)
    status = models.CharField(
        max_length=50, choices=USER_STATUS_CHOICES, default=UserStatus.ON_BOARDED
    )
    is_active = models.BooleanField(default=True)

    objects = UserManager()
    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = ["phone_number", "first_name", "last_name"]

    class Meta:
        ordering = ["-created_at"]

        constraints = [
            models.UniqueConstraint(
                fields=["email"],
                condition=~Q(email__in=[None, ""]),
                name="unique_email_not_null_or_empty",
            ),
        ]

    def __str__(self) -> str:
        """
        Returns the string representation of the user, which is the user's email.
        """
        return f"{self.phone_number} - {self.first_name} {self.last_name}"

    def save(self, *args, **kwargs):
        self.is_active = self.status == UserStatus.ACTIVE.value
        if self.is_superuser:
            self.is_active = True

        self.full_clean()
        super().save(*args, **kwargs)

    def _get_user_type(self):
        """
        Returns user type of created user.
        """

        if self.is_superuser:
            return UserTypes.ADMIN
        elif hasattr(self, UserTypes.EMPLOYEE) and hasattr(
            self.employee, UserTypes.SERVICE_PROVIDER
        ):
            return UserTypes.SERVICE_PROVIDER
        elif hasattr(self, UserTypes.EMPLOYEE):
            return UserTypes.EMPLOYEE
        elif hasattr(self, UserTypes.COORDINATOR):
            return UserTypes.COORDINATOR
        elif hasattr(self, UserTypes.CLIENT):
            return UserTypes.CLIENT

        else:
            return UserTypes.UNKNOWN

    def _get_serializer_class(self):
        """
        Returns the serializer class for the user.
        """

        from users.serializers import (
            BaseUserSerializer,
            ClientSerializer,
            CoordinatorSerializer,
            EmployeeSerializer,
        )

        user_type = self._get_user_type()

        if user_type == UserTypes.EMPLOYEE:
            return EmployeeSerializer
        elif user_type == UserTypes.COORDINATOR:
            return CoordinatorSerializer
        elif user_type == UserTypes.CLIENT:
            return ClientSerializer

        else:
            return BaseUserSerializer
