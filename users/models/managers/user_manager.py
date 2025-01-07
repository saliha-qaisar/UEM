from django.contrib.auth.models import BaseUserManager


class UserManager(BaseUserManager):
    """
    Custom user manager for handling the creation of regular users and superusers.

    Methods:
        create_user(email, password, **extra_fields):
            Creates and saves a regular user with the provided email, password, and any extra fields.
            Raises a ValueError if email is not provided.

        create_superuser(email, password, **extra_fields):
            Creates and saves a superuser with the provided email, password, and any extra fields.
            Ensures that is_superuser and is_staff are set to True.
    """

    def create_user(self, phone_number, password, **extra_fields):
        """
        Creates and saves a regular user with the provided email, password, and any extra fields.

        Args:
            email (str): The user's email address (required).
            password (str): The user's password (required).
            **extra_fields: Additional fields to set for the user.

        Raises:
            ValueError: If the email is not provided.
            Exception: If any other error occurs during user creation.

        Returns:
            user: The created user instance.
        """
        if not phone_number:
            raise ValueError("The user must have phone_number.")

        try:
            user = self.model(phone_number=phone_number, **extra_fields)

            if password:
                user.set_password(password)
            user.save(using=self._db)

            return user
        except Exception as exp:
            raise exp

    def create_superuser(self, phone_number, password, **extra_fields):
        """
        Creates and saves a superuser with the provided email, password, and any extra fields.

        Ensures that the superuser has is_superuser and is_staff fields set to True.

        Args:
            email (str): The superuser's email address (required).
            password (str): The superuser's password (required).
            **extra_fields: Additional fields to set for the superuser.

        Returns:
            user: The created superuser instance.
        """
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_staff", True)

        return self.create_user(phone_number, password=password, **extra_fields)
