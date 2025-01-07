from rest_framework import status
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.exceptions import TokenError, InvalidToken
from users.enums import UserStatusCodes, UserTypes
from users.serializers import LoginSerializer


class MobileLoginEmployeeAPIView(TokenObtainPairView):
    """
    Mobile-specific JWT login API view for Employee, extending from `TokenObtainPairView`.
    """

    allowed_user_types = [UserTypes.EMPLOYEE]
    serializer_class = LoginSerializer

    def post(self, request, *args, **kwargs):
        """
        Handle POST requests for the mobile login API for Employee.
        Validates the incoming request data using the `TokenObtainSerializer` and
        checks if the user is a employee. If the user is not a employee, returns a
        403 Forbidden response.

        Args:
            request: The incoming request object.

        Returns:
            A response object containing the JWT tokens if the user is a employee,
            otherwise a 403 Forbidden response.
        """
        serializer = self.get_serializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except InvalidToken as e:
            return Response(
                {"detail": str(e)},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        except TokenError as e:
            return Response(
                {"detail": str(e)},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        except Exception as e:
            return Response(
                {"detail": UserStatusCodes.USER_401_UNAUTHORIZED},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        user = serializer.user
        user_type = user._get_user_type()

        if user_type not in self.allowed_user_types:
            return Response(
                {"detail": UserStatusCodes.USER_403_FORBIDDEN},
                status=status.HTTP_403_FORBIDDEN,
            )

        user.generate_and_send_otp()

        return super().post(request, *args, **kwargs)
