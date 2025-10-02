from datetime import date
from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated

from jobs.models import Subscription
from jobs.serializers import BookingSerializer
from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class SubscriptionViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Subscription.objects.all()
    serializer_class = BookingSerializer
