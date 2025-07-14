from django.contrib.auth.models import BaseUserManager
from django.contrib.auth.password_validation import validate_password

from users.enums.user_status import UserStatus


class UserManager(BaseUserManager):
    def create_user(
        self, username, email=None, phone_number=None, password=None, **extra_fields
    ):
        if not username:
            raise ValueError("The username must be set")

        email = self.normalize_email(email)

        user = self.model(
            username=username, email=email, phone_number=phone_number, **extra_fields
        )
        user.set_password(password)
        validate_password(password, user)
        user.save(using=self._db)
        return user

    def create_superuser(
        self, email=None, phone_number=None, password=None, **extra_fields
    ):
        """Create and return a superuser with an email or phone number and password."""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("status", UserStatus.ACTIVE.value)
        return self.create_user(
            email=email, phone_number=phone_number, password=password, **extra_fields
        )

    def get_user_by_phone_number(self, phone_number):
        """
        Retrieve an user by phone number.
        """
        return self.get(phone_number=phone_number)

    def get_user_by_id(self, id):
        """
        Retrieve an user by ID.
        """
        return self.get(pk=id)
