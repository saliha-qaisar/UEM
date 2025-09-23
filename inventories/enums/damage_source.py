from enum import StrEnum


class DamageSource(StrEnum):
    """
    Enum for damage source types.
    """

    RECEIVED_AS_DAMAGED = "Received as Damaged"
    WAREHOUSE_DAMAGE = "Warehouse Damage"
    DELIVERY_DAMAGE = "Delivery Damage"
    WORKER_RETURN_AS_DAMAGED = "Worker Return as Damaged"


DAMAGE_SOURCE_CHOICES = [(type.value, type.value) for type in DamageSource]
