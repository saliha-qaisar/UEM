from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from jobs.models import Calendar
from jobs.serializers import CalendarSerializer
from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class CalendarViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Calendar.objects.all()
    serializer_class = CalendarSerializer

    @action(detail=False, methods=["get"], url_path="filter")
    def filter(self, request):
        """
        Custom endpoint to filter calendars by any field.
        Pass query parameters in the request to filter the data.
        """
        queryset = Calendar.objects.all()

        for field, value in request.query_params.items():
            if hasattr(Calendar, field):
                queryset = queryset.filter(**{field: value})

        serializer = CalendarSerializer(queryset, many=True)
        return Response(serializer.data)
