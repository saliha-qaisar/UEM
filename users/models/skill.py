from django.contrib.postgres.fields import ArrayField
from django.db import models

from users.models.timestamp import Timestamp


class Skill(Timestamp):
    name = models.CharField(max_length=50, unique=True)
    description = models.CharField(max_length=250)
    is_active = models.BooleanField(default=True)

    def __str__(self) -> str:
        return f"{self.name} - {self.description}" if self.description else self.name
