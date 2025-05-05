from datetime import datetime
from django.forms import ValidationError
from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework import status

from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.views import CustomPagination
from users.utils import check_holiday

from jobs.models import Slot
from jobs.serializers import SlotSerializer
from jobs.utils.segregation_utility import get_segregation_type_or_404
from jobs.utils import (
    get_all_available_slots_with_spillage_against_date,
    get_job_with_job_employees_by_id,
)
from users.utils.serializers_utility import clean_error_message
from jobs.enums import JobType


class SlotViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Slot.objects.all()
    serializer_class = SlotSerializer
    pagination_class = CustomPagination

    @action(detail=False, methods=["get"], url_path="filter")
    def filter(self, request):
        """
        Custom endpoint to filter  by any field.
        Pass query parameters in the request to filter the data.
        """
        queryset = Slot.objects.all()

        for field, value in request.query_params.items():
            if hasattr(Slot, field):
                queryset = queryset.filter(**{field: value})

        serializer = SlotSerializer(queryset, many=True)

        return Response(serializer.data)

    @action(detail=False, methods=["get"], url_path="get_available_slots_against_date")
    def get_available_slots_against_date(self, request):
        """
        Parameters:
            - segregation_type_id (int): ID of the job sub-category type for which slots are to be retrieved.
            - date (str): The date for which slots need to be retrieved.
            - number_of_hours (Optional, int): Required if the segregation type is hourly-based.
            - number_of_workers (Optional, int): Required if the segregation type is hourly-based.

        Returns:

            - list: A list of valid slots for the specified date, including available employees/service providers and their corresponding workload.

        """
        try:
            date = request.query_params.get("date", None)
            selected_date = datetime.strptime(date, "%Y-%m-%d").date()

            if selected_date < datetime.today().date():

                raise ValidationError(
                    "Invalid date selection: Please provide today's date or a future date to retrieve valid slots. Past dates are not allowed."
                )

            no_of_hours = request.query_params.get("number_of_hours", None)
            no_of_employees = request.query_params.get("number_of_workers", None)
            segregation_type_id = request.query_params.get("segregation_type_id", None)
            job_id = request.query_params.get("job_id", None)

            if not date or not segregation_type_id:

                raise ValidationError("Date or Segregation Type is required.")

            seggregation_type = get_segregation_type_or_404(
                segregation_type_id=segregation_type_id
            )
            if seggregation_type.job_type == JobType.FIXED.value:

                no_of_hours = seggregation_type.no_of_hours
                no_of_employees = seggregation_type.no_of_employees

            else:

                if not no_of_hours or not no_of_employees:
                    raise ValidationError(
                        "Number of hours and Number of workers are required in case of Hourly Type Job"
                    )
            job = None
            if job_id:

                job = get_job_with_job_employees_by_id(int(job_id))
            if check_holiday(selected_date):
                raise ValidationError("Selected date is a holiday.")

            slots = get_all_available_slots_with_spillage_against_date(
                date, no_of_hours, no_of_employees, seggregation_type, job
            )

            return Response(slots)

        except Exception as e:
            err_msg = clean_error_message(str(e))

            return Response({"error": err_msg}, status=status.HTTP_400_BAD_REQUEST)
