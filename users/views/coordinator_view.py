from rest_framework import generics
from users.models import Coordinator
from users.serializers import (
    CoordinatorRegistrationSerializer,
    CoordinatorTokenObtainPairSerializer,
)
from rest_framework_simplejwt.views import TokenObtainPairView


class CoordinatorRegistrationView(generics.CreateAPIView):
    queryset = Coordinator.objects.all()
    serializer_class = CoordinatorRegistrationSerializer


class CoordinatorLoginView(TokenObtainPairView):
    serializer_class = CoordinatorTokenObtainPairSerializer
