from django.urls import path, re_path
from rest_framework_simplejwt.views import TokenRefreshView

from users.views import (
    EmployeeRegistrationView,
    EmployeeOTPLoginView,
    EmployeeOTPVerifyView,
    ClientRegistrationView,
    ClientLoginView,
    CoordinatorRegistrationView,
    CoordinatorLoginView,
)


urlpatterns = [
    path(
        "register/employee/",
        EmployeeRegistrationView.as_view(),
        name="register-employee",
    ),
    path("register/client/", ClientRegistrationView.as_view(), name="register-client"),
    path("login/employee/", EmployeeOTPLoginView.as_view(), name="employee-login"),
    path("verify/employee/", EmployeeOTPVerifyView.as_view(), name="employee-verify"),
    path("login/client/", ClientLoginView.as_view(), name="client-login"),
    path(
        "login/coordinator/", CoordinatorLoginView.as_view(), name="coordinator-login"
    ),
    path(
        "register/coordinator/",
        CoordinatorRegistrationView.as_view(),
        name="register-coordinator",
    ),
]
