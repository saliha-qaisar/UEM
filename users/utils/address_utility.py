from users.enums.user_types import UserTypes


def validate_address_boundry(user, latitude, longitude, is_contract_client=False):

    from users.models import ServiceLocation

    if is_contract_client or user._get_user_type() in [
        UserTypes.SERVICE_PROVIDER,
        UserTypes.EMPLOYEE,
    ]:
        is_within_ksa_check = ServiceLocation.is_within_ksa(
            float(latitude), float(longitude)
        )
        if not is_within_ksa_check:
            raise ValueError(
                "The provided address is outside the boundaries of Saudi Arabia."
            )
    elif user._get_user_type() == UserTypes.CLIENT:
        is_within_serviceable_location = ServiceLocation.is_location_serviceable(
            float(latitude), float(longitude)
        )
        if not is_within_serviceable_location:
            raise ValueError(
                "Services are currently unavailable in the specified region."
            )
    return True
