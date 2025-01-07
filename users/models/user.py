from datetime import datetime, timedelta
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models
from django.db.models import Q
from users.enums import UserTypes
from users.models.managers.user_manager import UserManager
from users.enums.gender_type import GENDER_TYPE_CHOICES
from users.models.timestamp import Timestamp
from phonenumber_field.modelfields import PhoneNumberField
from users.utils.otp import generate_otp, send_otp


class BaseUser(AbstractBaseUser, PermissionsMixin, Timestamp):
    """
    Base user model for the application, extending Django's AbstractBaseUser, PermissionsMixin, and Timestamp models.
    This model provides core fields such as email, first name, last name, and others. It also includes permissions-related fields
    like `is_active`, `is_staff`, and uses `email` as the username field for authentication.
    """

    email = models.EmailField(max_length=255, blank=True, null=True)
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    phone_number = PhoneNumberField(max_length=250, unique=True)
    address = models.CharField(max_length=250)
    date_of_birth = models.DateField(null=True, blank=True)
    is_logged_in = models.BooleanField(default=False, blank=True)
    is_active = models.BooleanField(default=True)
    gender = models.CharField(max_length=10, choices=GENDER_TYPE_CHOICES)
    is_staff = models.BooleanField(default=False)
    otp = models.CharField(max_length=6, null=True, blank=True)
    otp_expiry = models.DateTimeField(blank=True, null=True)
    max_otp_try = models.IntegerField(default=3)
    otp_max_out = models.DateTimeField(blank=True, null=True)

    objects = UserManager()
    USERNAME_FIELD = "phone_number"
    REQUIRED_FIELDS = []

    class Meta:
        ordering = ["-created_at"]

        constraints = [
            models.UniqueConstraint(
                fields=["email"], condition=~Q(email=None), name="unique_email_not_null"
            ),
        ]

    def __str__(self) -> str:
        """
        Returns the string representation of the user, which is the user's email.
        """
        return f"{self.phone_number} - {self.first_name} {self.last_name}"

    def _get_user_type(self):
        """
        Returns user type of created user.
        """
        if self.is_staff or self.is_superuser:
            return UserTypes.ADMIN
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
            CoordinatorSerializer,
            EmployeeSerializer,
            ClientSerializer,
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

    def generate_and_send_otp(self):
        """
        Generates a new OTP for the user and sends it via SMS to the user's phone number.

        The OTP is valid for 5 minutes and the user is allowed to make 3 incorrect OTP attempts
        before the OTP is disabled for the next 24 hours.

        :return: None
        """
        self.otp = generate_otp()
        self.otp_expiry = datetime.now() + timedelta(minutes=5)
        self.max_otp_try -= 1
        self.save()

        send_otp(self.phone_number, self.otp)
