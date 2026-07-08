from django.contrib.auth.models import BaseUserManager


class VendorManager(BaseUserManager):
    def create_vendor(self, phone_number, **extra_fields):
        if not phone_number:
            raise ValueError("Phone number must be set for vendor")

        user = self.model(phone_number=phone_number, **extra_fields)
        user.set_password(None)
        user.save(using=self._db)
        return user
