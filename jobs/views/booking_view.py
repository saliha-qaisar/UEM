from datetime import date
from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework import status
from django.shortcuts import get_object_or_404
from jobs.models import Booking
from jobs.serializers import BookingSerializer
from users.permissions import IsLoggedIn
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication


class BookingViewSet(ModelViewSet):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Booking.objects.all()
    serializer_class = BookingSerializer

    @action(detail=False, methods=["get"], url_path="today")
    def today_bookings(self, request):
        """
        Custom endpoint to fetch bookings for today.
        """
        today = date.today()
        bookings = Booking.objects.filter(date=today)
        serializer = BookingSerializer(bookings, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"], url_path="upcoming")
    def upcoming_bookings(self, request):
        """
        Custom endpoint to fetch upcoming bookings.
        """
        today = date.today()
        bookings = Booking.objects.filter(date__gt=today)
        serializer = BookingSerializer(bookings, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"], url_path="filter")
    def filter_bookings(self, request):
        """
        Custom endpoint to filter bookings by any field.
        Pass query parameters in the request to filter the data.
        """
        queryset = Booking.objects.all()

        for field, value in request.query_params.items():
            if hasattr(Booking, field):
                queryset = queryset.filter(**{field: value})

        serializer = BookingSerializer(queryset, many=True)
        return Response(serializer.data)
