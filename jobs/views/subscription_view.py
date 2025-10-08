from datetime import date, datetime, timedelta
from dateutil.relativedelta import relativedelta

from django.db import transaction
from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework import status


from jobs.constants import TAX_PERCENTAGE
from jobs.enums import SubscriptionStatus, FrequencyPattern
from jobs.enums.invoice_type import InvoiceType
from jobs.models import Subscription, Package
from jobs.serializers import SubscriptionSerializer
from jobs.utils import validate_request_keys

from jobs.utils.job_utility import convert_epoch_to_datetime
from jobs.utils.package_utility import get_valid_dates_excluding_holidays
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.pagination import CustomPagination
from users.utils import get_user_from_token
from users.utils.serializers_utility import (
    clean_error_message,
    format_serializer_errors,
)


class SubscriptionViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Subscription.objects.all()
    serializer_class = SubscriptionSerializer
    pagination_class = CustomPagination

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

                        valid_dates, _ = get_valid_dates_excluding_holidays(
                            package, first_visit_date
                        )

                        if parsed_second_date not in valid_dates:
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
                    data["status"] = SubscriptionStatus.ACTIVE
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

                    serializer = SubscriptionSerializer(data=data)
                    if serializer.is_valid():
                        instance = serializer.save()
                        instance.address = address
                        instance.save()
                        tax = (instance.package.flat_price * TAX_PERCENTAGE) / 100
                        total_amount = instance.package.flat_price + tax
                        invoice = {
                            "subscription": instance.id,
                            "invoice_type": InvoiceType.SUBSCRIPTION.value,
                            "service_price": instance.package.flat_price,
                            "total_amount": total_amount,
                        }
                        from jobs.serializers import SubscriptionInvoiceSerializer

                        invoice_serializer = SubscriptionInvoiceSerializer(data=invoice)
                        if invoice_serializer.is_valid():
                            invoice_serializer.save()
                        else:
                            raise Exception(
                                format_serializer_errors(serializer=invoice_serializer)
                            )
                        instance.refresh_from_db()

                        return Response(
                            SubscriptionSerializer(instance).data,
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
