from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.exceptions import TokenError, InvalidToken
from users.enums import UserStatusCodes, UserTypes
from users.serializers import LoginSerializer


class WebLoginAPIView(APIView):
    """
    API view for web login using JWT, extending from `TokenObtainPairView`.
    """

    allowed_user_types = [UserTypes.COORDINATOR, UserTypes.ADMIN]
    serializer_class = LoginSerializer

    def post(self, request, *args, **kwargs):

        serializer = self.serializer_class(data=request.data)

        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        user = serializer.user

        user_type = user._get_user_type()

        if user_type not in self.allowed_user_types:
            return Response(
                {"detail": UserStatusCodes.USER_403_FORBIDDEN},
                status=status.HTTP_403_FORBIDDEN,
            )

        user.generate_and_send_otp()

        return Response(
            {"detail": "OTP sent successfully."},
            status=status.HTTP_200_OK,
        )
