from django.contrib.auth.models import BaseUserManager
from django.contrib.auth.password_validation import validate_password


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

    def create_employee(self, phone_number, **extra_fields):
        if not phone_number:
            raise ValueError("Phone number must be set for Employee")

        user = self.model(phone_number=phone_number, **extra_fields)
        user.set_password(None)
        user.save(using=self._db)
        return user

    def create_superuser(
        self, email=None, phone_number=None, password=None, **extra_fields
    ):
        """Create and return a superuser with an email or phone number and password."""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        return self.create_user(
            email=email, phone_number=phone_number, password=password, **extra_fields
        )
