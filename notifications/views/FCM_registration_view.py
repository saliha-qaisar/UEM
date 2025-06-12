from rest_framework import status
from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from fcm_django.models import FCMDevice
from notifications.serializers import FCMDeviceSerializer
from rest_framework.permissions import IsAuthenticated

from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.utils.serializers_utility import clean_error_message


class FCMRegistrationView(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = FCMDevice.objects.all()
    serializer_class = FCMDeviceSerializer

    def create(self, request, *args, **kwargs):
        try:
            data = request.data
            device_id = data.get("device_id")
            user = request.user

            device, created = FCMDevice.objects.update_or_create(
                user=user,
                device_id=device_id,
                defaults={
                    "registration_id": data.get("registration_id"),
                    "type": data.get("type"),
                    "name": user.first_name,
                },
            )
            serializer = self.get_serializer(device)
            return Response(
                serializer.data,
                status=status.HTTP_200_OK if not created else status.HTTP_201_CREATED,
            )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"}, status=status.HTTP_400_BAD_REQUEST
            )
