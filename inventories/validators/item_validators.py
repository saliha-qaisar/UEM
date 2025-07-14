from PIL import Image
from rest_framework.exceptions import ValidationError


def validate_image_format(image):
    """
    Validates that the uploaded image is in PNG or JPG format and within 800x400 dimensions.
    """
    if not image:
        return
    allowed_formats = ["JPEG", "JPG", "PNG"]

    try:
        img = Image.open(image)
        img_format = img.format.upper()
        if img_format not in allowed_formats:
            raise ValidationError("Only PNG and JPG images are allowed.")

        max_width, max_height = 800, 400
        if img.width > max_width or img.height > max_height:
            raise ValidationError(
                f"Image size should not exceed {max_width}x{max_height} pixels."
            )

    except Exception as e:
        raise ValidationError("Invalid image file.")
