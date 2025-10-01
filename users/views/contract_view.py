from datetime import datetime, date
from calendar import monthrange
from dateutil.relativedelta import relativedelta
import json

from django.db import transaction
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.exceptions import ValidationError
from rest_framework import status, filters, viewsets
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action

from jobs.utils import validate_request_keys, parse_nested_querydict
from users.models import ContractClient, Contract, ContractServices, ContractPayment
from users.constants import (
    CONTRACT_REQUIRED_KEYS,
    CONTRACT_OPTIONAL_KEYS,
    CONTRACT_SERVICE_KEYS,
    CONTRACT_SERVICE_DAYS,
)
from users.enums import PaymentTerms
from users.serializers import (
    ContractClientSerializer,
    ContractSerializer,
    ContractServicesSerializer,
    ContractPaymentSerializer,
)
from users.utils import format_serializer_errors, clean_error_message


class ContractViewSet(viewsets.ModelViewSet):
    queryset = Contract.objects.all()
    serializer_class = ContractSerializer

    def validate(self, data):
        validate_request_keys(
            data,
            required_keys=CONTRACT_REQUIRED_KEYS,
            optional_keys=CONTRACT_OPTIONAL_KEYS,
        )
        company_name = data.get("company_name", "").strip()
        if company_name:
            vat = data.get("vat", "").strip()
            crn = data.get("crn", "").strip()
            if not vat or not crn:
                raise Exception(
                    "Please provide both VAT number and CRN for the company."
                )
        else:
            resident_id = data.get("resident_id", "").strip()
            if not resident_id:
                raise Exception("Please provide the Resident ID for the client.")

        start_date = data["start_date"]
        end_date = data["end_date"]
        start_date = datetime.strptime(start_date, "%Y-%m-%d").date()
        end_date = datetime.strptime(end_date, "%Y-%m-%d").date()

        if start_date < datetime.now().date():
            raise Exception(
                "The contract start date cannot be in the past. Please select a valid date."
            )
        if start_date > end_date:
            raise Exception("The contract end date must be after the start date.")

        service_days = data["service_days"]
        if not service_days:
            raise Exception("Please select at least one service day.")

        normalized_service_days = [day.lower() for day in service_days]
        if not all(day in CONTRACT_SERVICE_DAYS for day in normalized_service_days):
            raise Exception("Invalid service days provided.")

        if len(set(normalized_service_days)) != len(normalized_service_days):
            raise Exception(
                "Duplicate service days are not allowed. Please remove duplicates."
            )

        payment_start_date = data["payment_start_date"]
        payment_start_date = datetime.strptime(payment_start_date, "%Y-%m-%d").date()
        if payment_start_date < start_date:
            raise Exception(
                "The payment start date cannot be earlier than the contract start date."
            )
        if (
            payment_start_date.month != start_date.month
            or payment_start_date.year != start_date.year
        ):
            raise Exception(
                "The payment start date must be within the same month and year as the contract start date."
            )

        contract_proposal = data.get("contract_proposal", None)
        if contract_proposal and len(contract_proposal) > 3:
            raise Exception(
                "You can upload a maximum of 3 files for the contract proposal."
            )

        service_proposal = data.get("service_proposal", None)
        if service_proposal and len(service_proposal) > 3:
            raise Exception(
                "You can upload a maximum of 3 files for the service proposal."
            )

        services = data["services"]
        for service in services:
            service_start_date = service["start_date"]
            service_end_date = service["end_date"]

            service_start_date = datetime.strptime(
                service_start_date, "%Y-%m-%d"
            ).date()
            service_end_date = datetime.strptime(service_end_date, "%Y-%m-%d").date()

            if service_start_date < start_date:
                raise Exception(
                    "The service start date cannot be earlier than the contract start date."
                )

            if service_end_date > end_date:
                raise Exception(
                    "The service end date cannot be later than the contract end date."
                )

            if service_start_date > service_end_date:
                raise Exception(
                    "The service end date must be after the service start date."
                )

    def create(self, request, *args, **kwargs):
        try:
            request_data = request.POST.copy()
            data = parse_nested_querydict(request_data)
            self.validate(data)

            with transaction.atomic():
                try:
                    contract_client_data = {
                        "first_name": data["first_name"],
                        "last_name": data["last_name"],
                        "contact_number": data["contact_number"],
                        "email": data.get("email", None),
                        "company_name": data.get("company_name", None),
                        "vat": data.get("vat", None),
                        "crn": data.get("crn", None),
                        "resident_id": data.get("resident_id", None),
                        "pin_code": data.get("pin_code", None),
                    }

                    contract_client_serializer = ContractClientSerializer(
                        data=contract_client_data
                    )

                    if contract_client_serializer.is_valid():
                        contract_client = contract_client_serializer.save()
                    else:
                        raise ValidationError(
                            format_serializer_errors(contract_client_serializer)
                        )

                    start_date = data["start_date"]
                    end_date = data["end_date"]
                    payment_start_date = data["payment_start_date"]
                    start_date = datetime.strptime(start_date, "%Y-%m-%d").date()
                    end_date = datetime.strptime(end_date, "%Y-%m-%d").date()
                    payment_start_date = datetime.strptime(
                        payment_start_date, "%Y-%m-%d"
                    ).date()

                    delta = relativedelta(start_date, end_date)
                    duration = delta.years * 12 * delta.months
                    if delta.days > 0:
                        duration += 1

                    contract_data = {
                        "contract_client": contract_client.id,
                        "start_date": start_date,
                        "end_date": end_date,
                        "duration": duration,
                        "service_days": data["service_days"],
                        "payment_term": data["payment_term"],
                        "payment_start_date": payment_start_date,
                    }

                    contract_serializer = ContractSerializer(data=contract_data)

                    if contract_serializer.is_valid():
                        contract = contract_serializer.save()
                    else:
                        raise ValidationError(
                            format_serializer_errors(contract_serializer)
                        )

                    services = data["services"]
                    total_amount = 0.0
                    for serivce in services:
                        total_amount += float(serivce["price"])
                        service_data = {
                            "contract": contract.id,
                            "start_date": service["start_date"],
                            "end_date": service["end_date"],
                            "segregation_type": service["segregation_type"],
                            "no_of_hours": service["no_of_hours"],
                            "no_of_employees": service["no_of_employees"],
                            "price": service["price"],
                        }
                        service_serializer = ContractServicesSerializer(
                            data=service_data
                        )
                        if service_serializer.is_valid():
                            service_serializer.save()
                        else:
                            raise ValidationError(
                                format_serializer_errors(service_serializer)
                            )

                    payment_term = data["payment_term"]
                    if payment_term == PaymentTerms.UPFRONT_ONE_TIME_PAYMENT.value:
                        last_day = monthrange(
                            payment_start_date.year, start_date.month
                        )[1]
                        due_date = date(
                            payment_start_date.year, start_date.month, last_day
                        )

                        contract_payment_data = {
                            "contract": contract.id,
                            "start_date": payment_start_date,
                            "due_date": due_date,
                            "amount": total_amount,
                        }

                        contract_payment_serializer = ContractPaymentSerializer(
                            data=contract_payment_data
                        )
                        if contract_payment_serializer.is_valid():
                            contract_payment_serializer.save()
                        else:
                            raise ValidationError(
                                format_serializer_errors(contract_payment_serializer)
                            )

                    elif payment_term == PaymentTerms.MONTHLY.value:
                        monthly_amount = round(total_amount / duration, 2)

                        for i in range(duration):
                            if i == 0:
                                start_date = payment_start_date
                            else:
                                next_month = payment_start_date.month + i
                                next_year = (
                                    payment_start_date.year + (next_month - 1) // 12
                                )
                                next_month = ((next_month - 1) % 12) + 1
                                start_date = date(next_year, next_year, 1)

                            last_day = monthrange(start_date.year, start_date.month)[1]
                            due_date = date(start_date.year, start_date.month, last_day)

                            contract_payment_data = {
                                "contract": contract.id,
                                "start_date": start_date,
                                "due_date": due_date,
                                "amount": monthly_amount,
                            }

                            contract_payment_serializer = ContractPaymentSerializer(
                                data=contract_payment_data
                            )
                            if contract_payment_serializer.is_valid():
                                contract_payment_serializer.save()
                            else:
                                raise ValidationError(
                                    format_serializer_errors(
                                        contract_payment_serializer
                                    )
                                )

                    elif payment_term == PaymentTerms.QUARTERLY.value:
                        quarters = (duration + 2) // 3
                        quarterly_amount = round(total_amount / quarters, 2)

                        for i in range(quarters):
                            if i == 0:
                                start_date = payment_start_date
                            else:
                                next_month = payment_start_date.month + (i * 3)
                                next_year = (
                                    payment_start_date.year + (next_month - 1) // 12
                                )
                                next_month = ((next_month - 1) % 12) + 1
                                start_date = date(next_year, next_year, 1)

                            last_day = monthrange(start_date.year, start_date.month)[1]
                            due_date = date(start_date.year, start_date.month, last_day)

                            contract_payment_data = {
                                "contract": contract.id,
                                "start_date": start_date,
                                "due_date": due_date,
                                "amount": quarterly_amount,
                            }

                            contract_payment_serializer = ContractPaymentSerializer(
                                data=contract_payment_data
                            )
                            if contract_payment_serializer.is_valid():
                                contract_payment_serializer.save()
                            else:
                                raise ValidationError(
                                    format_serializer_errors(
                                        contract_payment_serializer
                                    )
                                )
                    return Response(status=status.HTTP_200_OK)
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {"error": f"{err_message}"}, status=status.HTTP_400_BAD_REQUEST
                    )

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )
