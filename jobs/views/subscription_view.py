from datetime import date, datetime, timedelta
from dateutil.relativedelta import relativedelta

from django.db import transaction
from django.db.models import Q
from django_filters.rest_framework import DjangoFilterBackend


from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework import status, filters


from jobs.constants import TAX_PERCENTAGE
from jobs.enums import (
    SubscriptionStatus,
    FrequencyPattern,
    InvoiceType,
    PackageStatus,
    JobStatus,
    CancellationReason,
)
from jobs.models import Subscription, Package, Job
from jobs.serializers import SubscriptionSerializer, SubscriptionInvoiceSerializer
from jobs.utils import (
    validate_request_keys,
    get_valid_dates_excluding_holidays,
    handle_client_status_update,
)

from jobs.permissions import IsClientSubscription, IsSubscriptionOwner


from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.decorators.module_access_decorators import require_module_access
from users.models.client import Client
from users.pagination import CustomPagination
from users.permissions.user_permission import Modules
from users.utils import get_user_from_token
from users.utils.serializers_utility import (
    clean_error_message,
    format_serializer_errors,
)
from users.permissions import IsClient, IsAdminOrCoordinatorOrActiveClient


@require_module_access(Modules.SUBSCRIPTION)
class SubscriptionViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Subscription.objects.all()
    serializer_class = SubscriptionSerializer
    pagination_class = CustomPagination
    filter_backends = [
        filters.SearchFilter,
        DjangoFilterBackend,
    ]
    search_fields = [
        "package__name",
        "client__first_name",
    ]
    filterset_fields = [
        "package__id",
        "package__name",
        "client__first_name",
        "status",
    ]

    def get_permissions(self):
        if self.action == "create":
            self.permission_classes = [IsClient]
        elif self.action in ["list", "retrieve"]:
            self.permission_classes = [IsAdminOrCoordinatorOrActiveClient]
        return super(SubscriptionViewSet, self).get_permissions()

    def create(self, request, *args, **kwargs):
        request_data = request.data.copy()

        validate_request_keys(
            request_data,
            [
                "package_id",
                "first_visit_date",
                "preferred_timing",
                "address",
            ],
            ["detailed_address", "second_visit_date"],
        )
        try:
            with transaction.atomic():
                try:

                    package = Package.objects.filter(
                        id=int(request_data["package_id"])
                    ).first()
                    if not package:
                        raise Exception("Invalid Package")

                    user = get_user_from_token(request)

                    start_date = date.today()

                    if package.frequency_type == FrequencyPattern.MONTHLY.value:
                        end_date = start_date + relativedelta(months=package.validity)
                    else:

                        end_date = start_date + timedelta(weeks=package.validity)

                    first_visit_date = request_data.get("first_visit_date", None)
                    parsed_second_date = None
                    if first_visit_date:
                        try:

                            parsed_date = datetime.strptime(
                                first_visit_date, "%Y-%m-%d"
                            ).date()
                        except Exception:
                            raise Exception(
                                "Invalid date format. Expected 'YYYY-MM-DD'."
                            )

                        valid_dates, _ = get_valid_dates_excluding_holidays(package)

                        if parsed_date not in valid_dates:
                            raise Exception(
                                "The provided first date is not a valid working date (may be a holiday)."
                            )
                    if package.frequency_type == FrequencyPattern.TWICE_WEEK.value:
                        if not request_data.get("second_visit_date", None):
                            raise Exception("Please provide second visit date")
                        second_visit_data = request_data.get("second_visit_date", None)
                        try:

                            parsed_second_date = datetime.strptime(
                                second_visit_data, "%Y-%m-%d"
                            ).date()
                        except Exception:
                            raise Exception(
                                "Invalid date format. Expected 'YYYY-MM-DD'."
                            )

                        valid_dates, increment = get_valid_dates_excluding_holidays(
                            package, first_visit_date
                        )

                        if parsed_second_date not in valid_dates[:increment]:
                            raise Exception(
                                "The provided date is not a valid working date (may be a holiday)."
                            )

                    preferred_timing = request_data.get("preferred_timing", None)

                    if preferred_timing:
                        try:
                            parsed_time = datetime.strptime(
                                preferred_timing, "%H:%M"
                            ).time()
                        except ValueError:
                            raise Exception(
                                "Invalid time format. Expected 'HH:MM' (24-hour)."
                            )

                        if parsed_time.minute % 15 != 0:
                            raise Exception(
                                "preferred time must be in 15-minute intervals."
                            )
                    else:
                        parsed_time = None

                    data = {}

                    data["client"] = user.id
                    data["package"] = package.id
                    data["start_date"] = start_date
                    data["ending_date"] = end_date
                    data["status"] = SubscriptionStatus.PENDING.value
                    data["execution_date"] = parsed_date
                    data["preferred_start_time"] = parsed_time
                    if request_data.get("detailed_address", None):
                        data["detailed_address"] = request_data.get(
                            "detailed_address", None
                        )
                    if parsed_second_date:
                        data["second_execution_date"] = parsed_second_date
                    address_id = request_data.get("address", None)
                    address = user.addresses.filter(id=int(address_id)).first()
                    if not address:
                        raise Exception("Client doesn't have that address.")
                    data["address"] = address.address
                    data["latitude"] = address.latitude
                    data["longitude"] = address.longitude

                    serializer = SubscriptionSerializer(data=data)
                    if serializer.is_valid():
                        instance = serializer.save()

                        tax = (instance.package.flat_price * TAX_PERCENTAGE) / 100
                        total_amount = instance.package.flat_price + tax
                        invoice = {
                            "subscription": instance.id,
                            "invoice_type": InvoiceType.SUBSCRIPTION.value,
                            "service_price": instance.package.flat_price,
                            "total_amount": total_amount,
                        }

                        invoice_serializer = SubscriptionInvoiceSerializer(data=invoice)
                        if invoice_serializer.is_valid():
                            invoice_serializer.save()

                        else:
                            raise Exception(
                                format_serializer_errors(serializer=invoice_serializer)
                            )
                        from jobs.utils.subscription_utility import (
                            generate_visit_schedule,
                        )

                        visit_dates = generate_visit_schedule(instance)
                        instance.visit_dates = visit_dates
                        instance.next_visit_schedule = visit_dates[0]["date"]
                        instance.save()

                        instance.refresh_from_db()

                        return Response(
                            {
                                "details": "Subscription created successfully",
                                "data": SubscriptionSerializer(instance).data,
                            },
                            status=status.HTTP_201_CREATED,
                        )
                    else:
                        raise Exception(format_serializer_errors(serializer=serializer))

                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {"error": f"{err_message}"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=False,
        methods=["get"],
        url_path="get-client-subscriptions",
        permission_classes=[IsAdminOrCoordinatorOrActiveClient],
    )
    def get_client_subscriptions(self, request, *args, **kwargs):
        try:
            client_id = request.query_params.get("client_id", None)
            page = request.query_params.get("page", None)

            if not client_id:
                raise Exception("Client ID is required to access jobs.")
            queryset = self.filter_queryset(self.get_queryset())
            client = Client.objects.get(id=client_id)
            subscriptions = queryset.filter(client=client)
            search = request.query_params.get("search", None)
            if search:
                subscriptions = subscriptions.filter(
                    Q(package__name__icontains=search)
                    | Q(package__plan_type__icontains=search)
                    | Q(package__frequency_type__icontains=search)
                )

            page = self.paginate_queryset(subscriptions)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)
            serializer = self.get_serializer(subscriptions, many=True)

            return Response(
                {"data": serializer.data},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=True,
        methods=["patch"],
        url_path="cancel-subscriptions",
        permission_classes=[IsClientSubscription],
    )
    def cancel_subscriptions(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                try:
                    instance = self.get_object()
                    today = date.today()
                    current_time = datetime.now().time()
                    jobs = Job.objects.filter(
                        subscription=instance,
                    ).filter(
                        Q(booking__date__gt=today)
                        | Q(booking__date=today, booking__start_time__gt=current_time)
                    )

                    for job in jobs:
                        handle_client_status_update(
                            job,
                            new_status=JobStatus.CANCELLED.value,
                            cancellation_reason=CancellationReason.SUBSCRIPTION_CANCELLATION.value,
                        )
                    instance.status = SubscriptionStatus.CANCELLED
                    instance.save()
                    instance.refresh_from_db()

                    serializer = self.get_serializer(instance)

                    return Response(
                        {"data": serializer.data},
                        status=status.HTTP_200_OK,
                    )
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {"error": f"{err_message}"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=True,
        methods=["post"],
        url_path="renew",
        permission_classes=[IsSubscriptionOwner],
    )
    def renew_subscription(self, request, pk=None):
        """
        Renew an existing subscription and create a new one based on it.
        """
        try:
            user = get_user_from_token(request)
            parent_subscription = Subscription.objects.filter(
                id=pk, client=user
            ).first()
            if not parent_subscription:
                return Exception("Subscription not found or not owned by client")
            if parent_subscription.package.status != PackageStatus.ACTIVE.value:
                raise Exception("Only active packages can be renewed.")

            if parent_subscription.status != SubscriptionStatus.INACTIVE.value:
                raise Exception("Only expired subscriptions can be renewed.")
            request_data = request.data.copy()
            validate_request_keys(
                request_data,
                [
                    "first_visit_date",
                ],
                ["second_visit_date"],
            )

            first_visit_date = request_data.get("first_visit_date", None)
            second_visit_date = request_data.get("second_visit_date", None)

            with transaction.atomic():
                try:
                    package = parent_subscription.package
                    start_date = date.today()

                    # Calculate end date
                    if package.frequency_type == FrequencyPattern.MONTHLY.value:
                        end_date = start_date + relativedelta(months=package.validity)
                    else:
                        end_date = start_date + timedelta(weeks=package.validity)

                    # Validate execution dates
                    parsed_date = datetime.strptime(first_visit_date, "%Y-%m-%d").date()
                    valid_dates, _ = get_valid_dates_excluding_holidays(package)
                    if parsed_date not in valid_dates:
                        raise Exception("Invalid first visit date (may be holiday).")

                    parsed_second_date = None
                    if package.frequency_type == FrequencyPattern.TWICE_WEEK.value:
                        if not second_visit_date:
                            raise Exception("Please provide second visit date.")
                        parsed_second_date = datetime.strptime(
                            second_visit_date, "%Y-%m-%d"
                        ).date()
                        valid_dates, _ = get_valid_dates_excluding_holidays(
                            package, first_visit_date
                        )
                        if parsed_second_date not in valid_dates:
                            raise Exception(
                                "Invalid second visit date (may be holiday)."
                            )

                    # Create new subscription
                    data = {
                        "client": user.id,
                        "package": package.id,
                        "start_date": start_date,
                        "ending_date": end_date,
                        "status": SubscriptionStatus.PENDING.value,
                        "execution_date": parsed_date,
                        "preferred_start_time": parent_subscription.preferred_start_time,
                        "address": parent_subscription.address,
                        "latitude": parent_subscription.latitude,
                        "longitude": parent_subscription.longitude,
                        "parent_subscription": parent_subscription.id,
                        "renewed": True,
                    }
                    if parent_subscription.detailed_address:
                        data["detailed_address"] = parent_subscription.detailed_address
                    if parent_subscription.second_execution_date:
                        data["second_execution_date"] = parsed_second_date

                    serializer = SubscriptionSerializer(data=data)
                    if serializer.is_valid():
                        new_subscription = serializer.save()

                        # Create invoice
                        tax = (
                            new_subscription.package.flat_price * TAX_PERCENTAGE
                        ) / 100
                        total_amount = new_subscription.package.flat_price + tax
                        invoice_data = {
                            "subscription": new_subscription.id,
                            "invoice_type": InvoiceType.SUBSCRIPTION.value,
                            "service_price": new_subscription.package.flat_price,
                            "total_amount": total_amount,
                        }

                        invoice_serializer = SubscriptionInvoiceSerializer(
                            data=invoice_data
                        )
                        if invoice_serializer.is_valid():
                            invoice_serializer.save()
                        else:
                            raise Exception(
                                format_serializer_errors(invoice_serializer)
                            )

                        return Response(
                            {
                                "details": "Subscription renewed successfully",
                                "data": SubscriptionSerializer(new_subscription).data,
                            },
                            status=status.HTTP_201_CREATED,
                        )

                    else:
                        raise Exception(format_serializer_errors(serializer))

                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {"error": err_message}, status=status.HTTP_400_BAD_REQUEST
                    )

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)
