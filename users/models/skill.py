from django.db import models
from django.contrib.postgres.fields import ArrayField

from users.models.timestamp import Timestamp


class Skill(Timestamp):
    name = models.CharField(max_length=50, unique=True)
    equipments = ArrayField(models.CharField(max_length=100), blank=True, default=list)

    def __str__(self) -> str:
        return self.name
