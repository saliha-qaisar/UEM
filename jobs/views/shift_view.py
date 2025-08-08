from datetime import date, datetime, timezone

from django.core.exceptions import ObjectDoesNotExist
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from jobs.constants import day_mapping
from jobs.enums import ShiftResponse
from jobs.models import Calendar, Shift
from jobs.serializers.shift_serializer import ShiftSerializer
from jobs.utils import get_shift_for_employee_on_date, map_date_to_week
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.models import Employee


class ShiftViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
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
        try:
            employee_id = request.data.get("employee_id", None)
            given_date = request.data.get("date", None)
            shift_data = request.data.get("shifts", None)

            given_date = datetime.strptime(given_date, "%Y-%m-%d").date()

            employee = Employee.objects.get(id=employee_id)

            week = map_date_to_week(given_date.year, given_date.month, given_date.day)

            calendar, _ = Calendar.objects.get_or_create(
                employee=employee,
                year=given_date.year,
                month=given_date.month,
                week=week,
            )

            shift, created = Shift.objects.update_or_create(
                calendar=calendar,
                defaults={day_mapping[given_date.weekday()]: shift_data},
            )

            serializer = ShiftSerializer(shift)
            status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK

            return Response(serializer.data, status=status_code)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        except ObjectDoesNotExist as e:
            return Response({"error": str(e)}, status=status.HTTP_404_NOT_FOUND)
        except (TypeError, ValueError):
            return Response(
                {"error": ShiftResponse.SHIFT_400_INVALID_FORMAT},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["get"], url_path="filter")
    def filter(self, request):
        """
        Custom endpoint to filter shifts by any field.
        Pass query parameters in the request to filter the data.
        """
        try:
            queryset = Shift.objects.all()

            for field, value in request.query_params.items():
                if hasattr(Shift, field):
                    queryset = queryset.filter(**{field: value})

            serializer = ShiftSerializer(queryset, many=True)
            return Response(serializer.data)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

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
        try:
            given_date = request.query_params.get("date", None)
            if given_date:
                given_date = datetime.strptime(given_date, "%Y-%m-%d").date()
            else:
                given_date = date.today()
            shifts = get_shift_for_employee_on_date(given_date=given_date)
            return Response(shifts)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except (TypeError, ValueError):
            return Response(
                {"error": ShiftResponse.SHIFT_400_INVALID_FORMAT},
                status=status.HTTP_400_BAD_REQUEST,
            )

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
        try:
            employee_id = request.query_params.get("employee_id", None)
            given_date = request.query_params.get("date", None)

            try:

                given_date = datetime.strptime(given_date, "%Y-%m-%d").date()

            except (TypeError, ValueError):
                return Response(
                    {"error": ShiftResponse.SHIFT_400_INVALID_FORMAT},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            employee = Employee.objects.get(id=employee_id)

            shifts = get_shift_for_employee_on_date(
                employee=employee, given_date=given_date
            )

            return Response(shifts)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except ObjectDoesNotExist as e:
            return Response({"error": str(e)}, status=status.HTTP_404_NOT_FOUND)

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

        employee_id = request.query_params.get("employee_id", None)
        month = request.query_params.get("month", None)
        year = request.query_params.get("year", None)
        try:
            if not employee_id:
                raise Exception(
                    "Employee Id  is required to fetch shifts by month or year."
                )
            if not year:
                raise Exception("Year is required")
            try:
                employee = Employee.objects.get(id=employee_id)

            except Employee.DoesNotExist as e:
                raise ObjectDoesNotExist("Employee Doesn't exist")

            params = {"employee": employee, "year": year}
            if month:
                params["month"] = month

                shifts = get_shift_for_employee_on_date(**params)
                return Response(shifts)

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except ObjectDoesNotExist as e:
            return Response({"error": str(e)}, status=status.HTTP_404_NOT_FOUND)

    @action(
        detail=False,
        methods=["get"],
        url_path="get_shifts_of_employees",
        url_name="Get all shifts of employees",
    )
    def get_shift_of_employee(self, request):
        """
        Get all shifts of employees regardless of date.

        params:
         employee_id: id of employee of which shifts are to be fetched
        """
        try:
            employee_id = request.query_params.get("employee_id", None)
            employee = Employee.objects.get(id=employee_id)
            shifts = get_shift_for_employee_on_date(employee=employee)
            return Response(shifts)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except ObjectDoesNotExist as e:
            return Response({"error": str(e)}, status=status.HTTP_404_NOT_FOUND)
