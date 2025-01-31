from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from users.authentications import UserLoggedInAuthentication
from users.constants import PUBLIC_ACTIONS_CLIENT
from users.models import Client
from users.permissions import CustomUserPermission
from users.serializers import (ClientRegistrationSerializer, ClientSerializer,
                               ClientTokenObtainPairSerializer)


class ClientViewSet(viewsets.ModelViewSet):
    queryset = Client.objects.all()
    serializer_class = ClientSerializer
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated, CustomUserPermission]


    def get_permissions(self):
        if self.action in PUBLIC_ACTIONS_CLIENT:
            return []
        return super().get_permissions()


    def create(self, request, *args, **kwargs):
        try:
            serializer = ClientRegistrationSerializer(data=request.data)
            if serializer.is_valid():
                serializer.save()
                return Response({"message": "Client account created."}, status=status.HTTP_201_CREATED)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response(
                {"error": "Error occurred while creating client.", "details": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )


    @action(detail=False, methods=['post'], url_path='login', url_name='login')
    def login(self, request, *args, **kwargs):
        try:
            serializer = ClientTokenObtainPairSerializer(data=request.data)
            if serializer.is_valid(raise_exception=True):
                return Response(serializer.validated_data, status=status.HTTP_200_OK)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response(
                {"error": "Error occurred while login.", "details": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )
