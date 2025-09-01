from django.contrib.contenttypes.fields import GenericRelation
from django.core.validators import MinValueValidator
from django.db import models

from users.models import Employee
from users.models.managers import ServiceProviderManager


class ServiceProvider(Employee):
    company_name = models.CharField(max_length=100, unique=True)
    company_registration_number = models.CharField(max_length=100, unique=True)
    vat_number = models.CharField(max_length=100, unique=True)
    iban_number = models.CharField(max_length=100, unique=True)
    workload_limit = models.IntegerField(default=1, validators=[MinValueValidator(1)])
    address = models.CharField(max_length=250)
    GenericRelation("jobs.Media", related_query_name="service_provider")
    objects = ServiceProviderManager()

    class Meta:
        verbose_name = "Service Provider"
        verbose_name_plural = "Service Providers"
        db_table = "service_provider"

    def __str__(self):
        """
        String representation of the Employee object.
        Includes the name, category type, and all associated skills.
        """
        skill_names = ", ".join(self.skills.values_list("name", flat=True))
        return f"{self.first_name} - {self.company_name} -  (Skills: {skill_names})"

    def save(self, *args, **kwargs) -> None:
        self.full_clean()
        self._is_service_provider = True
        super().save(*args, **kwargs)
