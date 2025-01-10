from enum import StrEnum


class PlanType(StrEnum):
    ON_DEMAND = "On-Demand"
    FIXED = "Fixed"


PLAN_TYPE_CHOICES = [(type.value, type.value) for type in PlanType]
