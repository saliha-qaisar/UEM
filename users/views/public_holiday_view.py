import datetime
from datetime import date, datetime

from django.db.models import Q
from django.forms import ValidationError

from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.filters import SearchFilter
from rest_framework.exceptions import PermissionDenied


from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.constants.user import PUBLIC_HOLIDAYS_PRIVATE_ACTIONS
from users.enums import LeavesTypesStatus, PublicHolidayResponse
from users.models import Holiday
from users.serializers import PublicHolidaySerializer
from users.permissions import IsAdminOrSuperAdmin
from users.utils import format_serializer_errors
from users.utils.serializers_utility import clean_error_message
from users.views import CustomPagination

from jobs.utils import get_calendar_ids_between_dates


def check_date_overlap(start_date: date, end_date: date, exclude_id=None) -> bool:
    """
    Check if the provided date range (start_date to end_date) overlaps with any existing public holiday
    in the database.
    """

    query = Holiday.objects.filter(status=LeavesTypesStatus.ACTIVE.value).filter(
        Q(start_date__lte=end_date) & Q(end_date__gte=start_date)
    )
    if exclude_id is not None:
        query = query.exclude(id=exclude_id)

    if query.exists():
        return True

    return False


class PublicHolidayViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Holiday.objects.all()
    serializer_class = PublicHolidaySerializer
    filter_backends = [SearchFilter]
    search_fields = ["name", "status"]
    pagination_class = CustomPagination

    def get_permissions(self):
        if self.action in PUBLIC_HOLIDAYS_PRIVATE_ACTIONS:
            return [IsAdminOrSuperAdmin()]
        elif self.action == "destroy":
            raise PermissionDenied(
                "You do not have permission to delete this resource."
            )

        return super().get_permissions()

    def create(self, request, *args, **kwargs):
        try:
            data = request.data

            start_date = data.get("start_date", None)
            end_date = data.get("end_date", None)

            if start_date:
                start_date = datetime.strptime(start_date, "%Y-%m-%d").date()
            if end_date:
                end_date = datetime.strptime(end_date, "%Y-%m-%d").date()

            if not end_date:
                end_date = start_date
                data["end_date"] = end_date
            if start_date > end_date:
                raise ValidationError(
                    PublicHolidayResponse.PUBLIC_HOLIDAYS_400_START_DATE_GREATER_END_DATE
                )

            if check_date_overlap(start_date, end_date):
                raise ValidationError(
                    PublicHolidayResponse.PUBLIC_HOLIDAYS_400_DATE_OVERLAP
                )

            calendar_ids = get_calendar_ids_between_dates(
                data["start_date"], data["end_date"]
            )
            if calendar_ids:
                data["calendar"] = calendar_ids

            serializer = PublicHolidaySerializer(data=request.data)
            if serializer.is_valid():
                serializer.save()

                return Response(
                    {
                        "details": PublicHolidayResponse.PUBLIC_HOLIDAYS_201_CREATION,
                        "data": serializer.data,
                    },
                    status=status.HTTP_201_CREATED,
                )
            raise Exception(
                {"error": format_serializer_errors(serializer=serializer)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    def update(self, request, *args, **kwargs):
        try:
            data = request.data

            start_date = data.get("start_date", None)
            end_date = data.get("end_date", None)

            if start_date:
                start_date = datetime.strptime(start_date, "%Y-%m-%d").date()
            if end_date:
                end_date = datetime.strptime(end_date, "%Y-%m-%d").date()

            #
            if not end_date:
                end_date = start_date
                data["end_date"] = end_date
            if start_date > end_date:
                raise ValidationError(
                    PublicHolidayResponse.PUBLIC_HOLIDAYS_400_START_DATE_GREATER_END_DATE
                )
            instance = self.get_object()

            if check_date_overlap(start_date, end_date, instance.id):
                raise ValidationError(
                    PublicHolidayResponse.PUBLIC_HOLIDAYS_400_DATE_OVERLAP
                )

            calendar_ids = get_calendar_ids_between_dates(
                data["start_date"], data["end_date"]
            )
            if calendar_ids:
                data["calendar"] = calendar_ids

            serializer = PublicHolidaySerializer(instance, data=request.data)
            if serializer.is_valid():
                serializer.save()

                return Response(
                    {
                        "details": PublicHolidayResponse.PUBLIC_HOLIDAYS_200_UPDATION,
                        "data": serializer.data,
                    },
                    status=status.HTTP_201_CREATED,
                )
            raise Exception(
                {"error": format_serializer_errors(serializer=serializer)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            return Response(
                {"error": f"{str(e)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    def partial_update(self, request, *args, **kwargs):
        try:
            holiday_status = request.data.get("status", None)
            if holiday_status:

                updated_data = {"status": holiday_status}

            else:
                raise ValidationError(
                    PublicHolidayResponse.PUBLIC_HOLIDAYS_400_DISABLED_ERROR
                )
            serializer = PublicHolidaySerializer(
                data=updated_data, partial=True, instance=self.get_object()
            )
            if serializer.is_valid():
                serializer.save()

                return Response(
                    {
                        "details": PublicHolidayResponse.PUBLIC_HOLIDAYS_200_UPDATION,
                        "data": serializer.data,
                    },
                    status=status.HTTP_201_CREATED,
                )
            raise Exception(
                {"error": format_serializer_errors(serializer=serializer)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            return Response(
                {"error": f"{str(e)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )
