import re

from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _


class CustomPasswordValidator:
    """
    Custom password validator enforcing:
    - At least 8 characters
    - At least one uppercase letter
    - At least one digit
    - At least one special character
    """

    def validate(self, password, user=None):
        if len(password) < 8:
            raise ValidationError(_("Password must be at least 8 characters long."))

        if not any(char.isupper() for char in password):
            raise ValidationError(
                _("Password must contain at least one uppercase letter.")
            )

        if not any(char.isdigit() for char in password):
            raise ValidationError(
                _("Password must contain at least one numeric digit.")
            )

        if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
            raise ValidationError(
                _("Password must contain at least one special character.")
            )

    def get_help_text(self):
        return _(
            "Your password must contain at least 8 characters, one uppercase letter, "
            "one number, and one special character."
        )
