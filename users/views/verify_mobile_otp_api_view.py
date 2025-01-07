from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from users.enums import UserStatusCodes, UserTypes
from users.serializers import VerifyOTPSerializer


class VerifyMobileOTPAPIView(APIView):
    """
    API view for mobile login using JWT, extending from `TokenObtainPairView`.
    """

    allowed_user_types = [UserTypes.CLIENT, UserTypes.EMPLOYEE]
    serializer_class = VerifyOTPSerializer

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

        user.is_logged_in = True
        user.otp = None
        user.otp_expiry = None
        user.max_otp_try = 3
        user.save()

        refresh = RefreshToken.for_user(user)
        access = refresh.access_token

        return Response(
            {
                "refresh": str(refresh),
                "access": str(access),
                "detail": "OTP verified successfully.",
            },
            status=status.HTTP_200_OK,
        )
