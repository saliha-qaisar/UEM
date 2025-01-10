from rest_framework import generics
from users.models import Client
from users.serializers import (
    ClientRegistrationSerializer,
    ClientTokenObtainPairSerializer,
)
from rest_framework_simplejwt.views import TokenObtainPairView


class ClientRegistrationView(generics.CreateAPIView):
    queryset = Client.objects.all()
    serializer_class = ClientRegistrationSerializer


class ClientLoginView(TokenObtainPairView):
    serializer_class = ClientTokenObtainPairSerializer
