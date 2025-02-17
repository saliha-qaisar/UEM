from enum import StrEnum


class MeasurementUnitTypes(StrEnum):
    """
    Enum for measurement unit types.
    """

    GRAM = "g"
    KILOGRAM = "kg"
    POUND = "lb"
    OUNCE = "oz"
    TON = "t"
    MILILITER = "ml"
    LITER = "l"
    CENTIMETER = "cm"
    METER = "m"
    INCH = "inch"
    FOOT = "ft"
    YARD = "yd"
    PIECE = "pcs"
    UNIT = "unit"
    PACK = "pack"
    BOX = "box"
    SQUARE_METER = "m²"
    SQUARE_FOOT = "ft²"


MEASUREMENT_UNIT_CHOICES = [(type.value, type.value) for type in MeasurementUnitTypes]
