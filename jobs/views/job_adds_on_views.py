from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework import status

from django.core.exceptions import ObjectDoesNotExist
from django_filters.rest_framework import DjangoFilterBackend
from django.db import transaction


from jobs.constants import TAX_PERCENTAGE
from jobs.enums import (
    InvoiceType,
    AddsOnType,
    JobStatus,
    JobType,
    AddsOnStatus,
    AddsOnType,
)
from jobs.enums.employee_job_status import EmployeeJobStatus
from jobs.filter_sets import JobAddOnFilter
from jobs.models import JobAddsOnRequest, JobEmployee
from jobs.serializers import JobAddsOnSerializer
from jobs.utils import (
    validate_request_keys,
    get_job_or_404,
    get_segregation_type_or_404,
    validate_segregation_type_against_job,
    get_job_employees,
)
from jobs.permissions import IsAdminOrWorkerHimself

from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.utils.serializers_utility import clean_error_message
from users.utils import format_serializer_errors, get_user_from_token
from users.pagination import CustomPagination


from notifications.utils import (
    push_notification_to_user,
    send_silent_notification_to_user,
    push_real_time_notification_to_user,
)


class JobAddsOnViewSet(ModelViewSet):
    queryset = JobAddsOnRequest.objects.all()
    serializer_class = JobAddsOnSerializer
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = JobAddsOnSerializer
    pagination_class = CustomPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = JobAddOnFilter

    # def get_permissions(self):
    #     if self.action == "create":
    #         self.permission_classes = [IsAdminOrWorkerHimself]
    #     else:
    #         self.permission_classes = [IsAuthenticated]
    #     return super().get_permissions()

    def validate(self, data):
        adds_on_type = data.get("adds_on_type")
        no_of_hours = data.get("no_of_hours")
        segregation_id = data.get("type_id")

        job_id = data.get("job_id")
        job = get_job_or_404(job_id)
        segregation = None
        if segregation_id:
            segregation = get_segregation_type_or_404(segregation_id)
        if not JobEmployee.objects.filter(
            job=job,
            employee=self.request.user,
            status=EmployeeJobStatus.IN_PROGRESS.value,
        ).exists():
            raise Exception("Please start job to request add-on.")

        add_on = job.add_on_services.filter(
            adds_on_type=adds_on_type,
            status__in=[AddsOnStatus.PENDING_PAYMENT.value, AddsOnStatus.PAID.value],
        )

        if add_on.exists():
            raise Exception(
                f"Add-on request of type {adds_on_type} already exists for this job."
            )
        if adds_on_type == AddsOnType.HOURS.value:
            if not no_of_hours or int(no_of_hours) <= 0:
                raise Exception("Number of hours must be greater than 0 for HOURS type")

            if segregation is not None:
                raise Exception("Segregation must be empty when add-on type is HOURS.")

        elif adds_on_type == AddsOnType.SERVICES.value:
            if segregation is None:
                raise Exception(
                    "Segregation must not be empty when add-on type is SERVICES."
                )

            if segregation.job_type == JobType.FIXED.value and no_of_hours is not None:
                raise Exception(
                    "Number of hours must be empty when Segregation Type is FIXED."
                )
            elif segregation.job_type == JobType.HOURLY.value and no_of_hours is None:
                raise Exception(
                    "Number of hours must not be empty when Segregation Type is HOURLY."
                )

    def create(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                user = get_user_from_token(request)

                validate_request_keys(
                    request.data, ["job_id", "adds_on_type"], ["no_of_hours", "type_id"]
                )
                job = get_job_or_404(request.data["job_id"])
                type = job.segregation_type

                if request.data.get("type_id", None):
                    type = get_segregation_type_or_404(request.data["type_id"])
                    is_valid_type = validate_segregation_type_against_job(type, job)
                    if not is_valid_type:
                        raise Exception("Segregation Type is not valid for this job.")

                self.validate(request.data)

                add_on_type = request.data["adds_on_type"]

                rate_per_hour = type.price_per_unit.first().price
                hours = request.data.get("no_of_hours", None)
                if type.job_type == JobType.FIXED.value:

                    price = type.price_per_unit.first().price
                    no_of_employees = job.segregation_type.no_of_employees
                    no_of_hours = type.no_of_hours

                    one_employee_price_of_x_hours = price / no_of_hours
                    one_employee_price_of_1_hour = (
                        one_employee_price_of_x_hours / no_of_employees
                    )

                    rate_per_hour = one_employee_price_of_1_hour

                if (
                    add_on_type == AddsOnType.SERVICES.value
                    and type.job_type == JobType.FIXED.value
                ):
                    hours = type.no_of_hours

                no_of_employees = (
                    type.no_of_employees
                    if type.job_type == JobType.FIXED.value
                    else int(get_job_employees(job))
                )
                total_price = int(hours) * rate_per_hour * int(no_of_employees)
                payload = {
                    "rate_per_hour": rate_per_hour,
                    "job": job.id,
                    "adds_on_type": add_on_type,
                    "no_of_hours": hours,
                    "segregation_type": type.id if type else None,
                    "total_price": total_price,
                    "no_of_employees": no_of_employees,
                    "requested_by": user.id,
                }

                serializer = JobAddsOnSerializer(data=payload)
                if serializer.is_valid():
                    instance = serializer.save()
                    tax = (instance.total_price * TAX_PERCENTAGE) / 100
                    total_amount = instance.total_price + tax
                    invoice = {
                        "job": job.id,
                        "add_on_request": instance.id,
                        "invoice_type": (
                            InvoiceType.ADDITIONAL_HOURS.value
                            if instance.adds_on_type == AddsOnType.HOURS.value
                            else InvoiceType.ADDITIONAL_SERVICE.value
                        ),
                        "service_price": instance.total_price,
                        "total_amount": total_amount,
                    }
                    from jobs.serializers import JobsAddsOnInvoiceSerializer

                    invoice_serializer = JobsAddsOnInvoiceSerializer(data=invoice)
                    if invoice_serializer.is_valid():
                        instance = invoice_serializer.save()
                        title = "Additional hours payment Pending"
                        message = f"Please review and complete payment for the additional hours on {job.id} - {job.segregation_type.category.name} job."
                        type = "ADDITIONAL_HOURS_PAID"

                        if (
                            instance.invoice_type
                            == InvoiceType.ADDITIONAL_SERVICE.value
                        ):
                            title = "Additional Service Payment Pending"
                            message = f"Please review and complete payment for the additional services on {job.id} - {job.segregation_type.category.name} job."
                            type = "ADDITIONAL_SERVICE_PAID"

                        payload = {
                            "data_id": str(job.id),
                            "type": "job_update",
                        }
                        transaction.on_commit(
                            lambda: (
                                push_notification_to_user(
                                    user=job.client,
                                    title=title,
                                    message=message,
                                    type=type,
                                    data_id=job.id,
                                ),
                                send_silent_notification_to_user(
                                    user=job.client, data_payload=payload
                                ),
                                push_real_time_notification_to_user(
                                    user=job.client,
                                    title=title,
                                    body=message,
                                    type=type,
                                    data_id=job.id,
                                ),
                            )
                        )

                    else:
                        err_message = format_serializer_errors(
                            invoice_serializer.errors
                        )
                        return Response(
                            {"error": err_message}, status=status.HTTP_400_BAD_REQUEST
                        )
                else:

                    err_message = format_serializer_errors(serializer)
                    return Response(
                        {"error": err_message}, status=status.HTTP_400_BAD_REQUEST
                    )

                return Response(serializer.data, status=status.HTTP_201_CREATED)

        except Exception as e:
            err_message = clean_error_message(str(e))

            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)
