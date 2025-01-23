from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from users.models import Client
from users.serializers import (ClientRegistrationSerializer, ClientSerializer,
                               ClientTokenObtainPairSerializer)
from users.utils import handle_serializer


class ClientViewSet(viewsets.ModelViewSet):
    queryset = Client.objects.all()
    serializer_class = ClientSerializer


    def create(self, request, *args, **kwargs):
        return handle_serializer(ClientRegistrationSerializer, request.data, save_instance=True)


    @action(detail=False, methods=['post'], url_path='login', url_name='login')
    def login(self, request, *args, **kwargs):
        return handle_serializer(ClientTokenObtainPairSerializer, request.data)
