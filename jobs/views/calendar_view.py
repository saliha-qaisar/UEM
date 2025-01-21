from datetime import date
from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from jobs.models import Calendar
from jobs.serializers import CalendarSerializer
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication


class CalendarViewSet(ModelViewSet):
    authentication_classes = [JWTAuthentication]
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
