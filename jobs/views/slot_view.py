from datetime import datetime, timedelta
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
import os

AVAILABLE_SLOT_DAYS = int(os.getenv("NO_OF_SLOT_DAYS", 7))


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
            assignment = request.query_params.get("assignment", False)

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
                date,
                int(no_of_hours),
                int(no_of_employees),
                seggregation_type,
                job,
                assignment=assignment,
            )

            return Response(slots)

        except Exception as e:
            err_msg = clean_error_message(str(e))

            return Response({"error": err_msg}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=False, methods=["get"], url_path="get_available_slots_next_seven_days"
    )
    def get_available_slots_next_seven_days(self, request):
        """
        Retrieves available slots for the next 7 days starting from today.

        Query Parameters:
            - segregation_type_id (int): Required. ID of the job sub-category type.
            - number_of_hours (Optional[int]): Required for Hourly type jobs.
            - number_of_workers (Optional[int]): Required for Hourly type jobs.
            - job_id (Optional[int]): If editing an existing job, its ID.

        Returns:
            - dict: Keys as dates, values as list of available slots.
        """
        try:
            segregation_type_id = request.query_params.get("segregation_type_id")
            no_of_hours = request.query_params.get("number_of_hours")
            no_of_employees = request.query_params.get("number_of_workers")
            job_id = request.query_params.get("job_id")

            if not segregation_type_id:
                raise ValidationError("Parameter 'segregation_type_id' is required.")

            segregation_type = get_segregation_type_or_404(
                segregation_type_id=segregation_type_id
            )

            if segregation_type.job_type == JobType.FIXED.value:
                no_of_hours = segregation_type.no_of_hours
                no_of_employees = segregation_type.no_of_employees
            else:
                if not no_of_hours or not no_of_employees:
                    raise ValidationError(
                        "Parameters 'number_of_hours' and 'number_of_workers' are required for Hourly type jobs."
                    )

            job = None
            if job_id:
                job = get_job_with_job_employees_by_id(int(job_id))

            today = datetime.today().date()
            results = {}

            for i in range(AVAILABLE_SLOT_DAYS):
                current_date = today + timedelta(days=i)

                if check_holiday(current_date):
                    results[str(current_date)] = []
                    continue

                try:
                    slots = get_all_available_slots_with_spillage_against_date(
                        str(current_date),
                        no_of_hours,
                        no_of_employees,
                        segregation_type,
                        job,
                    )
                    results[str(current_date)] = slots
                except Exception as slot_error:
                    raise Exception(slot_error)

            return Response(results, status=status.HTTP_200_OK)

        except Exception as e:
            err_msg = clean_error_message(str(e))
            return Response({"error": err_msg}, status=status.HTTP_400_BAD_REQUEST)
