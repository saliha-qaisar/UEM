from datetime import date, datetime
from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication
from django.core.exceptions import ObjectDoesNotExist
from rest_framework import status

from users.models import Employee

from jobs.models import Shift, Calendar
from jobs.serializers import ShiftSerializer
from jobs.utils import get_shift_for_employee_on_date, map_date_to_week
from jobs.constants import day_mapping


class ShiftViewSet(ModelViewSet):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Shift.objects.all()
    serializer_class = ShiftSerializer

    @action(
        detail=False,
        methods=["post"],
        url_path="create_shift_against_date",
        url_name="Create a shift against a date",
    )
    def create_shift(self, request):
        """
        Create a shift against a specific date and employee.
        """
        employee_id = request.data.get("employee_id")
        given_date = request.data.get("date")
        shift_data = request.data.get("shifts")

        if not employee_id:
            return Response({"error": "employee_id is required"}, status=400)
        if not given_date:
            return Response({"error": "date is required"}, status=400)
        if not shift_data:
            return Response({"error": "shifts data is required"}, status=400)

        try:
            given_date = datetime.strptime(given_date, "%Y-%m-%d").date()
        except ValueError:
            return Response(
                {"error": "Invalid date format. Use YYYY-MM-DD."}, status=400
            )

        employee = Employee.objects.filter(id=employee_id).first()
        if not employee:
            return Response({"error": "Employee not found"}, status=404)
        week = map_date_to_week(given_date.year, given_date.month, given_date.day)

        calendar, _ = Calendar.objects.get_or_create(
            employee=employee, year=given_date.year, month=given_date.month, week=week
        )

        shift, created = Shift.objects.update_or_create(
            calendar=calendar,
            defaults={day_mapping[given_date.weekday()]: shift_data},
        )

        serializer = ShiftSerializer(shift)
        status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        return Response(serializer.data, status=status_code)

    @action(detail=False, methods=["get"], url_path="filter")
    def filter(self, request):
        """
        Custom endpoint to filter shifts by any field.
        Pass query parameters in the request to filter the data.
        """
        queryset = Shift.objects.all()

        for field, value in request.query_params.items():
            if hasattr(Shift, field):
                queryset = queryset.filter(**{field: value})

        serializer = ShiftSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(
        detail=False,
        methods=["get"],
        url_path="get_shift_by_date",
        url_name="Get All the shifts on Specific Date",
    )
    def get_shift_by_date(self, request):
        """
        Get All the shifts on Specific Date

        params :
         date: date of which shifts are to be fetched


        """
        given_date = request.query_params.get("date")
        if given_date:
            given_date = datetime.strptime(given_date, "%Y-%m-%d").date()
        else:
            given_date = date.today()
        shifts = get_shift_for_employee_on_date(given_date=given_date)
        return Response(shifts)

    @action(
        detail=False,
        methods=["get"],
        url_path="get_shift_of_employee_by_date",
        url_name="Get shift of employee by Date",
    )
    def get_shift_of_employee_by_date(self, request):
        """
        Get shift of employee by Date

        params:
         employee_id: id of employee of which shifts are to be fetched
         date: date of which shifts are to be fetched
        """
        employee_id = request.query_params.get("employee_id")
        given_date = request.query_params.get("date")

        if not employee_id:
            return Response({"error": "employee_id is required"}, status=400)

        if not given_date:
            return Response({"error": "given_date is required"}, status=400)

        try:

            given_date = datetime.strptime(given_date, "%Y-%m-%d").date()

        except ValueError:
            return Response(
                {"error": "Invalid date format. Use YYYY-MM-DD."}, status=400
            )

        employee = Employee.objects.filter(id=employee_id).first()
        if not employee:
            raise ObjectDoesNotExist({"error": "Employee not found"})

        try:

            shifts = get_shift_for_employee_on_date(
                employee=employee, given_date=given_date
            )

            return Response(shifts)
        except Exception as e:
            return Response({"error": str(e)}, status=400)

    @action(
        detail=False,
        methods=["get"],
        url_path="get_shifts_of_employee",
        url_name="Get all shifts of employees",
    )
    def get_shift_of_employee(self, request):
        """
        Get all shifts of employees regardless of date.

        params:
         employee_id: id of employee of which shifts are to be fetched
        """
        employee_id = request.query_params.get("employee_id")
        if not employee_id:
            return Response({"error": "employee_id is required"}, status=400)

        employee = Employee.objects.filter(id=employee_id).first()
        if not employee:
            raise ObjectDoesNotExist({"error": "Employee not found"})

        try:
            shifts = get_shift_for_employee_on_date(employee=employee)
            return Response(shifts)
        except Exception as e:
            return Response({"error": str(e)}, status=400)

    @action(
        detail=False,
        methods=["get"],
        url_path="get_shifts_of_employee_by_month_or_year",
        url_name="Get Shifts of employee of an year or month",
    )
    def get_shift_of_employee(self, request):
        """
        Get Shifts of employee of an year or month

        params:
         employee_id: id of employee of which shifts are to be fetched
         month (Optional): month of which shifts are to be fetched.
         year: year of which shifts are to be fetched



        """
        employee_id = request.query_params.get("employee_id")
        month = request.query_params.get("month")
        year = request.query_params.get("year")

        if not employee_id:
            return Response({"error": "employee_id is required"}, status=400)
        if not year:
            return Response({"error": "year is required"}, status=400)

        employee = Employee.objects.filter(id=employee_id).first()
        if not employee:
            raise ObjectDoesNotExist({"error": "Employee not found"})

        # Prepare parameters for the function
        params = {"employee": employee, "year": year}
        if month:
            params["month"] = month
        try:
            shifts = get_shift_for_employee_on_date(**params)
            return Response(shifts)
        except Exception as e:
            return Response({"error": str(e)}, status=400)
