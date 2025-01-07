from django.urls import path, re_path
from rest_framework_simplejwt.views import TokenRefreshView

from users.views import (
    WebLoginAPIView,
    MobileLoginClientAPIView,
    MobileLoginEmployeeAPIView,
    LogoutAPIView,
    ClientSignupAPIView,
    VerifyWebOTPAPIView,
    VerifyMobileOTPAPIView,
)


urlpatterns = [
    path("login/web/", WebLoginAPIView.as_view(), name="login-web"),
    path(
        "login/mobile/client/",
        MobileLoginClientAPIView.as_view(),
        name="login-mobile-client",
    ),
    path(
        "login/mobile/employee/",
        MobileLoginEmployeeAPIView.as_view(),
        name="login-mobile-client",
    ),
    path("login/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("verify/web/otp/", VerifyWebOTPAPIView.as_view(), name="verify-web-otp"),
    path(
        "verify/mobile/otp/", VerifyMobileOTPAPIView.as_view(), name="verify-mobile-otp"
    ),
    path("logout/", LogoutAPIView.as_view(), name="logout"),
    path("clients/signup/", ClientSignupAPIView.as_view(), name="client-signup"),
]
