from datetime import date, datetime, timezone
from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from django.core.exceptions import ObjectDoesNotExist
from rest_framework import status

from users.authentications.logged_in_authentication import UserLoggedInAuthentication

from jobs.models import Invoice
from jobs.serializers import InvoiceSerializer


class InvoiceViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Invoice.objects.all()
    serializer_class = InvoiceSerializer
