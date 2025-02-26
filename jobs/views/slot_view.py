from django.forms import ValidationError
from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated

from jobs.models import Slot
from jobs.serializers import SlotSerializer
from jobs.utils.segregation_utility import get_segregation_type_or_404
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from rest_framework import status
from jobs.utils import get_all_available_slots_with_spillage_against_date
from users.views import CustomPagination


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
        try:
            date = request.query_params.get("date", None)
            no_of_hours = request.query_params.get("number_of_hours", None)
            no_of_employees = request.query_params.get("number_of_workers", None)
            segregation_type_id = request.query_params.get("segregation_type_id", None)
            if not date or not segregation_type_id:
                raise ValidationError("Date or Segregation Type is required.")

            seggregation_type = get_segregation_type_or_404(
                segregation_type_id=segregation_type_id
            )
            if seggregation_type.job_type == "FIXED":
                no_of_hours = seggregation_type.no_of_hours
                no_of_employees = seggregation_type.no_of_employees
            else:
                if not no_of_hours or not no_of_employees:
                    raise ValidationError(
                        "Number of hours and Number of workers are required in case of Hourly Type Job"
                    )

            slots = get_all_available_slots_with_spillage_against_date(
                date, no_of_hours, no_of_employees, seggregation_type
            )
            # page = self.paginate_queryset(slots)
            # if page is not None:
            #     serializer = SlotSerializer(page, many=True)
            #     return self.get_paginated_response(serializer.data)

            # serializer = SlotSerializer(slots, many=True)
            # return Response(serializer.data)
            return Response(slots)

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
