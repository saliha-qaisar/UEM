from rest_framework import viewsets
from rest_framework.decorators import action

from users.models import Coordinator
from users.serializers import (CoordinatorRegistrationSerializer,
                               CoordinatorSerializer,
                               CoordinatorTokenObtainPairSerializer)
from users.utils import handle_serializer


class CoordinatorViewSet(viewsets.ModelViewSet):
    queryset = Coordinator.objects.all()
    serializer_class = CoordinatorSerializer

    def create(self, request, *args, **kwargs):
        return handle_serializer(CoordinatorRegistrationSerializer, request.data, save_instance=True)

    @action(detail=False, methods=['post'], url_path='login', url_name='login')
    def login(self, request, *args, **kwargs):
        return handle_serializer(CoordinatorTokenObtainPairSerializer, request.data)
