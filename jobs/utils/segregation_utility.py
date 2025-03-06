from rest_framework.exceptions import ValidationError

from jobs.models import SegregationType


def get_segregation_type_or_404(segregation_type_id):
    try:
        return SegregationType.objects.get(id=segregation_type_id)
    except SegregationType.DoesNotExist:
        raise Exception("No segregation type found.")
